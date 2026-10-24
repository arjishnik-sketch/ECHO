"use client";

import React, { useEffect, useState } from "react";
import { Clock } from "lucide-react";

export const MarketStatusBadge: React.FC<{ className?: string }> = ({ className = "" }) => {
  const [sessionStatus, setSessionStatus] = useState<{
    label: string;
    state: "OPEN" | "CLOSED" | "POST_MARKET";
    timeStr: string;
  }>({
    label: "NSE/BSE: CHECKING",
    state: "CLOSED",
    timeStr: "",
  });

  useEffect(() => {
    const updateSession = () => {
      // Calculate IST time (UTC + 5:30)
      const now = new Date();
      const utcMs = now.getTime() + now.getTimezoneOffset() * 60000;
      const istDate = new Date(utcMs + 5.5 * 3600000);

      const day = istDate.getDay(); // 0 is Sunday, 6 is Saturday
      const hours = istDate.getHours();
      const minutes = istDate.getMinutes();
      const totalMinutes = hours * 60 + minutes;

      const timeFormatted = istDate.toLocaleTimeString("en-IN", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      });

      // Regular market: Mon-Fri 09:15 to 15:30 (555 to 930 mins)
      const isWeekday = day >= 1 && day <= 5;
      const isMarketOpen = isWeekday && totalMinutes >= 555 && totalMinutes < 930;
      const isPostMarket = isWeekday && totalMinutes >= 930 && totalMinutes <= 960; // 15:30 to 16:00

      if (isMarketOpen) {
        setSessionStatus({
          label: "NSE/BSE: OPEN",
          state: "OPEN",
          timeStr: `${timeFormatted} IST`,
        });
      } else if (isPostMarket) {
        setSessionStatus({
          label: "NSE/BSE: POST-MKT",
          state: "POST_MARKET",
          timeStr: `${timeFormatted} IST`,
        });
      } else {
        setSessionStatus({
          label: "NSE/BSE: CLOSED",
          state: "CLOSED",
          timeStr: `${timeFormatted} IST`,
        });
      }
    };

    updateSession();
    const interval = setInterval(updateSession, 1000);
    return () => clearInterval(interval);
  }, []);

  const badgeStyle = {
    OPEN: "border-emerald-800/60 bg-emerald-950/40 text-emerald-400",
    POST_MARKET: "border-amber-800/60 bg-amber-950/40 text-amber-300",
    CLOSED: "border-border bg-surface-elevated/60 text-slate-400",
  }[sessionStatus.state];

  const dotStyle = {
    OPEN: "bg-emerald-400 animate-pulse",
    POST_MARKET: "bg-amber-400",
    CLOSED: "bg-slate-500",
  }[sessionStatus.state];

  return (
    <div
      className={`inline-flex items-center space-x-2 rounded border px-2.5 py-1 text-xs font-mono tabular-nums ${badgeStyle} ${className}`}
      title={`Indian Equities Session (Asia/Kolkata regular hours: 09:15 - 15:30 IST Mon-Fri). Current IST: ${sessionStatus.timeStr}`}
    >
      <span className={`h-2 w-2 rounded-full ${dotStyle}`} />
      <span className="font-semibold">{sessionStatus.label}</span>
      <span className="text-[10px] text-slate-500 hidden lg:inline">({sessionStatus.timeStr})</span>
    </div>
  );
};
