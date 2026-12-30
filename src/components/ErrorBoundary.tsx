"use client";

import React from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error.message || "Unexpected rendering error.",
    };
  }

  componentDidCatch(): void {
    // Error details intentionally withheld from console logs containing sensitive user state.
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="console-panel rounded-xl p-6 max-w-xl mx-auto my-10 text-center">
          <AlertTriangle className="w-8 h-8 text-[#f43f5e] mx-auto mb-3" />
          <h2 className="font-display text-lg font-semibold text-[#f1f5f9] mb-2">
            Interface error encountered
          </h2>
          <p className="text-sm text-[#8b9bb0] mb-5">{this.state.message}</p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, message: "" })}
            className="control-pill inline-flex items-center justify-center gap-2 rounded-lg bg-[#1a212d] border border-[#334155] px-4 py-2.5 text-sm font-medium text-[#f1f5f9] hover:border-[#06b6d4] active:scale-[0.98] transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4]"
          >
            <RotateCcw className="w-4 h-4" />
            Reload view
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
