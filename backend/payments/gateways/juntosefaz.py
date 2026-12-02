"""
Integração com o gateway Juntos Se Faz (ambiente staging/sandbox).

Documentação: https://www.juntosefaz.com.br/gateway/docs

Pontos importantes da documentação que guiaram esta implementação:
- Base URL: https://www.juntosefaz.com.br/gateway/api/v1
- Autenticação: cabeçalho "Authorization: Bearer <token>".
- POST /pix cria a cobrança e devolve id, status ("pending") e pix_code.
- No staging as operações são SIMULADAS: o pix_code não pode ser pago e
  o GET /pix/:id não guarda estado (sempre devolve "pending"). Por isso o
  nosso banco de dados é a fonte da verdade do status do pedido.
- Para simular um resultado usamos as ações do recurso
  (POST /pix/:id/approve e POST /pix/:id/decline).
- Erros vêm como {"error": "<código>"}: invalid_token (401),
  invalid_amount (422), endpoint_not_found (404), sandbox_unavailable (503)
  e 429 quando passa de 120 requisições/minuto.
"""

import logging
from decimal import Decimal

import requests

from .base import GatewayError, GatewayPayment, PaymentGateway

logger = logging.getLogger("payments")

KNOWN_STATUSES = {"pending", "approved", "declined", "failed"}

# Mensagens amigáveis para os códigos de erro documentados.
ERROR_MESSAGES = {
    "invalid_token": "Token do gateway ausente ou inválido. Confira JUNTOSEFAZ_API_TOKEN.",
    "invalid_amount": "Valor inválido para o gateway.",
    "endpoint_not_found": "Endpoint do gateway não encontrado.",
    "sandbox_unavailable": "O sandbox do gateway está indisponível no momento.",
    "request_error": "O gateway não conseguiu processar a requisição.",
}


class JuntosSeFazGateway(PaymentGateway):
    name = "juntosefaz"

    def __init__(self, *, base_url: str, token: str, timeout: float = 10.0,
                 session: requests.Session | None = None):
        if not token:
            raise GatewayError(
                "JUNTOSEFAZ_API_TOKEN não configurado. Defina no .env ou use PAYMENT_GATEWAY=mock.",
                code="missing_credentials",
            )
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

    # ------------------------------------------------------------------
    def create_pix(self, *, amount: Decimal, reference: str, description: str,
                   customer_name: str, customer_email: str) -> GatewayPayment:
        body = {
            # A API espera número; o Decimal é convertido só aqui, na borda.
            "amount": float(amount),
            "currency": "BRL",
            "method": "pix",
            "reference": reference,
            "description": description[:255],
            "name": customer_name,
            "email": customer_email,
        }
        data = self._request("POST", "/pix", json=body)
        return self._to_payment(data)

    def get_payment(self, payment_id: str, *, reference: str = "") -> GatewayPayment:
        params = {"reference": reference} if reference else None
        data = self._request("GET", f"/pix/{payment_id}", params=params)
        return self._to_payment(data)

    def simulate(self, payment_id: str, outcome: str) -> GatewayPayment:
        action = {"approved": "approve", "declined": "decline"}.get(outcome)
        if not action:
            raise GatewayError("Resultado de simulação inválido.", code="invalid_outcome")
        try:
            data = self._request("POST", f"/pix/{payment_id}/{action}", json={})
        except GatewayError as exc:
            if exc.code != "endpoint_not_found":
                raise
            # Plano B: se a ação não existir no staging, a simulação é feita
            # só do nosso lado (o Pix de staging nunca é pago de verdade).
            logger.info("Ação %s indisponível no staging; simulando localmente.", action)
            return GatewayPayment(payment_id=payment_id, status=outcome, environment="staging",
                                  raw={"id": payment_id, "status": outcome, "local_simulation": True})
        payment = self._to_payment(data)
        # Se o staging não devolver o status final, usamos o resultado pedido:
        # a ação foi aceita pelo gateway (HTTP 2xx).
        if payment.status == "pending":
            payment.status = outcome
        return payment

    # ------------------------------------------------------------------
    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f"{self.base_url}{path}"
        try:
            response = self.session.request(method, url, timeout=self.timeout, **kwargs)
        except requests.Timeout as exc:
            logger.warning("Timeout ao chamar o gateway: %s %s", method, path)
            raise GatewayError("O gateway demorou demais para responder.", code="timeout") from exc
        except requests.RequestException as exc:
            logger.warning("Falha de conexão com o gateway: %s", exc)
            raise GatewayError("Não foi possível conectar ao gateway.", code="connection_error") from exc

        try:
            data = response.json()
        except ValueError:
            data = {}

        if response.status_code == 429:
            raise GatewayError(
                "Limite de requisições do gateway atingido. Tente em instantes.",
                code="rate_limited", http_status=429,
            )
        if not response.ok:
            code = data.get("error", "gateway_error") if isinstance(data, dict) else "gateway_error"
            logger.warning("Gateway respondeu %s em %s %s: %s", response.status_code, method, path, code)
            raise GatewayError(
                ERROR_MESSAGES.get(code, "Erro ao processar o pagamento no gateway."),
                code=code, http_status=response.status_code,
            )
        if not isinstance(data, dict):
            raise GatewayError("Resposta inesperada do gateway.", code="invalid_response")
        return data

    @staticmethod
    def _to_payment(data: dict) -> GatewayPayment:
        payment_id = str(data.get("id", "")).strip()
        if not payment_id:
            raise GatewayError("O gateway não retornou o ID do pagamento.", code="invalid_response")
        status = str(data.get("status", "pending")).lower()
        if status not in KNOWN_STATUSES:
            status = "pending"
        return GatewayPayment(
            payment_id=payment_id,
            status=status,
            pix_code=str(data.get("pix_code", "")),
            environment=str(data.get("environment", "")),
            raw=data,
        )
