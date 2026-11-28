"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  createChart,
  IChartApi,
  ISeriesApi,
  CandlestickData,
  HistogramData,
  LineData,
  Time,
  ColorType,
  CrosshairMode,
} from "lightweight-charts";
import { CandleData } from "@/lib/api";
import { formatPrice, formatChange, formatVolume } from "@/lib/formatters";
import { BarChart2, TrendingUp, Maximize2, Layers } from "lucide-react";

export type ChartType = "candlestick" | "area" | "line";

interface PriceOverlayLine {
  price: number;
  color: string;
  title: string;
  lineStyle?: number;
}

interface TradingChartProps {
  candles: CandleData[];
  symbol: string;
  exchange?: string;
  timeframe: string;
  onTimeframeChange?: (tf: string) => void;
  height?: number;
  showVolume?: boolean;
  showIndicators?: boolean;
  priceOverlays?: PriceOverlayLine[];
  currency?: string;
  className?: string;
}

export const TradingChart: React.FC<TradingChartProps> = ({
  candles,
  symbol,
  exchange = "NSE",
  timeframe,
  onTimeframeChange,
  height = 460,
  showVolume = true,
  showIndicators = true,
  priceOverlays = [],
  currency = "INR",
  className = "",
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<any> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const sma20Ref = useRef<ISeriesApi<"Line"> | null>(null);
  const sma50Ref = useRef<ISeriesApi<"Line"> | null>(null);

  const [chartType, setChartType] = useState<ChartType>("candlestick");
  const [activeSMA, setActiveSMA] = useState<boolean>(true);
  const [hoverData, setHoverData] = useState<{
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
    change: number;
    time: string;
  } | null>(null);

  const timeframes = ["1m", "5m", "15m", "1h", "1d", "1w"];

  // Initialize and mount Lightweight Chart
  useEffect(() => {
    if (!containerRef.current) return;

    // Create chart instance
    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: height,
      layout: {
        background: { type: ColorType.Solid, color: "#070b14" },
        textColor: "#64748b",
        fontSize: 11,
        fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
      },
      grid: {
        vertLines: { color: "#111827" },
        horzLines: { color: "#111827" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: "#38bdf8",
          width: 1,
          style: 2,
          labelBackgroundColor: "#1e293b",
        },
        horzLine: {
          color: "#38bdf8",
          width: 1,
          style: 2,
          labelBackgroundColor: "#1e293b",
        },
      },
      rightPriceScale: {
        borderColor: "#162032",
        scaleMargins: {
          top: 0.08,
          bottom: showVolume ? 0.22 : 0.08,
        },
        autoScale: true,
      },
      timeScale: {
        borderColor: "#162032",
        timeVisible: true,
        secondsVisible: false,
        fixLeftEdge: true,
        fixRightEdge: true,
      },
    });

    chartRef.current = chart;

    // 1. Add Main Series based on active chartType
    let mainSeries: ISeriesApi<any>;
    if (chartType === "candlestick") {
      mainSeries = chart.addCandlestickSeries({
        upColor: "#10b981",
        downColor: "#f43f5e",
        borderUpColor: "#10b981",
        borderDownColor: "#f43f5e",
        wickUpColor: "#10b981",
        wickDownColor: "#f43f5e",
      });
    } else if (chartType === "area") {
      mainSeries = chart.addAreaSeries({
        topColor: "rgba(56, 189, 248, 0.4)",
        bottomColor: "rgba(56, 189, 248, 0.02)",
        lineColor: "#38bdf8",
        lineWidth: 2,
      });
    } else {
      mainSeries = chart.addLineSeries({
        color: "#38bdf8",
        lineWidth: 2,
      });
    }
    seriesRef.current = mainSeries;

    // 2. Add Volume Histogram Series
    let volSeries: ISeriesApi<"Histogram"> | null = null;
    if (showVolume) {
      volSeries = chart.addHistogramSeries({
        priceFormat: { type: "volume" },
        priceScaleId: "volume",
      });
      chart.priceScale("volume").applyOptions({
        scaleMargins: {
          top: 0.8,
          bottom: 0,
        },
      });
      volumeSeriesRef.current = volSeries;
    }

    // 3. Add Optional Technical Indicators (SMA 20 & SMA 50)
    let sma20: ISeriesApi<"Line"> | null = null;
    let sma50: ISeriesApi<"Line"> | null = null;
    if (showIndicators && activeSMA) {
      sma20 = chart.addLineSeries({
        color: "#eab308", // Yellow
        lineWidth: 1,
        title: "SMA 20",
      });
      sma50 = chart.addLineSeries({
        color: "#a855f7", // Purple
        lineWidth: 1,
        title: "SMA 50",
      });
      sma20Ref.current = sma20;
      sma50Ref.current = sma50;
    }

    // 4. Populate Data
    if (candles && candles.length > 0) {
      const sortedCandles = [...candles]
        .filter((c) => c && c.timestamp && !isNaN(Number(c.close)))
        .sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());

      // Deduplicate by unix second timestamp
      const uniqueCandles: CandleData[] = [];
      const seenTimes = new Set<number>();
      for (const c of sortedCandles) {
        const sec = Math.floor(new Date(c.timestamp).getTime() / 1000);
        if (!seenTimes.has(sec)) {
          seenTimes.add(sec);
          uniqueCandles.push(c);
        }
      }

      if (chartType === "candlestick") {
        const candleData: CandlestickData[] = uniqueCandles.map((c) => ({
          time: Math.floor(new Date(c.timestamp).getTime() / 1000) as Time,
          open: Number(c.open),
          high: Number(c.high),
          low: Number(c.low),
          close: Number(c.close),
        }));
        mainSeries.setData(candleData);
      } else {
        const lineData: LineData[] = uniqueCandles.map((c) => ({
          time: Math.floor(new Date(c.timestamp).getTime() / 1000) as Time,
          value: Number(c.close),
        }));
        mainSeries.setData(lineData);
      }

      // Populate Volume
      if (volSeries) {
        const volumeData: HistogramData[] = uniqueCandles.map((c) => {
          const isUp = Number(c.close) >= Number(c.open);
          return {
            time: Math.floor(new Date(c.timestamp).getTime() / 1000) as Time,
            value: Number(c.volume || 0),
            color: isUp ? "rgba(16, 185, 129, 0.35)" : "rgba(244, 63, 94, 0.35)",
          };
        });
        volSeries.setData(volumeData);
      }

      // Calculate Simple Moving Averages
      if (sma20 && uniqueCandles.length >= 20) {
        const sma20Data: LineData[] = [];
        for (let i = 19; i < uniqueCandles.length; i++) {
          const slice = uniqueCandles.slice(i - 19, i + 1);
          const mean = slice.reduce((acc, cur) => acc + Number(cur.close), 0) / 20;
          sma20Data.push({
            time: Math.floor(new Date(uniqueCandles[i].timestamp).getTime() / 1000) as Time,
            value: Number(mean.toFixed(2)),
          });
        }
        sma20.setData(sma20Data);
      }

      if (sma50 && uniqueCandles.length >= 50) {
        const sma50Data: LineData[] = [];
        for (let i = 49; i < uniqueCandles.length; i++) {
          const slice = uniqueCandles.slice(i - 49, i + 1);
          const mean = slice.reduce((acc, cur) => acc + Number(cur.close), 0) / 50;
          sma50Data.push({
            time: Math.floor(new Date(uniqueCandles[i].timestamp).getTime() / 1000) as Time,
            value: Number(mean.toFixed(2)),
          });
        }
        sma50.setData(sma50Data);
      }

      // Apply Price Overlays
      priceOverlays.forEach((overlay) => {
        mainSeries.createPriceLine({
          price: overlay.price,
          color: overlay.color,
          lineWidth: 1,
          lineStyle: overlay.lineStyle ?? 2,
          axisLabelVisible: true,
          title: overlay.title,
        });
      });

      chart.timeScale().fitContent();

      // Set initial hover data from the latest candle
      const latest = uniqueCandles[uniqueCandles.length - 1];
      const prev = uniqueCandles.length > 1 ? uniqueCandles[uniqueCandles.length - 2] : latest;
      const chg = prev.close ? ((latest.close - prev.close) / prev.close) * 100 : 0;
      setHoverData({
        open: Number(latest.open),
        high: Number(latest.high),
        low: Number(latest.low),
        close: Number(latest.close),
        volume: Number(latest.volume || 0),
        change: chg,
        time: latest.timestamp,
      });
    }

    // 5. Crosshair Movement Subscription for Dynamic OHLCV Readout
    chart.subscribeCrosshairMove((param) => {
      if (!param || !param.time || !param.seriesData) return;
      const data = param.seriesData.get(mainSeries) as any;
      if (data) {
        const o = data.open ?? data.value ?? 0;
        const h = data.high ?? data.value ?? 0;
        const l = data.low ?? data.value ?? 0;
        const c = data.close ?? data.value ?? 0;
        const chg = o ? ((c - o) / o) * 100 : 0;
        const volData = volSeries ? (param.seriesData.get(volSeries) as any) : null;
        setHoverData({
          open: Number(o),
          high: Number(h),
          low: Number(l),
          close: Number(c),
          volume: Number(volData?.value || 0),
          change: chg,
          time: String(param.time),
        });
      }
    });

    // 6. Responsive Resize via ResizeObserver
    const resizeObserver = new ResizeObserver((entries) => {
      if (entries.length === 0 || !entries[0].contentRect) return;
      const { width } = entries[0].contentRect;
      if (width > 0) {
        chart.applyOptions({ width });
      }
    });

    resizeObserver.observe(containerRef.current);

    // Cleanup: Dispose Chart and Observer to Prevent Leaks
    return () => {
      resizeObserver.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [candles, chartType, activeSMA, showVolume, showIndicators, height, priceOverlays]);

  return (
    <div className={`flex flex-col border border-border bg-[#070b14] rounded-lg overflow-hidden ${className}`}>
      {/* Chart Control Toolbar */}
      <div className="flex flex-wrap items-center justify-between border-b border-border bg-surface px-4 py-2 text-xs">
        {/* Symbol & Active OHLCV Readout */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 font-mono font-bold text-white">
            <span>{symbol}</span>
            <span className="rounded bg-surface-elevated px-1.5 py-0.5 text-[10px] text-slate-400 font-normal">
              {exchange}
            </span>
          </div>

          {hoverData && (
            <div className="hidden md:flex items-center space-x-3 text-[11px] font-mono tabular-nums">
              <span className="text-slate-400">
                O: <span className="text-slate-200">{formatPrice(hoverData.open, currency)}</span>
              </span>
              <span className="text-slate-400">
                H: <span className="text-slate-200">{formatPrice(hoverData.high, currency)}</span>
              </span>
              <span className="text-slate-400">
                L: <span className="text-slate-200">{formatPrice(hoverData.low, currency)}</span>
              </span>
              <span className="text-slate-400">
                C: <span className={hoverData.change >= 0 ? "text-emerald-400 font-bold" : "text-coral font-bold"}>
                  {formatPrice(hoverData.close, currency)}
                </span>
              </span>
              <span className={hoverData.change >= 0 ? "text-emerald-400" : "text-coral"}>
                {hoverData.change >= 0 ? "+" : ""}{hoverData.change.toFixed(2)}%
              </span>
              {showVolume && hoverData.volume > 0 && (
                <span className="text-slate-400">
                  Vol: <span className="text-slate-200">{formatVolume(hoverData.volume)}</span>
                </span>
              )}
            </div>
          )}
        </div>

        {/* Timeframe & Style Controls */}
        <div className="flex items-center space-x-2">
          {/* Timeframe Switcher */}
          <div className="inline-flex rounded border border-border bg-surface-elevated p-0.5">
            {timeframes.map((tf) => (
              <button
                key={tf}
                onClick={() => onTimeframeChange?.(tf)}
                className={`px-2 py-0.5 rounded text-[11px] font-mono uppercase transition-colors ${
                  timeframe === tf
                    ? "bg-primary text-black font-semibold shadow-sm"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                {tf}
              </button>
            ))}
          </div>

          {/* Chart Type Toggles */}
          <div className="inline-flex rounded border border-border bg-surface-elevated p-0.5">
            <button
              onClick={() => setChartType("candlestick")}
              title="Candlestick Chart"
              className={`px-2 py-0.5 rounded text-[11px] transition-colors ${
                chartType === "candlestick"
                  ? "bg-primary text-black font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Candles
            </button>
            <button
              onClick={() => setChartType("area")}
              title="Area Mountain Chart"
              className={`px-2 py-0.5 rounded text-[11px] transition-colors ${
                chartType === "area"
                  ? "bg-primary text-black font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Area
            </button>
            <button
              onClick={() => setChartType("line")}
              title="Line Chart"
              className={`px-2 py-0.5 rounded text-[11px] transition-colors ${
                chartType === "line"
                  ? "bg-primary text-black font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Line
            </button>
          </div>

          {/* Indicator Toggle */}
          {showIndicators && (
            <button
              onClick={() => setActiveSMA(!activeSMA)}
              className={`px-2 py-0.5 rounded border border-border text-[11px] font-mono transition-colors ${
                activeSMA
                  ? "bg-surface-highlight text-primary border-primary/40 font-semibold"
                  : "bg-surface-elevated text-slate-500 hover:text-slate-300"
              }`}
              title="Toggle SMA 20 / SMA 50 overlays"
            >
              SMA 20/50
            </button>
          )}
        </div>
      </div>

      {/* Chart Canvas Container */}
      <div className="relative flex-1" style={{ minHeight: height }}>
        {(!candles || candles.length === 0) ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-slate-500 text-xs font-mono">
            <BarChart2 className="h-8 w-8 mb-2 text-slate-600 animate-pulse" />
            <span>No candle data available for {symbol} ({timeframe})</span>
          </div>
        ) : null}
        <div ref={containerRef} className="w-full h-full" />
      </div>

      {/* Chart Footer with Attribution & Mode */}
      <div className="flex items-center justify-between border-t border-border bg-surface px-4 py-1.5 text-[10px] text-slate-500 font-mono">
        <div className="flex items-center space-x-3">
          <span>TIMEZONE: UTC</span>
          <span>•</span>
          <span>SCALE: DYNAMIC LOG</span>
          {activeSMA && (
            <>
              <span>•</span>
              <span className="text-yellow-400/90">■ SMA 20</span>
              <span className="text-purple-400/90">■ SMA 50</span>
            </>
          )}
        </div>
        <div className="flex items-center space-x-1 text-slate-600 hover:text-slate-400 transition-colors">
          <span>Powered by</span>
          <a
            href="https://www.tradingview.com/lightweight-charts/"
            target="_blank"
            rel="noreferrer"
            className="text-slate-400 hover:text-primary underline"
          >
            TradingView Lightweight Charts
          </a>
        </div>
      </div>
    </div>
  );
};
