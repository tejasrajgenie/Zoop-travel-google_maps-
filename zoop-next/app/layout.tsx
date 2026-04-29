import type { Metadata } from "next";
import Script from "next/script";
import { Providers } from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "Zoop Route Planner",
  description: "AI-powered multi-stop travel planning",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {/*
          Google Maps loads after page is interactive.
          MapView polls window.google every 100ms until ready — no onLoad callback needed.
          The API key comes from GOOGLE_MAPS_API_KEY (server-only env var, not NEXT_PUBLIC_).
          It will appear in the script src in HTML — that's expected and fine (restrict by domain in GCloud).
        */}
        <Script
          id="google-maps"
          src={`https://maps.googleapis.com/maps/api/js?key=${process.env.GOOGLE_MAPS_API_KEY}&libraries=places`}
          strategy="afterInteractive"
        />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
