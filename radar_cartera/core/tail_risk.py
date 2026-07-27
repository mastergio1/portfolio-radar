"""Dimension 3 — Riesgo de cola. Pregunta: que tan mal puede ir.

Tecnicas: volatilidad anualizada, VaR (historico + Monte Carlo + parametrico),
CVaR / Expected Shortfall, EWMA. Datos minimos: series de retornos (de la cartera).

Todo determinista (numpy/scipy). El Monte Carlo usa semilla fija. La fragilidad la
calcula el nucleo: se marca cuando hay pocas observaciones, cuando los tres VaR
divergen (senal de colas gordas o de datos escasos) o cuando el intervalo de
confianza por bootstrap del VaR historico es ancho (spec v2, cambio A).

Convencion: VaR y CVaR se expresan como perdida POSITIVA en fraccion. VaR95 = 0.02
significa "en el peor 5% de los dias, la perdida es de al menos 2%".
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from radar_cartera.core.fragility import Confianza, combinar, evaluar_por_observaciones

DIAS_ANIO = 252
LAMBDA_EWMA = 0.94          # RiskMetrics
SEMILLA_MC = 12345
N_SIM_MC = 50_000
N_BOOTSTRAP = 2_000

# Umbrales de fragilidad del contrato (spec 4bis).
DIVERGENCIA_VAR_REL = 0.35   # dispersion relativa entre los 3 VaR que dispara alerta
ANCHO_IC_REL = 0.50          # ancho del IC bootstrap relativo al VaR que dispara alerta


@dataclass(frozen=True)
class ResultadoRiesgoCola:
    confianza_nivel: float             # p. ej. 0.95
    vol_anualizada: float | None
    vol_ewma_anualizada: float | None
    var_historico: float | None
    var_parametrico: float | None
    var_montecarlo: float | None
    cvar_historico: float | None       # Expected Shortfall
    var_ic_bootstrap: tuple[float, float] | None
    score_0_100: float | None
    banda: str
    confianza: Confianza
    frase: str


def _banda(vol_anual: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad.
    if vol_anual < 0.10:
        return "bajo"
    if vol_anual < 0.25:
        return "medio"
    return "alto"


def _var_historico(r: np.ndarray, conf: float) -> float:
    return float(-np.quantile(r, 1.0 - conf))


def _cvar_historico(r: np.ndarray, conf: float) -> float:
    umbral = np.quantile(r, 1.0 - conf)
    cola = r[r <= umbral]
    if cola.size == 0:
        return float(-umbral)
    return float(-cola.mean())


def _var_parametrico(mu: float, sigma: float, conf: float) -> float:
    z = stats.norm.ppf(1.0 - conf)     # negativo
    return float(-(mu + z * sigma))


def _var_montecarlo(r: np.ndarray, conf: float) -> float:
    """Monte Carlo con Student-t ajustada por curtosis: capta colas gordas y por eso
    es una lente distinta del VaR parametrico gaussiano."""
    mu = float(r.mean())
    sigma = float(r.std(ddof=1))
    exceso_curtosis = float(stats.kurtosis(r, fisher=True, bias=False))
    rng = np.random.default_rng(SEMILLA_MC)
    if exceso_curtosis > 0.1:
        # df a partir del exceso de curtosis de la t: k = 6/(df-4) -> df = 6/k + 4.
        df = min(max(6.0 / exceso_curtosis + 4.0, 5.0), 100.0)
        escala = sigma * np.sqrt((df - 2.0) / df)
        sim = stats.t.rvs(df, loc=mu, scale=escala, size=N_SIM_MC, random_state=rng)
    else:
        sim = rng.normal(mu, sigma, N_SIM_MC)
    return float(-np.quantile(sim, 1.0 - conf))


def _ic_bootstrap_var(r: np.ndarray, conf: float) -> tuple[float, float]:
    rng = np.random.default_rng(SEMILLA_MC + 1)
    n = r.size
    idx = rng.integers(0, n, size=(N_BOOTSTRAP, n))
    muestras = r[idx]
    vars_ = -np.quantile(muestras, 1.0 - conf, axis=1)
    return float(np.quantile(vars_, 0.05)), float(np.quantile(vars_, 0.95))


def _ewma_vol(r: np.ndarray) -> float:
    var = float(np.var(r, ddof=1))
    for x in r:
        var = (1.0 - LAMBDA_EWMA) * x * x + LAMBDA_EWMA * var
    return float(np.sqrt(var))


def calcular(retorno_cartera: pd.Series, n_obs: int, confianza_nivel: float = 0.95) -> ResultadoRiesgoCola:
    conf_obs = evaluar_por_observaciones(n_obs)
    if not conf_obs.calculable:
        return ResultadoRiesgoCola(
            confianza_nivel, None, None, None, None, None, None, None, None,
            conf_obs.etiqueta, conf_obs,
            "Riesgo de cola: sin dato suficiente. " + " ".join(conf_obs.motivos),
        )

    r = retorno_cartera.to_numpy(dtype=float)
    mu = float(r.mean())
    sigma = float(r.std(ddof=1))

    vol_anual = sigma * np.sqrt(DIAS_ANIO)
    vol_ewma_anual = _ewma_vol(r) * np.sqrt(DIAS_ANIO)

    var_h = _var_historico(r, confianza_nivel)
    var_p = _var_parametrico(mu, sigma, confianza_nivel)
    var_mc = _var_montecarlo(r, confianza_nivel)
    cvar_h = _cvar_historico(r, confianza_nivel)
    ic = _ic_bootstrap_var(r, confianza_nivel)

    # --- Fragilidad calculada por el nucleo ---
    motivos_extra: list[str] = []
    vars3 = np.array([var_h, var_p, var_mc])
    media_var = float(np.mean(np.abs(vars3)))
    dispersion_rel = float((vars3.max() - vars3.min()) / media_var) if media_var > 0 else 0.0
    if dispersion_rel > DIVERGENCIA_VAR_REL:
        motivos_extra.append(
            f"los tres VaR divergen {dispersion_rel*100:.0f}% entre si "
            f"(historico {var_h*100:.2f}%, parametrico {var_p*100:.2f}%, "
            f"MonteCarlo {var_mc*100:.2f}%): senal de colas gordas o pocos datos."
        )
    ancho_ic_rel = float((ic[1] - ic[0]) / var_h) if var_h > 0 else 0.0
    if ancho_ic_rel > ANCHO_IC_REL:
        motivos_extra.append(
            f"el intervalo de confianza del VaR historico es ancho "
            f"(±{(ic[1]-ic[0])/2*100:.2f}%, {ancho_ic_rel*100:.0f}% del VaR): estimacion inestable."
        )
    conf_tail = Confianza(
        fragil=bool(motivos_extra),
        calculable=True,
        motivos=tuple(motivos_extra),
    )
    confianza = combinar(conf_obs, conf_tail)

    # Score/banda a partir de la volatilidad anualizada (robusta). Satura en 40%.
    score = float(min(100.0, vol_anual / 0.40 * 100.0))
    banda = _banda(vol_anual)

    frase = (
        f"Riesgo de cola {banda}: volatilidad anualizada {vol_anual*100:.1f}% "
        f"(EWMA reciente {vol_ewma_anual*100:.1f}%). En el peor {(1-confianza_nivel)*100:.0f}% "
        f"de los dias, la perdida diaria ronda o supera el {var_h*100:.2f}% (VaR historico); "
        f"cuando eso ocurre, la perdida media es {cvar_h*100:.2f}% (CVaR)."
    )
    if confianza.fragil and confianza.motivos:
        frase += " [baja confianza: " + " ".join(confianza.motivos) + "]"

    return ResultadoRiesgoCola(
        confianza_nivel=confianza_nivel,
        vol_anualizada=vol_anual,
        vol_ewma_anualizada=vol_ewma_anual,
        var_historico=var_h,
        var_parametrico=var_p,
        var_montecarlo=var_mc,
        cvar_historico=cvar_h,
        var_ic_bootstrap=ic,
        score_0_100=score,
        banda=banda,
        confianza=confianza,
        frase=frase,
    )
