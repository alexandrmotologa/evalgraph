import { Suspense } from "react";
import { DiffConsoleClient } from "@/components/DiffConsoleClient";

export default function HomePage() {
  return (
    <Suspense
      fallback={
        <div className="console-panel rounded-xl p-10 text-center text-sm text-[#8b9bb0]">
          Loading trajectory diff console...
        </div>
      }
    >
      <DiffConsoleClient />
    </Suspense>
  );
}
