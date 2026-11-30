"""Deja SIRAC listo para usarse con chats reales (29-nov-2026).

Borra los chats, clientes, mensajes e historial de la demo y las cuentas ficticias (Carla, Jorge, Diego, Milagros y
Kevin). Conserva el catálogo, el entrenamiento de Kinti y los ajustes (filtro de WhatsApp). Deja una sola cuenta de
administrador. Sin --si solo muestra lo que borraría.

    python manage.py crm_limpiar            (vista previa, no toca nada)
    python manage.py crm_limpiar --si       (borra y deja la cuenta de administrador)
"""
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from crm import demo
from crm.models import Cliente, Evento, Mensaje, Perfil, Producto, RespuestaKinti


class Command(BaseCommand):
    help = "Borra los datos de demostración del CRM y deja una sola cuenta de administrador (sin --si es solo una vista previa)."

    def add_arguments(self, parser):
        parser.add_argument("--si", action="store_true", help="Confirma el borrado")
        parser.add_argument("--correo", default="admin@kusihogar.pe", help="Correo (usuario) de la cuenta de administrador")
        parser.add_argument("--nombre", default="Luis", help="Nombre de la cuenta de administrador")
        parser.add_argument("--apellido", default="López", help="Apellido de la cuenta de administrador")

    def handle(self, *args, **o):
        User = get_user_model()
        ficticios = User.objects.filter(username__in=[u[0] for u in demo.USUARIOS])
        resumen = (f"{Cliente.objects.count()} chats, {Mensaje.objects.count()} mensajes, {Evento.objects.count()} eventos "
                   f"y {ficticios.count()} cuentas ficticias")
        if not o["si"]:
            self.stdout.write(f"Vista previa: se borrarían {resumen}. Se conservan {Producto.objects.count()} productos "
                              f"y {RespuestaKinti.objects.count()} respuestas de entrenamiento. Agrega --si para hacerlo.")
            return
        with transaction.atomic():
            Cliente.objects.all().delete()  # en cascada: mensajes e historial
            ficticios.delete()
            admin = User.objects.filter(username=o["correo"]).first() or User(username=o["correo"], email=o["correo"])
            admin.first_name, admin.last_name, admin.is_active, admin.is_staff = o["nombre"], o["apellido"], True, True
            clave = settings.CRM_CLAVE_DEMO or secrets.token_urlsafe(12)
            admin.set_password(clave)
            admin.save()
            Perfil.objects.update_or_create(usuario=admin, defaults=dict(rol="admin", cargo="Administrador", zona="Lima",
                                                                       especialidad="hogar", color="#1E2E4E"))
        self.stdout.write(f"Listo: se borraron {resumen}. Cuenta de administrador: {o['correo']}.")
        if settings.CRM_CLAVE_DEMO:
            self.stdout.write("La clave es la misma de antes (CRM_CLAVE_DEMO del .env).")
        else:
            self.stdout.write(f"No hay CRM_CLAVE_DEMO: clave generada {clave} (cámbiala desde Usuarios).")
