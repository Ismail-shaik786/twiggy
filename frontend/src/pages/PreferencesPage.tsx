import React, { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { ALLERGEN_OPTIONS, cn } from "@/lib/utils";

export function PreferencesPage() {
  const { user, setUser } = useAppStore();
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">(
    user?.profile?.diet || "veg"
  );
  const [allergens, setAllergens] = useState<string[]>(user?.profile?.allergens || []);
  const [spice, setSpice] = useState<number>(user?.profile?.preferred_spice_level ?? 2);
  const [avoidCC, setAvoidCC] = useState<boolean>(
    user?.preferences?.avoid_cross_contamination ?? true
  );
  const [saved, setSaved] = useState(false);

  const toggle = (id: string) =>
    setAllergens((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const handleSave = async () => {
    setSaved(false);
    await api.updateProfile({ diet, allergens, preferred_spice_level: spice });
    await api.updatePreferences({ avoid_cross_contamination: avoidCC });
    setUser(await api.me());
    setSaved(true);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-ink flex items-center gap-2">
          <ShieldCheck className="h-6 w-6 text-emerald-600" />
          Dietary & Allergen Guardrails
        </h1>
        <p className="text-sm text-muted mt-1">
          These safety rules are enforced strictly by the Flask commerce backend on every search, cart mutation, and order placement — regardless of AI prompts.
        </p>
      </div>

      <div className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-card space-y-6">
        {saved && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-semibold text-emerald-800">
            Preferences saved! Backend guardrails updated immediately.
          </div>
        )}

        <div>
          <label className="block text-sm font-bold text-ink mb-2">Dietary Classification</label>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {(
              [
                { id: "veg", label: "Vegetarian", desc: "Strictly veg" },
                { id: "jain", label: "Jain", desc: "Certified Jain only" },
                { id: "eggetarian", label: "Eggetarian", desc: "Veg + egg" },
                { id: "nonveg", label: "Non-Veg", desc: "All dishes" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setDiet(opt.id)}
                className={cn(
                  "rounded-2xl border p-3 text-left transition-colors",
                  diet === opt.id
                    ? "border-emerald-500 bg-emerald-50 text-emerald-900"
                    : "border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
                )}
              >
                <div className="text-xs font-extrabold">{opt.label}</div>
                <div className="text-[11px] opacity-75 mt-0.5">{opt.desc}</div>
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm font-bold text-ink mb-2">Blocked Allergens</label>
          <div className="flex flex-wrap gap-2">
            {ALLERGEN_OPTIONS.map((a) => (
              <button
                key={a.id}
                type="button"
                onClick={() => toggle(a.id)}
                className={cn(
                  "rounded-full border px-4 py-2 text-xs font-bold transition-colors",
                  allergens.includes(a.id)
                    ? "border-amber-500 bg-amber-100 text-amber-900"
                    : "border-stone-200 bg-stone-50 text-stone-600 hover:bg-stone-100"
                )}
              >
                {allergens.includes(a.id) ? `✕ ${a.label}` : a.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm font-bold text-ink mb-2">
            Preferred Spice Level: {spice}/5
          </label>
          <input
            type="range"
            min={0}
            max={5}
            value={spice}
            onChange={(e) => setSpice(Number(e.target.value))}
            className="w-full accent-brand-600"
          />
        </div>

        <label className="flex items-center gap-2.5 text-sm text-stone-700 cursor-pointer">
          <input type="checkbox" checked={avoidCC} onChange={(e) => setAvoidCC(e.target.checked)} />
          Block dishes carrying cross-contamination risk warnings for my allergens
        </label>

        <button
          onClick={handleSave}
          className="w-full rounded-xl bg-brand-600 px-5 py-3 text-sm font-bold text-white hover:bg-brand-700"
        >
          Save Guardrail Settings
        </button>
      </div>
    </div>
  );
}
