import React, { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight, Loader2, Wrench, XCircle } from "lucide-react";
import type { ToolTraceItem } from "@/types";
import { cn } from "@/lib/utils";

const TOOL_LABELS: Record<string, string> = {
  search_restaurants: "Searching restaurants",
  get_menu: "Retrieving menu",
  add_to_cart: "Adding to cart",
  view_cart: "Checking cart",
  preview_order: "Generating order preview",
  place_order: "Placing order",
  track_order: "Tracking order",
  cancel_order: "Cancelling order",
};

export function ToolTraceList({ trace }: { trace: ToolTraceItem[] }) {
  const [openIdx, setOpenIdx] = useState<number | null>(null);
  if (!trace.length) return null;

  return (
    <div className="mt-2.5 space-y-1.5">
      {trace.map((item, idx) => {
        const isRunning = item.status === "running";
        const isOk = !isRunning && item.ok !== false;
        const expanded = openIdx === idx;
        return (
          <div
            key={`${item.tool}-${idx}`}
            className={cn(
              "rounded-xl border text-xs transition-colors",
              isRunning
                ? "border-brand-200 bg-brand-50/50"
                : isOk
                  ? "border-emerald-200/80 bg-emerald-50/40"
                  : "border-red-200 bg-red-50/50"
            )}
          >
            <button
              type="button"
              onClick={() => setOpenIdx(expanded ? null : idx)}
              className="flex w-full items-center justify-between gap-2 px-3 py-1.5 text-left"
            >
              <span className="flex items-center gap-2 font-medium text-stone-700">
                {isRunning ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-500" />
                ) : isOk ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                ) : (
                  <XCircle className="h-3.5 w-3.5 text-red-600" />
                )}
                <Wrench className="h-3 w-3 text-stone-400" />
                <span>{TOOL_LABELS[item.tool] || item.tool}</span>
                <code className="rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-mono text-stone-500 border border-stone-200/60">
                  {item.tool}
                </code>
              </span>
              <span className="flex items-center gap-1.5 text-[10px] text-stone-400">
                {item.latency_ms !== undefined && <span>{item.latency_ms}ms</span>}
                {expanded ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
              </span>
            </button>
            {expanded && (
              <div className="border-t border-stone-200/60 bg-white/70 px-3 py-2 font-mono text-[10px] text-stone-600 overflow-x-auto space-y-1.5">
                <div>
                  <span className="font-semibold text-stone-800">Args:</span>{" "}
                  {JSON.stringify(item.arguments || {})}
                </div>
                {item.result && (
                  <div className="max-h-36 overflow-y-auto whitespace-pre-wrap">
                    <span className="font-semibold text-stone-800">Result:</span>{" "}
                    {JSON.stringify(item.result, null, 2).slice(0, 1200)}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
