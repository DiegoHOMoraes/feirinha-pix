"""Fábrica que escolhe o gateway pela variável PAYMENT_GATEWAY."""

from django.conf import settings

from .base import GatewayError, GatewayPayment, PaymentGateway
from .juntosefaz import JuntosSeFazGateway
from .mock import MockGateway

__all__ = ["GatewayError", "GatewayPayment", "PaymentGateway", "get_gateway"]


def get_gateway() -> PaymentGateway:
    provider = settings.PAYMENT_GATEWAY
    if provider == "juntosefaz":
        return JuntosSeFazGateway(
            base_url=settings.JUNTOSEFAZ_API_URL,
            token=settings.JUNTOSEFAZ_API_TOKEN,
            timeout=settings.GATEWAY_TIMEOUT_SECONDS,
        )
    if provider == "mock":
        return MockGateway()
    raise GatewayError(f"Gateway desconhecido: {provider}", code="invalid_gateway")
