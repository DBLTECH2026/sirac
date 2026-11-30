"""Pruebas rápidas de la Fase 4 (algoritmos avanzados). Usan los hiperparámetros ya elegidos por la validación
cruzada (HIPERPARAMETROS_FIJOS) para no repetir la búsqueda en cada push."""
from ia import servicio
from ia.ml import avanzados


def test_mejor_supervisado_discrimina_y_usa_la_misma_prueba_de_la_fase_3():
    _, info, _ = avanzados.entrenar_supervisados(ajustar=False)
    assert set(info["modelos"]) == {"logistica", "knn", "arbol", "svm", "boosting"}
    assert info["datos"]["prueba"] == 1700
    assert info["modelos"][info["mejor"]]["metricas"]["auc_roc"] >= 0.70
    # La línea base reproduce exactamente la Fase 3 (misma partición y mismo modelo)
    assert info["modelos"]["logistica"]["matriz_confusion"] == {"vn": 965, "fp": 455, "fn": 69, "vp": 211}
    # Todos los modelos predicen compras (ninguno se queda en "nadie compra")
    assert all(m["metricas"]["sensibilidad"] >= 0.5 for m in info["modelos"].values())


def test_k_elegido_entre_2_y_8_con_segmentos_nombrados():
    _, info, _ = avanzados.entrenar_segmentacion(comparar=False)
    k = info["kmeans"]["k_elegido"]
    assert 2 <= k <= 8
    assert len(info["segmentos"]) == k
    assert len({s["nombre"] for s in info["segmentos"]}) == k
    assert sum(s["conversaciones"] for s in info["segmentos"]) == 6800


def test_servicio_segmentar_devuelve_un_segmento_valido():
    nocturno = servicio.segmentar({"minutos_respuesta": 600, "fuera_de_horario": True, "provincia": True,
                                   "mensajes": 4, "precio": 279})
    decidido = servicio.segmentar({"minutos_respuesta": 3, "pidio_delivery": True, "pidio_precio": True,
                                   "mensajes": 8, "precio": 279})
    k = len(servicio.segmentador()["segmentos"])
    for r in (nocturno, decidido):
        assert set(r) == {"segmento", "nombre", "accion"}
        assert 1 <= r["segmento"] <= k and r["nombre"] and r["accion"]
    assert nocturno["segmento"] != decidido["segmento"]
