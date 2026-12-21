import React from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  ClipboardList,
  Home,
  LogOut,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Store,
  User as UserIcon,
  UtensilsCrossed,
} from "lucide-react";
import { useAppStore } from "@/stores/appStore";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/", label: "Home", icon: Home },
  { to: "/genie", label: "Genie AI", icon: Sparkles },
  { to: "/restaurants", label: "Restaurants", icon: Store },
  { to: "/menu", label: "Dishes", icon: UtensilsCrossed },
  { to: "/orders", label: "Orders", icon: ClipboardList },
];

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, cart, logout } = useAppStore();
  const navigate = useNavigate();

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex flex-col bg-cream">
      <header className="sticky top-0 z-40 border-b border-stone-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 text-white shadow-sm">
              <UtensilsCrossed className="h-5 w-5" />
            </div>
            <div className="leading-tight">
              <div className="text-lg font-extrabold tracking-tight text-ink">
                twiggy<span className="text-brand-600">.</span>
              </div>
              <div className="text-[10px] font-semibold uppercase tracking-widest text-brand-600 -mt-0.5">
                + Genie AI
              </div>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-1">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition-colors",
                    isActive
                      ? "bg-brand-50 text-brand-700"
                      : "text-stone-600 hover:bg-stone-100 hover:text-ink"
                  )
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            {user?.profile && (
              <Link
                to="/preferences"
                className="hidden sm:flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100 transition-colors"
                title="Dietary & Allergen Guardrails"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                <span className="capitalize">{user.profile.diet}</span>
                {user.profile.allergens.length > 0 && (
                  <span className="text-emerald-600/80">
                    · No {user.profile.allergens.slice(0, 2).join(", ")}
                  </span>
                )}
              </Link>
            )}

            <Link
              to="/cart"
              className="relative flex items-center gap-1.5 rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm font-semibold text-ink hover:border-brand-300 transition-colors"
            >
              <ShoppingBag className="h-4 w-4 text-brand-600" />
              <span className="hidden sm:inline">Cart</span>
              {cart && cart.item_count > 0 && (
                <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-brand-600 px-1 text-[11px] font-bold text-white">
                  {cart.item_count}
                </span>
              )}
            </Link>

            {user ? (
              <div className="flex items-center gap-1.5">
                <Link
                  to="/profile"
                  className="flex h-9 w-9 items-center justify-center rounded-xl border border-stone-200 bg-white text-stone-700 hover:border-brand-300"
                  title="Profile"
                >
                  <UserIcon className="h-4 w-4" />
                </Link>
                <button
                  onClick={onLogout}
                  className="flex h-9 w-9 items-center justify-center rounded-xl border border-stone-200 bg-white text-stone-500 hover:text-red-600 hover:border-red-200"
                  title="Log out"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <Link
                to="/login"
                className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                Sign in
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-7xl px-4 py-6 sm:px-6">{children}</main>

      <footer className="border-t border-stone-200/70 bg-white/70 py-5 text-center text-xs text-muted">
        Twiggy + Genie AI Food Commerce Platform · Remote MCP Streamable HTTP · Backend-enforced Diet & Allergen Guardrails
      </footer>
    </div>
  );
}
