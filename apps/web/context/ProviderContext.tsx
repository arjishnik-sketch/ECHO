"use client";

import React, { createContext, useContext, useEffect, useState, useCallback, ReactNode } from "react";
import { fetchActiveProviderStatus, selectActiveProvider, ActiveProviderStatus } from "@/lib/api";

export type MarketDataProvider = "samco" | "yfinance";

export interface ProviderInfo {
  code: string;
  name: string;
  feed_status: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";
  has_credentials: boolean;
  is_authenticated: boolean;
}

export interface ProviderContextType {
  selectedProvider: MarketDataProvider;
  activeProvider: ProviderInfo;
  activeProviderCode: string;
  providerStatus: ActiveProviderStatus | null;
  feedStatus: "REAL_TIME" | "DELAYED" | "HISTORICAL" | "STALE" | "UNAVAILABLE";
  isLive: boolean;
  providerChangeKey: number;
  isLoading: boolean;
  isSwitching: boolean;
  errorMessage: string | null;
  switchProvider: (provider: MarketDataProvider) => Promise<void>;
  refreshProvider: () => Promise<void>;
}

export const ProviderContext = createContext<ProviderContextType | undefined>(undefined);

const LOCAL_STORAGE_KEY = "echo_selected_provider";

export const ProviderProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [selectedProvider, setSelectedProviderState] = useState<MarketDataProvider>("yfinance");
  const [activeProviderCode, setActiveProviderCode] = useState<string>("yfinance");
  const [providerStatus, setProviderStatus] = useState<ActiveProviderStatus | null>(null);
  const [providerChangeKey, setProviderChangeKey] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSwitching, setIsSwitching] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Initialize from localStorage and sync with backend
  const refreshProvider = useCallback(async () => {
    try {
      const status = await fetchActiveProviderStatus();
      setProviderStatus(status);
      setActiveProviderCode(status.active_provider);

      // Reconcile local storage
      const stored = typeof window !== "undefined" ? localStorage.getItem(LOCAL_STORAGE_KEY) : null;
      if (stored === "samco" || stored === "yfinance") {
        setSelectedProviderState(stored);
      } else {
        setSelectedProviderState(status.active_provider === "samco" ? "samco" : "yfinance");
      }
    } catch (err: any) {
      console.warn("Could not fetch active provider status:", err);
      setErrorMessage(err.message || "Failed to load provider status");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProvider();
  }, [refreshProvider]);

  const switchProvider = async (provider: MarketDataProvider) => {
    setIsSwitching(true);
    setErrorMessage(null);
    try {
      // 1. Persist local UI preference
      setSelectedProviderState(provider);
      if (typeof window !== "undefined") {
        localStorage.setItem(LOCAL_STORAGE_KEY, provider);
      }

      // 2. Request backend provider selection
      const status = await selectActiveProvider(provider);
      setProviderStatus(status);
      setActiveProviderCode(status.active_provider);

      // 3. Increment change key to invalidate stale caches across all pages
      setProviderChangeKey((prev) => prev + 1);
    } catch (err: any) {
      console.error("Failed to switch provider:", err);
      setErrorMessage(err.message || "Failed to switch provider");
    } finally {
      setIsSwitching(false);
    }
  };

  const feedStatus = providerStatus?.feed_status || (selectedProvider === "yfinance" ? "DELAYED" : "UNAVAILABLE");
  const isLive = feedStatus === "REAL_TIME";

  const activeProvider: ProviderInfo = {
    code: activeProviderCode,
    name: providerStatus?.name || (activeProviderCode === "samco" ? "Samco Trade API" : "Yahoo Finance"),
    feed_status: feedStatus,
    has_credentials: providerStatus?.credentials_present ?? false,
    is_authenticated: providerStatus?.authenticated ?? false,
  };

  return (
    <ProviderContext.Provider
      value={{
        selectedProvider,
        activeProvider,
        activeProviderCode,
        providerStatus,
        feedStatus,
        isLive,
        providerChangeKey,
        isLoading,
        isSwitching,
        errorMessage,
        switchProvider,
        refreshProvider,
      }}
    >
      {children}
    </ProviderContext.Provider>
  );
};

export const useProvider = (): ProviderContextType => {
  const context = useContext(ProviderContext);
  if (!context) {
    throw new Error("useProvider must be used within a ProviderProvider");
  }
  return context;
};
