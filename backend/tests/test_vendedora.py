"""Pruebas de Kinti como IA vendedora (Claude) y de la limpieza de la demo. Claude se reemplaza por una IA falsa:
el CI no usa la suscripción ni necesita internet."""
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from crm import demo, kinti, vendedora
from crm.models import Cliente, Mensaje, Producto, RespuestaKinti

pytestmark = pytest.mark.django_db


@pytest.fixture
def catalogo(settings):
    settings.CRM_CLAVE_DEMO = "clave-de-prueba-123"
    demo._usuarios("clave-de-prueba-123", conservar=False)
    for nombre, cat, det, precio, stock, gar, foto, palabras, top, _ in demo.PRODUCTOS:
        Producto.objects.create(nombre=nombre, categoria=cat, detalle=det, precio=Decimal(precio), stock=stock,
                                garantia_meses=gar, foto=foto, palabras=palabras, mas_vendido=top)
    for tema, palabras, resp in demo.RESPUESTAS:
        RespuestaKinti.objects.create(tema=tema, palabras=palabras, respuesta=resp)


@pytest.fixture
def ia_falsa(monkeypatch):
    """Claude conectado (falso): guarda lo que recibió y responde lo que diga `ia_falsa.respuesta`."""
    pedidos = []

    class Falsa:
        respuesta = None

    def redactar(c, texto, borrador, derivar_a=None):
        pedidos.append({"texto": texto, "borrador": borrador, "derivar_a": derivar_a})
        return dict(Falsa.respuesta) if Falsa.respuesta else None

    monkeypatch.setattr(vendedora, "activa", lambda: True)
    monkeypatch.setattr(vendedora, "redactar", redactar)
    Falsa.pedidos = pedidos
    return Falsa


def test_sin_token_kinti_responde_por_reglas(catalogo, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert vendedora.activa() is False
    c = Cliente.objects.create(nombre="Rosa Pérez")
    nuevos = kinti.recibir(c, "Hola, ¿cuánto está la freidora de aire?")
    assert any("S/" in m.texto for m in nuevos)


def test_claude_redacta_con_lo_que_calcularon_los_algoritmos(catalogo, ia_falsa):
    ia_falsa.respuesta = {"respuesta": "¡Hola Rosa! La freidora de aire está a S/ 279. ¿A qué distrito te la enviamos?",
                          "producto_id": None, "cantidad": None, "quiere_pagar": False, "pide_persona": False}
    c = Cliente.objects.create(nombre="Rosa Pérez")
    nuevos = kinti.recibir(c, "Hola, ¿cuánto está la freidora de aire?")
    c.refresh_from_db()
    assert [m.texto for m in nuevos] == [ia_falsa.respuesta["respuesta"]]
    assert nuevos[0].producto_id == c.producto_id  # la ficha del producto viaja con el mensaje de Claude
    assert c.pidio_precio and c.estado_conv == "precio_informado"
    assert any("S/" in b for b in ia_falsa.pedidos[0]["borrador"])  # Claude recibe el borrador con las cifras


def test_claude_reconoce_el_producto_y_la_intencion_de_pagar(catalogo, ia_falsa):
    licuadora = Producto.objects.filter(nombre__icontains="licuadora").first()
    ia_falsa.respuesta = {"respuesta": "Perfecto, te paso con el equipo para el pago.", "producto_id": licuadora.id,
                          "cantidad": 2, "quiere_pagar": True, "pide_persona": False}
    c = Cliente.objects.create(nombre="Luis Ramos")
    nuevos = kinti.recibir(c, "mándame dos de esas para licuar, ya te yapeo")
    c.refresh_from_db()
    assert c.producto == licuadora and c.cantidad == 2
    assert c.kinti_activo is False and c.estado_conv == "listo_para_pagar"
    assert c.mensajes.filter(autor="sistema", texto__icontains="derivó").exists()
    assert len(nuevos) == 2  # la respuesta de Claude + el aviso del pase (Claude no sabía que se derivaba)


def test_si_claude_falla_queda_la_respuesta_por_reglas(catalogo, ia_falsa):
    ia_falsa.respuesta = None
    c = Cliente.objects.create(nombre="Rosa Pérez")
    nuevos = kinti.recibir(c, "Hola, ¿cuánto está la freidora de aire?")
    assert any("S/" in m.texto for m in nuevos)


def test_en_segundo_plano_responde_al_confirmar(catalogo, ia_falsa, monkeypatch, django_capture_on_commit_callbacks):
    ia_falsa.respuesta = {"respuesta": "¡Hola! ¿Qué producto buscas?", "producto_id": None, "cantidad": None,
                          "quiere_pagar": False, "pide_persona": False}
    monkeypatch.setattr(kinti.threading, "Thread", lambda target, daemon: type("T", (), {"start": lambda s: target()})())
    monkeypatch.setattr(kinti.connection, "close", lambda: None)
    enviados = []
    c = Cliente.objects.create(nombre="Ana Soto")
    with django_capture_on_commit_callbacks(execute=True):
        assert kinti.recibir_en_segundo_plano(c, "hola", al_terminar=lambda cl, ms: enviados.extend(ms)) == []
    assert [m.texto for m in enviados] == ["¡Hola! ¿Qué producto buscas?"]
    assert Mensaje.objects.filter(cliente=c, autor="cliente").count() == 1


def test_limpiar_borra_la_demo_y_deja_un_administrador(catalogo):
    c = Cliente.objects.create(nombre="Chat de demo")
    Mensaje.objects.create(cliente=c, autor="cliente", texto="hola")
    call_command("crm_limpiar")  # vista previa: no borra nada
    assert Cliente.objects.count() == 1
    call_command("crm_limpiar", "--si")
    User = get_user_model()
    assert Cliente.objects.count() == 0 and Mensaje.objects.count() == 0
    assert list(User.objects.values_list("username", flat=True)) == ["admin@kusihogar.pe"]
    assert User.objects.get().perfil.rol == "admin"
    assert Producto.objects.count() == len(demo.PRODUCTOS) and RespuestaKinti.objects.exists()
