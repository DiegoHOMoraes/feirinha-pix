"""Cria o catálogo inicial: python manage.py seed_products"""

from decimal import Decimal

from django.core.management.base import BaseCommand

from payments.models import Product

PRODUCTS = [
    ("Bolo de rolo (500g)", "Clássico pernambucano de goiabada, fatias finas.", "32.90", "🍰"),
    ("Queijo coalho (1kg)", "Do Agreste, ótimo na brasa.", "45.00", "🧀"),
    ("Cartola na marmita", "Banana, queijo, açúcar e canela.", "18.50", "🍌"),
    ("Tapioca recheada", "Coco com leite condensado ou carne de sol.", "12.00", "🌮"),
    ("Caldo de cana (500ml)", "Geladinho, com limão.", "8.00", "🥤"),
    ("Cuscuz com charque", "Café da manhã raiz do Nordeste.", "16.90", "🍲"),
]


class Command(BaseCommand):
    help = "Cadastra os produtos de exemplo da Feirinha Pix"

    def handle(self, *args, **options):
        created = 0
        for name, description, price, emoji in PRODUCTS:
            _, was_created = Product.objects.update_or_create(
                name=name,
                defaults={"description": description, "price": Decimal(price), "emoji": emoji},
            )
            created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"Catálogo pronto ({created} novos produtos)."))
