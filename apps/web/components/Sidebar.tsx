"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  TrendingUp,
  Search,
  BarChart3,
  Zap,
  History,
  Database,
  Settings,
  Radar,
  SlidersHorizontal,
  ShieldCheck,
  Compass,
  Microscope,
  Briefcase,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
  shortcut: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Terminal", href: "/", icon: LayoutDashboard, shortcut: "1" },
  { label: "Markets", href: "/markets", icon: TrendingUp, shortcut: "2" },
  { label: "Scanner", href: "/scanner", icon: SlidersHorizontal, shortcut: "3" },
  { label: "Deep Stock Analysis", href: "/instruments/1", icon: Microscope, shortcut: "4" },
  { label: "Prediction Lab", href: "/predictions", icon: ShieldCheck, shortcut: "5" },
  { label: "Backtesting & Metrics", href: "/backtesting", icon: History, shortcut: "6" },
  { label: "Portfolio Intelligence", href: "/portfolio", icon: Briefcase, shortcut: "7" },
  { label: "Analogue Explorer", href: "/analogue", icon: Search, shortcut: "8" },
  { label: "Autonomous Discovery", href: "/discovery", icon: Compass, shortcut: "" },
  { label: "Universe Indexing", href: "/universe", icon: Database, shortcut: "" },
  { label: "Settings", href: "/settings", icon: Settings, shortcut: "" },
];

export const Sidebar: React.FC<{
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}> = ({ isCollapsed = false, onToggleCollapse }) => {
  const pathname = usePathname();

  return (
    <aside
      className={`fixed left-0 top-0 z-40 flex h-screen flex-col border-r border-border bg-[#070b14] text-slate-300 transition-all duration-200 ${
        isCollapsed ? "w-16" : "w-60"
      }`}
    >
      {/* Brand Header */}
      <div className="flex h-14 items-center justify-between px-4 border-b border-border bg-surface">
        <div className="flex items-center space-x-2.5 overflow-hidden">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/20 text-primary border border-primary/30 shrink-0">
            <Radar className="h-4 w-4 animate-pulse" />
          </div>
          {!isCollapsed && (
            <div className="flex flex-col truncate">
              <span className="text-sm font-bold tracking-wider text-white font-mono">ECHO</span>
              <span className="text-[9px] tracking-widest text-slate-500 uppercase font-mono">
                Terminal
              </span>
            </div>
          )}
        </div>

        {onToggleCollapse && (
          <button
            onClick={onToggleCollapse}
            className="rounded p-1 text-slate-500 hover:text-white transition-colors"
            title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {isCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 space-y-1 px-2 py-3 overflow-y-auto scrollbar-none font-mono">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive =
            pathname === item.href ||
            (item.href !== "/" && pathname.startsWith(item.href));

          return (
            <Link
              key={item.href}
              href={item.href}
              title={`${item.label} ${item.shortcut ? `[${item.shortcut}]` : ""}`}
              className={`flex items-center rounded-lg py-2 px-2.5 text-xs font-medium transition-all group ${
                isActive
                  ? "bg-primary/10 text-primary border-l-2 border-primary font-semibold"
                  : "text-slate-400 hover:bg-surface-elevated hover:text-white"
              } ${isCollapsed ? "justify-center" : "justify-between"}`}
            >
              <div className="flex items-center space-x-2.5 min-w-0">
                <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-primary" : "text-slate-400 group-hover:text-slate-200"}`} />
                {!isCollapsed && <span className="truncate">{item.label}</span>}
              </div>

              {!isCollapsed && item.shortcut && (
                <span className="text-[10px] text-slate-600 font-mono group-hover:text-slate-400">
                  [{item.shortcut}]
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer Info */}
      <div className="border-t border-border p-3 text-[10px] text-slate-500 font-mono bg-surface">
        {!isCollapsed ? (
          <div className="flex items-center justify-between">
            <span>ECHO v13.0</span>
            <span className="flex items-center space-x-1 text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
              <span>TERMINAL OK</span>
            </span>
          </div>
        ) : (
          <div className="flex justify-center">
            <span className="h-2 w-2 rounded-full bg-emerald-400" title="Terminal Operational"></span>
          </div>
        )}
      </div>
    </aside>
  );
};
