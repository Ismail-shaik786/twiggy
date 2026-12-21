import { create } from "zustand";
import { api } from "@/services/api";
import type { Cart, OrderPreview, User } from "@/types";

interface AppState {
  token: string | null;
  user: User | null;
  cart: Cart | null;
  pendingPreview: OrderPreview | null;
  authChecked: boolean;
  setSession: (token: string, user: User) => void;
  setUser: (user: User) => void;
  setCart: (cart: Cart | null) => void;
  setPendingPreview: (preview: OrderPreview | null) => void;
  hydrate: () => Promise<void>;
  refreshCart: () => Promise<void>;
  logout: () => Promise<void>;
}

export const useAppStore = create<AppState>((set, get) => ({
  token: typeof window !== "undefined" ? localStorage.getItem("twiggy_token") : null,
  user: null,
  cart: null,
  pendingPreview: null,
  authChecked: false,

  setSession: (token, user) => {
    localStorage.setItem("twiggy_token", token);
    set({ token, user, authChecked: true });
    get().refreshCart();
  },

  setUser: (user) => set({ user }),
  setCart: (cart) => set({ cart }),
  setPendingPreview: (preview) => set({ pendingPreview: preview }),

  hydrate: async () => {
    const token = localStorage.getItem("twiggy_token");
    if (!token) {
      set({ token: null, user: null, cart: null, authChecked: true });
      return;
    }
    try {
      const user = await api.me();
      set({ token, user, authChecked: true });
      await get().refreshCart();
    } catch {
      localStorage.removeItem("twiggy_token");
      set({ token: null, user: null, cart: null, authChecked: true });
    }
  },

  refreshCart: async () => {
    if (!get().token) return;
    try {
      const cart = await api.getCart();
      set({ cart });
    } catch {
      // keep existing cart
    }
  },

  logout: async () => {
    try {
      if (get().token) await api.logout();
    } catch {
      // ignore
    }
    localStorage.removeItem("twiggy_token");
    set({ token: null, user: null, cart: null, pendingPreview: null, authChecked: true });
  },
}));
