export interface UserProfile {
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  city: string;
  default_budget: number | null;
  preferred_spice_level: number | null;
  usual_restaurant_id: string | null;
  updated_at?: string | null;
}

export interface Address {
  id: string;
  label: string;
  line1: string;
  line2?: string | null;
  city: string;
  pincode?: string | null;
  lat?: number | null;
  lng?: number | null;
  is_default: boolean;
  formatted: string;
}

export interface UserPreferences {
  favorite_cuisines: string[];
  max_eta_minutes: number | null;
  avoid_cross_contamination: boolean;
  notify_order_updates: boolean;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  is_eval_user: boolean;
  profile: UserProfile | null;
  preferences: UserPreferences | null;
  addresses: Address[];
}

export interface DeliveryETA {
  eta_minutes: number | null;
  prep_minutes: number;
  travel_minutes: number | null;
  distance_km: number | null;
  eta_status: string;
  note: string;
  is_guaranteed: boolean;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  restaurant_name?: string;
  restaurant_city?: string;
  restaurant_cuisine?: string;
  restaurant_is_open?: boolean;
  name: string;
  description?: string;
  veg_type: "veg" | "egg" | "nonveg" | null;
  jain_friendly: boolean | null;
  spice_level: number;
  allergens: string[];
  allergens_verified: boolean;
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
  estimated_delivery_minutes?: number | null;
  eta_status?: string;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  untrusted_content_sanitized?: boolean;
  detected_injection_flags?: string[];
  security_notice?: string;
  lat?: number | null;
  lng?: number | null;
  rating: number;
  open_hours: string;
  timezone: string;
  is_open: boolean;
  availability_reason?: string | null;
  price_band: number;
  delivery_eta?: DeliveryETA;
  estimated_delivery_minutes?: number | null;
  matching_dishes?: Dish[];
  matching_dish_count?: number;
  price_range?: { min: number; max: number } | null;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string | null;
  veg_type: "veg" | "egg" | "nonveg" | null;
  jain_friendly: boolean | null;
  spice_level: number;
  allergens: string[];
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
  is_available: boolean;
  is_valid: boolean;
  validation_error?: { code: string; message: string } | null;
}

export interface Cart {
  cart_id: string;
  version: number;
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
    is_open: boolean;
    open_hours: string;
  } | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  platform_fee: number;
  taxes: number;
  total: number;
  delivery_eta: DeliveryETA | null;
  budget: {
    total_amount: number;
    user_default_budget: number | null;
    high_value_threshold: number;
    exceeds_user_budget: boolean;
    requires_high_value_confirm: boolean;
    warnings: string[];
  };
  validation_status: "valid" | "invalid";
  validation_errors: Array<{ dish_id: string; dish_name: string; code: string; message: string }>;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  ttl_seconds: number;
  cart_version: number;
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
    open_hours: string;
    is_open: boolean;
  };
  items: Array<{
    dish_id: string;
    dish_name: string;
    veg_type: string;
    allergens: string[];
    quantity: number;
    unit_price: number;
    line_total: number;
  }>;
  delivery_address: Address;
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  platform_fee: number;
  taxes: number;
  total: number;
  delivery_eta: DeliveryETA;
  requires_high_value_confirm: boolean;
  high_value_threshold: number;
  warnings: string[];
  message: string;
}

export interface Order {
  order_id: string;
  restaurant: {
    id: string;
    name: string;
    city?: string | null;
    cuisine?: string | null;
  };
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED" | "FAILED";
  items: Array<{
    dish_id: string;
    dish_name: string;
    veg_type: string;
    allergens: string[];
    quantity: number;
    unit_price: number;
    line_total: number;
  }>;
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  platform_fee: number;
  taxes: number;
  total_amount: number;
  delivery_address: Address;
  eta_minutes: number | null;
  eta_status: string;
  estimated_delivery_at?: string | null;
  can_cancel: boolean;
  cancellation_reason?: string | null;
  status_history: Array<{
    status: string;
    note?: string | null;
    timestamp: string;
  }>;
  created_at: string;
}

export interface ToolTraceItem {
  tool: string;
  arguments: Record<string, unknown>;
  latency_ms?: number;
  ok?: boolean;
  result?: Record<string, unknown>;
  status?: "running" | "ok" | "error";
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_trace?: ToolTraceItem[];
  preview?: OrderPreview | null;
  order?: Order | null;
  suggested_replies?: string[];
  clarifying_question?: boolean;
  confirmation_required?: boolean;
  high_value_confirmation_required?: boolean;
  mode?: string;
  latency_ms?: number;
  created_at: string;
}
