"""
Endpoints da API (todos sob /api/):

GET  /api/health/                       -> status da API e gateway em uso
GET  /api/products/                     -> catálogo
POST /api/orders/                       -> cria pedido + cobrança Pix
GET  /api/orders/?ids=<uuid>,<uuid>     -> histórico (pedidos deste navegador)
GET  /api/orders/<uuid>/                -> detalhes do pedido
POST /api/orders/<uuid>/sync/           -> consulta o status no gateway
POST /api/orders/<uuid>/simulate/       -> sandbox: aprova ou recusa o Pix
POST /api/webhooks/payments/            -> recebe notificação do gateway
"""

import hmac
import uuid

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from . import services
from .models import Order, Product
from .serializers import (
    CheckoutSerializer, OrderListSerializer, OrderSerializer, ProductSerializer,
    SimulateSerializer, WebhookSerializer,
)

MAX_HISTORY_IDS = 50


def _get_order(public_id) -> Order:
    return get_object_or_404(
        Order.objects.prefetch_related("items__product", "events"), public_id=public_id
    )


@api_view(["GET"])
def health(request):
    return Response({
        "status": "ok",
        "gateway": settings.PAYMENT_GATEWAY,
        "simulation_enabled": settings.ALLOW_PAYMENT_SIMULATION,
    })


@api_view(["GET"])
def product_list(request):
    products = Product.objects.filter(active=True)
    return Response(ProductSerializer(products, many=True).data)


@api_view(["GET", "POST"])
def orders(request):
    if request.method == "POST":
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = services.create_order(**serializer.validated_data)
        return Response(OrderSerializer(_get_order(order.public_id)).data, status=status.HTTP_201_CREATED)

    # Sem login, o histórico é dos pedidos que o próprio navegador criou:
    # o front guarda os UUIDs (difíceis de adivinhar) e pede só esses.
    raw_ids = [i.strip() for i in request.query_params.get("ids", "").split(",") if i.strip()]
    valid_ids = []
    for raw in raw_ids[:MAX_HISTORY_IDS]:
        try:
            valid_ids.append(uuid.UUID(raw))
        except ValueError:
            continue
    queryset = Order.objects.filter(public_id__in=valid_ids)
    return Response(OrderListSerializer(queryset, many=True).data)


@api_view(["GET"])
def order_detail(request, public_id):
    return Response(OrderSerializer(_get_order(public_id)).data)


@api_view(["POST"])
def order_sync(request, public_id):
    order = services.sync_order(_get_order(public_id))
    return Response(OrderSerializer(_get_order(order.public_id)).data)


@api_view(["POST"])
def order_simulate(request, public_id):
    if not settings.ALLOW_PAYMENT_SIMULATION:
        return Response({"error": {"code": "simulation_disabled",
                                   "message": "Simulação desativada neste ambiente."}},
                        status=status.HTTP_403_FORBIDDEN)
    serializer = SimulateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    order = services.simulate_payment(_get_order(public_id), serializer.validated_data["outcome"])
    return Response(OrderSerializer(_get_order(order.public_id)).data)


class WebhookThrottle(AnonRateThrottle):
    rate = "120/min"


@api_view(["POST"])
@throttle_classes([WebhookThrottle])
def payment_webhook(request):
    secret = settings.WEBHOOK_SECRET
    if not secret:
        return Response({"error": {"code": "webhook_disabled", "message": "Webhook desativado."}},
                        status=status.HTTP_404_NOT_FOUND)
    received = request.headers.get("X-Webhook-Secret", "")
    # compare_digest evita ataque de tempo (timing attack) na comparação.
    if not hmac.compare_digest(received.encode(), secret.encode()):
        return Response({"error": {"code": "invalid_signature", "message": "Assinatura inválida."}},
                        status=status.HTTP_401_UNAUTHORIZED)
    serializer = WebhookSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    order = services.apply_webhook(serializer.validated_data["id"],
                                   serializer.validated_data["status"], dict(request.data))
    if order is None:
        return Response({"error": {"code": "order_not_found", "message": "Pagamento desconhecido."}},
                        status=status.HTTP_404_NOT_FOUND)
    return Response({"received": True, "status": order.status})
