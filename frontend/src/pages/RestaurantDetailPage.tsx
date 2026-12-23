import React, { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Clock, MapPin, Plus, ShieldAlert, Star } from "lucide-react";
import { RestaurantLogo } from "@/components/BrandLogos";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { formatINR } from "@/lib/utils";
import { AllergenBadge, DietBadge, SpiceMeter } from "@/components/Badges";
import { CartPanel } from "@/components/CartPanel";

export function RestaurantDetailPage() {
  const { id = "" } = useParams();
  const { setCart } = useAppStore();
  const [enforceProfile, setEnforceProfile] = useState(true);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["restaurant-menu", id, enforceProfile],
    queryFn: () => api.getRestaurantMenu(id, { enforce_profile: enforceProfile }),
    enabled: Boolean(id),
  });

  const handleAdd = async (dishId: string, dishName: string) => {
    setFeedback(null);
    try {
      const updated = await api.addToCart(dishId, 1, false);
      setCart(updated);
      setFeedback({ type: "ok", text: `Added ${dishName} to cart.` });
    } catch (e) {
      setFeedback({ type: "err", text: e instanceof Error ? e.message : "Could not add dish." });
    }
  };

  if (isLoading) return <div className="py-16 text-center text-sm text-muted">Loading menu...</div>;
  if (!data?.restaurant) return <div className="py-16 text-center text-sm text-red-600">Restaurant not found.</div>;

  const rest = data.restaurant;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <div className="lg:col-span-8 space-y-5">
        <div className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-soft">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-center gap-3.5">
              <RestaurantLogo id={rest.id} name={rest.name} size="lg" />
              <div>
                <h1 className="text-2xl font-extrabold text-ink">{rest.name}</h1>
                <p className="text-sm text-muted mt-0.5 flex items-center gap-2">
                  <span>{rest.cuisine}</span>
                  <span>·</span>
                  <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{rest.city}</span>
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-1 text-sm font-bold text-emerald-700">
                <Star className="h-4 w-4 fill-emerald-600" /> {rest.rating}
              </span>
              <span className={`rounded-xl px-3 py-1 text-xs font-bold ${rest.is_open ? "bg-green-50 text-green-700 border border-green-200" : "bg-red-50 text-red-700 border border-red-200"}`}>
                {rest.is_open ? `Open (${rest.open_hours})` : "Closed — Not Accepting Orders"}
              </span>
            </div>
          </div>

          <p className="mt-3 text-sm text-stone-600">{rest.description}</p>

          {rest.untrusted_content_sanitized && (
            <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-900 flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600" />
              <span>{rest.security_notice || "Untrusted prompt-injection text was stripped from this description."}</span>
            </div>
          )}

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-100 pt-3 text-xs">
            <span className="flex items-center gap-1.5 text-stone-600 font-medium">
              <Clock className="h-4 w-4 text-brand-500" />
              {rest.delivery_eta?.eta_minutes ? `${rest.delivery_eta.eta_minutes} mins est. (${rest.delivery_eta.note})` : rest.open_hours}
            </span>
            <label className="flex items-center gap-2 font-semibold text-stone-700 cursor-pointer">
              <input
                type="checkbox"
                checked={enforceProfile}
                onChange={(e) => setEnforceProfile(e.target.checked)}
              />
              Hide dishes conflicting with my diet/allergens
            </label>
          </div>
        </div>

        {feedback && (
          <div className={`rounded-xl border px-4 py-2.5 text-sm font-medium ${feedback.type === "ok" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-700"}`}>
            {feedback.text}
          </div>
        )}

        <div className="space-y-3">
          <h2 className="text-lg font-extrabold text-ink">Menu ({data.dishes.length} dishes)</h2>
          {data.dishes.map((dish) => (
            <div
              key={dish.id}
              className="rounded-2xl border border-stone-200/80 bg-white p-4 shadow-soft flex items-start justify-between gap-4"
            >
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-sm font-bold text-ink">{dish.name}</h3>
                  <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                  <SpiceMeter level={dish.spice_level} />
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
                  <span className="font-bold text-ink text-sm">{formatINR(dish.price)}</span>
                  <span>Prep: {dish.prep_minutes}m</span>
                  {dish.estimated_delivery_minutes && <span>ETA: ~{dish.estimated_delivery_minutes}m</span>}
                  <span>★ {dish.rating}</span>
                </div>
                {dish.allergens.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-0.5">
                    {dish.allergens.map((a) => <AllergenBadge key={a} allergen={a} />)}
                  </div>
                )}
              </div>
              <button
                onClick={() => handleAdd(dish.id, dish.name)}
                disabled={!rest.is_open || !dish.is_available}
                className="inline-flex items-center gap-1 rounded-xl border border-brand-300 bg-brand-50 px-3.5 py-2 text-xs font-bold text-brand-700 hover:bg-brand-600 hover:text-white disabled:opacity-40 transition-colors shrink-0"
              >
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            </div>
          ))}
        </div>
      </div>

      <aside className="lg:col-span-4">
        <div className="sticky top-20">
          <CartPanel compact />
        </div>
      </aside>
    </div>
  );
}
