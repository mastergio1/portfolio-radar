"""Dimension 6 — Exposicion a factores. Pregunta: a que se le esta apostando en realidad.

Tecnicas: CAPM (beta, alpha, R^2 a un factor de mercado), atribucion de riesgo
(component contribution to risk), tracking error. Datos: retornos de la cartera y,
opcional, series de factores.

Honestidad de datos: la atribucion de riesgo se calcula solo con los retornos por
activo y los pesos (siempre disponible con precios). La beta/alpha/R^2 y el tracking
error necesitan una serie de factores; si falta, esa parte se declara "sin dato" y
la dimension igual reporta la atribucion de riesgo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from radar_cartera.core.fragility import Confianza, combinar, evaluar_por_observaciones

DIAS_ANIO = 252


@dataclass(frozen=True)
class ResultadoFactores:
    # Atribucion de riesgo (siempre que haya retornos por activo):
    contribucion_riesgo: dict[str, float] = field(default_factory=dict)  # % de la vol
    top_contribuyente: str | None = None
    top_contribucion_pct: float | None = None
    # CAPM / factores (si hay serie de factores):
    beta_mercado: float | None = None
    alpha_anual: float | None = None
    r2: float | None = None
    betas_multifactor: dict[str, float] = field(default_factory=dict)
    tracking_error_anual: float | None = None
    score_0_100: float | None = None
    banda: str = "sin dato"
    confianza: Confianza | None = None
    frase: str = ""


def _banda(score: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad.
    if score < 40:
        return "bajo"
    if score < 70:
        return "medio"
    return "alto"


def _atribucion_riesgo(retornos_activos: pd.DataFrame, pesos: pd.Series) -> tuple[dict[str, float], float]:
    """Component Contribution to Risk: cuanto de la volatilidad total aporta cada
    activo. Puede diferir del peso: un activo chico pero volatil/correlacionado
    puede dominar el riesgo."""
    cols = list(retornos_activos.columns)
    w = pesos.reindex(cols).fillna(0.0).to_numpy()
    w = w / w.sum()
    cov = retornos_activos.cov().to_numpy()
    var_p = float(w @ cov @ w)
    if var_p <= 0:
        return {c: 0.0 for c in cols}, 0.0
    sigma_p = np.sqrt(var_p)
    ccr = w * (cov @ w) / sigma_p          # contribucion absoluta, suma sigma_p
    pct = ccr / sigma_p                     # fraccion del riesgo total, suma 1
    return {c: float(p) for c, p in zip(cols, pct)}, float(sigma_p)


def _regresion(y: np.ndarray, factores: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Regresion por minimos cuadrados con intercepto. Devuelve (coefs, alpha, R^2)."""
    n = y.size
    X = np.column_stack([np.ones(n), factores])
    coefs, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    residual = y - X @ coefs
    ss_res = float(residual @ residual)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    alpha = float(coefs[0])
    return coefs[1:], alpha, r2


def calcular(
    retorno_cartera: pd.Series,
    retornos_activos: pd.DataFrame,
    pesos: pd.Series,
    n_obs: int,
    factores: pd.DataFrame | None = None,
) -> ResultadoFactores:
    conf_obs = evaluar_por_observaciones(n_obs)
    if not conf_obs.calculable:
        return ResultadoFactores(
            confianza=conf_obs, banda=conf_obs.etiqueta,
            frase="Exposicion a factores: sin dato suficiente. " + " ".join(conf_obs.motivos),
        )

    contrib, _ = _atribucion_riesgo(retornos_activos, pesos)
    top = max(contrib, key=contrib.get) if contrib else None
    top_pct = contrib[top] if top else None

    beta_mkt = alpha_anual = r2 = tracking = None
    betas_multi: dict[str, float] = {}
    motivos: list[str] = []

    if factores is not None and not factores.empty:
        comun = retorno_cartera.index.intersection(factores.index)
        if len(comun) >= 30:
            y = retorno_cartera.reindex(comun).to_numpy(dtype=float)
            F = factores.reindex(comun)
            coefs, alpha, r2 = _regresion(y, F.to_numpy(dtype=float))
            betas_multi = {c: float(b) for c, b in zip(F.columns, coefs)}
            # Se toma la primera columna como "mercado" para CAPM y tracking error.
            col_mkt = F.columns[0]
            beta_mkt = betas_multi[col_mkt]
            alpha_anual = alpha * DIAS_ANIO
            tracking = float((y - F[col_mkt].to_numpy()).std(ddof=1) * np.sqrt(DIAS_ANIO))
        else:
            motivos.append("los factores comparten muy pocas fechas con la cartera (<30).")
    else:
        motivos.append("no se entrego serie de factores; beta/alpha/R^2 no se calculan.")

    # Score: si hay R^2 al mercado, mide cuanto del movimiento es una sola apuesta
    # sistematica. Si no, usa la concentracion del riesgo (HHI de las contribuciones).
    if r2 is not None:
        score = float(min(100.0, max(0.0, r2 * 100.0)))
    else:
        hhi_riesgo = float(sum(v * v for v in contrib.values())) if contrib else 1.0
        score = float(min(100.0, hhi_riesgo * 100.0))
    banda = _banda(score)

    conf_factores = Confianza(fragil=bool(motivos), calculable=True, motivos=tuple(motivos))
    confianza = combinar(conf_obs, conf_factores)

    partes = []
    if beta_mkt is not None:
        partes.append(
            f"beta al mercado {beta_mkt:.2f} (R^2 {r2*100:.0f}%: el mercado explica esa "
            f"parte del movimiento), alpha anual {alpha_anual*100:+.1f}%"
        )
    if top is not None:
        partes.append(
            f"'{top}' aporta {top_pct*100:.0f}% del riesgo total (atribucion por "
            f"contribucion de componentes)"
        )
    frase = f"Exposicion a factores {banda}: " + "; ".join(partes) + "."
    if confianza.fragil and confianza.motivos:
        frase += " [baja confianza: " + " ".join(confianza.motivos) + "]"

    return ResultadoFactores(
        contribucion_riesgo=contrib,
        top_contribuyente=top,
        top_contribucion_pct=top_pct,
        beta_mercado=beta_mkt,
        alpha_anual=alpha_anual,
        r2=r2,
        betas_multifactor=betas_multi,
        tracking_error_anual=tracking,
        score_0_100=score,
        banda=banda,
        confianza=confianza,
        frase=frase,
    )
