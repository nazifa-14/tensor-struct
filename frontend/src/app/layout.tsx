import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Space_Grotesk } from "next/font/google";
import { Footer } from "@/components/shell/Footer";
import { TopNav } from "@/components/shell/TopNav";
import "./globals.css";

const display = Space_Grotesk({ subsets: ["latin"], variable: "--font-display-face" });
const body = Inter({ subsets: ["latin"], variable: "--font-body-face" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono-face" });

export const metadata: Metadata = {
  title: { default: "tensor-struct · passive cooling and retrofit decisions", template: "%s · tensor-struct" },
  description:
    "Trace a building, simulate it hour by hour, and compare every retrofit package on cost, comfort and uncertainty. Every number traces to a stored run.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body className="flex min-h-screen flex-col font-sans antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:bg-ink focus:px-3 focus:py-2 focus:text-paper">
          Skip to content
        </a>
        <TopNav />
        <div className="flex-1">{children}</div>
        <Footer />
      </body>
    </html>
  );
}
