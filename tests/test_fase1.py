"""Pruebas de la Fase 1: entrada, concentracion, diversificacion y honestidad de datos.

Verifican el comportamiento y, sobre todo, que la herramienta NO inventa numeros
cuando faltan datos (principio 3 / spec 4bis).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from radar_cartera.core import concentration, diversification
from radar_cartera.core.fragility import (
    OBS_MINIMAS_CALCULO,
    OBS_MINIMAS_CONFIABLE,
    evaluar_por_observaciones,
)
from radar_cartera.data import Cartera, DatosInsuficientes, Posicion


# ----------------------------- Entrada / pesos -----------------------------

def test_pesos_suman_uno_moneda_unica():
    cartera = Cartera(
        posiciones=(
            Posicion("A", 850.0, "CLP"),
            Posicion("B", 150.0, "CLP"),
        ),
        moneda_base="CLP",
    )
    pesos = cartera.pesos()
    assert pytest.approx(pesos.sum()) == 1.0
    assert pytest.approx(pesos["A"], abs=1e-9) == 0.85


def test_conversion_fx_afecta_los_pesos():
    # 1 USD y 950 CLP deberian pesar igual si 1 USD = 950 CLP.
    cartera = Cartera(
        posiciones=(Posicion("US", 1.0, "USD"), Posicion("CL", 950.0, "CLP")),
        moneda_base="CLP",
    )
    pesos = cartera.pesos({"USD": 950.0})
    assert pytest.approx(pesos["US"], abs=1e-9) == 0.5


def test_falta_tipo_de_cambio_es_error_no_paridad():
    cartera = Cartera(
        posiciones=(Posicion("US", 1.0, "USD"),),
        moneda_base="CLP",
    )
    with pytest.raises(DatosInsuficientes):
        cartera.pesos()  # sin FX para USD: no se asume 1:1


# ----------------------------- Concentracion -----------------------------

def test_concentracion_extrema_una_sola_apuesta():
    pesos = pd.Series({"A": 1.0})
    r = concentration.calcular(pesos)
    assert r.banda == "alto"
    assert pytest.approx(r.hhi) == 1.0
    assert pytest.approx(r.numero_efectivo) == 1.0
    assert r.confianza.calculable and not r.confianza.fragil


def test_concentracion_equiponderada_es_baja():
    pesos = pd.Series({c: 0.1 for c in "ABCDEFGHIJ"})  # 10 iguales
    r = concentration.calcular(pesos)
    assert r.banda == "bajo"
    assert pytest.approx(r.numero_efectivo, rel=1e-6) == 10.0


# ----------------------------- Diversificacion -----------------------------

def _retornos_correlacionados(n: int, k: int, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    factor = rng.normal(0, 0.01, n)
    idio = rng.normal(0, 0.001, (n, k))
    datos = factor[:, None] + idio
    return pd.DataFrame(datos, columns=[f"X{i}" for i in range(k)])


def _retornos_independientes(n: int, k: int, seed: int = 2) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    datos = rng.normal(0, 0.01, (n, k))
    return pd.DataFrame(datos, columns=[f"X{i}" for i in range(k)])


def test_diversificacion_activos_correlacionados_es_alta_de_riesgo():
    ret = _retornos_correlacionados(300, 5)
    r = diversification.calcular(ret, n_obs=len(ret))
    assert r.banda == "alto"
    assert r.frac_var_pc1 > 0.7
    assert r.correlacion_media > 0.7


def test_diversificacion_activos_independientes_es_baja_de_riesgo():
    ret = _retornos_independientes(300, 8)
    r = diversification.calcular(ret, n_obs=len(ret))
    assert r.banda == "bajo"
    assert r.frac_var_pc1 < 0.4
    assert r.n_apuestas_independientes > 5


def test_diversificacion_una_sola_posicion_no_aplica():
    ret = pd.DataFrame({"X0": np.random.default_rng(0).normal(0, 0.01, 300)})
    r = diversification.calcular(ret, n_obs=len(ret))
    assert not r.confianza.calculable
    assert r.score_0_100 is None


# ----------------------------- Honestidad de datos -----------------------------

def test_pocas_observaciones_no_se_calcula():
    ret = _retornos_independientes(OBS_MINIMAS_CALCULO - 1, 4)
    r = diversification.calcular(ret, n_obs=len(ret))
    assert not r.confianza.calculable          # no se inventa un numero
    assert r.score_0_100 is None
    assert r.confianza.motivos                 # dice por que


def test_observaciones_intermedias_marca_baja_confianza():
    n = (OBS_MINIMAS_CALCULO + OBS_MINIMAS_CONFIABLE) // 2
    conf = evaluar_por_observaciones(n)
    assert conf.calculable and conf.fragil     # calcula, pero avisa fragilidad


def test_pocas_obs_frente_a_muchos_instrumentos_marca_fragil():
    # 70 obs (>60, calculable) pero 40 instrumentos -> matriz inestable.
    ret = _retornos_independientes(70, 40, seed=3)
    r = diversification.calcular(ret, n_obs=len(ret))
    assert r.confianza.calculable and r.confianza.fragil
