"use client";

import { useEffect } from "react";
import { motion, useMotionTemplate, useMotionValue, useSpring } from "framer-motion";

export function CursorSpotlight() {
  const mouseX = useMotionValue(-500);
  const mouseY = useMotionValue(-500);

  const smoothX = useSpring(mouseX, { stiffness: 220, damping: 28, mass: 0.4 });
  const smoothY = useSpring(mouseY, { stiffness: 220, damping: 28, mass: 0.4 });

  useEffect(() => {
    const handleMove = (e: PointerEvent) => {
      mouseX.set(e.clientX);
      mouseY.set(e.clientY);
    };
    window.addEventListener("pointermove", handleMove, { passive: true });
    return () => window.removeEventListener("pointermove", handleMove);
  }, [mouseX, mouseY]);

  const background = useMotionTemplate`radial-gradient(460px circle at ${smoothX}px ${smoothY}px, rgba(0, 255, 135, 0.14), rgba(0, 229, 255, 0.06) 45%, transparent 80%)`;

  return (
    <motion.div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 transition-opacity duration-300"
      style={{ background }}
    />
  );
}
