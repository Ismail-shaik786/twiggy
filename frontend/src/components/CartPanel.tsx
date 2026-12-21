import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Clock, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { cn, formatINR } from "@/lib/utils";
import { AllergenBadge, DietBadge } from "./Badges";

export function CartPanel({ compact = false }: { compact?: boolean }) {
  const { cart, setCart, setPendingPreview } = useAppStore();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const navigate = useNavigate();

  const updateQty = async (itemId: string, qty: number) => {
    setBusy(true);
    setErr(null);
    try {
      const updated = qty <= 0 ? await api.removeCartItem(itemId) : await api.updateCartItem(itemId, qty);
      setCart(updated);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to update cart");
    } finally {
      setBusy(false);
    }
  };

  const handleClear = async () => {
    setBusy(true);
    setErr(null);
    try {
      setCart(await api.clearCart());
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to clear cart");
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setBusy(true);
    setErr(null);
    try {
      const preview = await api.previewOrder();
      setPendingPreview(preview);
      navigate("/confirm");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not preview order");
    } finally {
      setBusy(false);
    }
  };

  if (!cart || !cart.items.length) {
    return (
      <div className="rounded-2xl border border-stone-200/80 bg-white p-6 text-center shadow-soft">
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-500">
          <ShoppingBag className="h-6 w-6" />
        </div>
        <h3 className="text-sm font-semibold text-ink">Your cart is empty</h3>
        <p className="mt-1 text-xs text-muted">
          Ask Genie or browse restaurants to add verified dishes.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-stone-200/80 bg-white shadow-soft overflow-hidden flex flex-col">
      <div className="border-b border-stone-100 bg-brand-50/40 px-4 py-3 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-ink flex items-center gap-1.5">
            <ShoppingBag className="h-4 w-4 text-brand-600" />
            {cart.restaurant?.name || "Your Cart"}
          </h3>
          {cart.delivery_eta?.eta_minutes && (
            <p className="text-[11px] text-muted flex items-center gap-1 mt-0.5">
              <Clock className="h-3 w-3 text-brand-500" />
              Est. {cart.delivery_eta.eta_minutes} mins ({cart.delivery_eta.distance_km ?? "?"} km)
            </p>
          )}
        </div>
        <button
          onClick={handleClear}
          disabled={busy}
          className="text-[11px] font-medium text-stone-400 hover:text-red-600 flex items-center gap-1"
        >
          <Trash2 className="h-3 w-3" /> Clear
        </button>
      </div>

      {err && (
        <div className="mx-4 mt-3 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          {err}
        </div>
      )}

      {cart.budget?.requires_high_value_confirm && (
        <div className="mx-4 mt-3 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 flex gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
          <span>
            Total exceeds <strong>₹{cart.budget.high_value_threshold}</strong>. Extra explicit confirmation required.
          </span>
        </div>
      )}

      <div className={cn("divide-y divide-stone-100 px-4", compact ? "max-h-72 overflow-y-auto scrollbar-thin" : "")}>
        {cart.items.map((item) => (
          <div key={item.id} className="py-3 flex items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-sm font-semibold text-ink truncate">{item.dish_name}</span>
                <DietBadge vegType={item.veg_type} jainFriendly={item.jain_friendly} />
              </div>
              <p className="text-xs text-muted mt-0.5">{formatINR(item.unit_price)} each</p>
              {item.allergens.length > 0 && (
                <div className="mt-1 flex flex-wrap gap-1">
                  {item.allergens.map((a) => (
                    <AllergenBadge key={a} allergen={a} />
                  ))}
                </div>
              )}
              {!item.is_valid && item.validation_error && (
                <p className="mt-1 text-[11px] font-medium text-red-600">
                  {item.validation_error.message}
                </p>
              )}
            </div>
            <div className="flex flex-col items-end gap-1.5 shrink-0">
              <div className="flex items-center rounded-lg border border-brand-200 bg-brand-50/50">
                <button
                  disabled={busy}
                  onClick={() => updateQty(item.id, item.quantity - 1)}
                  className="p-1.5 text-brand-700 hover:bg-brand-100 rounded-l-lg"
                  aria-label="Decrease quantity"
                >
                  <Minus className="h-3 w-3" />
                </button>
                <span className="px-2.5 text-xs font-bold text-ink">{item.quantity}</span>
                <button
                  disabled={busy}
                  onClick={() => updateQty(item.id, item.quantity + 1)}
                  className="p-1.5 text-brand-700 hover:bg-brand-100 rounded-r-lg"
                  aria-label="Increase quantity"
                >
                  <Plus className="h-3 w-3" />
                </button>
              </div>
              <span className="text-xs font-semibold text-ink">{formatINR(item.line_total)}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="border-t border-stone-100 bg-stone-50/60 px-4 py-3 space-y-1.5 text-xs">
        <div className="flex justify-between text-muted">
          <span>Subtotal</span>
          <span>{formatINR(cart.subtotal)}</span>
        </div>
        <div className="flex justify-between text-muted">
          <span>Delivery fee</span>
          <span>{cart.delivery_fee === 0 ? <span className="text-emerald-600 font-semibold">FREE</span> : formatINR(cart.delivery_fee)}</span>
        </div>
        <div className="flex justify-between text-muted">
          <span>Packaging & Platform</span>
          <span>{formatINR(cart.packaging_fee + cart.platform_fee)}</span>
        </div>
        <div className="flex justify-between text-muted">
          <span>GST (5%)</span>
          <span>{formatINR(cart.taxes)}</span>
        </div>
        <div className="flex justify-between border-t border-stone-200 pt-2 text-sm font-bold text-ink">
          <span>Total</span>
          <span>{formatINR(cart.total)}</span>
        </div>
        <button
          onClick={handlePreview}
          disabled={busy || cart.validation_status !== "valid"}
          className="mt-2 w-full rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-700 disabled:opacity-50 transition-colors"
        >
          {busy ? "Preparing preview..." : "Preview & Confirm Order"}
        </button>
      </div>
    </div>
  );
}
