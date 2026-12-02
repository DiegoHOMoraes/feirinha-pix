"""
Regras de negócio do checkout. As views só recebem a requisição e chamam
estas funções; assim a lógica fica fácil de testar e de reaproveitar.
"""

import logging
from decimal import Decimal

from django.db import transaction

from .gateways import GatewayError, GatewayPayment, get_gateway
from .models import Order, OrderItem, PaymentEvent, PaymentStatus, Product

logger = logging.getLogger("payments")


class CheckoutError(Exception):
    def __init__(self, message: str, *, code: str = "checkout_error", status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def create_order(*, customer_name: str, customer_email: str, items: list[dict]) -> Order:
    """
    1. Busca os produtos no banco (o preço vem do banco, NUNCA do front-end,
       para o cliente não conseguir alterar o valor).
    2. Calcula o total e salva o pedido.
    3. Cria a cobrança Pix no gateway e guarda o retorno.
    Se o gateway falhar, o pedido é apagado (transação) e o erro sobe.
    """
    product_ids = [item["product_id"] for item in items]
    products = {p.id: p for p in Product.objects.filter(id__in=product_ids, active=True)}
    missing = set(product_ids) - set(products)
    if missing:
        raise CheckoutError(f"Produto(s) indisponível(is): {sorted(missing)}", code="invalid_product")

    total = sum(
        (products[item["product_id"]].price * item["quantity"] for item in items),
        Decimal("0.00"),
    )

    gateway = get_gateway()

    with transaction.atomic():
        order = Order.objects.create(
            customer_name=customer_name,
            customer_email=customer_email,
            total=total,
            gateway=gateway.name,
        )
        OrderItem.objects.bulk_create([
            OrderItem(
                order=order,
                product=products[item["product_id"]],
                quantity=item["quantity"],
                unit_price=products[item["product_id"]].price,
            )
            for item in items
        ])

        description = ", ".join(
            f"{item['quantity']}x {products[item['product_id']].name}" for item in items
        )
        try:
            payment = gateway.create_pix(
                amount=total,
                reference=order.reference,
                description=f"Feirinha Pix: {description}",
                customer_name=customer_name,
                customer_email=customer_email,
            )
        except GatewayError as exc:
            # Desfaz o pedido: não existe pedido sem cobrança.
            transaction.set_rollback(True)
            logger.warning("Falha ao criar Pix: %s (%s)", exc, exc.code)
            raise

        order.gateway_payment_id = payment.payment_id
        order.pix_code = payment.pix_code
        order.gateway_environment = payment.environment
        order.apply_status(payment.status)
        order.save()
        _log_event(order, PaymentEvent.Kind.CREATED, payment)

    return order


def sync_order(order: Order) -> Order:
    """Consulta o gateway e atualiza o status se ele avançou."""
    if order.is_final or not order.gateway_payment_id:
        return order
    try:
        payment = get_gateway().get_payment(order.gateway_payment_id, reference=order.reference)
    except GatewayError as exc:
        PaymentEvent.objects.create(order=order, kind=PaymentEvent.Kind.ERROR,
                                    payload={"code": exc.code, "message": str(exc)})
        raise
    if order.apply_status(payment.status):
        order.save(update_fields=["status", "updated_at"])
    _log_event(order, PaymentEvent.Kind.SYNC, payment)
    return order


def simulate_payment(order: Order, outcome: str) -> Order:
    """Sandbox: força aprovação ou recusa do Pix (o código simulado não pode ser pago)."""
    if order.is_final:
        raise CheckoutError("Este pedido já foi finalizado.", code="order_finalized", status_code=409)
    payment = get_gateway().simulate(order.gateway_payment_id, outcome)
    if order.apply_status(payment.status):
        order.save(update_fields=["status", "updated_at"])
    _log_event(order, PaymentEvent.Kind.SIMULATION, payment)
    return order


def apply_webhook(payment_id: str, status: str, payload: dict) -> Order | None:
    order = Order.objects.filter(gateway_payment_id=payment_id).first()
    if not order:
        return None
    if order.apply_status(status):
        order.save(update_fields=["status", "updated_at"])
    PaymentEvent.objects.create(order=order, kind=PaymentEvent.Kind.WEBHOOK,
                                status=status, payload=payload)
    return order


def _log_event(order: Order, kind: str, payment: GatewayPayment) -> None:
    PaymentEvent.objects.create(order=order, kind=kind, status=payment.status, payload=payment.raw)


__all__ = [
    "CheckoutError", "create_order", "sync_order", "simulate_payment",
    "apply_webhook", "PaymentStatus",
]
