import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Space_Grotesk } from "next/font/google";
import "./globals.css";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { NavBar } from "@/components/NavBar";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "evalgraph | LangGraph Trajectory Diff & Release Gate Console",
  description:
    "Side-by-side LangGraph v1 vs v2 trajectory diff analyzer using Needleman-Wunsch node alignment, hard invariant checks, SHIP/WARN/BLOCK release gates, and JUnit XML CI exports.",
  metadataBase: new URL("https://evalgraph-alpha.vercel.app"),
  openGraph: {
    title: "evalgraph | LangGraph Trajectory Diff & Release Gate Console",
    description:
      "Compare LangGraph v1 vs v2 execution trajectories node-by-node, verify hard invariants, and export JUnit XML CI release gates.",
    type: "website",
    siteName: "evalgraph",
  },
  twitter: {
    card: "summary",
    title: "evalgraph | LangGraph Trajectory Diff & Release Gate Console",
    description:
      "Needleman-Wunsch trajectory alignment, invariant checks, and SHIP/WARN/BLOCK release gates for LangGraph workflows.",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${spaceGrotesk.variable} ${jetbrainsMono.variable}`}
    >
      <body className="antialiased">
        <div className="noise-layer" aria-hidden="true" />
        <div className="relative z-10 min-h-screen flex flex-col">
          <NavBar />
          <main className="flex-1 w-full max-w-[1680px] mx-auto px-3 sm:px-6 lg:px-8 py-5 sm:py-6">
            <ErrorBoundary>{children}</ErrorBoundary>
          </main>
          <footer className="border-t border-[#263040] bg-[#0a0d12]">
            <div className="max-w-[1680px] mx-auto px-3 sm:px-6 lg:px-8 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs text-[#8b9bb0]">
              <span className="font-mono-data">
                evalgraph release console: deterministic LangGraph trajectory verification
              </span>
              <span>Needleman-Wunsch alignment (+2 / -1 / -2) and invariant gates</span>
            </div>
          </footer>
        </div>
      </body>
    </html>
  );
}
