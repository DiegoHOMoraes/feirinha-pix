export type PaymentStatus = "pending" | "approved" | "declined" | "failed";

export interface Product {
  id: number;
  name: string;
  description: string;
  price: string; // a API devolve Decimal como string ("32.90")
  emoji: string;
}

export interface OrderItem {
  product_name: string;
  emoji: string;
  quantity: number;
  unit_price: string;
  subtotal: string;
}

export interface PaymentEvent {
  kind: string;
  kind_display: string;
  status: string;
  created_at: string;
}

export interface Order {
  id: string;
  customer_name: string;
  total: string;
  status: PaymentStatus;
  status_display: string;
  gateway: string;
  gateway_payment_id: string;
  gateway_environment: string;
  pix_code: string;
  items: OrderItem[];
  events: PaymentEvent[];
  created_at: string;
  updated_at: string;
}

export type OrderSummary = Pick<Order, "id" | "customer_name" | "total" | "status" | "status_display" | "created_at">;

export interface CheckoutPayload {
  customer_name: string;
  customer_email: string;
  items: { product_id: number; quantity: number }[];
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: Record<string, unknown> };
}
