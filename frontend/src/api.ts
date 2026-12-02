import type { ApiErrorBody, CheckoutPayload, Order, OrderSummary, Product } from "./types";

const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000/api").replace(/\/$/, "");

/** Erro da API com mensagem pronta para mostrar ao usuário. */
export class ApiError extends Error {
  code: string;
  details?: Record<string, unknown>;

  constructor(message: string, code: string, details?: Record<string, unknown>) {
    super(message);
    this.code = code;
    this.details = details;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers ?? {}) },
    });
  } catch {
    throw new ApiError("Não foi possível conectar ao servidor. Verifique se a API está rodando.", "network_error");
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const err = (body as ApiErrorBody | null)?.error;
    throw new ApiError(err?.message ?? "Erro inesperado.", err?.code ?? "unknown_error", err?.details);
  }
  return body as T;
}

export const api = {
  products: () => request<Product[]>("/products/"),
  createOrder: (payload: CheckoutPayload) =>
    request<Order>("/orders/", { method: "POST", body: JSON.stringify(payload) }),
  getOrder: (id: string) => request<Order>(`/orders/${id}/`),
  syncOrder: (id: string) => request<Order>(`/orders/${id}/sync/`, { method: "POST" }),
  simulate: (id: string, outcome: "approved" | "declined") =>
    request<Order>(`/orders/${id}/simulate/`, { method: "POST", body: JSON.stringify({ outcome }) }),
  history: (ids: string[]) =>
    ids.length ? request<OrderSummary[]>(`/orders/?ids=${ids.join(",")}`) : Promise.resolve([]),
};
