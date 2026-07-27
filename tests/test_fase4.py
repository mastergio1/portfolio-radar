"""Pruebas de la Fase 4: proyecciones Monte Carlo y generacion de graficos/HTML."""

from __future__ import annotations

import numpy as np
import pandas as pd

from radar_cartera import charts
from radar_cartera.core import concentration, projections
from radar_cartera.core.fragility import OBS_MINIMAS_CALCULO
from radar_cartera.report_html import informe_html


def _serie(datos) -> np.ndarray:
    return np.asarray(datos, dtype=float)


# ----------------------------- Monte Carlo -----------------------------

def test_montecarlo_bandas_ordenadas_y_deterministas():
    rng = np.random.default_rng(0)
    r = _serie(rng.normal(0.0005, 0.012, 300))
    a = projections.montecarlo_trayectorias(r)
    b = projections.montecarlo_trayectorias(r)
    assert a.confianza.calculable
    # Determinista: misma entrada, mismas bandas.
    assert np.allclose(a.bandas[50], b.bandas[50])
    # Percentiles ordenados en el punto terminal.
    assert a.terminal_p5 < a.terminal_p50 < a.terminal_p95


def test_montecarlo_centrado_sin_deriva():
    # Retornos con fuerte deriva positiva: aun asi la mediana terminal ~1x
    # porque la proyeccion se centra en cero rentabilidad (solo dispersion).
    rng = np.random.default_rng(1)
    r = _serie(rng.normal(0.01, 0.01, 300))  # +1% diario de deriva
    proy = projections.montecarlo_trayectorias(r)
    assert abs(proy.terminal_p50 - 1.0) < 0.05
    # El abanico se abre: p95 por encima y p5 por debajo del capital.
    assert proy.terminal_p95 > 1.0 > proy.terminal_p5


def test_montecarlo_pocos_datos_no_calcula():
    r = _serie(np.zeros(OBS_MINIMAS_CALCULO - 1))
    proy = projections.montecarlo_trayectorias(r)
    assert not proy.confianza.calculable
    assert proy.terminal_p50 is None


# ----------------------------- Graficos SVG -----------------------------

def test_graficos_devuelven_svg_valido():
    rng = np.random.default_rng(2)
    r = rng.normal(0, 0.01, 300)
    corr = np.corrcoef(rng.normal(0, 1, (4, 300)))
    proy = projections.montecarlo_trayectorias(r)
    for svg in (
        charts.fan_montecarlo(proy),
        charts.histograma_retornos(r, 0.02, 0.03, 0.95),
        charts.heatmap_correlacion(corr, ["A", "B", "C", "D"]),
        charts.curva_patrimonio(r),
        charts.underwater_drawdown(r),
    ):
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")


def test_informe_html_incluye_graficos_y_aviso():
    rng = np.random.default_rng(3)
    r = rng.normal(0, 0.01, 300)
    conc = concentration.calcular(pd.Series({"A": 0.6, "B": 0.4}))
    from radar_cartera.core.diversification import ResultadoDiversificacion
    from radar_cartera.core.fragility import Confianza
    from radar_cartera.core.tail_risk import calcular as tail_calcular

    div = ResultadoDiversificacion(None, None, None, None, None, "sin dato",
                                   Confianza(True, False, ("x",)), "sin dato")
    tail = tail_calcular(pd.Series(r), 300, 0.95)
    proy = projections.montecarlo_trayectorias(r)
    series = {"retorno": r, "corr": None, "etiquetas": ["A"], "proyeccion": proy}
    htm = informe_html("CLP", series=series, conc=conc, div=div, tail=tail)
    assert "NO ES CONSEJO DE INVERSIÓN" in htm
    assert "Monte Carlo" in htm
    assert "<svg" in htm
