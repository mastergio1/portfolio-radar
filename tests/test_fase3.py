"""Pruebas de la Fase 3: shocks (dim 4), factores (dim 6) y riesgo cambiario (dim 7)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from radar_cartera.core import currency_risk, factor_exposure, shock_resistance
from radar_cartera.data import Cartera, Posicion, exposicion_por_moneda


def _serie(datos, inicio="2023-01-02") -> pd.Series:
    idx = pd.bdate_range(inicio, periods=len(datos))
    return pd.Series(np.asarray(datos, dtype=float), index=idx, name="cartera")


# ----------------------------- Dim 6: factores -----------------------------

def test_capm_recupera_la_beta():
    rng = np.random.default_rng(0)
    mercado = rng.normal(0.0003, 0.01, 300)
    y = 1.3 * mercado + rng.normal(0, 0.0005, 300)   # beta verdadera = 1.3
    idx = pd.bdate_range("2023-01-02", periods=300)
    factores = pd.DataFrame({"MERCADO": mercado}, index=idx)
    retorno = pd.Series(y, index=idx)
    activos = pd.DataFrame({"X": y}, index=idx)       # cartera = un activo
    res = factor_exposure.calcular(retorno, activos, pd.Series({"X": 1.0}), 300, factores)
    assert res.beta_mercado == pytest.approx(1.3, abs=0.05)
    assert res.r2 > 0.95


def test_atribucion_de_riesgo_suma_uno():
    rng = np.random.default_rng(1)
    activos = pd.DataFrame(rng.normal(0, 0.01, (300, 4)), columns=list("ABCD"))
    pesos = pd.Series({"A": 0.4, "B": 0.3, "C": 0.2, "D": 0.1})
    retorno = _serie(activos.to_numpy() @ pesos.reindex(activos.columns).to_numpy())
    res = factor_exposure.calcular(retorno, activos, pesos, 300, None)
    assert pytest.approx(sum(res.contribucion_riesgo.values()), abs=1e-6) == 1.0
    assert res.beta_mercado is None       # sin factores, no hay beta
    assert res.confianza.calculable        # pero la atribucion si se calcula


# ----------------------------- Dim 4: shocks -----------------------------

def test_crisis_fuera_de_rango_es_sin_dato():
    # Historia 2023: no cubre 2008/2020/2019 -> todas "sin dato".
    rng = np.random.default_rng(2)
    r = _serie(rng.normal(0, 0.01, 300), inicio="2023-01-02")
    res = shock_resistance.calcular(r, 300, beta_mercado=1.0)
    assert all(v.startswith("sin dato") for v in res.crisis_historicas.values())


def test_crisis_dentro_de_rango_se_calcula():
    # Historia que cubre la ventana COVID (2020-02-19 a 2020-04-30).
    r = _serie([0.0] * 400, inicio="2020-01-01")
    res = shock_resistance.calcular(r, 400, beta_mercado=1.0)
    assert not res.crisis_historicas["2020 (COVID)"].startswith("sin dato")


def test_escenario_de_mercado_usa_la_beta():
    r = _serie(np.zeros(300))
    res = shock_resistance.calcular(r, 300, beta_mercado=1.5)
    # Mercado -20% con beta 1.5 -> impacto -30%.
    assert res.escenarios_mercado["Mercado -20%"] == pytest.approx(-0.30, abs=1e-9)


def test_peor_ventana_detecta_la_caida():
    datos = [0.0] * 100 + [-0.05] * 5 + [0.0] * 100   # racha de 5 dias de -5%
    res = shock_resistance.calcular(_serie(datos), 205)
    # Peor 5 dias ~ (0.95^5 - 1) = -22.6%.
    assert res.peor_5d == pytest.approx(1 - 0.95 ** 5, abs=1e-6)


# ----------------------------- Dim 7: riesgo cambiario -----------------------------

def test_exposicion_por_moneda_convierte_a_base():
    cartera = Cartera(
        posiciones=(Posicion("US", 1.0, "USD"), Posicion("CL", 950.0, "CLP")),
        moneda_base="CLP",
    )
    exp = exposicion_por_moneda(cartera, {"USD": 950.0})
    assert exp["USD"] == pytest.approx(0.5, abs=1e-9)
    assert exp["CLP"] == pytest.approx(0.5, abs=1e-9)


def test_riesgo_cambiario_marca_exposicion_no_base():
    exp = pd.Series({"CLP": 0.4, "USD": 0.6})
    res = currency_risk.calcular(exp, "CLP")
    assert res.exposicion_no_base == pytest.approx(0.6)
    assert res.banda == "alto"
    assert res.score_0_100 == pytest.approx(60.0)


def test_riesgo_cambiario_todo_en_base_es_bajo():
    exp = pd.Series({"CLP": 1.0})
    res = currency_risk.calcular(exp, "CLP")
    assert res.exposicion_no_base == pytest.approx(0.0)
    assert res.banda == "bajo"


def test_descomposicion_fx_cuando_hay_series():
    rng = np.random.default_rng(3)
    fx = rng.normal(0, 0.008, 200)
    local = rng.normal(0, 0.006, 200)
    base = local + fx                       # retorno base = local + fx
    exp = pd.Series({"CLP": 0.3, "USD": 0.7})
    res = currency_risk.calcular(
        exp, "CLP",
        componente_fx=pd.Series(fx), retorno_base=pd.Series(base),
    )
    assert res.contribucion_fx_a_varianza is not None
    assert 0.0 < res.contribucion_fx_a_varianza < 1.0


# ----------------------------- Cableado FX (series -> eje 7) -----------------------------

def test_cargar_fx_series(tmp_path):
    from radar_cartera.data import cargar_fx_series
    csv = tmp_path / "fx.csv"
    csv.write_text("fecha,USD\n2023-01-02,900\n2023-01-03,910\n2023-01-04,905\n")
    series = cargar_fx_series(str(csv))
    assert "USD" in series and len(series["USD"]) == 3
    assert series["USD"].iloc[1] == 910


def test_componente_fx_pondera_por_exposicion():
    from radar_cartera.data import componente_fx_cartera
    idx = pd.bdate_range("2023-01-02", periods=4)
    usd = pd.Series([900.0, 918.0, 909.0, 909.0], index=idx)   # +2%, -1%, 0%
    exp = pd.Series({"CLP": 0.4, "USD": 0.6})
    comp = componente_fx_cartera(exp, {"USD": usd}, "CLP", idx)
    # dia 2: 0.6 * (+2%) = 0.012 ; dia 1 no tiene retorno FX -> 0
    assert comp.iloc[0] == pytest.approx(0.0)
    assert comp.iloc[1] == pytest.approx(0.6 * 0.02, abs=1e-9)


def test_fx_correlacionado_suma_a_la_varianza():
    # Si el FX ES parte del retorno base, su contribucion a la varianza es positiva.
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2023-01-02", periods=300)
    fx = pd.Series(rng.normal(0, 0.01, 300), index=idx)
    base = pd.Series(rng.normal(0, 0.006, 300), index=idx) + fx   # base incluye el FX
    res = currency_risk.calcular(pd.Series({"CLP": 0.5, "USD": 0.5}), "CLP",
                                 componente_fx=fx, retorno_base=base)
    assert res.contribucion_fx_a_varianza > 0.1
