import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import type { Order, Product } from "../types";
import { cartTotal, formatMoney, isValidEmail } from "../utils";

interface Props {
  onOrderCreated: (order: Order) => void;
}

type FieldErrors = Partial<Record<"customer_name" | "customer_email" | "items", string>>;

export function Shop({ onOrderCreated }: Props) {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [cart, setCart] = useState<Record<number, number>>({});
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api.products()
      .then(setProducts)
      .catch((e: ApiError) => setLoadError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const prices = useMemo(() => Object.fromEntries(products.map((p) => [p.id, p.price])), [products]);
  const total = cartTotal(prices, cart);
  const itemCount = Object.values(cart).reduce((a, b) => a + b, 0);

  const changeQty = (id: number, delta: number) =>
    setCart((prev) => {
      const qty = Math.min(50, Math.max(0, (prev[id] ?? 0) + delta));
      const next = { ...prev };
      if (qty === 0) delete next[id];
      else next[id] = qty;
      return next;
    });

  // Validação no front = feedback rápido. A validação que vale é a do back-end.
  function validate(): FieldErrors {
    const errors: FieldErrors = {};
    if (name.trim().length < 3) errors.customer_name = "Informe seu nome (mínimo 3 letras).";
    if (!isValidEmail(email)) errors.customer_email = "Informe um e-mail válido.";
    if (itemCount === 0) errors.items = "Adicione pelo menos um produto.";
    return errors;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitError("");
    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    setSubmitting(true);
    try {
      const order = await api.createOrder({
        customer_name: name.trim(),
        customer_email: email.trim(),
        items: Object.entries(cart).map(([id, quantity]) => ({ product_id: Number(id), quantity })),
      });
      setCart({});
      onOrderCreated(order);
    } catch (e) {
      const err = e as ApiError;
      if (err.code === "validation_error" && err.details) {
        const fromApi: FieldErrors = {};
        for (const key of ["customer_name", "customer_email", "items"] as const) {
          const value = err.details[key];
          if (value) fromApi[key] = Array.isArray(value) ? String(value[0]) : "Valor inválido.";
        }
        setFieldErrors(fromApi);
      }
      setSubmitError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <p className="muted">Carregando produtos…</p>;
  if (loadError) return <div className="alert alert-error">{loadError}</div>;

  return (
    <div className="shop">
      <section>
        <h2>Produtos</h2>
        <ul className="product-grid">
          {products.map((p) => (
            <li key={p.id} className="card product">
              <span className="product-emoji" aria-hidden>{p.emoji}</span>
              <h3>{p.name}</h3>
              <p className="muted">{p.description}</p>
              <div className="product-footer">
                <strong>{formatMoney(p.price)}</strong>
                <div className="qty" role="group" aria-label={`Quantidade de ${p.name}`}>
                  <button type="button" onClick={() => changeQty(p.id, -1)} disabled={!cart[p.id]} aria-label="Remover um">−</button>
                  <span aria-live="polite">{cart[p.id] ?? 0}</span>
                  <button type="button" onClick={() => changeQty(p.id, 1)} aria-label="Adicionar um">+</button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <aside className="card checkout">
        <h2>Seu pedido</h2>
        {itemCount === 0 ? (
          <p className="muted">Nenhum item ainda.</p>
        ) : (
          <ul className="cart-lines">
            {products.filter((p) => cart[p.id]).map((p) => (
              <li key={p.id}>
                <span>{cart[p.id]}× {p.name}</span>
                <span>{formatMoney(Number(p.price) * cart[p.id])}</span>
              </li>
            ))}
          </ul>
        )}
        {fieldErrors.items && <p className="field-error">{fieldErrors.items}</p>}
        <p className="total">Total: <strong>{formatMoney(total)}</strong></p>

        <form onSubmit={handleSubmit} noValidate>
          <label>
            Nome
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={120}
                   aria-invalid={!!fieldErrors.customer_name} autoComplete="name" />
          </label>
          {fieldErrors.customer_name && <p className="field-error">{fieldErrors.customer_name}</p>}

          <label>
            E-mail
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} maxLength={254}
                   aria-invalid={!!fieldErrors.customer_email} autoComplete="email" />
          </label>
          {fieldErrors.customer_email && <p className="field-error">{fieldErrors.customer_email}</p>}

          {submitError && <div className="alert alert-error" role="alert">{submitError}</div>}

          <button className="btn-primary" type="submit" disabled={submitting}>
            {submitting ? "Gerando Pix…" : "Pagar com Pix"}
          </button>
        </form>
      </aside>
    </div>
  );
}
