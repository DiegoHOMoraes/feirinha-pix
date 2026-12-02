from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("products/", views.product_list, name="product-list"),
    path("orders/", views.orders, name="orders"),
    path("orders/<uuid:public_id>/", views.order_detail, name="order-detail"),
    path("orders/<uuid:public_id>/sync/", views.order_sync, name="order-sync"),
    path("orders/<uuid:public_id>/simulate/", views.order_simulate, name="order-simulate"),
    path("webhooks/payments/", views.payment_webhook, name="payment-webhook"),
]
