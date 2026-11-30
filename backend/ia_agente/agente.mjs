// Kinti · IA vendedora de SIRAC por el SDK de agentes de Claude (29-nov-2026). Es el mismo puente que usa el ERP de
// ELESS: el token de la suscripción (CLAUDE_CODE_OAUTH_TOKEN) solo vale por Claude Code / este SDK, no por llamadas
// directas a la API.
//
// Lo llama backend/crm/vendedora.py (subprocess) para redactar cada respuesta de WhatsApp.
//   stdin : {"instrucciones": "...", "contenido": [bloques de texto], "esquema": {...}, "modelo": "...", "esfuerzo": "low"}
//   stdout: {"ok": true, "datos": {...}}  |  {"ok": false, "error": "..."}
// Sin herramientas: el modelo solo mira lo que se le manda y responde JSON.
import { query } from "@anthropic-ai/claude-agent-sdk";

function salir(obj, codigo = 0) {
  process.stdout.write(JSON.stringify(obj));
  process.exit(codigo);
}

function extraerJson(texto) {
  const i = texto.indexOf("{");
  const j = texto.lastIndexOf("}");
  if (i < 0 || j <= i) return null;
  try {
    return JSON.parse(texto.slice(i, j + 1));
  } catch {
    return null;
  }
}

async function leerEntrada() {
  let s = "";
  for await (const trozo of process.stdin) s += trozo;
  return JSON.parse(s);
}

try {
  const { instrucciones, contenido, esquema, modelo, esfuerzo } = await leerEntrada();

  // Los bloques de imagen llegan con la forma del SDK de PHP (mediaType): aquí van como en la API (media_type)
  const imagenes = (contenido ?? [])
    .filter((b) => b.type === "image")
    .map((b) => ({
      type: "image",
      source: { type: "base64", media_type: b.source.media_type ?? b.source.mediaType, data: b.source.data },
    }));
  const textos = (contenido ?? []).filter((b) => b.type === "text").map((b) => b.text);
  const pedido = [
    instrucciones,
    textos.join("\n"),
    "Responde SOLO con un objeto JSON válido, sin texto antes ni después, que cumpla este esquema JSON:",
    JSON.stringify(esquema),
  ].join("\n\n");

  const errores = [];
  const q = query({
    prompt: (async function* () {
      yield {
        type: "user",
        message: { role: "user", content: [...imagenes, { type: "text", text: pedido }] },
        parent_tool_use_id: null,
      };
    })(),
    options: {
      model: modelo || "claude-opus-5-5",
      effort: esfuerzo || "low",
      tools: [],
      maxTurns: 2,
      persistSession: false,
      stderr: (d) => {
        if (errores.length < 5) errores.push(String(d).replace(/[A-Za-z0-9+/=]{120,}/g, "<base64>").slice(0, 300));
      },
    },
  });

  let salida = "";
  for await (const m of q) {
    if (m.type === "assistant") {
      for (const b of m.message.content) if (b.type === "text") salida += b.text;
    }
    if (m.type === "result") {
      if (m.subtype !== "success") {
        salir({ ok: false, error: `La IA terminó con «${m.subtype}»`, detalle: errores.join(" | ").slice(0, 400) }, 1);
      }
      if (!extraerJson(salida) && m.result) salida += "\n" + m.result;
    }
  }
  const datos = extraerJson(salida);
  if (!datos) salir({ ok: false, error: "La IA no devolvió datos legibles", detalle: salida.slice(0, 300) }, 1);
  salir({ ok: true, datos });
} catch (e) {
  salir({ ok: false, error: e instanceof Error ? e.message : String(e) }, 1);
}
