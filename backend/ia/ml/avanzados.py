"""Fase 4 de SIRAC: algoritmos avanzados de machine learning sobre los datos SIMULADOS de Kusi Hogar S.A.C.

1. Supervisados (¿comprará esta conversación?): regresión logística (línea base de la Fase 3), KNN, árbol de
   decisión, SVM con kernel RBF y boosting. Mismo preprocesador y MISMA partición entrenamiento/prueba de la Fase 3,
   para que la comparación sea justa. Los hiperparámetros se ajustan con validación cruzada SOLO en entrenamiento.
2. No supervisados (segmentación de conversaciones): K-Means con k elegido por codo + silueta, comparado con
   mezcla gaussiana (GMM, criterio BIC), clustering jerárquico aglomerativo (Ward) y DBSCAN.

Uso:  python -m ia.ml.avanzados                 (modelos + métricas)
      python -m ia.ml.avanzados --graficos DIR  (además, gráficos PNG y CSV para el informe)
"""
import argparse
import json
import re
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, adjusted_rand_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score, roc_curve, silhouette_score)
from sklearn.mixture import GaussianMixture
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.neighbors import KNeighborsClassifier, NearestNeighbors
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from .datos import leads, preparar_leads
from .entrenar import DIR_MODELOS, SEMILLA, calificador

NOMBRES = {"logistica": "Regresión logística", "knn": "KNN", "arbol": "Árbol de decisión",
           "svm": "SVM (RBF)", "boosting": "Boosting (HistGB)"}

# Rejillas de búsqueda (1–2 hiperparámetros clave por modelo). Los nombres llevan el prefijo del paso "modelo".
REJILLAS = {
    "knn": {"modelo__n_neighbors": [31, 51, 101, 201, 301, 401, 501], "modelo__weights": ["uniform", "distance"]},
    "arbol": {"modelo__max_depth": [3, 4, 5, 6, 8, 10], "modelo__min_samples_leaf": [20, 50, 100]},
    "svm": {"modelo__C": [0.1, 0.3, 1, 3], "modelo__gamma": ["scale", 0.01, 0.03, 0.1]},
    "boosting": {"modelo__learning_rate": [0.01, 0.03, 0.1], "modelo__max_depth": [2, 3, 5]},
}

# Valores que eligió la validación cruzada al correr el script completo (semilla fija). Se usan con ajustar=False
# para que las pruebas automáticas del CI sean rápidas sin repetir la búsqueda.
HIPERPARAMETROS_FIJOS = {
    "knn": {"modelo__n_neighbors": 301, "modelo__weights": "uniform"},
    "arbol": {"modelo__max_depth": 4, "modelo__min_samples_leaf": 100},
    "svm": {"modelo__C": 1, "modelo__gamma": 0.01},
    "boosting": {"modelo__learning_rate": 0.03, "modelo__max_depth": 2},
}

# Variables de la segmentación: comportamiento de la conversación (sin "compra", que solo se usa para describir).
VARIABLES_SEGMENTO = ["log_minutos", "mensajes", "precio", "fuera_de_horario", "pidio_precio", "pidio_delivery",
                      "provincia"]
RANGO_K = range(2, 9)
TOLERANCIA_SILUETA = 0.02  # el codo se acepta si su silueta está a menos de 0.02 de la mejor

ETIQUETAS = {"log_minutos": "Minutos de espera (log)", "mensajes": "Mensajes del cliente", "precio": "Precio del producto",
             "fuera_de_horario": "Llega fuera de horario", "pidio_precio": "Pidió el precio",
             "pidio_delivery": "Pidió delivery", "provincia": "Es de provincia", "origen": "Origen del contacto",
             "origen_google": "Viene de Google", "origen_organico": "Orgánico", "origen_directo": "Directo (sin anuncio)"}


# ----------------------------------------------------------------------------------------------------------------
# Supervisados
# ----------------------------------------------------------------------------------------------------------------
def particion():
    """Exactamente la misma partición de la Fase 3 (25 % prueba, estratificada, random_state=42)."""
    df = leads()
    X, y = preparar_leads(df), df["compra"].values
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=SEMILLA, stratify=y)
    return df, Xtr, Xte, ytr, yte


def candidatos():
    """Cada modelo usa el MISMO preprocesador de la Fase 3 (escalado + one-hot del origen)."""
    pre = calificador().named_steps["prep"]

    def tubo(modelo):
        return Pipeline([("prep", clone(pre)), ("modelo", modelo)])

    return {
        "logistica": calificador(),
        "knn": tubo(KNeighborsClassifier()),  # KNN no admite pesos por clase
        "arbol": tubo(DecisionTreeClassifier(class_weight="balanced", random_state=SEMILLA)),
        "svm": tubo(SVC(kernel="rbf", class_weight="balanced")),
        "boosting": tubo(HistGradientBoostingClassifier(class_weight="balanced", max_iter=200, random_state=SEMILLA)),
    }


def puntaje(modelo, X):
    """Puntaje continuo para la curva ROC: probabilidad de compra o, en la SVM, la distancia al margen."""
    if hasattr(modelo, "predict_proba"):
        return modelo.predict_proba(X)[:, 1]
    return modelo.decision_function(X)


def _metricas(yte, pred, score):
    vn, fp, fn, vp = confusion_matrix(yte, pred, labels=[0, 1]).ravel()
    return ({"auc_roc": round(roc_auc_score(yte, score), 4), "exactitud": round(accuracy_score(yte, pred), 4),
             "precision": round(precision_score(yte, pred, zero_division=0), 4),
             "sensibilidad": round(recall_score(yte, pred), 4), "f1": round(f1_score(yte, pred, zero_division=0), 4)},
            {"vn": int(vn), "fp": int(fp), "fn": int(fn), "vp": int(vp)})


def _limpiar(params):
    return {k.replace("modelo__", ""): (v.item() if hasattr(v, "item") else v) for k, v in params.items()}


def entrenar_supervisados(ajustar=True, solo=None):
    """Entrena y evalúa los 5 clasificadores. ajustar=False usa HIPERPARAMETROS_FIJOS (rápido, para pruebas)."""
    _, Xtr, Xte, ytr, yte = particion()
    cv = StratifiedKFold(5, shuffle=True, random_state=SEMILLA)
    ajustados, info, scores = {}, {}, {}
    for clave, tubo in candidatos().items():
        if solo and clave not in solo:
            continue
        t0 = time.perf_counter()
        auc_cv = None
        if clave == "logistica":  # línea base: idéntica a la Fase 3, sin búsqueda
            if ajustar:
                auc_cv = float(cross_val_score(clone(tubo), Xtr, ytr, cv=cv, scoring="roc_auc").mean())
            t1 = time.perf_counter()
            modelo = tubo.fit(Xtr, ytr)
            t_fit, params = time.perf_counter() - t1, {"C": 1.0, "class_weight": "balanced"}
        elif ajustar:
            busq = GridSearchCV(tubo, REJILLAS[clave], cv=cv, scoring="roc_auc", n_jobs=-1).fit(Xtr, ytr)
            modelo, t_fit, auc_cv = busq.best_estimator_, busq.refit_time_, float(busq.best_score_)
            params = _limpiar(busq.best_params_)
        else:
            t1 = time.perf_counter()
            modelo = tubo.set_params(**HIPERPARAMETROS_FIJOS[clave]).fit(Xtr, ytr)
            t_fit, params = time.perf_counter() - t1, _limpiar(HIPERPARAMETROS_FIJOS[clave])
        t_total = time.perf_counter() - t0
        s = puntaje(modelo, Xte)
        umbral, extra = 0.5, {}
        if clave == "knn":
            # KNN no tiene class_weight: con umbral 0.5 casi nunca predice "compra" (clase de ~15 %). Comparar la
            # probabilidad con la tasa de compra del entrenamiento equivale a balancear las clases, como en los otros.
            umbral = round(float(ytr.mean()), 4)
            crudo, mc_crudo = _metricas(yte, (s >= 0.5).astype(int), s)
            extra = {"sin_balancear_umbral_0_5": {"metricas": crudo, "matriz_confusion": mc_crudo}}
        pred = (s >= umbral).astype(int) if clave == "knn" else modelo.predict(Xte)  # predict(): umbral 0.5 / margen 0
        metr, mc = _metricas(yte, pred, s)
        info[clave] = {"nombre": NOMBRES[clave], "hiperparametros": params, "umbral": umbral, **extra,
                       "auc_validacion_cruzada": round(auc_cv, 4) if auc_cv is not None else None,
                       "metricas": metr, "matriz_confusion": mc,
                       "segundos_entrenamiento": round(t_fit, 3), "segundos_busqueda_total": round(t_total, 2)}
        ajustados[clave], scores[clave] = modelo, s
    mejor = max(info, key=lambda k: info[k]["metricas"]["auc_roc"])
    resumen = {"modelos": info, "mejor": mejor,
               "datos": {"entrenamiento": len(Xtr), "prueba": len(Xte), "tasa_compra_prueba": round(float(yte.mean()), 4)},
               "validacion": "StratifiedKFold(5) sobre el entrenamiento, scoring = AUC-ROC; prueba intacta"}
    if "logistica" in info:
        resumen["comparacion_con_logistica"] = comparar_con_logistica(yte, scores, info, mejor)
    return ajustados, resumen, (Xte, yte, scores)


def comparar_con_logistica(yte, scores, info, mejor, repeticiones=1000):
    """Diferencia de AUC (mejor no lineal − logística) con intervalo bootstrap pareado al 95 % sobre la prueba."""
    rivales = [k for k in info if k != "logistica"]
    if not rivales:
        return None
    rival = max(rivales, key=lambda k: info[k]["metricas"]["auc_roc"])
    rng = np.random.default_rng(SEMILLA)
    dif = []
    for _ in range(repeticiones):
        i = rng.integers(0, len(yte), len(yte))
        if yte[i].min() == yte[i].max():
            continue
        dif.append(roc_auc_score(yte[i], scores[rival][i]) - roc_auc_score(yte[i], scores["logistica"][i]))
    lo, hi = np.percentile(dif, [2.5, 97.5])
    d = info[rival]["metricas"]["auc_roc"] - info["logistica"]["metricas"]["auc_roc"]
    empate = lo <= 0 <= hi
    if empate:
        texto = (f"{NOMBRES[rival]} obtiene AUC {info[rival]['metricas']['auc_roc']:.3f} frente a "
                 f"{info['logistica']['metricas']['auc_roc']:.3f} de la logística: diferencia {d:+.3f}, con IC 95 % "
                 f"[{lo:+.3f}; {hi:+.3f}] que incluye el cero, es decir, EMPATE estadístico. La regresión logística "
                 "se queda en producción por ser interpretable (odds ratios), rápida y más simple de mantener.")
    elif d > 0:
        texto = (f"{NOMBRES[rival]} supera a la logística en AUC por {d:+.3f} (IC 95 % [{lo:+.3f}; {hi:+.3f}]); "
                 "conviene evaluarlo como reemplazo, considerando su menor interpretabilidad.")
    else:
        texto = (f"La logística supera a {NOMBRES[rival]} (diferencia {d:+.3f}, IC 95 % [{lo:+.3f}; {hi:+.3f}]); "
                 "se mantiene en producción.")
    return {"mejor_no_lineal": rival, "mejor_global": mejor, "diferencia_auc": round(float(d), 4),
            "ic95_bootstrap": [round(float(lo), 4), round(float(hi), 4)], "empate_estadistico": bool(empate),
            "conclusion": texto}


def importancia_permutacion(modelo, Xte, yte):
    r = permutation_importance(modelo, Xte, yte, scoring="roc_auc", n_repeats=10, random_state=SEMILLA, n_jobs=-1)
    imp = {c: {"media": round(float(m), 4), "desv": round(float(s), 4)}
           for c, m, s in zip(Xte.columns, r.importances_mean, r.importances_std)}
    return dict(sorted(imp.items(), key=lambda kv: -kv[1]["media"]))


# ----------------------------------------------------------------------------------------------------------------
# No supervisados
# ----------------------------------------------------------------------------------------------------------------
def preprocesador_segmentos():
    return ColumnTransformer([("esc", StandardScaler(), VARIABLES_SEGMENTO)])


def codo(ks, inercias):
    """Método del codo (tipo 'kneedle'): el k más alejado por debajo de la recta que une el primer y el último punto."""
    ks, y = np.asarray(ks, float), np.asarray(inercias, float)
    recta = y[0] + (y[-1] - y[0]) * (ks - ks[0]) / (ks[-1] - ks[0])
    return int(ks[int(np.argmax(recta - y))])


def elegir_k(ks, inercias, siluetas):
    k_codo = codo(ks, inercias)
    sil = dict(zip(ks, siluetas))
    k_sil = max(sil, key=sil.get)
    k = k_codo if sil[k_codo] >= sil[k_sil] - TOLERANCIA_SILUETA else k_sil
    return k, k_codo, k_sil


def nombrar(p):
    """Nombre corto y acción comercial a partir del perfil del segmento (reglas explícitas)."""
    noct, prov = p["fuera_de_horario"] >= 0.5, p["provincia"] >= 0.5
    if noct and prov:
        return ("Nocturnos de provincia",
                "Kinti responde al instante con el costo y el plazo del envío por agencia; el vendedor hace "
                "seguimiento a primera hora solo si el cliente contestó.")
    if noct:
        return ("Nocturnos que esperan",
                "Kinti contesta de inmediato fuera de horario, deja la cotización y agenda la llamada del vendedor "
                "a primera hora (son los que más se pierden por la espera).")
    if prov:
        return ("Provincia en horario",
                "Cotizar el envío por agencia en el primer mensaje y ofrecer un pago seguro con foto de la guía.")
    if p["pidio_delivery"] >= 0.5:
        return ("Decididos con delivery",
                "Prioridad alta: derivar al vendedor en menos de 5 minutos y cerrar con fecha y costo del delivery.")
    if p["pidio_delivery"] <= 0.2:
        return ("En horario sin delivery",
                "Ofrecer delivery o recojo en tienda con un incentivo (envío gratis o regalo) para empujar la decisión.")
    return ("Conversaciones en horario", "Seguimiento estándar de Kinti con recordatorio a las 24 horas.")


def perfil_segmentos(df, etiquetas):
    d = df.assign(segmento=etiquetas)
    g = d.groupby("segmento")
    perf = pd.DataFrame({
        "conversaciones": g.size(), "compra": g["compra"].mean(), "minutos_respuesta": g["minutos_respuesta"].mean(),
        "mensajes": g["mensajes"].mean(), "fuera_de_horario": g["fuera_de_horario"].mean(),
        "pidio_precio": g["pidio_precio"].mean(), "pidio_delivery": g["pidio_delivery"].mean(),
        "provincia": g["provincia"].mean(), "precio": g["precio"].mean()})
    perf["pct_del_total"] = perf["conversaciones"] / len(d)
    return perf


def entrenar_segmentacion(df=None, comparar=True):
    """K-Means (k por codo + silueta) y, si comparar=True, GMM, jerárquico Ward y DBSCAN como contraste."""
    df = leads() if df is None else df
    X = preparar_leads(df)
    prep = preprocesador_segmentos().fit(X)
    Z = prep.transform(X)
    ks, inercias, siluetas, kms = list(RANGO_K), [], [], {}
    for k in ks:
        km = KMeans(k, n_init=10, random_state=SEMILLA).fit(Z)
        kms[k] = km
        inercias.append(float(km.inertia_))
        siluetas.append(float(silhouette_score(Z, km.labels_)))
    k, k_codo, k_sil = elegir_k(ks, inercias, siluetas)
    km = kms[k]

    # Segmentos numerados 1..k de mayor a menor % de compra (compra SOLO describe; no entrenó el modelo)
    perf = perfil_segmentos(df, km.labels_).sort_values("compra", ascending=False)
    mapa = {int(lab): i + 1 for i, lab in enumerate(perf.index)}
    perf.index = [mapa[int(lab)] for lab in perf.index]
    perf.index.name = "segmento"
    nombres = {}
    for seg, fila in perf.iterrows():
        nombre, accion = nombrar(fila)
        while nombre in [v["nombre"] for v in nombres.values()]:
            nombre += " (2)"
        nombres[int(seg)] = {"nombre": nombre, "accion": accion}
    perf.insert(0, "nombre", [nombres[s]["nombre"] for s in perf.index])
    perf["accion_crm"] = [nombres[s]["accion"] for s in perf.index]

    paquete = {"modelo": Pipeline([("prep", prep), ("kmeans", km)]), "mapa": mapa, "segmentos": nombres,
               "variables": VARIABLES_SEGMENTO}
    info = {
        "variables": VARIABLES_SEGMENTO, "escalado": "StandardScaler (z-score)",
        "kmeans": {"k_probados": ks, "inercia": [round(v, 1) for v in inercias],
                   "silueta": [round(v, 4) for v in siluetas], "k_codo": k_codo, "k_mejor_silueta": k_sil,
                   "k_elegido": k, "silueta_elegido": round(siluetas[ks.index(k)], 4),
                   "regla": (f"Se toma el codo (k={k_codo}) si su silueta está a menos de {TOLERANCIA_SILUETA} de la "
                             f"mejor (k={k_sil}); si no, el k de mayor silueta.")},
        "modelo_elegido": f"K-Means con k={k}",
        "segmentos": [{"segmento": int(s), "nombre": f["nombre"], "conversaciones": int(f["conversaciones"]),
                       "pct_del_total": round(float(f["pct_del_total"]), 4), "pct_compra": round(float(f["compra"]), 4),
                       "minutos_respuesta_prom": round(float(f["minutos_respuesta"]), 1),
                       "mensajes_prom": round(float(f["mensajes"]), 2),
                       "pct_fuera_de_horario": round(float(f["fuera_de_horario"]), 4),
                       "pct_pidio_precio": round(float(f["pidio_precio"]), 4),
                       "pct_pidio_delivery": round(float(f["pidio_delivery"]), 4),
                       "pct_provincia": round(float(f["provincia"]), 4), "precio_prom": round(float(f["precio"]), 1),
                       "accion_crm": f["accion_crm"]} for s, f in perf.iterrows()],
    }
    if comparar:
        info["comparacion"] = comparar_clustering(Z, km.labels_, k)
    return paquete, info, (Z, np.array([mapa[int(l)] for l in km.labels_]), perf)


def comparar_clustering(Z, etiquetas_km, k):
    bics = {}
    for kk in RANGO_K:
        bics[kk] = float(GaussianMixture(kk, covariance_type="full", random_state=SEMILLA).fit(Z).bic(Z))
    k_bic = min(bics, key=bics.get)
    gmm_k = GaussianMixture(k, covariance_type="full", random_state=SEMILLA).fit(Z).predict(Z)
    gmm_bic = GaussianMixture(k_bic, covariance_type="full", random_state=SEMILLA).fit(Z).predict(Z)
    ward = AgglomerativeClustering(k, linkage="ward").fit_predict(Z)
    min_muestras = 2 * Z.shape[1]
    kdist = np.sort(NearestNeighbors(n_neighbors=min_muestras).fit(Z).kneighbors(Z)[0][:, -1])
    eps = float(np.percentile(kdist, 95))
    db = DBSCAN(eps=eps, min_samples=min_muestras).fit_predict(Z)
    ok = db != -1
    n_db = len(set(db[ok]))
    sil_km, sil_gmm = float(silhouette_score(Z, etiquetas_km)), float(silhouette_score(Z, gmm_k))
    sil_ward = float(silhouette_score(Z, ward))
    sil_db = float(silhouette_score(Z[ok], db[ok])) if n_db > 1 else None
    porque = (f"Con el mismo k={k}, GMM logra silueta {sil_gmm:.3f}, K-Means {sil_km:.3f} y Ward {sil_ward:.3f}: "
              "diferencias pequeñas. Se elige K-Means porque asigna clientes nuevos con predict() (el jerárquico y "
              "DBSCAN no pueden), sus centroides se explican en una tabla y es estable con la semilla. El BIC de GMM "
              f"no orienta: sigue bajando hasta el k máximo probado ({k_bic}) porque las variables sí/no 'aplastan' "
              "las gaussianas. DBSCAN obtiene más silueta"
              + (f" ({sil_db:.3f})" if sil_db is not None else "")
              + f" porque separa {n_db} combinaciones de variables sí/no: demasiados grupos para el equipo comercial.")
    return {
        "gmm": {"bic": {str(kk): round(v, 1) for kk, v in bics.items()}, "k_mejor_bic": k_bic,
                "silueta_k_mejor_bic": round(float(silhouette_score(Z, gmm_bic)), 4),
                "silueta_mismo_k": round(sil_gmm, 4),
                "coincidencia_con_kmeans_ari": round(float(adjusted_rand_score(etiquetas_km, gmm_k)), 4)},
        "jerarquico_ward": {"k": k, "silueta": round(sil_ward, 4),
                            "coincidencia_con_kmeans_ari": round(float(adjusted_rand_score(etiquetas_km, ward)), 4)},
        "dbscan": {"eps": round(eps, 3), "min_samples": min_muestras, "clusters": n_db,
                   "pct_ruido": round(float((~ok).mean()), 4),
                   "silueta_sin_ruido": round(sil_db, 4) if sil_db is not None else None},
        "kmeans_silueta": round(sil_km, 4),
        "por_que_kmeans": porque,
    }


def guardar_segmentador():
    """Entrena solo la segmentación (rápido) y guarda el joblib. Lo usa servicio.segmentar si aún no existe."""
    DIR_MODELOS.mkdir(parents=True, exist_ok=True)
    paquete, info, _ = entrenar_segmentacion(comparar=False)
    joblib.dump(paquete, DIR_MODELOS / "segmentador.joblib")
    return paquete, info


# ----------------------------------------------------------------------------------------------------------------
# Gráficos (mismo estilo de la Fase 3)
# ----------------------------------------------------------------------------------------------------------------
def graficos(directorio, sup_modelos, sup_info, roc_datos, importancia, seg_info, seg_datos):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_rgb
    from sklearn.tree import plot_tree

    d = Path(directorio)
    d.mkdir(parents=True, exist_ok=True)
    noche, verde, verde_osc, celeste, violeta = "#0A1424", "#0EB155", "#07843F", "#16B6D8", "#7C5CFC"
    gris, gris_texto, borde = "#9FB3CC", "#5F7189", "#DCE5EF"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    estilo = {"logistica": (verde, "-"), "knn": (celeste, "--"), "arbol": (violeta, "-."),
              "svm": (noche, ":"), "boosting": (verde_osc, (0, (6, 2, 1, 2)))}
    info = sup_info["modelos"]
    Xte, yte, scores = roc_datos

    # 1. Curvas ROC de los 5 supervisados
    fig, ax = plt.subplots(figsize=(7.2, 6.2), dpi=160)
    for clave in sorted(info, key=lambda k: -info[k]["metricas"]["auc_roc"]):
        fpr, tpr, _ = roc_curve(yte, scores[clave])
        c, ls = estilo[clave]
        ax.plot(fpr, tpr, color=c, ls=ls, lw=2.3, label=f"{NOMBRES[clave]} · AUC = {info[clave]['metricas']['auc_roc']:.3f}")
    ax.plot([0, 1], [0, 1], color=gris, ls="--", lw=1.2, label="Azar (AUC = 0.5)")
    ax.set_xlabel("Tasa de falsos positivos")
    ax.set_ylabel("Tasa de verdaderos positivos (sensibilidad)")
    ax.set_title(f"Curvas ROC: cinco modelos, misma prueba ({len(yte):,})", color=noche, fontsize=13, loc="left")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(d / "ml4-curvas-roc-supervisados.png")
    plt.close(fig)

    # 2. Barras: AUC, sensibilidad y precisión por modelo
    orden = list(NOMBRES)
    metricas = [("auc_roc", "AUC-ROC", verde), ("sensibilidad", "Sensibilidad", celeste), ("precision", "Precisión", violeta)]
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=160)
    x, ancho = np.arange(len(orden)), 0.26
    for i, (m, etq, c) in enumerate(metricas):
        vals = [info[k]["metricas"][m] for k in orden]
        barras = ax.bar(x + (i - 1) * ancho, vals, ancho, color=c, label=etq)
        for b, v in zip(barras, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", va="bottom", fontsize=8.5,
                    color=gris_texto)
    ax.set_xticks(x, [NOMBRES[k].replace(" (", "\n(") for k in orden])
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Valor en la prueba (umbral 0.5 o equivalente)")
    ax.set_title("Comparación de los modelos supervisados", color=noche, fontsize=13, loc="left")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout()
    fig.savefig(d / "ml4-comparacion-metricas.png")
    plt.close(fig)

    # 3. Árbol de decisión dibujado a profundidad 3, con umbrales en unidades reales
    if "arbol" in sup_modelos:
        _dibujar_arbol(sup_modelos["arbol"], roc_datos, d, plt, plot_tree, to_rgb, noche, verde, borde, gris_texto)

    # 4. Importancia por permutación del mejor modelo no lineal
    rival = sup_info["comparacion_con_logistica"]["mejor_no_lineal"]
    cols = list(importancia)[::-1]
    fig, ax = plt.subplots(figsize=(8.4, 5.2), dpi=160)
    ax.barh([ETIQUETAS.get(c, c) for c in cols], [importancia[c]["media"] for c in cols],
            xerr=[importancia[c]["desv"] for c in cols], color=celeste, ecolor=gris_texto, capsize=3)
    ax.axvline(0, color=noche, lw=1)
    ax.set_xlabel("Caída del AUC al desordenar la variable (más = más importante)")
    ax.set_title(f"Qué variables usa {NOMBRES[rival]} (permutación)", color=noche, fontsize=13, loc="left")
    fig.tight_layout()
    fig.savefig(d / "ml4-importancia-permutacion.png")
    plt.close(fig)

    # 5. Codo + silueta para elegir k
    km = seg_info["kmeans"]
    ks, k = km["k_probados"], km["k_elegido"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.6), dpi=160)
    a1.plot(ks, km["inercia"], color=celeste, marker="o", lw=2.2)
    a1.plot([ks[0], ks[-1]], [km["inercia"][0], km["inercia"][-1]], color=gris, ls="--", lw=1)
    a1.scatter([km["k_codo"]], [km["inercia"][ks.index(km["k_codo"])]], s=140, color=verde, zorder=3,
               label=f"Codo: k = {km['k_codo']}")
    a1.set_xlabel("Número de segmentos (k)")
    a1.set_ylabel("Inercia (suma de distancias²)")
    a1.set_title("Método del codo", color=noche, fontsize=12, loc="left")
    a1.legend(frameon=False)
    colores = [verde if kk == k else gris for kk in ks]
    barras = a2.bar(ks, km["silueta"], color=colores)
    for b, v in zip(barras, km["silueta"]):
        a2.text(b.get_x() + b.get_width() / 2, v + 0.004, f"{v:.3f}", ha="center", fontsize=9, color=gris_texto)
    a2.set_ylim(0, max(km["silueta"]) * 1.2)
    a2.set_xlabel("Número de segmentos (k)")
    a2.set_ylabel("Coeficiente de silueta")
    a2.set_title(f"Silueta (verde = k elegido: {k})", color=noche, fontsize=12, loc="left")
    for a in (a1, a2):
        a.set_xticks(ks)
    fig.tight_layout()
    fig.savefig(d / "ml4-codo-silueta.png")
    plt.close(fig)

    # 6. Dispersión 2D (PCA) coloreada por segmento
    Z, segs, perf = seg_datos
    paleta = [verde, celeste, violeta, gris, noche, verde_osc, "#5F7189", "#B9A8FF"]
    pca = PCA(2, random_state=SEMILLA).fit(Z)
    P = pca.transform(Z)
    fig, ax = plt.subplots(figsize=(9, 6), dpi=160)
    for i, s in enumerate(perf.index):
        m = segs == s
        ax.scatter(P[m, 0], P[m, 1], s=7, alpha=0.55, color=paleta[i % len(paleta)], lw=0,
                   label=f"{s}. {perf.loc[s, 'nombre']} ({int(perf.loc[s, 'conversaciones']):,})")
    var = pca.explained_variance_ratio_
    ax.set_xlabel(f"Componente principal 1 ({var[0]:.0%} de la varianza)")
    ax.set_ylabel(f"Componente principal 2 ({var[1]:.0%} de la varianza)")
    ax.set_title(f"Segmentos de conversaciones (K-Means, k = {k}) vistos en 2D", color=noche, fontsize=13, loc="left")
    ax.legend(frameon=False, markerscale=3, fontsize=9.5, loc="center left", bbox_to_anchor=(1.0, 0.5))
    fig.tight_layout()
    fig.savefig(d / "ml4-segmentos-pca.png")
    plt.close(fig)

    # 7. % de compra por segmento
    orden_s = perf.sort_values("compra").index
    fig, ax = plt.subplots(figsize=(9, 5), dpi=160)
    vals = perf.loc[orden_s, "compra"].values
    ax.barh([f"{s}. {perf.loc[s, 'nombre']}" for s in orden_s], vals, color=[verde if v >= 0.15 else gris for v in vals])
    tasa = float((perf["compra"] * perf["conversaciones"]).sum() / perf["conversaciones"].sum())
    ax.axvline(tasa, color=noche, ls="--", lw=1.2, label=f"Promedio general: {tasa:.1%}")
    for i, s in enumerate(orden_s):
        ax.text(vals[i] + 0.005, i, f"{vals[i]:.1%}  ·  n = {int(perf.loc[s, 'conversaciones']):,}", va="center",
                fontsize=9.5, color=gris_texto, zorder=3,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    ax.set_xlim(0, max(vals) * 1.35)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Conversaciones que terminaron en compra")
    ax.set_title("¿Qué segmento compra más?", color=noche, fontsize=13, loc="left")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(d / "ml4-compra-por-segmento.png")
    plt.close(fig)

    # CSV para el informe
    perf.to_csv(d / "segmentos-perfil.csv", encoding="utf-8-sig", float_format="%.4f")
    pd.DataFrame([{"modelo": NOMBRES[c], **info[c]["metricas"], **info[c]["matriz_confusion"],
                   "hiperparametros": json.dumps(info[c]["hiperparametros"], ensure_ascii=False),
                   "segundos_entrenamiento": info[c]["segundos_entrenamiento"]} for c in orden]
                 ).to_csv(d / "supervisados-metricas.csv", index=False, encoding="utf-8-sig")


def _dibujar_arbol(arbol, roc_datos, d, plt, plot_tree, to_rgb, noche, verde, borde, gris_texto):
    """Árbol a profundidad 3. Reescribe cada nodo con su condición en unidades reales y el % REAL de compra
    (el árbol usa pesos balanceados, por eso sus proporciones internas no son la tasa real)."""
    _, Xtr, _, ytr, _ = particion()
    prep, tree = arbol.named_steps["prep"], arbol.named_steps["modelo"]
    Ztr = prep.transform(Xtr)
    indic = tree.decision_path(Ztr)
    n_nodo = np.asarray(indic.sum(axis=0)).ravel()
    compra_nodo = indic.T @ ytr
    nombres = [n.split("__")[-1] for n in prep.get_feature_names_out()]
    esc = prep.named_transformers_["num"]
    num = list(prep.transformers_[0][2])

    def condicion(nodo):
        f, thr = tree.tree_.feature[nodo], tree.tree_.threshold[nodo]
        var = nombres[f]
        if var in num:
            i = num.index(var)
            v = thr * esc.scale_[i] + esc.mean_[i]
            if var == "log_minutos":
                return f"Espera ≤ {np.expm1(v):.0f} min"
            if var == "precio":
                return f"Precio ≤ S/ {v:.0f}"
            return f"Mensajes ≤ {v:.1f}"
        return f"{ETIQUETAS.get(var, var)}: no"

    fig, ax = plt.subplots(figsize=(18, 8.6), dpi=160)
    anots = plot_tree(tree, max_depth=3, node_ids=True, filled=False, impurity=False, rounded=True, fontsize=9, ax=ax,
                      feature_names=nombres, class_names=["No compra", "Compra"])
    total = n_nodo[0]
    tasa_max = max(compra_nodo[i] / n_nodo[i] for i in range(len(n_nodo)) if n_nodo[i] > 0)
    blanco, vrd = np.array([1, 1, 1]), np.array(to_rgb(verde))
    for a in anots:
        m = re.search(r"node #(\d+)", a.get_text())
        if not m:
            texto = a.get_text().strip()
            if texto in ("True", "False"):
                a.set_text("Sí" if texto == "True" else "No")
                a.set_fontsize(11)
            elif a.get_bbox_patch() is not None:  # ramas recortadas "(...)"
                a.get_bbox_patch().set_facecolor("white")
                a.get_bbox_patch().set_edgecolor(borde)
                a.set_color(gris_texto)
            continue
        nodo = int(m.group(1))
        tasa = compra_nodo[nodo] / n_nodo[nodo]
        hoja = tree.tree_.children_left[nodo] == -1
        lineas = [] if hoja else [condicion(nodo)]
        lineas += [f"{n_nodo[nodo]:,} conv. ({n_nodo[nodo] / total:.0%})", f"compran: {tasa:.0%}"]
        a.set_text("\n".join(lineas))
        caja = a.get_bbox_patch()
        caja.set_facecolor(tuple(blanco + (vrd - blanco) * 0.75 * tasa / tasa_max))
        caja.set_edgecolor(borde)
        a.set_color(noche)
    ax.set_title("Árbol de decisión (primeros 3 niveles) · izquierda = se cumple la condición · "
                 "color más verde = más compra", color=noche, fontsize=13, loc="left")
    fig.tight_layout()
    fig.savefig(d / "ml4-arbol-decision.png")
    plt.close(fig)


# ----------------------------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--graficos", help="carpeta donde guardar gráficos PNG y CSV")
    args = ap.parse_args(argv)
    DIR_MODELOS.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    sup_modelos, sup_info, roc_datos = entrenar_supervisados(ajustar=True)
    rival = sup_info["comparacion_con_logistica"]["mejor_no_lineal"]
    importancia = importancia_permutacion(sup_modelos[rival], roc_datos[0], roc_datos[1])
    sup_info["importancia_permutacion"] = {"modelo": rival, "scoring": "roc_auc", "repeticiones": 10,
                                           "variables": importancia}
    paquete, seg_info, seg_datos = entrenar_segmentacion(comparar=True)
    joblib.dump(paquete, DIR_MODELOS / "segmentador.joblib")
    metricas = {"supervisados": sup_info, "clustering": seg_info, "segundos_totales": round(time.perf_counter() - t0, 1),
                "nota": "Datos simulados de Kusi Hogar S.A.C. (caso hipotético); semilla fija para reproducibilidad."}
    (DIR_MODELOS / "metricas_avanzados.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2),
                                                         encoding="utf-8")
    if args.graficos:
        graficos(args.graficos, sup_modelos, sup_info, roc_datos, importancia, seg_info, seg_datos)
    print(json.dumps({"supervisados": {NOMBRES[k]: {**v["metricas"], "hiper": v["hiperparametros"],
                                                    "seg": v["segundos_entrenamiento"]}
                                       for k, v in sup_info["modelos"].items()},
                      "conclusion": sup_info["comparacion_con_logistica"]["conclusion"],
                      "kmeans": seg_info["kmeans"], "comparacion": seg_info["comparacion"],
                      "segmentos": [(s["segmento"], s["nombre"], s["pct_compra"], s["conversaciones"])
                                    for s in seg_info["segmentos"]]}, ensure_ascii=False, indent=1))
    return metricas


if __name__ == "__main__":
    main()
