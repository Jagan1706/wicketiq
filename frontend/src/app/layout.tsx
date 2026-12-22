import type { Metadata, Viewport } from "next";
import { CursorSpotlight } from "@/components/CursorSpotlight";
import "./globals.css";

export const metadata: Metadata = {
  title: "WicketIQ — The Intelligent Cricket Universe",
  description:
    "AI-powered real-time cricket intelligence, ML predictions, FanVerse chat, and CricketGPT.",
  manifest: "/manifest.json",
};

export const viewport: Viewport = {
  themeColor: "#00FF87",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="relative antialiased">
        <CursorSpotlight />
        <div className="relative z-10">{children}</div>
      </body>
    </html>
  );
}
