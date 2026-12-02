"""
Contrato (interface) que todo gateway de pagamento precisa seguir.

O resto do sistema só conversa com esta interface, nunca com um gateway
específico. Assim dá para trocar a Juntos Se Faz por outro gateway
(ex.: Pagsmile) criando uma nova classe, sem mexer nas views.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class GatewayPayment:
    """Resposta normalizada de um gateway (independe do formato do provedor)."""

    payment_id: str
    status: str  # pending | approved | declined | failed
    pix_code: str = ""
    environment: str = ""
    raw: dict = field(default_factory=dict)


class GatewayError(Exception):
    """Erro de comunicação ou erro retornado pelo gateway."""

    def __init__(self, message: str, *, code: str = "gateway_error", http_status: int | None = None):
        super().__init__(message)
        self.code = code
        self.http_status = http_status


class PaymentGateway(ABC):
    name: str = "base"

    @abstractmethod
    def create_pix(self, *, amount: Decimal, reference: str, description: str,
                   customer_name: str, customer_email: str) -> GatewayPayment:
        """Cria uma cobrança Pix e devolve os dados do pagamento."""

    @abstractmethod
    def get_payment(self, payment_id: str, *, reference: str = "") -> GatewayPayment:
        """Consulta o status de um pagamento no gateway."""

    @abstractmethod
    def simulate(self, payment_id: str, outcome: str) -> GatewayPayment:
        """Força um resultado (approved/declined) — só existe em sandbox."""
