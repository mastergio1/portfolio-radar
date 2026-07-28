"""Pruebas de la Fase 6: El Laboratorio (Zona B) — optimizacion educativa."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from radar_cartera import laboratory as lab


def _retornos(n=400, k=5, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    mercado = rng.normal(0.0003, 0.01, n)
    betas = np.array([0.4, 0.6, -0.2, 0.5, 0.1])[:k]
    idio = rng.normal(0, 0.008, (n, k))
    datos = mercado[:, None] * betas[None, :] + idio
    return pd.DataFrame(datos, columns=[f"A{i}" for i in range(k)])


# ----------------------------- Ledoit-Wolf (obligatorio) -----------------------------

def test_shrinkage_intensidad_en_rango_y_matriz_valida():
    cov, delta = lab.covarianza_ledoit_wolf(_retornos())
    assert 0.0 <= delta <= 1.0
    assert np.allclose(cov, cov.T)                       # simetrica
    assert np.all(np.linalg.eigvalsh(cov) > -1e-12)      # PSD


def test_sin_shrinkage_no_se_optimiza_un_solo_activo():
    with pytest.raises(lab.SinShrinkage):
        lab.covarianza_ledoit_wolf(_retornos(k=1))


def test_sin_shrinkage_pocas_observaciones():
    with pytest.raises(lab.SinShrinkage):
        lab.covarianza_ledoit_wolf(_retornos(n=4, k=5))


# ----------------------------- Optimizadores -----------------------------

def test_gmv_tiene_menos_varianza_que_equiponderado():
    ret = _retornos()
    cov, _ = lab.covarianza_ledoit_wolf(ret)
    w_gmv = lab.minima_varianza(cov)
    w_eq = np.full(len(cov), 1.0 / len(cov))
    assert w_gmv @ cov @ w_gmv <= w_eq @ cov @ w_eq + 1e-12
    assert pytest.approx(w_gmv.sum()) == 1.0
    assert (w_gmv >= -1e-9).all()                        # long-only


def test_max_sharpe_mejora_el_sharpe_in_sample():
    ret = _retornos()
    cov, _ = lab.covarianza_ledoit_wolf(ret)
    mu = ret.mean(axis=0).to_numpy()
    w_ms = lab.maxima_sharpe(mu, cov)
    w_eq = np.full(len(mu), 1.0 / len(mu))
    s_ms = lab._metricas(w_ms, mu, cov)["sharpe"]
    s_eq = lab._metricas(w_eq, mu, cov)["sharpe"]
    assert s_ms >= s_eq - 1e-6


def test_risk_parity_reparte_el_riesgo():
    ret = _retornos()
    cov, _ = lab.covarianza_ledoit_wolf(ret)
    w = lab.risk_budgeting(cov)
    s = float(w @ cov @ w)
    rc = w * (cov @ w) / np.sqrt(s)
    rc = rc / rc.sum()
    # Contribuciones de riesgo aproximadamente iguales (1/k cada una).
    assert np.allclose(rc, 1.0 / len(cov), atol=0.05)


def test_frontera_tiene_puntos():
    ret = _retornos()
    cov, _ = lab.covarianza_ledoit_wolf(ret)
    pts = lab.frontera_eficiente(ret.mean(axis=0).to_numpy(), cov, n=15)
    assert len(pts) >= 10
    assert all(v > 0 for v, _ in pts)                    # volatilidades positivas


# ----------------------------- Fragilidad y orquestador -----------------------------

def test_fragilidad_turnover_en_rango():
    ret = _retornos()
    cov, _ = lab.covarianza_ledoit_wolf(ret)
    w = lab.minima_varianza(cov)
    frag = lab.fragilidad_optimo(ret, lambda r: lab.minima_varianza(lab.covarianza_ledoit_wolf(r)[0]), w, n_sim=40)
    assert 0.0 <= frag["turnover_medio"] <= 1.0
    assert frag["n_sim"] > 0


def test_laboratorio_lleva_aviso_y_excluidos():
    res = lab.laboratorio(_retornos(), n_sim_fragilidad=30)
    assert res.aviso == lab.AVISO_LAB
    assert "Kelly Criterion" in res.excluidos
    assert "ML / redes neuronales" in res.excluidos
    for o in res.optimos:
        assert lab.AVISO_LAB in o.frase                  # etiqueta en cada resultado
        assert not any(p in o.frase.lower() for p in ("deberias comprar", "recomiendo"))


def test_laboratorio_falla_sin_dos_instrumentos():
    with pytest.raises(lab.SinShrinkage):
        lab.laboratorio(_retornos(k=1))
