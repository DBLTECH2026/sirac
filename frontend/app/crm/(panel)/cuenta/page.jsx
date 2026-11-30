"use client";
import { useEffect, useState } from "react";
import { Eye, EyeOff, KeyRound, LoaderCircle, Mail, Save, ShieldCheck } from "lucide-react";
import { Top, useSesion } from "../../Marco";
import { api, useAviso } from "../../lib";

function Clave({ etiqueta, valor, cambiar, ver, auto }) {
  return (
    <label className="campo"><span>{etiqueta}</span>
      <input className="input" type={ver ? "text" : "password"} value={valor} onChange={(e) => cambiar(e.target.value)} autoComplete={auto} />
    </label>
  );
}

export default function Cuenta() {
  const { yo, refrescar } = useSesion();
  const [aviso, mostrar] = useAviso();
  const [datos, setDatos] = useState({ nombre: yo.nombre, correo: yo.correo, clave_actual: "" });
  const [clave, setClave] = useState({ actual: "", nueva: "", repetir: "" });
  const [ver, setVer] = useState(false);
  const [guardando, setGuardando] = useState("");

  useEffect(() => { setDatos((d) => ({ ...d, nombre: yo.nombre, correo: yo.correo })); }, [yo.nombre, yo.correo]);
  const cambiaCorreo = datos.correo.trim().toLowerCase() !== yo.correo;

  async function guardar(cual, cuerpo, texto, limpiar) {
    setGuardando(cual);
    try { await api("/crm/mi-cuenta", { metodo: "PATCH", datos: cuerpo }); await refrescar(); limpiar(); mostrar(texto); }
    catch (err) { mostrar(err.message, true); }
    finally { setGuardando(""); }
  }

  function guardarDatos(e) {
    e.preventDefault();
    const cuerpo = { nombre: datos.nombre };
    if (cambiaCorreo) Object.assign(cuerpo, { correo: datos.correo, clave_actual: datos.clave_actual });
    guardar("datos", cuerpo, cambiaCorreo ? "Listo. Desde ahora entras con tu correo nuevo." : "Tus datos se guardaron.",
      () => setDatos((d) => ({ ...d, clave_actual: "" })));
  }

  function guardarClave(e) {
    e.preventDefault();
    if (clave.nueva.length < 8) return mostrar("La nueva contraseña debe tener 8 caracteres o más.", true);
    if (clave.nueva !== clave.repetir) return mostrar("Las dos contraseñas nuevas no coinciden.", true);
    guardar("clave", { clave_actual: clave.actual, clave_nueva: clave.nueva }, "Contraseña cambiada. Tu sesión sigue abierta.",
      () => setClave({ actual: "", nueva: "", repetir: "" }));
  }

  const setC = (k) => (v) => setClave((c) => ({ ...c, [k]: v }));
  const largo = clave.nueva.length;

  return (
    <main className="main">
      {aviso}
      <Top sobre="Kusi Hogar S.A.C." titulo="Mi cuenta" sub="Tu nombre, el correo con el que entras y tu contraseña." />
      <div className="dos-col">
        <div className="card-osc ilus-card" style={{ minHeight: 270 }}>
          <div className="luna" /><img className="ilus" src="/crm-img/acceso.webp" alt="" />
          <span className="av av-lg" style={{ background: yo.color, width: 56, height: 56, fontSize: 20 }}>{yo.iniciales}</span>
          <h3 style={{ fontSize: 19, margin: "14px 0 4px" }}>{yo.nombre}</h3>
          <div className="lbl" style={{ color: "#0EB155" }}>{yo.rol_nombre}</div>
          <p className="muted" style={{ fontSize: 13, marginTop: 14, display: "flex", gap: 6, alignItems: "center", maxWidth: 220, wordBreak: "break-all" }}>
            <Mail className="i16" style={{ flex: "0 0 16px" }} />{yo.correo}
          </p>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <form className="card" onSubmit={guardarDatos} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <h3>Mis datos</h3>
            <div className="grid2">
              <label className="campo"><span>Nombre y apellido</span>
                <input className="input" required value={datos.nombre} onChange={(e) => setDatos({ ...datos, nombre: e.target.value })} autoComplete="name" />
              </label>
              <label className="campo"><span>Correo (para entrar)</span>
                <input className="input" type="email" required value={datos.correo} onChange={(e) => setDatos({ ...datos, correo: e.target.value })} autoComplete="email" />
              </label>
            </div>
            {cambiaCorreo && (
              <Clave etiqueta="Tu contraseña actual (para cambiar el correo)" valor={datos.clave_actual} ver={ver} auto="current-password"
                cambiar={(v) => setDatos({ ...datos, clave_actual: v })} />
            )}
            <button className="btn btn-verde btn-sm" style={{ alignSelf: "flex-start" }} disabled={guardando === "datos" || (cambiaCorreo && !datos.clave_actual)}>
              {guardando === "datos" ? <><LoaderCircle className="girar" />Guardando…</> : <><Save />Guardar datos</>}
            </button>
          </form>

          <form className="card" onSubmit={guardarClave} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <h3 style={{ flex: 1 }}>Contraseña</h3>
              <button type="button" className="btn btn-borde btn-xs" onClick={() => setVer(!ver)}>{ver ? <><EyeOff />Ocultar</> : <><Eye />Ver</>}</button>
            </div>
            {/* Campo oculto para que el gestor de contraseñas asocie la clave nueva al correo */}
            <input type="email" value={yo.correo} autoComplete="username" readOnly hidden />
            <Clave etiqueta="Contraseña actual" valor={clave.actual} cambiar={setC("actual")} ver={ver} auto="current-password" />
            <div className="grid2">
              <Clave etiqueta="Nueva (mínimo 8)" valor={clave.nueva} cambiar={setC("nueva")} ver={ver} auto="new-password" />
              <Clave etiqueta="Repite la nueva" valor={clave.repetir} cambiar={setC("repetir")} ver={ver} auto="new-password" />
            </div>
            {largo > 0 && (
              <div className="muted" style={{ fontSize: 12.5, display: "flex", gap: 6, alignItems: "center" }}>
                <ShieldCheck className="i16" style={{ color: largo >= 12 ? "#0EB155" : largo >= 8 ? "#B45309" : "#D64545" }} />
                {largo < 8 ? `Faltan ${8 - largo} caracteres` : largo < 12 ? "Válida · mejor si pasa de 12" : "Segura"}
                {clave.repetir && clave.repetir !== clave.nueva && <span style={{ color: "#D64545", marginLeft: 8 }}>· No coinciden</span>}
              </div>
            )}
            <button className="btn btn-verde btn-sm" style={{ alignSelf: "flex-start" }}
              disabled={guardando === "clave" || !clave.actual || largo < 8 || clave.nueva !== clave.repetir}>
              {guardando === "clave" ? <><LoaderCircle className="girar" />Guardando…</> : <><KeyRound />Cambiar contraseña</>}
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
