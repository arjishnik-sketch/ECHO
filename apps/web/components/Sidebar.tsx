"use client";

import React from "react";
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
} from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Overview", href: "/", icon: LayoutDashboard },
  { label: "Autonomous Discovery", href: "/discovery", icon: Compass },
  { label: "Deep Stock Analysis", href: "/instruments/1", icon: Microscope },
  { label: "Markets", href: "/markets", icon: TrendingUp },
  { label: "Market Scanner", href: "/scanner", icon: SlidersHorizontal },
  { label: "Validation Ledger", href: "/predictions", icon: ShieldCheck },
  { label: "Universe Indexing", href: "/universe", icon: Database },
  { label: "Analogue Explorer", href: "/analogue", icon: Search },
  { label: "Forecast", href: "/forecast", icon: BarChart3 },
  { label: "Signals", href: "/signals", icon: Zap },
  { label: "Backtesting", href: "/backtesting", icon: History },
  { label: "Settings", href: "/settings", icon: Settings },
];

export const Sidebar: React.FC = () => {
  const pathname = usePathname();

  return (
    <aside className="fixed left-0 top-0 z-40 flex h-screen w-64 flex-col border-r border-border bg-surface text-slate-300">
      {/* Brand Header */}
      <div className="flex h-16 items-center px-6 border-b border-border">
        <div className="flex items-center space-x-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/20 text-primary border border-primary/30">
            <Radar className="h-5 w-5 animate-pulse" />
          </div>
          <div>
            <div className="text-base font-bold tracking-wider text-white">ECHO</div>
            <div className="text-[10px] tracking-widest text-slate-400 uppercase font-mono">
              Intelligence
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 space-y-1.5 px-3 py-6">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;

          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center space-x-3 rounded-lg px-3.5 py-2.5 text-sm font-medium transition-all ${
                isActive
                  ? "bg-primary/10 text-primary border-l-2 border-primary font-semibold shadow-sm"
                  : "text-slate-400 hover:bg-surface-elevated hover:text-white"
              }`}
            >
              <Icon className={`h-4 w-4 ${isActive ? "text-primary" : "text-slate-400"}`} />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      {/* Footer Info */}
      <div className="border-t border-border p-4 text-xs text-slate-500">
        <div className="flex items-center justify-between font-mono">
          <span>v0.1.0-alpha</span>
          <span className="flex items-center space-x-1.5 text-emerald-400">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
            <span>SYSTEM READY</span>
          </span>
        </div>
      </div>
    </aside>
  );
};
