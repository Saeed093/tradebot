import { useEffect, useRef } from "react";
import { createChart, IChartApi, ISeriesApi } from "lightweight-charts";

interface CandleData {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

interface Marker {
  time: string;
  position: "aboveBar" | "belowBar";
  color: string;
  shape: "arrowUp" | "arrowDown" | "circle";
  text: string;
}

interface CandlestickChartProps {
  data?: CandleData[];
  markers?: Marker[];
  height?: number;
}

export default function CandlestickChart({
  data = [],
  markers = [],
  height = 500,
}: CandlestickChartProps) {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  useEffect(() => {
    if (!chartContainerRef.current) return;

    const chart = createChart(chartContainerRef.current, {
      height,
      layout: {
        background: { color: "#1a1d2e" },
        textColor: "#9ca3af",
      },
      grid: {
        vertLines: { color: "#252940" },
        horzLines: { color: "#252940" },
      },
      crosshair: {
        mode: 0,
      },
      rightPriceScale: {
        borderColor: "#2f3452",
      },
      timeScale: {
        borderColor: "#2f3452",
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderUpColor: "#22c55e",
      borderDownColor: "#ef4444",
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
    });

    chartRef.current = chart;
    seriesRef.current = candleSeries;

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth });
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
    };
  }, [height]);

  useEffect(() => {
    if (seriesRef.current && data.length > 0) {
      seriesRef.current.setData(data as Parameters<typeof seriesRef.current.setData>[0]);
      if (markers.length > 0) {
        seriesRef.current.setMarkers(markers as Parameters<typeof seriesRef.current.setMarkers>[0]);
      }
    }
  }, [data, markers]);

  return (
    <div className="card p-0 overflow-hidden">
      <div ref={chartContainerRef} className="w-full" />
      {data.length === 0 && (
        <div className="flex items-center justify-center h-[500px] text-gray-500">
          <p>Upload a chart or select from dataset to visualize</p>
        </div>
      )}
    </div>
  );
}
