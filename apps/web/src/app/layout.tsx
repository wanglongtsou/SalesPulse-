import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SalesPulse — Proactive Sales Intelligence for Life Sciences",
  description:
    "Independent B2B sales intelligence and decision-support portfolio platform using synthetic life sciences data (USD) and UCI Online Retail II (GBP).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">{children}</body>
    </html>
  );
}
