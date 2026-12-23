import React, { useEffect } from "react";
import { Link } from "react-router-dom";
import { GenieIcon } from "@/components/BrandLogos";
import { useAppStore } from "@/stores/appStore";
import { CartPanel } from "@/components/CartPanel";

export function CartPage() {
  const { refreshCart } = useAppStore();
  useEffect(() => {
    refreshCart();
  }, [refreshCart]);

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-ink">Your Cart</h1>
          <p className="text-sm text-muted">Live backend-validated cart, fees, and ETA.</p>
        </div>
        <Link
          to="/genie"
          className="inline-flex items-center gap-1.5 rounded-xl border border-brand-200 bg-brand-50 px-3.5 py-2 text-xs font-bold text-brand-700 hover:bg-brand-100"
        >
          <GenieIcon className="h-3.5 w-3.5" /> Edit with Genie
        </Link>
      </div>
      <CartPanel />
    </div>
  );
}
