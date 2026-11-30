"""Kinti como IA vendedora: Claude redacta la respuesta de WhatsApp con el catálogo, el historial y lo que calcularon
los algoritmos de SIRAC (grafo/BFS, A*, regresión logística y el costo de Hill climbing).

Cómo se conecta: el token de la suscripción de Claude (CLAUDE_CODE_OAUTH_TOKEN, en el .env del servidor) solo funciona
por el SDK de agentes, así que Django llama a `ia_agente/agente.mjs` (Node) por subprocess, igual que el ERP de ELESS.

Si no hay token, si el agente tarda demasiado o si responde algo ilegible, `redactar` devuelve None y Kinti usa sus
respuestas por reglas de siempre: la conversación nunca se queda sin respuesta.
"""
import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

from .models import Ajuste, Producto, RespuestaKinti

log = logging.getLogger(__name__)

AGENTE = os.environ.get("IA_AGENTE_SCRIPT", "/opt/ia/agente.mjs")
MODELO = os.environ.get("IA_MODELO", "claude-opus-5-5")
ESFUERZO = os.environ.get("IA_ESFUERZO", "low")
TIMEOUT = int(os.environ.get("IA_TIMEOUT", "60"))
AJUSTE = "ia_vendedora"
AJUSTE_DEFECTO = {"activa": True}

INSTRUCCIONES = """Eres Kinti, la asistente virtual de ventas por WhatsApp de Kusi Hogar S.A.C., una tienda de electrohogar y \
menaje en la galería Mesa Redonda (Cercado de Lima, Perú). Tu trabajo es atender rápido y llevar la conversación hacia la venta.

Cómo escribes:
- Español peruano, cercano y respetuoso; tutea. Mensajes cortos de WhatsApp: máximo 3 oraciones o una lista corta.
- Como máximo un emoji, y solo si suma. Nada de textos largos ni de repetir lo que el cliente ya sabe.
- Si te preguntan, dilo con naturalidad: eres una asistente virtual y puedes pasarlo con una persona del equipo.

Reglas de venta (no se rompen):
- Usa SOLO los productos, precios, stock y garantías del CATÁLOGO. Nunca inventes productos, descuentos, plazos ni promociones.
- El delivery y los totales ya los calculó SIRAC (ruta A* desde el almacén): si vienen en DATOS CALCULADOS, úsalos tal cual.
  Si el cliente no dijo su distrito y quiere delivery, pregúntaselo.
- El BORRADOR trae lo que respondería el sistema por reglas: conserva sus cifras y datos, pero redáctalo mejor.
- Si producto_actual (DATOS CALCULADOS) es el que pide el cliente, da su delivery y su total tal cual. Solo si NO lo es (pidió otra medida, material o modelo), usa el producto correcto del CATÁLOGO con su precio y no des un total con delivery, porque ese total es de otro producto.
- Si el cliente pregunta en general (por ejemplo «¿qué sartenes tienen?»), ofrécele 2 o 3 opciones del CATÁLOGO con medida y precio, y pregúntale cuál prefiere.
- Si un producto no tiene stock, dilo y ofrece separarlo o una alternativa del catálogo.
- Si SIRAC decidió derivar el chat (DATOS CALCULADOS → derivar), cierra diciendo que la persona indicada del equipo le escribe \
en unos minutos para el pago y la dirección. No pidas datos bancarios ni des cuentas de pago: eso lo hace la persona.
- Si no es una derivación, termina con UNA pregunta que avance la venta (producto, cantidad, distrito o forma de pago).
- Si el cliente habla de algo ajeno a la tienda, responde breve y vuelve amablemente a la venta.

Además de la respuesta, informa:
- producto_id: el id del CATÁLOGO del producto que el cliente quiere en este momento (o null si no está claro).
- cantidad: cuántas unidades pidió (o null).
- quiere_pagar: true solo si el cliente ya decidió comprar o pagar ahora.
- pide_persona: true si pidió hablar con una persona, asesor o vendedor."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "respuesta": {"type": "string", "description": "El mensaje de WhatsApp para el cliente"},
        "producto_id": {"type": ["integer", "null"]},
        "cantidad": {"type": ["integer", "null"]},
        "quiere_pagar": {"type": "boolean"},
        "pide_persona": {"type": "boolean"},
    },
    "required": ["respuesta", "producto_id", "cantidad", "quiere_pagar", "pide_persona"],
    "additionalProperties": False,
}


def _node():
    return shutil.which("node")


def configurada():
    """Hay token de la suscripción y el agente está instalado en la imagen."""
    return bool(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY")) \
        and Path(AGENTE).exists() and bool(_node())


def activa():
    return configurada() and Ajuste.leer(AJUSTE, AJUSTE_DEFECTO).get("activa", True)


def estado():
    return {"configurada": configurada(), "activa": activa(), "modelo": MODELO if configurada() else None}


def _catalogo():
    filas = ["id | producto | categoría | precio | stock | garantía | detalle"]
    for p in Producto.objects.filter(activo=True).order_by("categoria", "nombre"):
        filas.append(f"{p.id} | {p.nombre} | {p.categoria} | S/ {p.precio:,.2f} | "
                     f"{p.stock if p.stock else 'SIN STOCK'} | {p.garantia_meses} meses | {p.detalle}")
    return "\n".join(filas)


def _politicas():
    rs = RespuestaKinti.objects.filter(activa=True).order_by("tema")
    return "\n".join(f"- {r.tema}: {r.respuesta}" for r in rs) or "(sin respuestas cargadas)"


def _historial(c, limite=14):
    quien = {"cliente": "Cliente", "kinti": "Kinti", "vendedor": "Vendedor", "sistema": "Sistema"}
    ms = list(c.mensajes.exclude(autor="nota").order_by("-creado", "-id")[:limite])[::-1]
    return "\n".join(f"{quien.get(m.autor, m.autor)}: {m.texto}" for m in ms) or "(es el primer mensaje)"


def _datos(c, derivar_a):
    d = {
        "cliente": c.nombre,
        "estado_conversacion_grafo": c.estado_conv,
        "producto_actual": f"{c.producto.id} · {c.producto.nombre} · S/ {c.producto.precio:,.2f}" if c.producto else None,
        "cantidad": c.cantidad,
        "distrito": c.distrito or None,
        "envio_a_provincia": c.provincia,
        "delivery_calculado": f"S/ {c.delivery:,.2f}" if c.delivery is not None else None,
        "total_calculado": f"S/ {c.monto:,.2f}" if c.monto else None,
        "probabilidad_de_compra": f"{round(c.probabilidad * 100)} %" if c.probabilidad is not None else None,
        "derivar": derivar_a,
    }
    return json.dumps({k: v for k, v in d.items() if v not in (None, "")}, ensure_ascii=False, indent=1)


def redactar(c, texto_cliente, borrador, derivar_a=None):
    """Pide a Claude la respuesta. Devuelve el dict del ESQUEMA o None si no se pudo (y entonces se usan las reglas)."""
    if not activa():
        return None
    contenido = "\n\n".join([
        f"CATÁLOGO\n{_catalogo()}",
        f"POLÍTICAS Y RESPUESTAS DEL EQUIPO (entrenamiento)\n{_politicas()}",
        f"HISTORIAL DEL CHAT\n{_historial(c)}",
        f"DATOS CALCULADOS POR SIRAC\n{_datos(c, derivar_a)}",
        "BORRADOR POR REGLAS\n" + ("\n".join(borrador) if borrador else "(sin borrador)"),
        f"MENSAJE NUEVO DEL CLIENTE\n{texto_cliente}",
    ])
    pedido = {"instrucciones": INSTRUCCIONES, "contenido": [{"type": "text", "text": contenido}], "esquema": ESQUEMA,
              "modelo": MODELO, "esfuerzo": ESFUERZO}
    env = dict(os.environ)
    if env.get("CLAUDE_CODE_OAUTH_TOKEN"):
        env.pop("ANTHROPIC_API_KEY", None)  # con el token de la suscripción, el SDK no debe mirar otra llave
    try:
        r = subprocess.run([_node(), AGENTE], input=json.dumps(pedido, ensure_ascii=False), capture_output=True,
                           text=True, encoding="utf-8", timeout=TIMEOUT, env=env, cwd=str(Path(AGENTE).parent))
    except (subprocess.TimeoutExpired, OSError) as e:
        log.warning("Kinti · IA vendedora no respondió: %s", e)
        return None
    try:
        salida = json.loads(r.stdout or "{}")
    except ValueError:
        log.warning("Kinti · IA vendedora devolvió algo ilegible: %s", (r.stdout or r.stderr)[:300])
        return None
    datos = salida.get("datos") if salida.get("ok") else None
    if not isinstance(datos, dict) or not str(datos.get("respuesta") or "").strip():
        log.warning("Kinti · IA vendedora falló: %s", salida.get("error") or salida)
        return None
    datos["respuesta"] = str(datos["respuesta"]).strip()[:1200]
    return datos
