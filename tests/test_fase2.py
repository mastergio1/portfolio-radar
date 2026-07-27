"""Pruebas de la Fase 2: riesgo de cola (dim 3) y riesgo de secuencia (dim 5)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from radar_cartera.core import sequence_risk, tail_risk
from radar_cartera.core.fragility import OBS_MINIMAS_CALCULO
from radar_cartera.data import (
    Cartera,
    Posicion,
    Retornos,
    retornos_cartera,
)


def _serie(datos) -> pd.Series:
    idx = pd.bdate_range("2023-01-02", periods=len(datos))
    return pd.Series(np.asarray(datos, dtype=float), index=idx, name="cartera")


# ----------------------------- Retorno de la cartera -----------------------------

def test_retorno_cartera_es_combinacion_ponderada():
    idx = pd.bdate_range("2023-01-02", periods=3)
    df = pd.DataFrame({"A": [0.10, -0.10, 0.0], "B": [0.0, 0.0, 0.20]}, index=idx)
    ret = Retornos(df=df, n_obs=3, fechas_descartadas=0)
    cartera = Cartera((Posicion("A", 75.0, "CLP"), Posicion("B", 25.0, "CLP")), "CLP")
    r = retornos_cartera(ret, cartera.pesos())
    # 75/25: dia 1 = 0.75*0.10 = 0.075 ; dia 3 = 0.25*0.20 = 0.05
    assert pytest.approx(r.iloc[0], abs=1e-9) == 0.075
    assert pytest.approx(r.iloc[2], abs=1e-9) == 0.05


# ----------------------------- Riesgo de cola -----------------------------

def test_var_y_cvar_positivos_y_ordenados():
    rng = np.random.default_rng(0)
    r = _serie(rng.normal(0.0003, 0.012, 400))
    res = tail_risk.calcular(r, n_obs=len(r), confianza_nivel=0.95)
    assert res.var_historico > 0 and res.cvar_historico > 0
    # El CVaR (perdida media en la cola) nunca es menor que el VaR.
    assert res.cvar_historico >= res.var_historico
    assert res.vol_anualizada > 0


def test_var_parametrico_coincide_con_la_formula():
    rng = np.random.default_rng(1)
    datos = rng.normal(0.0, 0.01, 500)
    r = _serie(datos)
    res = tail_risk.calcular(r, n_obs=len(r), confianza_nivel=0.95)
    from scipy import stats
    mu, sigma = datos.mean(), datos.std(ddof=1)
    esperado = -(mu + stats.norm.ppf(0.05) * sigma)
    assert pytest.approx(res.var_parametrico, rel=1e-9) == esperado


def test_pocas_observaciones_no_calcula_cola():
    rng = np.random.default_rng(2)
    r = _serie(rng.normal(0, 0.01, OBS_MINIMAS_CALCULO - 1))
    res = tail_risk.calcular(r, n_obs=len(r))
    assert not res.confianza.calculable
    assert res.var_historico is None


def test_colas_gordas_disparan_bandera_de_fragilidad():
    # Colas gordas inequivocas: dias diminutos con saltos raros y grandes. El VaR
    # historico captura los saltos; el parametrico normal los subestima -> divergen.
    rng = np.random.default_rng(7)
    datos = rng.normal(0.0, 0.002, 600)
    datos[:10] = -0.10          # 10 saltos grandes (colas gordas)
    rng.shuffle(datos)
    res = tail_risk.calcular(_serie(datos), n_obs=len(datos), confianza_nivel=0.99)
    assert res.confianza.fragil
    assert res.confianza.motivos  # dice por que


# ----------------------------- Riesgo de secuencia -----------------------------

def test_max_drawdown_conocido():
    # 50 dias planos, una caida de -50%, luego plano: max drawdown = 50%.
    datos = [0.0] * 50 + [-0.5] + [0.0] * 49
    res = sequence_risk.calcular(_serie(datos), n_obs=100)
    assert pytest.approx(res.max_drawdown, abs=1e-9) == 0.5
    # El dia de la caida ya esta bajo el agua: 50 dias (indices 50..99).
    assert res.duracion_max_drawdown == 50


def test_sin_flujos_no_hay_sequence_risk():
    rng = np.random.default_rng(3)
    r = _serie(rng.normal(0.0005, 0.01, 300))
    res = sequence_risk.calcular(r, n_obs=len(r))  # sin retiro
    assert res.con_flujos is False
    assert res.prob_ruina is None
    assert "no cambia el resultado final" in res.frase


def test_con_flujos_hay_dispersion_de_secuencia():
    rng = np.random.default_rng(4)
    r = _serie(rng.normal(0.0004, 0.012, 300))
    res = sequence_risk.calcular(
        r, n_obs=len(r), capital_base=10_000_000, retiro_mensual=200_000
    )
    assert res.con_flujos is True
    assert res.prob_ruina is not None
    # Con flujos, distintos ordenes dan distintos terminales -> dispersion > 0.
    assert res.dispersion_secuencia > 0
    assert res.terminal_p5 <= res.terminal_p50 <= res.terminal_p95


def test_retiro_agresivo_produce_riesgo_de_ruina():
    # Retiro enorme frente al capital: algun reordenamiento arruina la cuenta.
    rng = np.random.default_rng(5)
    r = _serie(rng.normal(0.0, 0.03, 300))
    res = sequence_risk.calcular(
        r, n_obs=len(r), capital_base=1_000_000, retiro_mensual=90_000
    )
    assert res.prob_ruina > 0
