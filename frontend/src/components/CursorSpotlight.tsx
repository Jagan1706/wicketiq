"use client";

import { useEffect, useRef } from "react";

interface TrailPoint {
  x: number;
  y: number;
  alpha: number;
}

export function CursorSpotlight() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const points: TrailPoint[] = [];
    let pointerX = -500;
    let pointerY = -500;
    let smoothX = -500;
    let smoothY = -500;
    let rafId = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = window.innerWidth * dpr;
      canvas.height = window.innerHeight * dpr;
      canvas.style.width = `${window.innerWidth}px`;
      canvas.style.height = `${window.innerHeight}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const handleMove = (e: PointerEvent) => {
      pointerX = e.clientX;
      pointerY = e.clientY;
      if (smoothX < -100) {
        smoothX = pointerX;
        smoothY = pointerY;
      }
      points.push({ x: e.clientX, y: e.clientY, alpha: 1 });
      if (points.length > 28) {
        points.shift();
      }
    };

    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", handleMove, { passive: true });

    const render = () => {
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);

      // Smoothly ease ambient spotlight toward cursor
      smoothX += (pointerX - smoothX) * 0.14;
      smoothY += (pointerY - smoothY) * 0.14;

      if (smoothX > -200 && smoothY > -200) {
        const aura = ctx.createRadialGradient(smoothX, smoothY, 0, smoothX, smoothY, 340);
        aura.addColorStop(0, "rgba(0, 255, 135, 0.12)");
        aura.addColorStop(0.45, "rgba(0, 229, 255, 0.05)");
        aura.addColorStop(1, "rgba(0, 0, 0, 0)");
        ctx.fillStyle = aura;
        ctx.fillRect(0, 0, window.innerWidth, window.innerHeight);
      }

      // Decay trail points
      for (let i = points.length - 1; i >= 0; i--) {
        points[i].alpha -= 0.038;
        if (points[i].alpha <= 0) {
          points.splice(i, 1);
        }
      }

      // Draw smooth tapered neon comet tail
      if (points.length > 2) {
        ctx.save();
        ctx.lineCap = "round";
        ctx.lineJoin = "round";

        for (let i = 1; i < points.length; i++) {
          const p0 = points[i - 1];
          const p1 = points[i];
          const progress = i / points.length;
          const alpha = Math.max(0, Math.min(1, p1.alpha * progress));

          ctx.beginPath();
          ctx.moveTo(p0.x, p0.y);
          const midX = (p0.x + p1.x) / 2;
          const midY = (p0.y + p1.y) / 2;
          ctx.quadraticCurveTo(p0.x, p0.y, midX, midY);

          ctx.strokeStyle =
            progress > 0.55
              ? `rgba(0, 255, 135, ${alpha * 0.75})`
              : `rgba(0, 229, 255, ${alpha * 0.55})`;
          ctx.lineWidth = Math.max(1.5, progress * 11);
          ctx.shadowColor = progress > 0.55 ? "#00FF87" : "#00E5FF";
          ctx.shadowBlur = 14 * progress;
          ctx.stroke();
        }
        ctx.restore();
      }

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", handleMove);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0"
    />
  );
}
