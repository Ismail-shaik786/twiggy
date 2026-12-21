import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Clock, PackageCheck, Truck, Utensils, XCircle } from "lucide-react";
import { api, subscribeOrderStream } from "@/services/api";
import { formatINR, formatTimeShort } from "@/lib/utils";
import type { Order } from "@/types";
import { StatusPill } from "@/components/Badges";

const STEPS = [
  { key: "PLACED", label: "Order Placed", icon: CheckCircle2 },
  { key: "ACCEPTED", label: "Accepted", icon: PackageCheck },
  { key: "PREPARING", label: "Preparing", icon: Utensils },
  { key: "OUT_FOR_DELIVERY", label: "Out for Delivery", icon: Truck },
  { key: "DELIVERED", label: "Delivered", icon: CheckCircle2 },
];

export function OrderTrackingPage() {
  const { id } = useParams();
  const [liveOrder, setLiveOrder] = useState<Order | null>(null);
  const [cancelReason, setCancelReason] = useState("Changed my mind");
  const [cancelErr, setCancelErr] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const listQuery = useQuery({
    queryKey: ["orders"],
    queryFn: () => api.listOrders(),
    enabled: !id,
  });

  useEffect(() => {
    if (!id) {
      setLiveOrder(null);
      return;
    }
    api.trackOrder(id).then(setLiveOrder).catch(() => {});
    const unsubscribe = subscribeOrderStream(id, (updated) => {
      setLiveOrder(updated);
    });
    return () => unsubscribe();
  }, [id]);

  const handleCancel = async () => {
    if (!liveOrder) return;
    setCancelling(true);
    setCancelErr(null);
    try {
      const updated = await api.cancelOrder(liveOrder.order_id, cancelReason);
      setLiveOrder(updated);
    } catch (e) {
      setCancelErr(e instanceof Error ? e.message : "Could not cancel order.");
    } finally {
      setCancelling(false);
    }
  };

  if (!id) {
    const orders = listQuery.data?.orders || [];
    return (
      <div className="space-y-5">
        <h1 className="text-2xl font-extrabold text-ink">Your Orders</h1>
        {listQuery.isLoading ? (
          <div className="py-12 text-center text-sm text-muted">Loading orders...</div>
        ) : !orders.length ? (
          <div className="rounded-2xl border border-stone-200 bg-white p-10 text-center text-sm text-muted">
            No orders yet. <Link to="/genie" className="font-bold text-brand-600 hover:underline">Ask Genie to order!</Link>
          </div>
        ) : (
          <div className="space-y-3">
            {orders.map((o) => (
              <Link
                key={o.order_id}
                to={`/orders/${o.order_id}`}
                className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-200/80 bg-white p-5 shadow-soft hover:border-brand-300 transition-colors"
              >
                <div>
                  <div className="flex items-center gap-2.5">
                    <span className="font-extrabold text-ink">{o.order_id}</span>
                    <StatusPill status={o.status} />
                  </div>
                  <p className="text-xs text-muted mt-1">
                    {o.restaurant.name} · {o.items.map((i) => `${i.quantity}× ${i.dish_name}`).join(", ")}
                  </p>
                </div>
                <div className="text-right">
                  <div className="text-base font-extrabold text-ink">{formatINR(o.total_amount)}</div>
                  <div className="text-xs text-muted">{formatTimeShort(o.created_at)}</div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (!liveOrder) {
    return <div className="py-16 text-center text-sm text-muted">Connecting to live order tracker...</div>;
  }

  const currentIdx = STEPS.findIndex((s) => s.key === liveOrder.status);
  const isCancelled = liveOrder.status === "CANCELLED";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-card space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <Link to="/orders" className="text-xs font-semibold text-brand-600 hover:underline">← All Orders</Link>
            <h1 className="text-2xl font-extrabold text-ink mt-1">{liveOrder.order_id}</h1>
            <p className="text-sm text-muted">{liveOrder.restaurant.name} · {liveOrder.restaurant.city}</p>
          </div>
          <div className="text-right space-y-1">
            <StatusPill status={liveOrder.status} />
            {liveOrder.eta_minutes && !isCancelled && liveOrder.status !== "DELIVERED" && (
              <p className="text-xs font-semibold text-brand-700 flex items-center justify-end gap-1">
                <Clock className="h-3.5 w-3.5" /> ~{liveOrder.eta_minutes} mins ETA
              </p>
            )}
          </div>
        </div>

        {/* Progress Bar */}
        {isCancelled ? (
          <div className="rounded-2xl border border-stone-200 bg-stone-50 p-4 flex items-center gap-3 text-stone-700">
            <XCircle className="h-5 w-5 text-red-500" />
            <div className="text-sm">
              <strong>Order Cancelled</strong>
              {liveOrder.cancellation_reason && <span className="text-muted"> — {liveOrder.cancellation_reason}</span>}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-5 gap-2">
            {STEPS.map((step, idx) => {
              const Icon = step.icon;
              const done = idx <= currentIdx;
              return (
                <div key={step.key} className="flex flex-col items-center text-center gap-1.5">
                  <div
                    className={`flex h-10 w-10 items-center justify-center rounded-full border-2 transition-colors ${
                      done ? "border-brand-600 bg-brand-600 text-white" : "border-stone-200 bg-stone-50 text-stone-400"
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className={`text-[11px] font-semibold ${done ? "text-ink" : "text-stone-400"}`}>
                    {step.label}
                  </span>
                </div>
              );
            })}
          </div>
        )}

        {/* History Timeline */}
        <div>
          <h2 className="text-sm font-bold text-ink mb-2">Live Status History</h2>
          <div className="space-y-2 border-l-2 border-brand-200 pl-4">
            {liveOrder.status_history.map((h, i) => (
              <div key={i} className="text-xs">
                <span className="font-bold text-ink">{h.status.replace(/_/g, " ")}</span>
                <span className="text-muted ml-2">{formatTimeShort(h.timestamp)}</span>
                {h.note && <p className="text-stone-600">{h.note}</p>}
              </div>
            ))}
          </div>
        </div>

        {/* Items */}
        <div className="border-t border-stone-100 pt-4 space-y-1.5 text-sm">
          {liveOrder.items.map((item) => (
            <div key={item.dish_id} className="flex justify-between">
              <span>{item.quantity}× {item.dish_name}</span>
              <span className="font-semibold">{formatINR(item.line_total)}</span>
            </div>
          ))}
          <div className="flex justify-between border-t border-stone-200 pt-2 font-extrabold">
            <span>Total Paid</span>
            <span>{formatINR(liveOrder.total_amount)}</span>
          </div>
        </div>

        {liveOrder.can_cancel && (
          <div className="border-t border-stone-100 pt-4 space-y-2">
            <label className="block text-xs font-semibold text-stone-700">Cancel Order (eligible while Placed / Accepted / Preparing)</label>
            <div className="flex gap-2">
              <input
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                className="flex-1 rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-xs"
              />
              <button
                onClick={handleCancel}
                disabled={cancelling}
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-xs font-bold text-red-700 hover:bg-red-100"
              >
                {cancelling ? "Cancelling..." : "Cancel Order"}
              </button>
            </div>
            {cancelErr && <p className="text-xs text-red-600">{cancelErr}</p>}
          </div>
        )}
      </div>
    </div>
  );
}
