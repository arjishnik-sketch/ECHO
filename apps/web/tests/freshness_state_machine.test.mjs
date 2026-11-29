/**
 * ECHO Intelligence — Frontend Freshness State Machine and Telemetry Tests
 * 
 * Verifies:
 * 1. Successful refresh (data updates, freshness_status updates, timestamp updates)
 * 2. Failed refresh (transition to stale indicator; last successful timestamp RETAINED, not overwritten)
 * 3. Component unmount (inflight timers/requests aborted/cleaned up without leaks)
 * 4. Concurrency lock (overlapping requests blocked while request in flight)
 * 5. Unknown provider state (UNVERIFIED / UNAVAILABLE rendered with neutral badge, not broken UI)
 * 6. Recovery sequence (Normal -> Failed/Stale -> Recovered/Fresh)
 */

import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";

/**
 * Controller modeling MarketTickerRibbon & WatchlistPanel freshness state machine.
 */
class MarketDataFreshnessController {
  constructor() {
    this.state = {
      data: null,
      error: null,
      isStale: false,
      lastUpdated: null,
      loading: true,
      freshnessStatus: "UNAVAILABLE",
    };
    this.isFetchingRef = { current: false };
    this.isMounted = true;
    this.timerId = null;
    this.fetchCallsCount = 0;
  }

  mount(intervalMs = 30000, fetchFn) {
    this.isMounted = true;
    // Initial fetch
    this.executeRefresh(fetchFn);
    // Polling setup
    this.timerId = setInterval(() => {
      this.executeRefresh(fetchFn);
    }, intervalMs);
  }

  unmount() {
    this.isMounted = false;
    if (this.timerId) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
  }

  async executeRefresh(fetchFn) {
    if (this.isFetchingRef.current) {
      // Concurrency lock: reject concurrent fetch while one is in flight
      return false;
    }
    this.isFetchingRef.current = true;
    this.fetchCallsCount++;

    try {
      const response = await fetchFn();
      if (!this.isMounted) return false;

      this.state.data = response.data;
      this.state.freshnessStatus = response.freshnessStatus || "DELAYED_15M";
      this.state.error = null;
      this.state.isStale = false;
      this.state.lastUpdated = new Date();
      this.state.loading = false;
      return true;
    } catch (err) {
      if (!this.isMounted) return false;

      // Failed refresh: if we had prior data, mark stale; retain last successful timestamp
      if (this.state.data !== null) {
        this.state.isStale = true;
        this.state.freshnessStatus = "STALE";
        // CRITICAL: lastUpdated is RETAINED, NOT overwritten with failure time or null
      } else {
        this.state.error = err.message || "Market data unavailable";
        this.state.freshnessStatus = "UNAVAILABLE";
      }
      this.state.loading = false;
      return false;
    } finally {
      this.isFetchingRef.current = false;
    }
  }
}

/**
 * Helper representing the badge rendering resolution logic from MarketRegimeWidget.
 */
function resolveProviderBadge(feedStatus) {
  const normalizedStatus = feedStatus ? feedStatus.toUpperCase() : "UNAVAILABLE";
  const isLive = normalizedStatus === "REAL_TIME" || normalizedStatus === "LIVE";
  const isDelayed = normalizedStatus.includes("DELAYED");
  const isUnavailable = normalizedStatus === "UNAVAILABLE" || normalizedStatus === "UNKNOWN" || normalizedStatus === "UNVERIFIED";

  let dotClass = "bg-slate-500";
  let textClass = "text-slate-400";

  if (isLive) {
    dotClass = "bg-emerald-400 animate-pulse";
    textClass = "text-emerald-400";
  } else if (isDelayed) {
    dotClass = "bg-amber-400";
    textClass = "text-amber-400";
  } else if (isUnavailable) {
    dotClass = "bg-slate-500";
    textClass = "text-slate-400";
  }

  return {
    normalizedStatus,
    isLive,
    isDelayed,
    isUnavailable,
    dotClass,
    textClass,
    badgeText: `STATUS: ${normalizedStatus}`,
  };
}

describe("Frontend Freshness & Telemetry State Machine", () => {
  let controller;

  beforeEach(() => {
    controller = new MarketDataFreshnessController();
  });

  it("1. Successful refresh: updates data, freshness status, and timestamp", async () => {
    const mockApiResponse = {
      data: [{ symbol: "NIFTY50", price: 24150.25 }],
      freshnessStatus: "DELAYED_15M",
    };

    const success = await controller.executeRefresh(async () => mockApiResponse);

    assert.equal(success, true);
    assert.equal(controller.state.isStale, false);
    assert.equal(controller.state.freshnessStatus, "DELAYED_15M");
    assert.deepEqual(controller.state.data, mockApiResponse.data);
    assert.ok(controller.state.lastUpdated instanceof Date);
    assert.equal(controller.state.error, null);
    assert.equal(controller.state.loading, false);
  });

  it("2. Failed refresh: transitions to stale, RETAINS last successful timestamp unchanged", async () => {
    // Step A: Seed with successful fetch
    const initialTimestamp = new Date(Date.now() - 5000); // 5 seconds ago
    controller.state.data = [{ symbol: "NIFTY50", price: 24150.25 }];
    controller.state.lastUpdated = initialTimestamp;
    controller.state.freshnessStatus = "DELAYED_15M";
    controller.state.isStale = false;

    // Step B: Simulate network failure on refresh
    const success = await controller.executeRefresh(async () => {
      throw new Error("503 Upstream Service Unavailable");
    });

    assert.equal(success, false);
    assert.equal(controller.state.isStale, true);
    assert.equal(controller.state.freshnessStatus, "STALE");
    // Prior data must be preserved (not wiped or replaced with static mock)
    assert.deepEqual(controller.state.data, [{ symbol: "NIFTY50", price: 24150.25 }]);
    // Prior successful timestamp must be strictly RETAINED
    assert.equal(controller.state.lastUpdated.getTime(), initialTimestamp.getTime());
    assert.notEqual(controller.state.lastUpdated, null);
  });

  it("3. Component unmount: cleans up timers and ignores late inflight responses", async () => {
    let lateResolve;
    const pendingPromise = new Promise((resolve) => {
      lateResolve = resolve;
    });

    controller.mount(30000, () => pendingPromise);
    assert.equal(controller.isMounted, true);
    assert.ok(controller.timerId !== null);
    assert.equal(controller.isFetchingRef.current, true);

    // Unmount while request is inflight
    controller.unmount();
    assert.equal(controller.isMounted, false);
    assert.equal(controller.timerId, null);

    // Resolve late promise after unmount
    lateResolve({
      data: [{ symbol: "NIFTY50", price: 24200.0 }],
      freshnessStatus: "DELAYED_15M",
    });

    await pendingPromise;
    // Allow any microtasks to run
    await new Promise((r) => setTimeout(r, 10));

    // Controller state must NOT have updated after unmount
    assert.equal(controller.state.data, null);
    assert.equal(controller.state.lastUpdated, null);
  });

  it("4. Concurrency lock: blocks overlapping refresh requests while request in flight", async () => {
    let finishFirstFetch;
    const slowFetchPromise = new Promise((resolve) => {
      finishFirstFetch = resolve;
    });

    // Start first fetch (which hangs waiting for finishFirstFetch)
    const firstCallPromise = controller.executeRefresh(() => slowFetchPromise);

    // While first fetch is in flight, attempt second fetch
    assert.equal(controller.isFetchingRef.current, true);
    const secondCallResult = await controller.executeRefresh(async () => ({
      data: [{ symbol: "NIFTY50", price: 99999 }],
    }));

    // Second call should have been blocked by concurrency lock
    assert.equal(secondCallResult, false);
    assert.equal(controller.fetchCallsCount, 1);

    // Complete the first fetch
    finishFirstFetch({
      data: [{ symbol: "NIFTY50", price: 24150.25 }],
      freshnessStatus: "DELAYED_15M",
    });

    const firstCallResult = await firstCallPromise;
    assert.equal(firstCallResult, true);
    assert.equal(controller.isFetchingRef.current, false);
    assert.equal(controller.state.data[0].price, 24150.25);
  });

  it("5. Unknown/Unverified provider state: renders neutral badge without errors", () => {
    const unverifiedBadge = resolveProviderBadge("UNVERIFIED");
    assert.equal(unverifiedBadge.isUnavailable, true);
    assert.equal(unverifiedBadge.isLive, false);
    assert.equal(unverifiedBadge.isDelayed, false);
    assert.equal(unverifiedBadge.dotClass, "bg-slate-500");
    assert.equal(unverifiedBadge.textClass, "text-slate-400");
    assert.equal(unverifiedBadge.badgeText, "STATUS: UNVERIFIED");

    const unavailableBadge = resolveProviderBadge("UNAVAILABLE");
    assert.equal(unavailableBadge.isUnavailable, true);
    assert.equal(unavailableBadge.dotClass, "bg-slate-500");
    assert.equal(unavailableBadge.textClass, "text-slate-400");

    const nullBadge = resolveProviderBadge(null);
    assert.equal(nullBadge.isUnavailable, true);
    assert.equal(nullBadge.badgeText, "STATUS: UNAVAILABLE");

    const liveBadge = resolveProviderBadge("REAL_TIME");
    assert.equal(liveBadge.isLive, true);
    assert.equal(liveBadge.dotClass, "bg-emerald-400 animate-pulse");
    assert.equal(liveBadge.textClass, "text-emerald-400");

    const delayedBadge = resolveProviderBadge("DELAYED_15M");
    assert.equal(delayedBadge.isDelayed, true);
    assert.equal(delayedBadge.dotClass, "bg-amber-400");
    assert.equal(delayedBadge.textClass, "text-amber-400");
  });

  it("6. Complete recovery cycle: Normal -> Failed (Stale) -> Recovered (Fresh)", async () => {
    // 1. Initial success
    await controller.executeRefresh(async () => ({
      data: [{ symbol: "NIFTY50", price: 24000.0 }],
      freshnessStatus: "DELAYED_15M",
    }));
    const firstTimestamp = controller.state.lastUpdated;
    assert.equal(controller.state.isStale, false);
    assert.equal(controller.state.freshnessStatus, "DELAYED_15M");

    // Wait 50ms so timestamp would differ
    await new Promise((r) => setTimeout(r, 50));

    // 2. Transient failure
    await controller.executeRefresh(async () => {
      throw new Error("ETIMEDOUT");
    });
    assert.equal(controller.state.isStale, true);
    assert.equal(controller.state.freshnessStatus, "STALE");
    assert.equal(controller.state.lastUpdated.getTime(), firstTimestamp.getTime());

    // Wait 50ms
    await new Promise((r) => setTimeout(r, 50));

    // 3. Recovery
    await controller.executeRefresh(async () => ({
      data: [{ symbol: "NIFTY50", price: 24100.0 }],
      freshnessStatus: "DELAYED_15M",
    }));
    assert.equal(controller.state.isStale, false);
    assert.equal(controller.state.freshnessStatus, "DELAYED_15M");
    assert.equal(controller.state.data[0].price, 24100.0);
    assert.ok(controller.state.lastUpdated.getTime() > firstTimestamp.getTime());
  });
});
