"""
Modelos da Feirinha Pix.

- Product: item do catálogo (produtos regionais de Pernambuco).
- Order: pedido do cliente, com os itens e o pagamento Pix vinculado.
- OrderItem: cada produto do pedido, com o preço "congelado" no momento
  da compra (se o preço do produto mudar depois, o pedido não muda).
- PaymentEvent: histórico de tudo que aconteceu com o pagamento
  (criação, consultas, webhooks). Ajuda a auditar e a depurar.

Valores em dinheiro usam DecimalField (nunca float) para evitar erros de
arredondamento.
"""

import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Product(models.Model):
    name = models.CharField("nome", max_length=120)
    description = models.CharField("descrição", max_length=255, blank=True)
    price = models.DecimalField(
        "preço", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    emoji = models.CharField(max_length=8, blank=True, help_text="Ícone simples exibido no catálogo")
    active = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "produto"

    def __str__(self) -> str:
        return f"{self.name} (R$ {self.price})"


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Aguardando pagamento"
    APPROVED = "approved", "Pago"
    DECLINED = "declined", "Recusado"
    FAILED = "failed", "Falhou"

    @classmethod
    def final_states(cls) -> set[str]:
        return {cls.APPROVED, cls.DECLINED, cls.FAILED}


class Order(models.Model):
    # UUID público: o cliente acompanha o pedido sem expor o ID sequencial.
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    customer_name = models.CharField("nome do cliente", max_length=120)
    customer_email = models.EmailField("e-mail do cliente")
    total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )

    # Dados retornados pelo gateway
    gateway = models.CharField(max_length=30)
    gateway_payment_id = models.CharField(max_length=100, blank=True, db_index=True)
    pix_code = models.TextField(blank=True)
    gateway_environment = models.CharField(max_length=30, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "pedido"

    def __str__(self) -> str:
        return f"Pedido {self.public_id} - {self.get_status_display()}"

    @property
    def reference(self) -> str:
        """Identificador que enviamos ao gateway para ligar o Pix ao pedido."""
        return f"feirinha-{self.public_id}"

    @property
    def is_final(self) -> bool:
        return self.status in PaymentStatus.final_states()

    def apply_status(self, new_status: str) -> bool:
        """
        Atualiza o status respeitando a regra de negócio:
        um pagamento só sai de "pending" para um estado final, e um
        estado final nunca volta para "pending" nem muda para outro.
        Retorna True se o status mudou.
        """
        if new_status not in PaymentStatus.values or new_status == self.status:
            return False
        if self.is_final:
            return False
        if new_status == PaymentStatus.PENDING:
            return False
        self.status = new_status
        return True


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity


class PaymentEvent(models.Model):
    class Kind(models.TextChoices):
        CREATED = "created", "Pagamento criado"
        SYNC = "sync", "Consulta ao gateway"
        SIMULATION = "simulation", "Simulação (sandbox)"
        WEBHOOK = "webhook", "Webhook recebido"
        ERROR = "error", "Erro no gateway"

    order = models.ForeignKey(Order, related_name="events", on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(max_length=20, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
