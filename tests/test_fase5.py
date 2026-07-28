"""Pruebas de la Fase 5: narrativa (briefing, plantillas, guardarrailes, fallback)."""

from __future__ import annotations

import pandas as pd

from radar_cartera import narrative
from radar_cartera.core import concentration
from radar_cartera.core.diversification import ResultadoDiversificacion
from radar_cartera.core.fragility import Confianza


def _dims_basicos():
    conc = concentration.calcular(pd.Series({"ACCION_A": 0.85, "B": 0.15}))
    div = ResultadoDiversificacion(
        None, None, None, None, None, "sin dato",
        Confianza(True, False, ("una sola posicion con datos",)), "sin dato",
    )
    return {"conc": conc, "div": div}


# ----------------------------- Briefing -----------------------------

def test_briefing_solo_contiene_numeros_del_nucleo():
    b = narrative.construir_briefing("CLP", _dims_basicos())
    assert b["moneda_base"] == "CLP"
    eje1 = next(e for e in b["ejes"] if e["n"] == 1)
    assert eje1["banda"] == "alto"
    assert eje1["metricas"]["mayor_peso_pct"] == 85.0
    # La dimension sin dato viaja marcada como fragil con su motivo.
    eje2 = next(e for e in b["ejes"] if e["n"] == 2)
    assert eje2["confianza"] == "sin dato" and eje2["fragil"]
    assert eje2["motivos_fragilidad"]


# ----------------------------- Narrador por plantillas -----------------------------

def test_plantilla_titular_apunta_al_eje_alto():
    n = narrative.generar_narrativa("CLP", _dims_basicos(), usar_llm=False)
    assert n.fuente == "plantilla"
    assert "concentracion" in n.titular.lower()
    # El esceptico es obligatorio y menciona el eje sin dato.
    assert any("Diversificacion" in p for p in n.esceptico)
    assert any("predice el futuro" in p for p in n.esceptico)


def test_narrativa_nunca_da_consejo():
    n = narrative.generar_narrativa("CLP", _dims_basicos(), usar_llm=False)
    for tramo in [n.titular, n.resumen, *n.esceptico]:
        assert not narrative.contiene_consejo(tramo)


# ----------------------------- Guardarrailes -----------------------------

def test_detecta_lenguaje_de_consejo():
    assert narrative.contiene_consejo("deberías vender tus acciones")
    assert narrative.contiene_consejo("te recomiendo comprar más")
    assert narrative.contiene_consejo("conviene invertir en esto")
    assert not narrative.contiene_consejo("la volatilidad anual es media")
    assert not narrative.contiene_consejo("esto describe el riesgo, no te dice que hacer")


def test_numeros_no_permitidos_atrapa_cifras_inventadas():
    permitidos = {21.1, 46.0}
    # 46% esta permitido; 99% no; conteos (7) y años (2020) son seguros.
    assert narrative.numeros_no_permitidos("exposicion 46% y 7 activos en 2020", permitidos) == []
    malos = narrative.numeros_no_permitidos("la rentabilidad sera 99%", permitidos)
    assert "99" in malos


# ----------------------------- Fallback robusto -----------------------------

def test_usar_llm_sin_credenciales_cae_a_plantilla(monkeypatch):
    # Forzar fallo del narrador LLM: debe caer a plantillas sin lanzar excepcion.
    monkeypatch.setattr(narrative, "narrar_llm",
                        lambda briefing: (_ for _ in ()).throw(RuntimeError("sin credenciales")))
    n = narrative.generar_narrativa("CLP", _dims_basicos(), usar_llm=True)
    assert n.fuente == "plantilla"
    assert n.titular and n.resumen
