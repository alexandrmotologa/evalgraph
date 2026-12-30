"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { GitCompareArrows, SlidersHorizontal, FileCode2, Menu, X } from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Trajectory Diff", icon: GitCompareArrows },
  { href: "/versions", label: "Versions", icon: SlidersHorizontal },
  { href: "/ci", label: "Golden Suite & CI", icon: FileCode2 },
];

export function NavBar() {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
        toggleRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [menuOpen]);

  return (
    <header className="sticky top-0 z-40 border-b border-[#263040] bg-[#0a0d12]/95 backdrop-blur-md">
      <div className="max-w-[1680px] mx-auto px-3 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/"
            className="flex items-center gap-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4] rounded-lg px-1 py-1 control-pill"
          >
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[#12171f] border border-[#263040] shadow-[inset_0_1px_0_0_rgba(255,255,255,0.08)]">
              <GitCompareArrows className="w-4 h-4 text-[#06b6d4]" />
            </span>
            <span className="font-display text-lg font-semibold tracking-tight text-[#f1f5f9]">
              evalgraph
            </span>
          </Link>
          <span className="hidden xl:inline-block text-xs text-[#8b9bb0] border-l border-[#263040] pl-3 whitespace-nowrap truncate">
            LangGraph v1 vs v2 release gate console
          </span>
        </div>

        <nav className="hidden md:flex items-center gap-1.5" aria-label="Primary navigation">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={`control-pill inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-all duration-150 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4] ${
                  active
                    ? "bg-[#1a212d] text-[#f1f5f9] border border-[#334155] shadow-[inset_0_1px_0_0_rgba(255,255,255,0.08)]"
                    : "text-[#8b9bb0] border border-transparent hover:text-[#f1f5f9] hover:bg-[#12171f]"
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? "text-[#06b6d4]" : "text-[#8b9bb0]"}`} />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>

        <button
          ref={toggleRef}
          type="button"
          onClick={() => setMenuOpen((prev) => !prev)}
          aria-expanded={menuOpen}
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          className="md:hidden control-pill inline-flex h-11 w-11 items-center justify-center rounded-lg border border-[#263040] bg-[#12171f] text-[#f1f5f9] hover:border-[#334155] active:scale-[0.98] cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4]"
        >
          {menuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {menuOpen && (
        <nav
          className="md:hidden border-t border-[#263040] bg-[#0f141c] px-3 py-3 flex flex-col gap-1.5"
          aria-label="Mobile navigation"
        >
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                onClick={() => setMenuOpen(false)}
                className={`control-pill flex items-center gap-2.5 rounded-lg px-3.5 py-3 text-sm font-medium min-h-[44px] ${
                  active
                    ? "bg-[#1a212d] text-[#f1f5f9] border border-[#334155]"
                    : "text-[#8b9bb0] border border-transparent hover:bg-[#12171f] hover:text-[#f1f5f9]"
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? "text-[#06b6d4]" : "text-[#8b9bb0]"}`} />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>
      )}
    </header>
  );
}
