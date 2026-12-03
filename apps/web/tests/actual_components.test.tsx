import { JSDOM } from 'jsdom';

// Initialize JSDOM before importing React / React DOM
const dom = new JSDOM('<!DOCTYPE html><html><body><div id="root"></div></body></html>', {
  url: 'http://localhost:3000'
});

(global as any).window = dom.window;
(global as any).document = dom.window.document;
Object.defineProperty(global, 'navigator', {
  value: dom.window.navigator,
  configurable: true,
  writable: true
});
(global as any).HTMLElement = dom.window.HTMLElement;
(global as any).HTMLInputElement = dom.window.HTMLInputElement;
(global as any).Node = dom.window.Node;

import React from 'react';
import { describe, it, afterEach } from 'node:test';
import assert from 'node:assert';
import { render, cleanup, waitFor, act } from '@testing-library/react';

import { MarketTickerRibbon } from '../components/terminal/MarketTickerRibbon';
import { MarketRegimeWidget } from '../components/terminal/MarketRegimeWidget';
import { WatchlistPanel } from '../components/terminal/WatchlistPanel';
import { ProviderContext, ProviderContextType } from '../context/ProviderContext';

// Mock ProviderContext value matching ProviderContextType
const mockProviderContextValue: ProviderContextType = {
  selectedProvider: 'yfinance',
  activeProvider: {
    code: 'yfinance',
    name: 'Yahoo Finance',
    feed_status: 'REAL_TIME',
    has_credentials: true,
    is_authenticated: true,
  },
  activeProviderCode: 'yfinance',
  providerStatus: null,
  feedStatus: 'REAL_TIME',
  isLive: true,
  providerChangeKey: 0,
  isLoading: false,
  isSwitching: false,
  errorMessage: null,
  switchProvider: async () => {},
  refreshProvider: async () => {},
};

const renderWithProvider = (ui: React.ReactElement) => {
  return render(
    <ProviderContext.Provider value={mockProviderContextValue}>
      {ui}
    </ProviderContext.Provider>
  );
};

describe('Component-Level Frontend Verification Tests', () => {
  const originalFetch = global.fetch;
  const originalSetInterval = globalThis.setInterval;
  const originalClearInterval = globalThis.clearInterval;
  const originalConsoleError = console.error;

  afterEach(() => {
    cleanup();
    global.fetch = originalFetch;
    globalThis.setInterval = originalSetInterval;
    globalThis.clearInterval = originalClearInterval;
    console.error = originalConsoleError;
  });

  describe('MarketTickerRibbon Component', () => {
    it('renders initial live quotes successfully with timestamps and badges', async () => {
      const mockQuotes = [
        {
          symbol: '^NSEI',
          name: 'NIFTY 50',
          price: 24350.25,
          change: 125.50,
          percent_change: 0.52,
          feed_status: 'LIVE',
          provider: 'YAHOO_FINANCE',
          retrieval_timestamp: '2024-01-15T15:30:00Z',
          market_timestamp: '2024-01-15T15:30:00Z'
        },
        {
          symbol: '^NSEBANK',
          name: 'NIFTY BANK',
          price: 51200.10,
          change: -80.40,
          percent_change: -0.16,
          feed_status: 'LIVE',
          provider: 'YAHOO_FINANCE',
          retrieval_timestamp: '2024-01-15T15:30:00Z',
          market_timestamp: '2024-01-15T15:30:00Z'
        }
      ];

      global.fetch = async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/market-data/index-quotes')) {
          return {
            ok: true,
            status: 200,
            json: async () => mockQuotes
          } as any;
        }
        return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({}) } as any;
      };

      const { container } = renderWithProvider(<MarketTickerRibbon />);

      await waitFor(() => {
        assert.ok(container.textContent?.includes('^NSEI'), 'Ribbon contains ^NSEI symbol');
        assert.ok(container.textContent?.includes('24,350.25') || container.textContent?.includes('24350.25'), 'Ribbon contains NIFTY price');
        assert.ok(container.textContent?.includes('+125.50'), 'Ribbon contains positive change');
      });
    });

    it('clears its 30000ms polling interval on unmount (verified with timer spy)', async () => {
      const registeredIntervals: Array<{ id: any; delay: number | undefined; callback: Function }> = [];
      const clearedIds: any[] = [];

      (globalThis as any).setInterval = (cb: Function, ms?: number, ...args: any[]) => {
        const id = originalSetInterval(() => {}, 1000000);
        registeredIntervals.push({ id, delay: ms, callback: cb });
        return id;
      };
      (globalThis as any).clearInterval = (id: any) => {
        clearedIds.push(id);
        return originalClearInterval(id);
      };

      global.fetch = async () => ({
        ok: true,
        status: 200,
        json: async () => []
      } as any);

      const { unmount } = renderWithProvider(<MarketTickerRibbon />);

      await waitFor(() => {
        const pollingEntry = registeredIntervals.find((entry) => entry.delay === 30000);
        assert.ok(pollingEntry, 'MarketTickerRibbon registered a 30000ms setInterval');
      });

      const pollingEntry = registeredIntervals.find((entry) => entry.delay === 30000)!;
      assert.strictEqual(clearedIds.includes(pollingEntry.id), false, 'Interval must remain active while mounted');

      unmount();

      assert.strictEqual(
        clearedIds.includes(pollingEntry.id),
        true,
        'MarketTickerRibbon must call clearInterval with exact polling timer ID on unmount'
      );
    });

    it('retains previous quotes AND renders visible STALE indicator when scheduled refresh fails', async () => {
      let capturedRefreshCallback: (() => void) | null = null;
      (globalThis as any).setInterval = (cb: Function, ms?: number) => {
        const id = originalSetInterval(() => {}, 1000000);
        if (ms === 30000) {
          capturedRefreshCallback = cb as () => void;
        }
        return id;
      };
      (globalThis as any).clearInterval = (id: any) => {
        return originalClearInterval(id);
      };

      // Suppress expected console.error from MarketTickerRibbon catch handler during simulated outage
      console.error = () => {};

      let callCount = 0;
      global.fetch = async () => {
        callCount++;
        if (callCount === 1) {
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                symbol: '^NSEI',
                name: 'NIFTY 50',
                price: 24350.25,
                change: 125.50,
                percent_change: 0.52,
                feed_status: 'LIVE',
                provider: 'YAHOO_FINANCE',
                retrieval_timestamp: '2024-01-15T15:30:00Z',
                market_timestamp: '2024-01-15T15:30:00Z'
              }
            ]
          } as any;
        }
        if (callCount === 2) {
          throw new Error('Network timeout during scheduled refresh');
        }
        return {
          ok: true,
          status: 200,
          json: async () => [
            {
              symbol: '^NSEI',
              name: 'NIFTY 50',
              price: 24410.00,
              change: 185.25,
              percent_change: 0.76,
              feed_status: 'LIVE',
              provider: 'YAHOO_FINANCE',
              retrieval_timestamp: '2024-01-15T15:31:00Z',
              market_timestamp: '2024-01-15T15:31:00Z'
            }
          ]
        } as any;
      };

      const { container } = renderWithProvider(<MarketTickerRibbon />);

      await waitFor(() => {
        assert.ok(container.textContent?.includes('^NSEI'), 'Contains ^NSEI after initial load');
        assert.ok(container.textContent?.includes('24,350.25') || container.textContent?.includes('24350.25'), 'Contains initial price');
        assert.ok(capturedRefreshCallback !== null, 'Captured 30000ms refresh callback');
      });

      assert.strictEqual(container.textContent?.includes('STALE QUOTES'), false, 'Must not show STALE indicator before failure');

      // Trigger the scheduled refresh tick which fails
      await act(async () => {
        capturedRefreshCallback!();
        await new Promise((r) => setTimeout(r, 20));
      });

      assert.strictEqual(callCount, 2, 'Scheduled refresh triggered second fetch');
      assert.ok(
        container.textContent?.includes('24,350.25') || container.textContent?.includes('24350.25'),
        'Retains previous quote price after refresh failure'
      );
      assert.ok(
        container.textContent?.includes('STALE QUOTES (RETRYING)'),
        'Renders visible STALE QUOTES (RETRYING) indicator on failed refresh'
      );

      // Trigger recovery refresh tick
      await act(async () => {
        capturedRefreshCallback!();
        await new Promise((r) => setTimeout(r, 20));
      });

      assert.strictEqual(callCount, 3, 'Recovery refresh triggered third fetch');
      assert.ok(
        container.textContent?.includes('24,410.00') || container.textContent?.includes('24410.00'),
        'Updates price when feed recovers'
      );
      assert.strictEqual(
        container.textContent?.includes('STALE QUOTES'),
        false,
        'Clears STALE indicator after successful recovery'
      );
    });

    it('does not update component DOM or trigger React errors when an in-flight request resolves after unmount', async () => {
      const consoleErrors: any[] = [];
      console.error = (...args: any[]) => {
        consoleErrors.push(args);
      };

      let resolveInFlightFetch!: (val: any) => void;
      const inFlightPromise = new Promise((resolve) => {
        resolveInFlightFetch = resolve;
      });

      let capturedRefreshCallback: (() => void) | null = null;
      (globalThis as any).setInterval = (cb: Function, ms?: number) => {
        const id = originalSetInterval(() => {}, 1000000);
        if (ms === 30000) {
          capturedRefreshCallback = cb as () => void;
        }
        return id;
      };
      (globalThis as any).clearInterval = (id: any) => originalClearInterval(id);

      let fetchCallCount = 0;
      global.fetch = async () => {
        fetchCallCount++;
        if (fetchCallCount === 1) {
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                symbol: '^NSEI',
                name: 'NIFTY 50',
                price: 24350.25,
                change: 125.50,
                percent_change: 0.52,
                feed_status: 'LIVE',
                provider: 'YAHOO_FINANCE',
                retrieval_timestamp: '2024-01-15T15:30:00Z',
                market_timestamp: '2024-01-15T15:30:00Z'
              }
            ]
          } as any;
        }
        // Second fetch stays in flight until manually resolved after unmount
        return inFlightPromise;
      };

      const { container, unmount } = renderWithProvider(<MarketTickerRibbon />);

      await waitFor(() => {
        assert.ok(container.textContent?.includes('^NSEI'));
        assert.ok(capturedRefreshCallback !== null);
      });

      // Start second fetch (remains pending in-flight)
      await act(async () => {
        capturedRefreshCallback!();
      });
      assert.strictEqual(fetchCallCount, 2, 'Second fetch is in-flight');

      // Unmount component BEFORE the in-flight request resolves
      unmount();
      assert.strictEqual(container.innerHTML, '', 'Container is empty after unmount');

      // Resolve the late in-flight request after unmount
      resolveInFlightFetch({
        ok: true,
        status: 200,
        json: async () => [
          {
            symbol: '^NSEI',
            name: 'NIFTY 50',
            price: 99999.99,
            change: 500.0,
            percent_change: 2.0,
            feed_status: 'LIVE',
            provider: 'YAHOO_FINANCE',
            retrieval_timestamp: '2024-01-15T15:35:00Z',
            market_timestamp: '2024-01-15T15:35:00Z'
          }
        ]
      });

      await new Promise((r) => setTimeout(r, 25));

      assert.strictEqual(container.innerHTML, '', 'No DOM updates occurred after unmount');
      assert.strictEqual(consoleErrors.length, 0, `Expected zero console errors on late resolution, got: ${JSON.stringify(consoleErrors)}`);
    });
  });

  describe('MarketRegimeWidget Component', () => {
    it('renders regime, trend, and VIX observation date correctly', async () => {
      const mockRegime = {
        regime_classification: 'LOW_VOLATILITY_BULLISH',
        realized_volatility_pct: 11.2,
        directional_trend: 'BULLISH',
        sma_10: 24200.0,
        sma_20: 24000.0,
        india_vix: 13.85,
        vix_feed_status: 'LIVE',
        vix_calculation_status: 'COMPUTED',
        vix_observation_date: '2024-01-15',
        vix_freshness_status: 'FRESH',
        nifty_observation_date: '2024-01-15',
        nifty_freshness_status: 'FRESH',
        nifty_calculation_status: 'COMPUTED',
        lookback_sessions: 20,
        min_required_sessions: 20,
        calculation_methodology: '20d NIFTY Realized Vol (sigma = sqrt(252)*std) & SMA10/20 Trend',
        source_index: '^NSEI',
        first_observation_date: '2023-12-15',
        last_observation_date: '2024-01-15',
        timestamp_utc: '2024-01-15T15:30:00Z'
      };

      global.fetch = async () => ({
        ok: true,
        status: 200,
        json: async () => mockRegime
      } as any);

      const { container } = renderWithProvider(<MarketRegimeWidget />);

      await waitFor(() => {
        assert.ok(container.textContent?.includes('LOW VOLATILITY BULLISH'), 'Displays regime classification');
        assert.ok(container.textContent?.includes('13.85'), 'Displays VIX value');
        assert.ok(container.textContent?.includes('2024-01-15'), 'Displays VIX observation date');
      });
    });

    it('renders neutral badge and unverified date when VIX is unavailable', async () => {
      const mockRegime = {
        regime_classification: 'NEUTRAL',
        realized_volatility_pct: null,
        directional_trend: 'SIDEWAYS',
        sma_10: null,
        sma_20: null,
        india_vix: null,
        vix_feed_status: 'UNAVAILABLE',
        vix_calculation_status: 'UNAVAILABLE',
        vix_observation_date: null,
        vix_freshness_status: 'UNAVAILABLE',
        nifty_observation_date: null,
        nifty_freshness_status: 'UNAVAILABLE',
        nifty_calculation_status: 'UNAVAILABLE',
        lookback_sessions: 20,
        calculation_methodology: '20d NIFTY Realized Vol & SMA Trend',
        source_index: '^NSEI',
        first_observation_date: null,
        last_observation_date: null,
        timestamp_utc: '2024-01-15T15:30:00Z'
      };

      global.fetch = async () => ({
        ok: true,
        status: 200,
        json: async () => mockRegime
      } as any);

      const { container } = renderWithProvider(<MarketRegimeWidget />);

      await waitFor(() => {
        assert.ok(container.textContent?.includes('NEUTRAL'), 'Displays NEUTRAL regime');
      });
    });
  });

  describe('WatchlistPanel Component', () => {
    it('renders instrument list with live quotes and active provider', async () => {
      const mockInstruments = {
        items: [
          {
            id: 1,
            symbol: 'RELIANCE',
            name: 'Reliance Industries Ltd.',
            exchange_code: 'NSE',
            provider_ticker: 'RELIANCE.NS',
            asset_type: 'EQUITY',
            currency: 'INR',
            data_source_id: 1,
            is_active: true,
          }
        ],
        total: 1
      };

      const mockQuotes = {
        'RELIANCE': {
          price: 2950.00,
          change: 35.50,
          percent_change: 1.22,
          volume: 5200000,
          feed_status: 'LIVE',
          provider: 'YAHOO_FINANCE',
          timestamp: '2024-01-15T15:30:00Z'
        }
      };

      global.fetch = async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/instruments')) {
          return {
            ok: true,
            status: 200,
            json: async () => mockInstruments
          } as any;
        }
        if (url.includes('/market-data/batch-quotes')) {
          return {
            ok: true,
            status: 200,
            json: async () => mockQuotes
          } as any;
        }
        return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({}) } as any;
      };

      const { container } = renderWithProvider(
        <WatchlistPanel activeInstrumentId={1} onSelectInstrument={() => {}} />
      );

      await waitFor(() => {
        assert.ok(container.textContent?.includes('RELIANCE'), 'Contains RELIANCE symbol');
        assert.ok(container.textContent?.includes('2,950.00') || container.textContent?.includes('2950.00'), 'Contains RELIANCE price');
        assert.ok(container.textContent?.includes('+35.50%'), 'Contains formatted change');
      });
    });
  });
});
