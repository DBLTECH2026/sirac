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


def test_catalogo_ampliado_300_productos_y_reconoce_cada_sarten(catalogo, ia_falsa):
    from django.core.management import call_command
    call_command("crm_catalogo")  # vista previa: no crea nada
    assert Producto.objects.count() == 10
    call_command("crm_catalogo", si=True)
    call_command("crm_catalogo", si=True)  # repetirlo no duplica
    assert Producto.objects.count() == 300
    assert Producto.objects.filter(palabras__contains="sarten").count() >= 35
    assert Producto.objects.exclude(foto="").count() >= 285  # casi todos con foto (las medidas comparten la del modelo)
    from pathlib import Path
    carpeta = Path(__file__).resolve().parents[2] / "frontend" / "public" / "catalogo"
    if carpeta.exists():  # en CI solo está el backend
        faltan = {f for f in Producto.objects.exclude(foto="").values_list("foto", flat=True)
                  if not (carpeta / f"{f}.webp").exists() or not (carpeta / f"{f}.jpg").exists()}
        assert not faltan, faltan

    def detecta(texto, actual=None):
        p = kinti.detectar_producto(kinti.normalizar(texto), actual)
        return p.nombre if p else None

    assert detecta("hola, ¿tienen sartén?") == "Sartén antiadherente 24 cm"  # el más vendido
    assert detecta("la sartén de granito de 28 cm") == "Sartén de granito 28 cm"
    assert detecta("un wok de 32 cm") == "Wok antiadherente 32 cm"
    granito24 = Producto.objects.get(nombre="Sartén de granito 24 cm")
    assert detecta("¿y la de 28 cm?", granito24) == "Sartén de granito 28 cm"  # otra medida de la misma familia
    assert detecta("vivo en el 24 cm de la avenida") is None  # una medida sola, sin producto en la conversación
    assert detecta("¿cuánto la olla a presión de 6 l?") == "Olla a presión 6 L"


def test_claude_puede_cambiar_a_otra_medida_del_catalogo(catalogo, ia_falsa):
    from django.core.management import call_command
    call_command("crm_catalogo", si=True)
    s32 = Producto.objects.get(nombre="Sartén antiadherente 32 cm")
    ia_falsa.respuesta = {"respuesta": "La de 32 cm está a S/ 99.00. ¿Te la separo?", "producto_id": s32.id,
                          "cantidad": None, "quiere_pagar": False, "pide_persona": False}
    c = Cliente.objects.create(nombre="Rosa Díaz")
    kinti.recibir(c, "quiero una sartén, la más grande que tengan")
    c.refresh_from_db()
    assert c.producto == s32 and c.monto == s32.precio
    assert c.mensajes.filter(autor="kinti", producto=s32).exists()  # la ficha es la del producto que eligió Claude
