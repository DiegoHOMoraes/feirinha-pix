"""
Serializers = validação de entrada e formato de saída da API.
Toda entrada do usuário passa por aqui antes de chegar na regra de negócio.
"""

from rest_framework import serializers

from .models import Order, OrderItem, PaymentEvent, Product

MAX_ITEMS_PER_ORDER = 20
MAX_QUANTITY_PER_ITEM = 50


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "name", "description", "price", "emoji"]


class CheckoutItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_QUANTITY_PER_ITEM)


class CheckoutSerializer(serializers.Serializer):
    customer_name = serializers.CharField(min_length=3, max_length=120, trim_whitespace=True)
    customer_email = serializers.EmailField(max_length=254)
    items = CheckoutItemSerializer(many=True, allow_empty=False)

    def validate_customer_name(self, value: str) -> str:
        if not any(ch.isalpha() for ch in value):
            raise serializers.ValidationError("Informe um nome válido.")
        return " ".join(value.split())

    def validate_items(self, items: list[dict]) -> list[dict]:
        if len(items) > MAX_ITEMS_PER_ORDER:
            raise serializers.ValidationError(f"Máximo de {MAX_ITEMS_PER_ORDER} itens por pedido.")
        # Junta itens repetidos (mesmo produto duas vezes vira uma linha só).
        merged: dict[int, int] = {}
        for item in items:
            merged[item["product_id"]] = merged.get(item["product_id"], 0) + item["quantity"]
        if any(qty > MAX_QUANTITY_PER_ITEM for qty in merged.values()):
            raise serializers.ValidationError(f"Máximo de {MAX_QUANTITY_PER_ITEM} unidades por produto.")
        return [{"product_id": pid, "quantity": qty} for pid, qty in merged.items()]


class SimulateSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["approved", "declined"])


class WebhookSerializer(serializers.Serializer):
    id = serializers.CharField(max_length=100)
    status = serializers.ChoiceField(choices=["pending", "approved", "declined", "failed"])


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name")
    emoji = serializers.CharField(source="product.emoji")
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        model = OrderItem
        fields = ["product_name", "emoji", "quantity", "unit_price", "subtotal"]


class PaymentEventSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display")

    class Meta:
        model = PaymentEvent
        fields = ["kind", "kind_display", "status", "created_at"]


class OrderSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    status_display = serializers.CharField(source="get_status_display")
    items = OrderItemSerializer(many=True)
    events = PaymentEventSerializer(many=True)

    class Meta:
        model = Order
        fields = [
            "id", "customer_name", "total", "status", "status_display",
            "gateway", "gateway_payment_id", "gateway_environment", "pix_code",
            "items", "events", "created_at", "updated_at",
        ]


class OrderListSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    status_display = serializers.CharField(source="get_status_display")

    class Meta:
        model = Order
        fields = ["id", "customer_name", "total", "status", "status_display", "created_at"]
