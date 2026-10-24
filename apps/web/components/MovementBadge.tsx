"use client";

import React from "react";
import { TrendingUp, TrendingDown, Minus } from "lucide-react";

interface MovementBadgeProps {
  change?: number | null;
  value?: number | null;
  percentChange?: number | null;
  percent?: number | null;
  currency?: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export const MovementBadge: React.FC<MovementBadgeProps> = ({
  change,
  value,
  percentChange,
  percent,
  currency = "₹",
  size = "md",
  className = "",
}) => {
  const actualChange = change !== undefined ? change : value;
  const actualPercent = percentChange !== undefined ? percentChange : percent;

  if (actualChange === null || actualChange === undefined) {
    return (
      <span className={`inline-flex items-center space-x-1 font-mono text-slate-500 tabular-nums ${className}`}>
        <Minus className="h-3 w-3" />
        <span>---</span>
      </span>
    );
  }

  const isPositive = actualChange > 0;
  const isNegative = actualChange < 0;

  const textClass = isPositive
    ? "text-emerald-400 font-bold"
    : isNegative
    ? "text-coral-dark font-bold"
    : "text-slate-400";

  const bgClass = isPositive
    ? "bg-emerald-950/40 border-emerald-800/40"
    : isNegative
    ? "bg-red-950/40 border-coral/30"
    : "bg-surface-elevated border-border";

  const sizeClasses = {
    sm: "px-1.5 py-0.5 text-[10px]",
    md: "px-2 py-0.5 text-xs",
    lg: "px-2.5 py-1 text-sm",
  }[size];

  const formattedChange = Math.abs(actualChange).toFixed(2);
  const formattedPct = actualPercent !== null && actualPercent !== undefined ? Math.abs(actualPercent).toFixed(2) : null;

  return (
    <span
      className={`inline-flex items-center space-x-1.5 rounded border font-mono tabular-nums ${sizeClasses} ${bgClass} ${textClass} ${className}`}
    >
      {isPositive ? (
        <TrendingUp className="h-3 w-3 text-emerald-400 shrink-0" />
      ) : isNegative ? (
        <TrendingDown className="h-3 w-3 text-coral shrink-0" />
      ) : (
        <Minus className="h-3 w-3 text-slate-400 shrink-0" />
      )}
      <span>
        {isPositive ? "+" : isNegative ? "-" : ""}
        {currency}
        {formattedChange}
        {formattedPct !== null && ` (${isPositive ? "+" : isNegative ? "-" : ""}${formattedPct}%)`}
      </span>
    </span>
  );
};
