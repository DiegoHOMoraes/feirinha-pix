"""
Testes do cliente HTTP da Juntos Se Faz. As respostas são as dos exemplos
da documentação oficial; a rede é simulada com unittest.mock.
"""

from decimal import Decimal
from unittest import TestCase
from unittest.mock import MagicMock

import requests

from payments.gateways.base import GatewayError
from payments.gateways.juntosefaz import JuntosSeFazGateway

BASE = "https://www.juntosefaz.com.br/gateway/api/v1"


def fake_response(status_code: int, body):
    response = MagicMock()
    response.status_code = status_code
    response.ok = 200 <= status_code < 300
    response.json.return_value = body
    return response


class JuntosSeFazGatewayTests(TestCase):
    def setUp(self):
        self.session = MagicMock(spec=requests.Session)
        self.session.headers = {}
        self.gateway = JuntosSeFazGateway(base_url=BASE, token="tok", session=self.session)

    def test_envia_token_bearer(self):
        self.assertEqual(self.session.headers["Authorization"], "Bearer tok")

    def test_exige_token(self):
        with self.assertRaises(GatewayError) as ctx:
            JuntosSeFazGateway(base_url=BASE, token="")
        self.assertEqual(ctx.exception.code, "missing_credentials")

    def test_cria_pix(self):
        self.session.request.return_value = fake_response(201, {
            "amount": 39.9, "currency": "BRL", "reference": "teste-1", "method": "pix",
            "id": "pix_0123456789abcdef", "type": "pix", "status": "pending",
            "environment": "staging", "simulated": True,
            "created_at": "2026-01-01T12:00:00.000Z",
            "pix_code": "SIMULATED_PIX_NOT_PAYABLE_pix_0123456789abcdef",
        })
        payment = self.gateway.create_pix(amount=Decimal("39.90"), reference="teste-1",
                                          description="x", customer_name="Ana", customer_email="a@b.com")
        method, url = self.session.request.call_args.args
        body = self.session.request.call_args.kwargs["json"]
        self.assertEqual((method, url), ("POST", f"{BASE}/pix"))
        self.assertEqual(body["amount"], 39.9)
        self.assertEqual(body["method"], "pix")
        self.assertEqual(payment.payment_id, "pix_0123456789abcdef")
        self.assertEqual(payment.status, "pending")
        self.assertEqual(payment.environment, "staging")

    def test_erros_documentados(self):
        cases = [(401, "invalid_token"), (422, "invalid_amount"), (503, "sandbox_unavailable")]
        for http_status, code in cases:
            self.session.request.return_value = fake_response(http_status, {"error": code})
            with self.assertRaises(GatewayError) as ctx:
                self.gateway.get_payment("pix_1")
            self.assertEqual(ctx.exception.code, code)
            self.assertEqual(ctx.exception.http_status, http_status)

    def test_rate_limit(self):
        self.session.request.return_value = fake_response(429, {})
        with self.assertRaises(GatewayError) as ctx:
            self.gateway.get_payment("pix_1")
        self.assertEqual(ctx.exception.code, "rate_limited")

    def test_timeout(self):
        self.session.request.side_effect = requests.Timeout()
        with self.assertRaises(GatewayError) as ctx:
            self.gateway.get_payment("pix_1")
        self.assertEqual(ctx.exception.code, "timeout")

    def test_status_desconhecido_vira_pending(self):
        self.session.request.return_value = fake_response(200, {"id": "pix_1", "status": "???"})
        self.assertEqual(self.gateway.get_payment("pix_1").status, "pending")

    def test_simulacao_chama_acao_do_recurso(self):
        self.session.request.return_value = fake_response(200, {"id": "pix_1", "status": "approved"})
        payment = self.gateway.simulate("pix_1", "approved")
        method, url = self.session.request.call_args.args
        self.assertEqual((method, url), ("POST", f"{BASE}/pix/pix_1/approve"))
        self.assertEqual(payment.status, "approved")

    def test_simulacao_local_se_acao_nao_existir(self):
        self.session.request.return_value = fake_response(404, {"error": "endpoint_not_found"})
        payment = self.gateway.simulate("pix_1", "declined")
        self.assertEqual(payment.status, "declined")
        self.assertTrue(payment.raw["local_simulation"])
