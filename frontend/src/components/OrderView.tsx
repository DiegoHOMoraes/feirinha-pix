import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Order } from "../types";
import { formatDate, formatMoney } from "../utils";
import { StatusBadge } from "./StatusBadge";

interface Props {
  orderId: string;
  simulationEnabled: boolean;
  onBack: () => void;
}

const POLL_INTERVAL_MS = 5000;

export function OrderView({ orderId, simulationEnabled, onBack }: Props) {
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const run = useCallback(async (action: () => Promise<Order>) => {
    setBusy(true);
    setError("");
    try {
      setOrder(await action());
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    run(() => api.getOrder(orderId));
  }, [orderId, run]);

  // Enquanto estiver pendente, consulta o gateway a cada 5 segundos.
  useEffect(() => {
    if (!order || order.status !== "pending") return;
    const timer = setInterval(() => {
      api.syncOrder(orderId).then(setOrder).catch(() => { /* tenta de novo no próximo ciclo */ });
    }, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [order, orderId]);

  async function copyPix() {
    if (!order) return;
    try {
      await navigator.clipboard.writeText(order.pix_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Não foi possível copiar. Selecione o código manualmente.");
    }
  }

  if (!order) {
    return error ? (
      <div className="card">
        <div className="alert alert-error">{error}</div>
        <button onClick={onBack}>Voltar à loja</button>
      </div>
    ) : <p className="muted">Carregando pedido…</p>;
  }

  return (
    <div className="card order">
      <button className="link" onClick={onBack}>← Voltar à loja</button>
      <div className="order-header">
        <h2>Pedido de {order.customer_name}</h2>
        <StatusBadge status={order.status} label={order.status_display} />
      </div>
      <p className="muted">Criado em {formatDate(order.created_at)} · ID do pagamento: {order.gateway_payment_id}</p>

      <ul className="cart-lines">
        {order.items.map((item) => (
          <li key={item.product_name}>
            <span>{item.emoji} {item.quantity}× {item.product_name}</span>
            <span>{formatMoney(item.subtotal)}</span>
          </li>
        ))}
      </ul>
      <p className="total">Total: <strong>{formatMoney(order.total)}</strong></p>

      {order.status === "pending" && (
        <section className="pix-box">
          <h3>Pix copia e cola</h3>
          <code className="pix-code">{order.pix_code}</code>
          <button onClick={copyPix}>{copied ? "Copiado!" : "Copiar código"}</button>
          <p className="muted small">Verificando o pagamento automaticamente a cada 5 segundos…</p>
          {order.gateway_environment !== "production" && (
            <p className="alert alert-info small">
              Ambiente de testes ({order.gateway_environment || order.gateway}): este código é simulado e não pode ser pago.
              Use os botões abaixo para simular o resultado.
            </p>
          )}
          <div className="actions">
            <button onClick={() => run(() => api.syncOrder(orderId))} disabled={busy}>Atualizar status</button>
            {simulationEnabled && (
              <>
                <button className="btn-success" disabled={busy}
                        onClick={() => run(() => api.simulate(orderId, "approved"))}>Simular pagamento aprovado</button>
                <button className="btn-danger" disabled={busy}
                        onClick={() => run(() => api.simulate(orderId, "declined"))}>Simular recusa</button>
              </>
            )}
          </div>
        </section>
      )}

      {order.status === "approved" && <div className="alert alert-success">Pagamento confirmado! Seu pedido está sendo preparado. 🎉</div>}
      {(order.status === "declined" || order.status === "failed") && (
        <div className="alert alert-error">O pagamento não foi aprovado. Você pode fazer um novo pedido.</div>
      )}
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      <details>
        <summary>Linha do tempo do pagamento</summary>
        <ul className="timeline">
          {order.events.map((ev, i) => (
            <li key={i}>{formatDate(ev.created_at)} — {ev.kind_display}{ev.status ? ` (${ev.status})` : ""}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}
