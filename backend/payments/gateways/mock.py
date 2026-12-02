"""
Gateway falso, 100% local. Serve para:
- rodar o projeto sem token (PAYMENT_GATEWAY=mock);
- testes automatizados, sem depender da internet.
Ele imita o formato de resposta da Juntos Se Faz.
"""

import uuid
from decimal import Decimal

from .base import GatewayError, GatewayPayment, PaymentGateway


class MockGateway(PaymentGateway):
    name = "mock"

    def create_pix(self, *, amount: Decimal, reference: str, description: str,
                   customer_name: str, customer_email: str) -> GatewayPayment:
        if amount <= 0:
            raise GatewayError("Valor inválido para o gateway.", code="invalid_amount", http_status=422)
        payment_id = f"pix_mock_{uuid.uuid4().hex[:16]}"
        return GatewayPayment(
            payment_id=payment_id,
            status="pending",
            pix_code=f"SIMULATED_PIX_NOT_PAYABLE_{payment_id}",
            environment="mock",
            raw={"id": payment_id, "status": "pending", "reference": reference},
        )

    def get_payment(self, payment_id: str, *, reference: str = "") -> GatewayPayment:
        return GatewayPayment(payment_id=payment_id, status="pending", environment="mock",
                              raw={"id": payment_id, "status": "pending"})

    def simulate(self, payment_id: str, outcome: str) -> GatewayPayment:
        if outcome not in {"approved", "declined"}:
            raise GatewayError("Resultado de simulação inválido.", code="invalid_outcome")
        return GatewayPayment(payment_id=payment_id, status=outcome, environment="mock",
                              raw={"id": payment_id, "status": outcome})
