"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CookingPot, House, LayoutGrid, LoaderCircle, PackageX, Save, Search, ShieldCheck, Star, UtensilsCrossed } from "lucide-react";
import { Top, useSesion } from "../../Marco";
import { api, soles, useAviso } from "../../lib";

function Producto({ p, editable, onGuardar }) {
  const [precio, setPrecio] = useState(p.precio);
  const [stock, setStock] = useState(p.stock);
  const cambio = Number(precio) !== p.precio || Number(stock) !== p.stock;
  return (
    <div className="prod-card">
      <img src={p.foto} alt={p.nombre} />
      <div className="c">
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {p.mas_vendido && <span className="chip chip-ganado" style={{ height: 22 }}><Star className="i12" />Más vendido</span>}
          {p.stock === 0 ? <span className="chip chip-perdido" style={{ height: 22 }}><i className="pt" />Sin stock</span> : <span className="chip chip-nuevo" style={{ height: 22 }}>{p.stock} en stock</span>}
        </div>
        <b style={{ fontSize: 15 }}>{p.nombre}</b>
        <small className="muted">{p.detalle} · <ShieldCheck className="i12" style={{ verticalAlign: -2 }} /> {p.garantia_meses} meses de garantía</small>
        <div className="precio">{soles(p.precio)}</div>
        {editable && (
          <div className="edit">
            <label className="campo" style={{ flex: 1 }}><span>Precio</span><input type="number" min="1" value={precio} onChange={(e) => setPrecio(e.target.value)} /></label>
            <label className="campo" style={{ flex: 1 }}><span>Stock</span><input type="number" min="0" value={stock} onChange={(e) => setStock(e.target.value)} /></label>
          </div>
        )}
        {editable && cambio && <button className="btn btn-verde btn-sm" onClick={() => onGuardar(p.id, { precio: Number(precio), stock: Number(stock) })}><Save />Guardar</button>}
      </div>
    </div>
  );
}

const CATEGORIAS = [["", "Todo", LayoutGrid], ["cocina", "Cocina", CookingPot], ["menaje", "Menaje", UtensilsCrossed], ["hogar", "Hogar", House]];
const POR_PAGINA = 48;
const sinTildes = (t) => (t || "").toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");

export default function Catalogo() {
  const { yo } = useSesion();
  const [lista, setLista] = useState(null);
  const [aviso, mostrar] = useAviso();
  const [buscar, setBuscar] = useState("");
  const [categoria, setCategoria] = useState("");
  const [soloSinStock, setSoloSinStock] = useState(false);
  const [mostrarN, setMostrarN] = useState(POR_PAGINA);
  const editable = ["admin", "gerente"].includes(yo.rol);
  const cargar = useCallback(() => api("/crm/productos").then((r) => setLista(r.productos)).catch(() => {}), []);
  useEffect(() => { cargar(); }, [cargar]);
  const filtrados = useMemo(() => {
    const q = sinTildes(buscar).trim().split(/\s+/).filter(Boolean);
    return (lista || []).filter((p) => (!categoria || p.categoria === categoria) && (!soloSinStock || p.stock === 0)
      && q.every((w) => sinTildes(`${p.nombre} ${p.detalle} ${p.palabras}`).includes(w)));
  }, [lista, buscar, categoria, soloSinStock]);
  const cuenta = (k) => (lista || []).filter((p) => !k || p.categoria === k).length;
  const filtrar = (f) => (v) => { f(v); setMostrarN(POR_PAGINA); };

  async function guardar(id, datos) {
    try { const p = await api(`/crm/productos/${id}`, { metodo: "PATCH", datos }); mostrar(`${p.nombre} actualizado. Kinti ya cotiza con el precio nuevo.`); cargar(); }
    catch (e) { mostrar(e.message, true); }
  }
  return (
    <main className="main">
      {aviso}
      <Top sobre="Kusi Hogar" titulo="Catálogo" sub={editable ? "Precios y stock que Kinti usa para cotizar. Si cambias un precio, Kinti lo usa en el siguiente mensaje." : "Precios y stock vigentes para cotizar."} />
      {!lista ? <div className="cargando"><LoaderCircle className="girar" /></div> : (
        <>
          <div className="cat-filtros">
            <label className="cat-buscar"><Search className="i18" />
              <input value={buscar} onChange={(e) => filtrar(setBuscar)(e.target.value)} placeholder="Buscar: sartén 24, olla, licuadora…" />
            </label>
            <div className="seg">
              {CATEGORIAS.map(([k, t, Icono]) => (
                <button key={k || "todo"} className={categoria === k ? "on" : ""} onClick={() => filtrar(setCategoria)(k)}><Icono className="i16" />{t} <small>{cuenta(k)}</small></button>
              ))}
            </div>
            <button className={`btn btn-xs ${soloSinStock ? "btn-verde" : "btn-borde"}`} onClick={() => filtrar(setSoloSinStock)(!soloSinStock)}><PackageX />Sin stock</button>
            <span className="muted" style={{ fontSize: 13, marginLeft: "auto" }}>{filtrados.length} de {lista.length} productos</span>
          </div>
          {filtrados.length === 0 ? <div className="vacio"><img src="/crm-img/kinti-catalogo.webp" alt="" />No hay productos con esa búsqueda.</div> : (
            <div className="catalogo">{filtrados.slice(0, mostrarN).map((p) => <Producto key={`${p.id}-${p.precio}-${p.stock}`} p={p} editable={editable} onGuardar={guardar} />)}</div>
          )}
          {filtrados.length > mostrarN && (
            <button className="btn btn-borde btn-sm" style={{ margin: "16px auto 0", display: "flex" }} onClick={() => setMostrarN(mostrarN + POR_PAGINA)}>
              Ver {Math.min(POR_PAGINA, filtrados.length - mostrarN)} más
            </button>
          )}
        </>
      )}
    </main>
  );
}
