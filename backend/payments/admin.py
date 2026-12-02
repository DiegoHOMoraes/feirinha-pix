from django.contrib import admin

from .models import Order, OrderItem, PaymentEvent, Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "active"]
    list_editable = ["active"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "quantity", "unit_price"]


class PaymentEventInline(admin.TabularInline):
    model = PaymentEvent
    extra = 0
    readonly_fields = ["kind", "status", "payload", "created_at"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["public_id", "customer_name", "total", "status", "gateway", "created_at"]
    list_filter = ["status", "gateway"]
    search_fields = ["customer_name", "customer_email", "gateway_payment_id"]
    readonly_fields = ["public_id", "gateway_payment_id", "pix_code", "created_at", "updated_at"]
    inlines = [OrderItemInline, PaymentEventInline]
