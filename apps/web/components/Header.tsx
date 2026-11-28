"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Database, Clock, ExternalLink, Search, Keyboard } from "lucide-react";
import { fetchHealth, HealthResponse } from "@/lib/api";
import { ProviderSelector } from "@/components/ProviderSelector";
import { MarketStatusBadge } from "@/components/MarketStatusBadge";
import { CommandPalette } from "@/components/CommandPalette";
import { KeyboardShortcutsModal } from "@/components/KeyboardShortcutsModal";

export const Header: React.FC = () => {
  const router = useRouter();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [currentTime, setCurrentTime] = useState<string>("");
  const [isPaletteOpen, setIsPaletteOpen] = useState<boolean>(false);
  const [isShortcutsOpen, setIsShortcutsOpen] = useState<boolean>(false);

  useEffect(() => {
    const updateClock = () => {
      const now = new Date();
      setCurrentTime(now.toUTCString().replace("GMT", "UTC"));
    };
    updateClock();
    const interval = setInterval(updateClock, 1000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch((err) => console.error("Header health check failed:", err));
  }, []);

  // Global Keyboard Shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't capture when typing in inputs/textareas
      const target = e.target as HTMLElement;
      if (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable) {
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setIsPaletteOpen((prev) => !prev);
      } else if (e.key === "?" && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        setIsShortcutsOpen((prev) => !prev);
      } else if (e.key === "1") {
        e.preventDefault();
        router.push("/");
      } else if (e.key === "2") {
        e.preventDefault();
        router.push("/markets");
      } else if (e.key === "3") {
        e.preventDefault();
        router.push("/scanner");
      } else if (e.key === "4") {
        e.preventDefault();
        router.push("/instruments/1");
      } else if (e.key === "5") {
        e.preventDefault();
        router.push("/predictions");
      } else if (e.key === "6") {
        e.preventDefault();
        router.push("/backtesting");
      } else if (e.key === "7") {
        e.preventDefault();
        router.push("/portfolio");
      } else if (e.key === "8") {
        e.preventDefault();
        router.push("/analogue");
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [router]);

  return (
    <>
      <header className="sticky top-0 z-30 flex h-14 w-full items-center justify-between border-b border-border bg-[#070b14]/90 px-4 lg:px-6 backdrop-blur-xl font-mono text-xs">
        {/* Title & Global Search Trigger */}
        <div className="flex items-center space-x-3">
          <button
            onClick={() => setIsPaletteOpen(true)}
            className="flex items-center space-x-2 rounded-lg border border-border bg-surface-elevated/80 px-3 py-1.5 text-slate-400 hover:text-white hover:border-primary/50 transition-all text-xs"
            title="Press Ctrl+K to search instruments or run commands"
          >
            <Search className="h-3.5 w-3.5 text-primary" />
            <span className="hidden sm:inline text-slate-300">Search symbols & commands...</span>
            <kbd className="hidden md:inline rounded bg-[#0a0f1d] px-1.5 py-0.5 text-[10px] text-slate-400 border border-border">
              Ctrl+K
            </kbd>
          </button>
        </div>

        {/* Reusable Terminal Header Controls */}
        <div className="flex items-center space-x-2.5">
          {/* Indian Market Session Indicator */}
          <MarketStatusBadge />

          {/* Persistent Provider Selector */}
          <ProviderSelector />

          {/* Database Connectivity Status */}
          <div
            className="flex items-center space-x-1.5 text-xs bg-surface-elevated/70 px-2 py-1.5 rounded-lg border border-border"
            title={health?.database_connected ? "PostgreSQL 16 connection verified" : "Database connection pending"}
          >
            <Database
              className={`h-3.5 w-3.5 ${
                health?.database_connected ? "text-emerald-400" : "text-amber-400"
              }`}
            />
            <span className={health?.database_connected ? "text-emerald-400" : "text-amber-400"}>
              {health?.database_connected ? "PG: OK" : "PG: DOWN"}
            </span>
          </div>

          {/* Normalized UTC Clock */}
          <div className="flex items-center space-x-1.5 text-slate-400 bg-surface-elevated/70 px-2.5 py-1.5 rounded-lg border border-border tabular-nums hidden sm:flex">
            <Clock className="h-3.5 w-3.5 text-primary" />
            <span>{currentTime || "UTC"}</span>
          </div>

          {/* Keyboard Shortcuts Cheatsheet Trigger */}
          <button
            onClick={() => setIsShortcutsOpen(true)}
            className="p-1.5 rounded-lg border border-border bg-surface-elevated/70 text-slate-400 hover:text-white transition-colors"
            title="Keyboard Shortcuts (?)"
          >
            <Keyboard className="h-3.5 w-3.5" />
          </button>

          {/* Swagger Docs Link */}
          <a
            href="http://localhost:8000/api/v1/docs"
            target="_blank"
            rel="noreferrer"
            className="flex items-center space-x-1 text-slate-400 hover:text-primary transition-colors px-2 py-1.5 rounded hover:bg-surface-elevated"
            title="Interactive API Swagger Documentation"
          >
            <span>DOCS</span>
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </header>

      {/* Global Command Palette Modal */}
      <CommandPalette isOpen={isPaletteOpen} onClose={() => setIsPaletteOpen(false)} />

      {/* Keyboard Shortcuts Modal */}
      <KeyboardShortcutsModal isOpen={isShortcutsOpen} onClose={() => setIsShortcutsOpen(false)} />
    </>
  );
};
