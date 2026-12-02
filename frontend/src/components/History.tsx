import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { OrderSummary } from "../types";
import { formatDate, formatMoney, loadHistoryIds } from "../utils";
import { StatusBadge } from "./StatusBadge";

export function History({ onOpen }: { onOpen: (id: string) => void }) {
  const [orders, setOrders] = useState<OrderSummary[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.history(loadHistoryIds())
      .then(setOrders)
      .catch((e: ApiError) => setError(e.message));
  }, []);

  if (error) return <div className="alert alert-error">{error}</div>;
  if (!orders) return <p className="muted">Carregando histórico…</p>;
  if (!orders.length) return <p className="muted">Você ainda não fez pedidos neste navegador.</p>;

  return (
    <div className="card">
      <h2>Meus pedidos</h2>
      <ul className="history">
        {orders.map((o) => (
          <li key={o.id}>
            <button className="history-row" onClick={() => onOpen(o.id)}>
              <span>{formatDate(o.created_at)}</span>
              <span>{formatMoney(o.total)}</span>
              <StatusBadge status={o.status} label={o.status_display} />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
