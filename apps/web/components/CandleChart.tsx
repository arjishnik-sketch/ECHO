"use client";

import React, { useEffect, useRef } from "react";
import { createChart, IChartApi, ISeriesApi, CandlestickData, Time } from "lightweight-charts";
import { CandleData } from "@/lib/api";

interface CandleChartProps {
  candles: CandleData[];
  symbol: string;
  timeframe: string;
}

export const CandleChart: React.FC<CandleChartProps> = ({ candles, symbol, timeframe }) => {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    if (!chartContainerRef.current) return;

    // Create chart instance
    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { color: "#0f1626" },
        textColor: "#94a3b8",
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      crosshair: {
        vertLine: { color: "#38bdf8", width: 1, style: 2 },
        horzLine: { color: "#38bdf8", width: 1, style: 2 },
      },
      rightPriceScale: {
        borderColor: "#1e293b",
        scaleMargins: {
          top: 0.1,
          bottom: 0.2,
        },
      },
      timeScale: {
        borderColor: "#1e293b",
        timeVisible: true,
        secondsVisible: false,
      },
      height: 400,
    });

    chartRef.current = chart;

    // Add Candlestick Series
    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#10b981",
      wickDownColor: "#ef4444",
    });

    // Add Volume Histogram Series
    const volumeSeries = chart.addHistogramSeries({
      color: "#334155",
      priceFormat: {
        type: "volume",
      },
      priceScaleId: "",
    });

    volumeSeries.priceScale().applyOptions({
      scaleMargins: {
        top: 0.8,
        bottom: 0,
      },
    });

    if (candles && candles.length > 0) {
      // Map and deduplicate candles by timestamp
      const candleMap = new Map<number, CandlestickData>();
      const volumeList: any[] = [];

      candles.forEach((c) => {
        const timeVal = Math.floor(new Date(c.timestamp).getTime() / 1000) as Time;
        const numTime = Number(timeVal);

        candleMap.set(numTime, {
          time: timeVal,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
        });

        const isUp = c.close >= c.open;
        volumeList.push({
          time: timeVal,
          value: c.volume,
          color: isUp ? "rgba(16, 185, 129, 0.3)" : "rgba(239, 68, 68, 0.3)",
        });
      });

      const sortedCandles = Array.from(candleMap.values()).sort(
        (a, b) => Number(a.time) - Number(b.time)
      );
      const sortedVolumes = volumeList.sort((a, b) => Number(a.time) - Number(b.time));

      candleSeries.setData(sortedCandles);
      volumeSeries.setData(sortedVolumes);
      chart.timeScale().fitContent();
    }

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({
          width: chartContainerRef.current.clientWidth,
        });
      }
    };

    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
    };
  }, [candles]);

  if (!candles || candles.length === 0) {
    return (
      <div className="flex h-96 w-full items-center justify-center rounded-lg border border-border bg-surface text-slate-400">
        <p>No historical candlestick records available for {symbol}.</p>
      </div>
    );
  }

  return (
    <div className="w-full rounded-lg border border-border bg-surface p-4 shadow-xl">
      <div className="mb-3 flex items-center justify-between border-b border-border pb-2">
        <div className="flex items-center space-x-3">
          <span className="text-lg font-bold text-white">{symbol}</span>
          <span className="rounded bg-surface-elevated px-2 py-0.5 text-xs font-semibold text-primary">
            {timeframe.toUpperCase()}
          </span>
          <span className="text-xs text-slate-400">{candles.length} Candles</span>
        </div>
        <div className="flex items-center space-x-2">
          <span className="h-2 w-2 rounded-full bg-warning"></span>
          <span className="text-xs text-slate-400">Delayed 15m Feed</span>
        </div>
      </div>
      <div ref={chartContainerRef} className="w-full" />
    </div>
  );
};
