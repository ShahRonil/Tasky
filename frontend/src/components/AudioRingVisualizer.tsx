"use client";

import { useEffect, useRef } from "react";

type VisualizerState = "idle" | "listening" | "thinking" | "speaking";

interface AudioRingVisualizerProps {
  state: VisualizerState;
  analyser?: AnalyserNode | null;
  size?: number;
}

const STATE_COLORS: Record<VisualizerState, string> = {
  idle: "#c4b5a5",
  listening: "#c17f59",
  thinking: "#b8956b",
  speaking: "#7d9b76",
};

export function AudioRingVisualizer({ state, analyser, size = 120 }: AudioRingVisualizerProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animRef = useRef<number>(0);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dataArray = new Uint8Array(analyser?.frequencyBinCount ?? 128);

    const draw = () => {
      const w = canvas.width;
      const h = canvas.height;
      const cx = w / 2;
      const cy = h / 2;
      ctx.clearRect(0, 0, w, h);

      let energy = 0.3;
      if (analyser && (state === "listening" || state === "speaking")) {
        analyser.getByteFrequencyData(dataArray);
        energy = dataArray.reduce((a, b) => a + b, 0) / dataArray.length / 255;
      } else if (state === "thinking") {
        energy = 0.4 + Math.sin(Date.now() / 300) * 0.15;
      }

      const color = STATE_COLORS[state];
      const rings = 3;

      for (let i = 0; i < rings; i++) {
        const radius = (size / 2) * (0.35 + i * 0.2) + energy * 12;
        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.strokeStyle = color;
        ctx.globalAlpha = 0.25 + (rings - i) * 0.2;
        ctx.lineWidth = 2 + energy * 3;
        ctx.shadowColor = color;
        ctx.shadowBlur = 12 + energy * 20;
        ctx.stroke();
      }

      ctx.globalAlpha = 1;
      ctx.shadowBlur = 0;
      animRef.current = requestAnimationFrame(draw);
    };

    draw();
    return () => cancelAnimationFrame(animRef.current);
  }, [analyser, state, size]);

  return (
    <canvas
      ref={canvasRef}
      width={size}
      height={size}
      style={{ display: "block", margin: "0 auto" }}
    />
  );
}
