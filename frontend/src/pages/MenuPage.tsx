import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { ALLERGEN_OPTIONS, CITIES, formatINR } from "@/lib/utils";
import { AllergenBadge, DietBadge, SpiceMeter } from "@/components/Badges";

export function MenuPage() {
  const { user, setCart } = useAppStore();
  const [q, setQ] = useState("");
  const [city, setCity] = useState(user?.profile?.city || "");
  const [maxPrice, setMaxPrice] = useState("");
  const [minSpice, setMinSpice] = useState("");
  const [maxPrep, setMaxPrep] = useState("");
  const [jainOnly, setJainOnly] = useState(false);
  const [exclude, setExclude] = useState<string>("");
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["dishes", q, city, maxPrice, minSpice, maxPrep, jainOnly, exclude],
    queryFn: () =>
      api.searchDishes({
        q: q || undefined,
        city: city || undefined,
        max_price: maxPrice || undefined,
        min_spice_level: minSpice || undefined,
        max_prep_minutes: maxPrep || undefined,
        jain_only: jainOnly || undefined,
        excluded_allergens: exclude || undefined,
        limit: 48,
      }),
  });

  const handleAdd = async (dishId: string, name: string) => {
    setMsg(null);
    try {
      setCart(await api.addToCart(dishId, 1, false));
      setMsg({ type: "ok", text: `Added ${name} to cart.` });
    } catch (e) {
      setMsg({ type: "err", text: e instanceof Error ? e.message : "Could not add dish." });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-ink">Browse Dishes</h1>
        <p className="text-sm text-muted">
          Search across 3,000 real dishes with dietary, Jain, allergen, spice, prep-time, and price filters.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-2xl border border-stone-200/80 bg-white p-4 shadow-soft sm:grid-cols-2 lg:grid-cols-7">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-3 h-4 w-4 text-stone-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search paneer, biryani, dosa..."
            className="w-full rounded-xl border border-stone-200 bg-stone-50 py-2.5 pl-9 pr-3 text-sm"
          />
        </div>
        <select value={city} onChange={(e) => setCity(e.target.value)} className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm">
          <option value="">All cities</option>
          {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <input type="number" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} placeholder="Max ₹" className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm" />
        <select value={minSpice} onChange={(e) => setMinSpice(e.target.value)} className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm">
          <option value="">Any spice</option>
          <option value="3">Spicy (3+)</option>
          <option value="4">Very spicy (4+)</option>
        </select>
        <select value={exclude} onChange={(e) => setExclude(e.target.value)} className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm">
          <option value="">Extra allergen exclusion</option>
          {ALLERGEN_OPTIONS.map((a) => <option key={a.id} value={a.id}>No {a.label}</option>)}
        </select>
        <div className="flex items-center gap-2">
          <input type="number" value={maxPrep} onChange={(e) => setMaxPrep(e.target.value)} placeholder="Prep ≤m" className="w-full rounded-xl border border-stone-200 bg-stone-50 px-2.5 py-2.5 text-sm" />
          <label className="flex items-center gap-1 text-xs font-semibold whitespace-nowrap">
            <input type="checkbox" checked={jainOnly} onChange={(e) => setJainOnly(e.target.checked)} />
            Jain
          </label>
        </div>
      </div>

      {msg && (
        <div className={`rounded-xl border px-4 py-2.5 text-sm font-medium ${msg.type === "ok" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-700"}`}>
          {msg.text}
        </div>
      )}

      {isLoading ? (
        <div className="py-12 text-center text-sm text-muted">Searching menu catalog...</div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(data?.dishes || []).map((d) => (
            <div key={d.id} className="rounded-2xl border border-stone-200/80 bg-white p-4 shadow-soft flex flex-col justify-between">
              <div className="space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-ink">{d.name}</h3>
                    <Link to={`/restaurants/${d.restaurant_id}`} className="text-xs text-brand-600 hover:underline">
                      {d.restaurant_name} · {d.restaurant_city}
                    </Link>
                  </div>
                  <span className="text-sm font-extrabold text-ink">{formatINR(d.price)}</span>
                </div>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <DietBadge vegType={d.veg_type} jainFriendly={d.jain_friendly} />
                  <SpiceMeter level={d.spice_level} />
                </div>
                <p className="text-[11px] text-muted">
                  Prep: {d.prep_minutes}m · Rating: ★ {d.rating}
                  {d.estimated_delivery_minutes ? ` · ETA ~${d.estimated_delivery_minutes}m` : ""}
                </p>
                {d.allergens.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {d.allergens.map((a) => <AllergenBadge key={a} allergen={a} />)}
                  </div>
                )}
              </div>
              <button
                onClick={() => handleAdd(d.id, d.name)}
                disabled={d.restaurant_is_open === false}
                className="mt-4 w-full inline-flex items-center justify-center gap-1 rounded-xl border border-brand-300 bg-brand-50 px-3 py-2 text-xs font-bold text-brand-700 hover:bg-brand-600 hover:text-white disabled:opacity-40 transition-colors"
              >
                <Plus className="h-3.5 w-3.5" /> {d.restaurant_is_open === false ? "Restaurant Closed" : "Add to Cart"}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
