import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Clock, MapPin, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { formatINR } from "@/lib/utils";
import { DietBadge } from "@/components/Badges";

export function OrderConfirmPage() {
  const { pendingPreview, setPendingPreview, refreshCart } = useAppStore();
  const navigate = useNavigate();
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [highValueChecked, setHighValueChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!pendingPreview) {
      api
        .previewOrder()
        .then(setPendingPreview)
        .catch((e) => setError(e instanceof Error ? e.message : "No items in cart to preview."));
    }
  }, [pendingPreview, setPendingPreview]);

  useEffect(() => {
    if (!pendingPreview?.expires_at) return;
    const tick = () => {
      const diff = Math.max(0, Math.floor((new Date(pendingPreview.expires_at).getTime() - Date.now()) / 1000));
      setSecondsLeft(diff);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [pendingPreview]);

  const handleRefreshPreview = async () => {
    setBusy(true);
    setError(null);
    try {
      const p = await api.previewOrder();
      setPendingPreview(p);
      setHighValueChecked(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to refresh preview.");
    } finally {
      setBusy(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!pendingPreview) return;
    setBusy(true);
    setError(null);
    try {
      const order = await api.placeOrder(pendingPreview.confirmation_id, highValueChecked);
      setPendingPreview(null);
      await refreshCart();
      navigate(`/orders/${order.order_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to place order.");
    } finally {
      setBusy(false);
    }
  };

  if (!pendingPreview) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-soft">
        <p className="text-sm text-muted">{error || "Generating order preview..."}</p>
        <button
          onClick={() => navigate("/cart")}
          className="mt-4 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-bold text-white"
        >
          Back to Cart
        </button>
      </div>
    );
  }

  const expired = secondsLeft <= 0;

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-card space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-stone-100 pb-4">
          <div>
            <h1 className="text-2xl font-extrabold text-ink">Confirm Your Order</h1>
            <p className="text-xs text-muted mt-0.5 flex items-center gap-1">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
              Cryptographically bound confirmation · Replay-protected
            </p>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
              expired ? "bg-red-50 text-red-700 border border-red-200" : "bg-brand-50 text-brand-700 border border-brand-200"
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            {expired ? "Confirmation Expired" : `Expires in ${Math.floor(secondsLeft / 60)}:${String(secondsLeft % 60).padStart(2, "0")}`}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div className="rounded-2xl bg-stone-50 p-3.5">
            <div className="font-bold text-ink">{pendingPreview.restaurant.name}</div>
            <div className="text-muted mt-0.5">{pendingPreview.restaurant.cuisine} · {pendingPreview.restaurant.city}</div>
            <div className="text-emerald-700 font-semibold mt-1">
              ETA: {pendingPreview.delivery_eta.eta_minutes ? `~${pendingPreview.delivery_eta.eta_minutes} mins` : "Unavailable"}
            </div>
          </div>
          <div className="rounded-2xl bg-stone-50 p-3.5">
            <div className="font-bold text-ink flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5 text-brand-600" /> Delivery Address
            </div>
            <div className="text-muted mt-0.5">{pendingPreview.delivery_address.formatted}</div>
          </div>
        </div>

        <div className="divide-y divide-stone-100">
          {pendingPreview.items.map((item) => (
            <div key={item.dish_id} className="py-2.5 flex items-center justify-between text-sm">
              <div className="flex items-center gap-2">
                <span className="font-bold text-brand-700">{item.quantity}×</span>
                <span className="font-semibold text-ink">{item.dish_name}</span>
                <DietBadge vegType={item.veg_type} />
              </div>
              <span className="font-bold text-ink">{formatINR(item.line_total)}</span>
            </div>
          ))}
        </div>

        <div className="border-t border-stone-100 pt-3 space-y-1.5 text-xs">
          <div className="flex justify-between text-muted"><span>Subtotal</span><span>{formatINR(pendingPreview.subtotal)}</span></div>
          <div className="flex justify-between text-muted"><span>Delivery Fee</span><span>{formatINR(pendingPreview.delivery_fee)}</span></div>
          <div className="flex justify-between text-muted"><span>Packaging Fee</span><span>{formatINR(pendingPreview.packaging_fee)}</span></div>
          <div className="flex justify-between text-muted"><span>Platform Fee</span><span>{formatINR(pendingPreview.platform_fee)}</span></div>
          <div className="flex justify-between text-muted"><span>GST (5%)</span><span>{formatINR(pendingPreview.taxes)}</span></div>
          <div className="flex justify-between border-t border-stone-200 pt-2.5 text-base font-extrabold text-ink">
            <span>Total Payable</span>
            <span>{formatINR(pendingPreview.total)}</span>
          </div>
        </div>

        {pendingPreview.requires_high_value_confirm && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 space-y-2.5">
            <div className="flex items-center gap-2 text-sm font-bold text-amber-900">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              High-Value Order Safety Check (&gt; ₹{pendingPreview.high_value_threshold})
            </div>
            <label className="flex items-start gap-2 text-xs text-amber-900 cursor-pointer">
              <input
                type="checkbox"
                checked={highValueChecked}
                onChange={(e) => setHighValueChecked(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                I explicitly confirm placing this order for the total amount of{" "}
                <strong>{formatINR(pendingPreview.total)}</strong>.
              </span>
            </label>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="flex flex-wrap gap-3">
          {expired ? (
            <button
              onClick={handleRefreshPreview}
              disabled={busy}
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 px-5 py-3 text-sm font-bold text-white hover:bg-brand-700"
            >
              <RefreshCw className="h-4 w-4" /> Refresh Confirmation
            </button>
          ) : (
            <button
              onClick={handlePlaceOrder}
              disabled={busy || (pendingPreview.requires_high_value_confirm && !highValueChecked)}
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              {busy ? "Placing order..." : `Place Order · ${formatINR(pendingPreview.total)}`}
            </button>
          )}
          <button
            onClick={() => navigate("/cart")}
            className="rounded-xl border border-stone-200 px-5 py-3 text-sm font-semibold text-stone-700 hover:bg-stone-50"
          >
            Modify Cart
          </button>
        </div>
      </div>
    </div>
  );
}
