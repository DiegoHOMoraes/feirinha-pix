import { useEffect, useState } from "react";
import { History } from "./components/History";
import { OrderView } from "./components/OrderView";
import { Shop } from "./components/Shop";
import type { Order } from "./types";
import { saveHistoryId } from "./utils";

type View = { page: "shop" } | { page: "history" } | { page: "order"; id: string };

/** Rotas simples pelo hash da URL: #/pedido/<id> pode ser compartilhado/recarregado. */
function viewFromHash(): View {
  const hash = window.location.hash;
  const match = hash.match(/^#\/pedido\/([0-9a-f-]{36})$/i);
  if (match) return { page: "order", id: match[1] };
  if (hash === "#/pedidos") return { page: "history" };
  return { page: "shop" };
}

export default function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const [simulationEnabled, setSimulationEnabled] = useState(true);
  const [gateway, setGateway] = useState("");

  useEffect(() => {
    const onHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    fetch(`${(import.meta.env.VITE_API_URL ?? "http://localhost:8000/api").replace(/\/$/, "")}/health/`)
      .then((r) => r.json())
      .then((data) => {
        setSimulationEnabled(Boolean(data.simulation_enabled));
        setGateway(String(data.gateway ?? ""));
      })
      .catch(() => { /* a própria tela mostra erro de conexão */ });
  }, []);

  const go = (hash: string) => { window.location.hash = hash; };

  function handleOrderCreated(order: Order) {
    saveHistoryId(order.id);
    go(`/pedido/${order.id}`);
  }

  return (
    <div className="app">
      <header className="topbar">
        <a href="#/" className="brand">🌵 Feirinha Pix</a>
        <nav>
          <a href="#/">Loja</a>
          <a href="#/pedidos">Meus pedidos</a>
        </nav>
      </header>
      <p className="tagline">Sabores de Pernambuco, pagos com Pix.
        {gateway && <span className="env-tag">gateway: {gateway} (sandbox)</span>}
      </p>

      <main>
        {view.page === "shop" && <Shop onOrderCreated={handleOrderCreated} />}
        {view.page === "history" && <History onOpen={(id) => go(`/pedido/${id}`)} />}
        {view.page === "order" && (
          <OrderView orderId={view.id} simulationEnabled={simulationEnabled} onBack={() => go("/")} />
        )}
      </main>
      <footer className="muted small">Projeto de teste técnico · pagamentos simulados, nenhum dinheiro real é movimentado.</footer>
    </div>
  );
}
