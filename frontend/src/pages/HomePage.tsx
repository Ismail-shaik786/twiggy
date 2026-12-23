import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Clock, ShieldCheck, Star } from "lucide-react";
import { GenieIcon, RestaurantLogo } from "@/components/BrandLogos";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { CUISINES } from "@/lib/utils";

const QUICK_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I am vegetarian",
  "Get me a light jain lunch",
  "Chicken biryani for two",
  "A vegetarian dinner without dairy under ₹350",
];

export function HomePage() {
  const [prompt, setPrompt] = useState("");
  const navigate = useNavigate();
  const { user } = useAppStore();

  const { data } = useQuery({
    queryKey: ["home-restaurants", user?.profile?.city],
    queryFn: () =>
      api.searchRestaurants({
        city: user?.profile?.city,
        open_only: true,
        minimum_rating: 4.0,
        limit: 6,
      }),
  });

  const handleAskGenie = (text: string) => {
    const q = text.trim();
    if (!q) return;
    navigate(`/genie?prompt=${encodeURIComponent(q)}`);
  };

  return (
    <div className="space-y-10">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-600 via-brand-500 to-orange-400 px-6 py-12 sm:px-12 sm:py-16 text-white shadow-card">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-white/20 backdrop-blur-sm px-3 py-1 text-xs font-semibold">
            <GenieIcon className="h-3.5 w-3.5" />
            Powered by Genie + Remote MCP
          </div>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight sm:text-5xl leading-[1.1]">
            Crave it. Say it.
            <br />
            Ordered safely in seconds.
          </h1>
          <p className="mt-4 text-sm sm:text-base text-orange-50/95 max-w-xl">
            Tell Genie what you want in natural language. Your diet, allergies, budget, and delivery ETA are verified directly on the backend before you ever confirm.
          </p>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleAskGenie(prompt);
            }}
            className="mt-7 flex flex-col sm:flex-row gap-2.5"
          >
            <input
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder='Try: "Spicy veg dinner under ₹300, no peanuts..."'
              className="flex-1 rounded-2xl bg-white px-4 py-3.5 text-sm text-ink placeholder:text-stone-400 shadow-sm outline-none focus:ring-4 focus:ring-white/30"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-2 rounded-2xl bg-ink px-6 py-3.5 text-sm font-bold text-white hover:bg-stone-800 transition-colors"
            >
              <GenieIcon className="h-4 w-4 text-brand-300" />
              Ask Genie
            </button>
          </form>

          <div className="mt-4 flex flex-wrap gap-2">
            {QUICK_PROMPTS.map((qp) => (
              <button
                key={qp}
                type="button"
                onClick={() => handleAskGenie(qp)}
                className="rounded-full bg-white/15 hover:bg-white/25 px-3 py-1.5 text-xs font-medium text-white backdrop-blur-sm transition-colors text-left"
              >
                {qp.length > 48 ? `${qp.slice(0, 48)}…` : qp}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Cuisines */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-extrabold text-ink">Browse by cuisine</h2>
          <Link to="/restaurants" className="text-xs font-bold text-brand-600 hover:underline flex items-center gap-1">
            All restaurants <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
          {CUISINES.map((c) => (
            <Link
              key={c}
              to={`/restaurants?cuisine=${encodeURIComponent(c)}`}
              className="rounded-2xl border border-stone-200/80 bg-white px-3 py-4 text-center text-xs font-bold text-ink shadow-soft hover:border-brand-300 hover:text-brand-700 transition-all"
            >
              {c}
            </Link>
          ))}
        </div>
      </section>

      {/* Featured Restaurants */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-xl font-extrabold text-ink">
              Top-rated open now{user?.profile?.city ? ` in ${user.profile.city}` : ""}
            </h2>
            <p className="text-xs text-muted mt-0.5 flex items-center gap-1">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
              Real catalog data · Prompt-injection sanitized · Verified ETAs
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(data?.restaurants || []).map((r) => (
            <Link
              key={r.id}
              to={`/restaurants/${r.id}`}
              className="group rounded-2xl border border-stone-200/80 bg-white p-5 shadow-soft hover:shadow-card hover:border-brand-200 transition-all flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-2.5">
                  <div className="flex items-start gap-3 min-w-0">
                    <RestaurantLogo id={r.id} name={r.name} size="md" />
                    <div className="min-w-0">
                      <h3 className="text-base font-bold text-ink group-hover:text-brand-700 truncate">
                        {r.name}
                      </h3>
                      <p className="text-xs text-muted">{r.cuisine} · {r.city}</p>
                    </div>
                  </div>
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-bold text-emerald-700">
                    <Star className="h-3 w-3 fill-emerald-600" />
                    {r.rating}
                  </span>
                </div>
                <p className="mt-2.5 text-xs text-stone-600 line-clamp-2">{r.description}</p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-stone-100 pt-3 text-xs">
                <span className="flex items-center gap-1 text-stone-600 font-medium">
                  <Clock className="h-3.5 w-3.5 text-brand-500" />
                  {r.estimated_delivery_minutes ? `${r.estimated_delivery_minutes} mins est.` : r.open_hours}
                </span>
                <span className="font-semibold text-emerald-600">
                  {r.is_open ? "Open" : "Closed"}
                </span>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
