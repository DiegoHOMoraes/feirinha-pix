"""
Testes da API com o gateway "mock" (sem internet).
Rodar: python manage.py test
"""

from decimal import Decimal
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase

from payments.gateways import GatewayError
from payments.models import Order, PaymentStatus, Product


@override_settings(PAYMENT_GATEWAY="mock", ALLOW_PAYMENT_SIMULATION=True, WEBHOOK_SECRET="segredo-teste")
class CheckoutApiTests(APITestCase):
    def setUp(self):
        self.bolo = Product.objects.create(name="Bolo de rolo", price=Decimal("32.90"))
        self.queijo = Product.objects.create(name="Queijo coalho", price=Decimal("45.00"))

    def checkout(self, **overrides):
        payload = {
            "customer_name": "Diego Moraes",
            "customer_email": "diego@example.com",
            "items": [{"product_id": self.bolo.id, "quantity": 2},
                      {"product_id": self.queijo.id, "quantity": 1}],
        }
        payload.update(overrides)
        return self.client.post("/api/orders/", payload, format="json")

    # --- criação ---------------------------------------------------------
    def test_cria_pedido_com_total_calculado_no_backend(self):
        response = self.checkout()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["total"], "110.80")  # 2 x 32,90 + 45,00
        self.assertEqual(response.data["status"], "pending")
        self.assertTrue(response.data["pix_code"].startswith("SIMULATED_PIX"))
        self.assertEqual(len(response.data["items"]), 2)

    def test_preco_enviado_pelo_cliente_e_ignorado(self):
        items = [{"product_id": self.bolo.id, "quantity": 1, "unit_price": "0.01"}]
        response = self.checkout(items=items)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["total"], "32.90")

    def test_itens_repetidos_sao_somados(self):
        items = [{"product_id": self.bolo.id, "quantity": 1}, {"product_id": self.bolo.id, "quantity": 2}]
        response = self.checkout(items=items)
        self.assertEqual(response.data["items"][0]["quantity"], 3)

    # --- validação -------------------------------------------------------
    def test_valida_email_nome_e_itens(self):
        response = self.checkout(customer_email="nao-e-email", customer_name="ab", items=[])
        self.assertEqual(response.status_code, 400)
        details = response.data["error"]["details"]
        self.assertIn("customer_email", details)
        self.assertIn("customer_name", details)
        self.assertIn("items", details)

    def test_quantidade_invalida(self):
        response = self.checkout(items=[{"product_id": self.bolo.id, "quantity": 0}])
        self.assertEqual(response.status_code, 400)

    def test_produto_inexistente_ou_inativo(self):
        self.queijo.active = False
        self.queijo.save()
        response = self.checkout(items=[{"product_id": self.queijo.id, "quantity": 1}])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "invalid_product")
        self.assertEqual(Order.objects.count(), 0)

    # --- falha do gateway ------------------------------------------------
    def test_erro_do_gateway_nao_deixa_pedido_orfao(self):
        with patch("payments.gateways.mock.MockGateway.create_pix",
                   side_effect=GatewayError("fora do ar", code="sandbox_unavailable", http_status=503)):
            response = self.checkout()
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data["error"]["code"], "sandbox_unavailable")
        self.assertEqual(Order.objects.count(), 0)

    # --- consulta, simulação e regras de status -------------------------
    def test_simula_aprovacao_e_nao_volta_atras(self):
        order_id = self.checkout().data["id"]
        approved = self.client.post(f"/api/orders/{order_id}/simulate/", {"outcome": "approved"}, format="json")
        self.assertEqual(approved.data["status"], "approved")

        again = self.client.post(f"/api/orders/{order_id}/simulate/", {"outcome": "declined"}, format="json")
        self.assertEqual(again.status_code, 409)

        synced = self.client.post(f"/api/orders/{order_id}/sync/")
        self.assertEqual(synced.data["status"], "approved")  # gateway diz pending, mas não regride

    def test_simulacao_com_resultado_invalido(self):
        order_id = self.checkout().data["id"]
        response = self.client.post(f"/api/orders/{order_id}/simulate/", {"outcome": "talvez"}, format="json")
        self.assertEqual(response.status_code, 400)

    @override_settings(ALLOW_PAYMENT_SIMULATION=False)
    def test_simulacao_pode_ser_desligada(self):
        order_id = self.checkout().data["id"]
        response = self.client.post(f"/api/orders/{order_id}/simulate/", {"outcome": "approved"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_historico_so_retorna_ids_informados(self):
        first = self.checkout().data["id"]
        self.checkout()
        response = self.client.get(f"/api/orders/?ids={first},lixo")
        self.assertEqual([o["id"] for o in response.data], [first])

    def test_pedido_inexistente(self):
        response = self.client.get("/api/orders/00000000-0000-0000-0000-000000000000/")
        self.assertEqual(response.status_code, 404)

    # --- webhook ---------------------------------------------------------
    def test_webhook_exige_segredo_e_atualiza_status(self):
        order = Order.objects.get(public_id=self.checkout().data["id"])
        body = {"id": order.gateway_payment_id, "status": "approved"}

        denied = self.client.post("/api/webhooks/payments/", body, format="json")
        self.assertEqual(denied.status_code, 401)

        ok = self.client.post("/api/webhooks/payments/", body, format="json",
                              HTTP_X_WEBHOOK_SECRET="segredo-teste")
        self.assertEqual(ok.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, PaymentStatus.APPROVED)


class OrderStatusRuleTests(APITestCase):
    def test_estado_final_e_imutavel(self):
        order = Order(total=Decimal("10"), status=PaymentStatus.PENDING)
        self.assertFalse(order.apply_status("pending"))
        self.assertFalse(order.apply_status("inventado"))
        self.assertTrue(order.apply_status("declined"))
        self.assertFalse(order.apply_status("approved"))
        self.assertEqual(order.status, "declined")
