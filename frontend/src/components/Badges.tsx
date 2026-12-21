import React from "react";
import { Flame, ShieldAlert } from "lucide-react";
import { cn } from "@/lib/utils";

export function DietBadge({
  vegType,
  jainFriendly,
  className,
}: {
  vegType?: "veg" | "egg" | "nonveg" | string | null;
  jainFriendly?: boolean | null;
  className?: string;
}) {
  const color =
    vegType === "veg"
      ? "border-veg text-veg bg-green-50"
      : vegType === "egg"
        ? "border-egg text-egg bg-amber-50"
        : "border-nonveg text-nonveg bg-red-50";
  const dot =
    vegType === "veg" ? "bg-veg" : vegType === "egg" ? "bg-egg" : "bg-nonveg";
  const label = vegType === "veg" ? "Veg" : vegType === "egg" ? "Egg" : "Non-Veg";

  return (
    <span className={cn("inline-flex items-center gap-1.5", className)}>
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-semibold",
          color
        )}
      >
        <span className={cn("h-2 w-2 rounded-full", dot)} />
        {label}
      </span>
      {jainFriendly && (
        <span className="inline-flex items-center rounded-md border border-emerald-300 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700">
          Jain
        </span>
      )}
    </span>
  );
}

export function SpiceMeter({ level }: { level: number }) {
  if (level <= 0) {
    return <span className="text-[11px] font-medium text-stone-400">No spice</span>;
  }
  return (
    <span className="inline-flex items-center gap-0.5" title={`Spice level ${level}/5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <Flame
          key={i}
          className={cn("h-3 w-3", i <= level ? "text-brand-500 fill-brand-500" : "text-stone-200")}
        />
      ))}
    </span>
  );
}

export function AllergenBadge({ allergen }: { allergen: string }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 border border-amber-200/70">
      <ShieldAlert className="h-2.5 w-2.5" />
      {allergen.replace("_", " ")}
    </span>
  );
}

export function StatusPill({ status }: { status: string }) {
  const styles: Record<string, string> = {
    PLACED: "bg-blue-50 text-blue-700 border-blue-200",
    ACCEPTED: "bg-indigo-50 text-indigo-700 border-indigo-200",
    PREPARING: "bg-amber-50 text-amber-700 border-amber-200",
    OUT_FOR_DELIVERY: "bg-brand-50 text-brand-700 border-brand-200",
    DELIVERED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    CANCELLED: "bg-stone-100 text-stone-600 border-stone-200",
    FAILED: "bg-red-50 text-red-700 border-red-200",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide",
        styles[status] || "bg-stone-100 text-stone-700 border-stone-200"
      )}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}
