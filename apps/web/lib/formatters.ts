/**
 * Centralized Financial and Numerical Formatting Utilities for ECHO Workstation.
 * Guarantees tabular numeral alignment, truthful currency symbols, and clean timestamp presentation.
 */

export function formatPrice(val: number | string | null | undefined, currency: string = "INR"): string {
  if (val === null || val === undefined || isNaN(Number(val))) return "—";
  const num = Number(val);
  const sym = currency.toUpperCase() === "USD" ? "$" : "₹";
  return `${sym}${num.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatChange(val: number | string | null | undefined): { text: string; isPositive: boolean; isNegative: boolean } {
  if (val === null || val === undefined || isNaN(Number(val))) {
    return { text: "—", isPositive: false, isNegative: false };
  }
  const num = Number(val);
  const sign = num > 0 ? "+" : "";
  const text = `${sign}${num.toFixed(2)}%`;
  return {
    text,
    isPositive: num > 0,
    isNegative: num < 0,
  };
}

export function formatVolume(val: number | string | null | undefined): string {
  if (val === null || val === undefined || isNaN(Number(val))) return "—";
  const num = Number(val);
  if (num >= 10_000_000) return `${(num / 10_000_000).toFixed(2)} Cr`;
  if (num >= 100_000) return `${(num / 100_000).toFixed(2)} L`;
  if (num >= 1_000) return `${(num / 1_000).toFixed(1)}k`;
  return num.toLocaleString("en-IN");
}

export function formatPercentage(val: number | string | null | undefined, decimals: number = 2): string {
  if (val === null || val === undefined || isNaN(Number(val))) return "—";
  const num = Number(val);
  return `${num.toFixed(decimals)}%`;
}

export function formatScore(val: number | string | null | undefined, decimals: number = 3): string {
  if (val === null || val === undefined || isNaN(Number(val))) return "—";
  return Number(val).toFixed(decimals);
}

export function formatUtcDateTime(dateStr: string | null | undefined): string {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toISOString().replace("T", " ").substring(0, 19) + " UTC";
  } catch {
    return String(dateStr);
  }
}

export function formatTimeAgo(dateStr: string | null | undefined): string {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    const now = new Date();
    const diffSec = Math.floor((now.getTime() - d.getTime()) / 1000);
    if (diffSec < 60) return `${diffSec}s ago`;
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
    return `${Math.floor(diffSec / 86400)}d ago`;
  } catch {
    return String(dateStr);
  }
}
