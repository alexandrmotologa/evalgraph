import Link from "next/link";
import { GitCompareArrows } from "lucide-react";

export default function NotFound() {
  return (
    <div className="console-panel rounded-xl p-8 max-w-lg mx-auto my-12 text-center">
      <div className="inline-flex h-11 w-11 items-center justify-center rounded-lg bg-[#1a212d] border border-[#334155] mb-4">
        <GitCompareArrows className="w-5 h-5 text-[#06b6d4]" />
      </div>
      <h1 className="font-display text-2xl font-semibold text-[#f1f5f9]">
        Page not found
      </h1>
      <p className="text-sm text-[#8b9bb0] mt-2 mb-6">
        The requested route does not exist in evalgraph. Return to the trajectory diff console to
        inspect runs and release gates.
      </p>
      <Link
        href="/"
        className="control-pill inline-flex items-center justify-center rounded-lg bg-[#10b981] hover:bg-[#059669] px-4 py-2.5 text-xs font-semibold text-[#052e16] active:scale-[0.98] transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#34d399]"
      >
        Back to Trajectory Diff
      </Link>
    </div>
  );
}
