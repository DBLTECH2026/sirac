"""Carga el catálogo ampliado de Kusi Hogar (crm/catalogo_kusi.py).

Solo crea los productos que faltan (busca por nombre) y les pone foto a los que no tienen: no cambia precios ni
stock que el equipo ya editó en el CRM.
Sin --si solo muestra lo que haría.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from crm.catalogo_kusi import productos
from crm.models import Producto


class Command(BaseCommand):
    help = "Agrega al catálogo los productos de crm/catalogo_kusi.py que todavía no existen."

    def add_arguments(self, parser):
        parser.add_argument("--si", action="store_true", help="Crear de verdad (sin esto solo es una vista previa)")

    def handle(self, *args, **o):
        existentes = set(Producto.objects.values_list("nombre", flat=True))
        catalogo = productos()
        faltan = [p for p in catalogo if p["nombre"] not in existentes]
        sin_foto = set(Producto.objects.filter(foto="").values_list("nombre", flat=True))
        fotos = {p["nombre"]: p["foto"] for p in catalogo if p["foto"] and p["nombre"] in sin_foto}
        self.stdout.write(f"Catálogo actual: {len(existentes)} productos · por agregar: {len(faltan)} · fotos por poner: {len(fotos)}")
        if not o["si"]:
            for p in faltan[:8]:
                self.stdout.write(f"  + {p['nombre']} · S/ {p['precio']} · {p['categoria']}")
            self.stdout.write("Vista previa. Para crearlos: python manage.py crm_catalogo --si")
            return
        with transaction.atomic():
            Producto.objects.bulk_create([Producto(**{**p, "precio": Decimal(str(p["precio"]))}) for p in faltan])
            for nombre, foto in fotos.items():
                Producto.objects.filter(nombre=nombre, foto="").update(foto=foto)
        self.stdout.write(self.style.SUCCESS(f"Listo: {Producto.objects.count()} productos en el catálogo, "
                                             f"{Producto.objects.exclude(foto='').count()} con foto."))
