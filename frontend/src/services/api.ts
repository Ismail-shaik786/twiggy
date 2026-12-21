import type { Address, Cart, Dish, Order, OrderPreview, Restaurant, ToolTraceItem, User, UserPreferences, UserProfile } from "@/types";

const API_BASE = import.meta.env.VITE_API_URL || "";
const GENIE_BASE = import.meta.env.VITE_GENIE_URL || "";

export class ApiError extends Error {
  code: string;
  status: number;
  details?: Record<string, unknown>;

  constructor(message: string, code = "API_ERROR", status = 400, details?: Record<string, unknown>) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

function getToken(): string | null {
  try {
    return localStorage.getItem("twiggy_token");
  } catch {
    return null;
  }
}

async function request<T>(base: string, path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${base}${path}`, { ...options, headers });
  const text = await resp.text();
  let data: Record<string, unknown> = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { error: text || `HTTP ${resp.status}` };
  }
  if (!resp.ok) {
    throw new ApiError(
      String(data.error || `Request failed (${resp.status})`),
      String(data.code || "API_ERROR"),
      resp.status,
      data.details as Record<string, unknown> | undefined
    );
  }
  return data as T;
}

export const api = {
  // Auth
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    phone?: string;
    diet: string;
    allergens: string[];
    city: string;
    default_budget?: number;
  }) =>
    request<{ access_token: string; refresh_token: string; user: User }>(API_BASE, "/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) =>
    request<{ access_token: string; refresh_token: string; user: User }>(API_BASE, "/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  logout: () => request<{ message: string }>(API_BASE, "/api/auth/logout", { method: "POST" }),
  me: () => request<User>(API_BASE, "/api/auth/me"),

  // Profile
  updateProfile: (payload: Partial<UserProfile & { full_name: string; phone: string }>) =>
    request<{ profile: UserProfile }>(API_BASE, "/api/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  getAddresses: () => request<{ addresses: Address[] }>(API_BASE, "/api/profile/addresses"),
  createAddress: (payload: Omit<Address, "id" | "formatted">) =>
    request<Address>(API_BASE, "/api/profile/addresses", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteAddress: (id: string) =>
    request<{ message: string }>(API_BASE, `/api/profile/addresses/${id}`, { method: "DELETE" }),
  updatePreferences: (payload: Partial<UserPreferences>) =>
    request<UserPreferences>(API_BASE, "/api/profile/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Restaurants & Menus
  searchRestaurants: (params: Record<string, string | number | boolean | undefined | null>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    });
    return request<{ restaurants: Restaurant[]; total: number }>(
      API_BASE,
      `/api/restaurants?${sp.toString()}`
    );
  },
  getRestaurant: (id: string) => request<Restaurant>(API_BASE, `/api/restaurants/${id}`),
  getRestaurantMenu: (id: string, params: Record<string, string | number | boolean | undefined | null> = {}) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    });
    return request<{ restaurant: Restaurant; dishes: Dish[]; total: number }>(
      API_BASE,
      `/api/restaurants/${id}/menu?${sp.toString()}`
    );
  },
  searchDishes: (params: Record<string, string | number | boolean | undefined | null>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    });
    return request<{ dishes: Dish[]; total: number }>(API_BASE, `/api/dishes?${sp.toString()}`);
  },

  // Cart
  getCart: () => request<Cart>(API_BASE, "/api/cart"),
  addToCart: (dish_id: string, quantity = 1, replace_cart = false) =>
    request<Cart>(API_BASE, "/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id, quantity, replace_cart }),
    }),
  updateCartItem: (item_id: string, quantity: number) =>
    request<Cart>(API_BASE, `/api/cart/items/${item_id}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),
  removeCartItem: (item_id: string) =>
    request<Cart>(API_BASE, `/api/cart/items/${item_id}`, { method: "DELETE" }),
  clearCart: () => request<Cart>(API_BASE, "/api/cart", { method: "DELETE" }),

  // Orders
  previewOrder: (address_id?: string) =>
    request<OrderPreview>(API_BASE, "/api/orders/preview", {
      method: "POST",
      body: JSON.stringify(address_id ? { address_id } : {}),
    }),
  placeOrder: (confirmation_id: string, high_value_confirmed = false) =>
    request<Order>(API_BASE, "/api/orders", {
      method: "POST",
      body: JSON.stringify({ confirmation_id, high_value_confirmed }),
    }),
  listOrders: () => request<{ orders: Order[] }>(API_BASE, "/api/orders"),
  trackOrder: (orderId: string) => request<Order>(API_BASE, `/api/orders/${orderId}`),
  cancelOrder: (orderId: string, reason: string) =>
    request<Order>(API_BASE, `/api/orders/${orderId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  // Conversations
  listConversations: () =>
    request<{ conversations: Array<{ id: string; title: string; updated_at: string }> }>(
      API_BASE,
      "/api/conversations"
    ),
  getConversation: (id: string) =>
    request<{ id: string; title: string; messages: Array<{ id: string; role: "user" | "assistant"; content: string; tool_trace?: ToolTraceItem[]; metadata?: Record<string, unknown>; created_at: string }> }>(
      API_BASE,
      `/api/conversations/${id}`
    ),

  // Genie Status
  genieStatus: () => request<{ status: string; mode: string; provider: string; model: string }>(GENIE_BASE, "/api/genie/status"),
};

export interface GenieStreamCallbacks {
  onStatus?: (data: { stage: string; mode?: string; conversation_id?: string }) => void;
  onToolStart?: (data: { tool: string; arguments: Record<string, unknown> }) => void;
  onToolResult?: (data: ToolTraceItem) => void;
  onToolError?: (data: ToolTraceItem) => void;
  onDelta?: (delta: string) => void;
  onCartUpdate?: (cart: Cart) => void;
  onConfirmationRequired?: (preview: OrderPreview) => void;
  onMessage?: (payload: Record<string, unknown>) => void;
  onError?: (err: string) => void;
  onDone?: () => void;
}

export async function streamGenieChat(
  message: string,
  conversationId: string | null,
  callbacks: GenieStreamCallbacks
): Promise<void> {
  const token = getToken();
  const resp = await fetch(`${GENIE_BASE}/api/genie/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, conversation_id: conversationId }),
  });

  if (!resp.ok || !resp.body) {
    const errText = await resp.text();
    callbacks.onError?.(errText || `Genie request failed (${resp.status})`);
    return;
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const block of parts) {
      let eventName = "message";
      let dataLine = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLine += line.slice(5).trim();
      }
      if (!dataLine) continue;
      let parsed: Record<string, unknown> = {};
      try {
        parsed = JSON.parse(dataLine);
      } catch {
        continue;
      }

      switch (eventName) {
        case "status":
          callbacks.onStatus?.(parsed as { stage: string; mode?: string; conversation_id?: string });
          break;
        case "tool_start":
          callbacks.onToolStart?.(parsed as { tool: string; arguments: Record<string, unknown> });
          break;
        case "tool_result":
          callbacks.onToolResult?.(parsed as unknown as ToolTraceItem);
          break;
        case "tool_error":
          callbacks.onToolError?.(parsed as unknown as ToolTraceItem);
          break;
        case "assistant_delta":
          callbacks.onDelta?.(String(parsed.delta || ""));
          break;
        case "cart_update":
          callbacks.onCartUpdate?.(parsed as unknown as Cart);
          break;
        case "confirmation_required":
          callbacks.onConfirmationRequired?.(parsed as unknown as OrderPreview);
          break;
        case "assistant_message":
          callbacks.onMessage?.(parsed);
          break;
        case "error":
          callbacks.onError?.(String(parsed.error || "Unknown error"));
          break;
        case "done":
          callbacks.onDone?.();
          break;
      }
    }
  }
}

export function subscribeOrderStream(
  orderId: string,
  onOrder: (order: Order) => void,
  onClose?: () => void
): () => void {
  const token = getToken();
  const controller = new AbortController();

  (async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/orders/${orderId}/stream`, {
        headers: {
          Accept: "text/event-stream",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal: controller.signal,
      });
      if (!resp.ok || !resp.body) return;
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";
        for (const block of parts) {
          const dataLine = block
            .split("\n")
            .find((l) => l.startsWith("data:"))
            ?.slice(5)
            .trim();
          if (dataLine) {
            try {
              onOrder(JSON.parse(dataLine));
            } catch {
              // ignore keepalive
            }
          }
        }
      }
    } catch {
      // aborted or disconnected
    } finally {
      onClose?.();
    }
  })();

  return () => controller.abort();
}
