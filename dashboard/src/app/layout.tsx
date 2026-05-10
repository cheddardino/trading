import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Trading Dashboard",
  description: "Live trading performance monitor",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-gray-950 text-gray-100 min-h-screen font-mono">
        <header className="border-b border-gray-800 px-6 py-4 flex items-center gap-3">
          <span className="text-brand font-bold text-lg">AlgoTrader</span>
          <span className="text-gray-500 text-sm">live dashboard</span>
        </header>
        <main className="p-6">{children}</main>
      </body>
    </html>
  );
}
