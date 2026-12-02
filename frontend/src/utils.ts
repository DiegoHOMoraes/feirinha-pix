const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export const formatMoney = (value: string | number) => brl.format(Number(value));

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });

export function cartTotal(prices: Record<number, string>, cart: Record<number, number>): number {
  return Object.entries(cart).reduce(
    (sum, [id, qty]) => sum + Number(prices[Number(id)] ?? 0) * qty,
    0,
  );
}

export function isValidEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
}

/**
 * Histórico sem login: guardamos no navegador só os IDs (UUID) dos pedidos.
 * Os dados em si continuam no banco do back-end.
 */
const HISTORY_KEY = "feirinha-pix:orders";

export function loadHistoryIds(): string[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(HISTORY_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === "string") : [];
  } catch {
    return [];
  }
}

export function saveHistoryId(id: string): void {
  try {
    const ids = [id, ...loadHistoryIds().filter((x) => x !== id)].slice(0, 50);
    localStorage.setItem(HISTORY_KEY, JSON.stringify(ids));
  } catch {
    /* navegador sem localStorage: o histórico só não é salvo */
  }
}
