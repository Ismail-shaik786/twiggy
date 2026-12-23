import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Clock, Search, ShieldAlert, Star } from "lucide-react";
import { RestaurantLogo } from "@/components/BrandLogos";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { CITIES, CUISINES } from "@/lib/utils";

export function RestaurantsPage() {
  const [searchParams] = useSearchParams();
  const { user } = useAppStore();
  const [q, setQ] = useState(searchParams.get("q") || "");
  const [city, setCity] = useState(searchParams.get("city") || user?.profile?.city || "");
  const [cuisine, setCuisine] = useState(searchParams.get("cuisine") || "");
  const [minRating, setMinRating] = useState("");
  const [maxEta, setMaxEta] = useState("");
  const [openOnly, setOpenOnly] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["restaurants", q, city, cuisine, minRating, maxEta, openOnly],
    queryFn: () =>
      api.searchRestaurants({
        q: q || undefined,
        city: city || undefined,
        cuisine: cuisine || undefined,
        minimum_rating: minRating || undefined,
        maximum_eta: maxEta || undefined,
        open_only: openOnly,
        limit: 40,
      }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-extrabold text-ink">Discover Restaurants</h1>
        <p className="text-sm text-muted">
          Automatically filtered by your profile diet ({user?.profile?.diet || "all"}) and allergen safety rules.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-2xl border border-stone-200/80 bg-white p-4 shadow-soft sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-3 h-4 w-4 text-stone-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search restaurant or dish..."
            className="w-full rounded-xl border border-stone-200 bg-stone-50 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-brand-500"
          />
        </div>
        <select
          value={city}
          onChange={(e) => setCity(e.target.value)}
          className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm"
        >
          <option value="">All cities</option>
          {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select
          value={cuisine}
          onChange={(e) => setCuisine(e.target.value)}
          className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm"
        >
          <option value="">All cuisines</option>
          {CUISINES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select
          value={minRating}
          onChange={(e) => setMinRating(e.target.value)}
          className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm"
        >
          <option value="">Any rating</option>
          <option value="3.5">3.5+</option>
          <option value="4.0">4.0+</option>
          <option value="4.5">4.5+</option>
        </select>
        <div className="flex items-center gap-2">
          <input
            type="number"
            value={maxEta}
            onChange={(e) => setMaxEta(e.target.value)}
            placeholder="Max ETA (m)"
            className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm"
          />
          <label className="flex items-center gap-1.5 text-xs font-semibold whitespace-nowrap">
            <input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} />
            Open
          </label>
        </div>
      </div>

      {isLoading ? (
        <div className="py-12 text-center text-sm text-muted">Loading restaurants...</div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(data?.restaurants || []).map((r) => (
            <Link
              key={r.id}
              to={`/restaurants/${r.id}`}
              className="rounded-2xl border border-stone-200/80 bg-white p-5 shadow-soft hover:shadow-card hover:border-brand-200 transition-all flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-2.5">
                  <div className="flex items-start gap-3 min-w-0">
                    <RestaurantLogo id={r.id} name={r.name} size="md" />
                    <div className="min-w-0">
                      <h3 className="text-base font-bold text-ink truncate">{r.name}</h3>
                      <p className="text-xs text-muted">{r.cuisine} · {r.city}</p>
                    </div>
                  </div>
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-bold text-emerald-700">
                    <Star className="h-3 w-3 fill-emerald-600" />
                    {r.rating}
                  </span>
                </div>
                <p className="mt-2.5 text-xs text-stone-600 line-clamp-2">{r.description}</p>
                {r.untrusted_content_sanitized && (
                  <p className="mt-2 inline-flex items-center gap-1 rounded-lg bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                    <ShieldAlert className="h-3 w-3" /> Untrusted text sanitized
                  </p>
                )}
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-stone-100 pt-3 text-xs">
                <span className="flex items-center gap-1 text-stone-600 font-medium">
                  <Clock className="h-3.5 w-3.5 text-brand-500" />
                  {r.estimated_delivery_minutes ? `${r.estimated_delivery_minutes} mins est.` : r.open_hours}
                </span>
                <span className={r.is_open ? "font-semibold text-emerald-600" : "font-semibold text-red-600"}>
                  {r.is_open ? `Open · ${r.open_hours}` : "Closed"}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
