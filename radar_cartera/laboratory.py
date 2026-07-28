"""Fase 6 — El Laboratorio (Zona B). Optimizacion EDUCATIVA.

REGLAS OBLIGATORIAS (spec seccion 5):
- Etiqueta permanente: "Simulacion educativa. No es una recomendacion de inversion."
- Nunca se presenta un portafolio "optimo" como instruccion: se muestra como un
  "¿que pasaria si...?" para entender conceptos.
- Shrinkage de Ledoit-Wolf OBLIGATORIO en la covarianza. Sin shrinkage no se optimiza
  (la covarianza muestral es inestable y produce "optimos" absurdos).
- Cada resultado muestra su FRAGILIDAD: cuanto cambia la "solucion optima" ante
  pequenas variaciones en los inputs. La inestabilidad es parte del mensaje.
- Excluidos y documentados: Kelly Criterion (revienta cuentas retail) y ML/redes
  neuronales (sobreajustan en carteras chicas; "quant scam").

GATE LEGAL (v2): esta zona es opt-in y NO forma parte del diagnostico por defecto.
Antes de exponerla en produccion se debe estresar la linea diagnostico/consejo con
un abogado. Es un gate, no un tramite.

Determinista (numpy/scipy). Ningun numero lo produce un LLM.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize

DIAS_ANIO = 252

AVISO_LAB = "Simulacion educativa. No es una recomendacion de inversion."

EXCLUIDOS_ZONA_PELIGRO = {
    "Kelly Criterion": "agresivo; mal aplicado revienta cuentas retail. Excluido a proposito.",
    "ML / redes neuronales": "sobreajustan en carteras chicas; es donde vive el 'quant scam'. Excluido.",
}


class SinShrinkage(Exception):
    """Se levanta si no se puede aplicar Ledoit-Wolf: sin shrinkage no se optimiza."""


# --------------------------- Ledoit-Wolf (obligatorio) ---------------------------

def covarianza_ledoit_wolf(retornos: pd.DataFrame) -> tuple[np.ndarray, float]:
    """Covarianza con shrinkage de Ledoit-Wolf hacia correlacion constante (2004).

    Devuelve (matriz de covarianza diaria encogida, intensidad de shrinkage en [0,1]).
    La covarianza muestral es inestable; el shrinkage la estabiliza. Obligatorio.
    """
    X = np.asarray(retornos, dtype=float)
    T, N = X.shape
    if N < 2:
        raise SinShrinkage("Se necesitan al menos 2 instrumentos para optimizar.")
    if T < N + 2:
        raise SinShrinkage(
            f"Muy pocas observaciones ({T}) para {N} instrumentos: la covarianza es "
            "singular. Sin shrinkage estable, no se optimiza."
        )

    x = X - X.mean(axis=0)
    S = (x.T @ x) / T                          # covarianza muestral (convencion 1/T)
    var = np.diag(S).reshape(-1, 1)
    sqrtvar = np.sqrt(var)
    # Objetivo F: correlacion constante.
    corr = S / (sqrtvar @ sqrtvar.T)
    r_bar = (np.sum(corr) - N) / (N * (N - 1))
    F = r_bar * (sqrtvar @ sqrtvar.T)
    np.fill_diagonal(F, var.flatten())

    # pi: varianza asintotica de la covarianza muestral.
    y = x ** 2
    phi_mat = (y.T @ y) / T - S ** 2
    pi = phi_mat.sum()

    # rho: covarianza asintotica entre objetivo y muestral.
    theta_mat = ((x ** 3).T @ x) / T - var * S
    np.fill_diagonal(theta_mat, 0.0)
    rho = np.diag(phi_mat).sum() + r_bar * np.sum((1.0 / sqrtvar) @ sqrtvar.T * theta_mat)

    # gamma: desajuste del objetivo.
    gamma = np.sum((F - S) ** 2)

    delta = 0.0 if gamma == 0 else max(0.0, min(1.0, (pi - rho) / gamma / T))
    shrunk = delta * F + (1.0 - delta) * S
    return shrunk, float(delta)


# --------------------------- Metricas y optimizadores ---------------------------

def _metricas(w: np.ndarray, mu: np.ndarray, cov: np.ndarray, rf: float = 0.0) -> dict:
    ret_d = float(w @ mu)
    vol_d = float(np.sqrt(max(w @ cov @ w, 0.0)))
    ret_a = ret_d * DIAS_ANIO
    vol_a = vol_d * np.sqrt(DIAS_ANIO)
    sharpe = (ret_a - rf) / vol_a if vol_a > 0 else 0.0
    return {"retorno_anual": ret_a, "vol_anual": vol_a, "sharpe": sharpe}


def _restr_suma_uno(N: int):
    return {"type": "eq", "fun": lambda w: w.sum() - 1.0}


def minima_varianza(cov: np.ndarray) -> np.ndarray:
    N = len(cov)
    res = minimize(lambda w: w @ cov @ w, np.full(N, 1.0 / N), method="SLSQP",
                   bounds=[(0.0, 1.0)] * N, constraints=[_restr_suma_uno(N)])
    return res.x / res.x.sum()


def maxima_sharpe(mu: np.ndarray, cov: np.ndarray, rf: float = 0.0) -> np.ndarray:
    N = len(mu)

    def neg_sharpe(w):
        v = np.sqrt(max(w @ cov @ w, 1e-18))
        return -((w @ mu) - rf / DIAS_ANIO) / v

    res = minimize(neg_sharpe, np.full(N, 1.0 / N), method="SLSQP",
                   bounds=[(0.0, 1.0)] * N, constraints=[_restr_suma_uno(N)])
    return res.x / res.x.sum()


def risk_budgeting(cov: np.ndarray, presupuestos: np.ndarray | None = None) -> np.ndarray:
    """Reparte el riesgo segun 'presupuestos' (por defecto, iguales = risk parity)."""
    N = len(cov)
    b = np.full(N, 1.0 / N) if presupuestos is None else np.asarray(presupuestos, float)
    b = b / b.sum()

    def obj(w):
        s = max(w @ cov @ w, 1e-18)
        rc = w * (cov @ w) / np.sqrt(s)
        rc = rc / rc.sum()
        return np.sum((rc - b) ** 2)

    res = minimize(obj, np.full(N, 1.0 / N), method="SLSQP",
                   bounds=[(1e-6, 1.0)] * N, constraints=[_restr_suma_uno(N)])
    return res.x / res.x.sum()


def frontera_eficiente(mu: np.ndarray, cov: np.ndarray, n: int = 25) -> list[tuple[float, float]]:
    """Puntos (vol_anual, retorno_anual) de la frontera eficiente de Markowitz."""
    N = len(mu)
    pts: list[tuple[float, float]] = []
    for objetivo in np.linspace(float(mu.min()), float(mu.max()), n):
        cons = [_restr_suma_uno(N), {"type": "eq", "fun": lambda w, o=objetivo: w @ mu - o}]
        res = minimize(lambda w: w @ cov @ w, np.full(N, 1.0 / N), method="SLSQP",
                       bounds=[(0.0, 1.0)] * N, constraints=cons)
        if res.success:
            m = _metricas(res.x, mu, cov)
            pts.append((m["vol_anual"], m["retorno_anual"]))
    return pts


def retornos_implicitos_bl(cov: np.ndarray, w_mercado: np.ndarray, aversion: float = 2.5) -> np.ndarray:
    """Black-Litterman (paso base): retornos de equilibrio que implican los pesos de
    mercado por optimizacion inversa. Sin 'views', es la referencia neutral."""
    return aversion * cov @ np.asarray(w_mercado, float)


# --------------------------- Fragilidad de la solucion ---------------------------

SEMILLA = 424242


def fragilidad_optimo(retornos: pd.DataFrame, optimizador, pesos_base: np.ndarray,
                      n_sim: int = 200) -> dict:
    """Reconstruye la 'solucion optima' sobre remuestreos (bootstrap) de la historia
    y mide cuanto se mueve. Turnover alto = solucion inestable = poco fiable.
    """
    X = np.asarray(retornos, dtype=float)
    T = X.shape[0]
    rng = np.random.default_rng(SEMILLA)
    pesos_sim = []
    for _ in range(n_sim):
        idx = rng.integers(0, T, size=T)
        try:
            w = optimizador(pd.DataFrame(X[idx], columns=retornos.columns))
        except SinShrinkage:
            continue
        pesos_sim.append(w)
    if not pesos_sim:
        return {"turnover_medio": None, "peso_max_rango": None, "n_sim": 0}
    P = np.array(pesos_sim)
    turnover = float(np.mean(0.5 * np.abs(P - pesos_base).sum(axis=1)))  # fraccion que cambia
    rango = float(np.max(P.max(axis=0) - P.min(axis=0)))
    return {"turnover_medio": turnover, "peso_max_rango": rango, "n_sim": len(pesos_sim)}


# --------------------------- Orquestador ---------------------------

@dataclass(frozen=True)
class ResultadoOptimo:
    nombre: str
    pesos: dict[str, float]
    retorno_anual: float
    vol_anual: float
    sharpe: float
    turnover_medio: float | None
    frase: str
    aviso: str = AVISO_LAB


@dataclass(frozen=True)
class ResultadoLaboratorio:
    shrink_intensidad: float
    optimos: tuple[ResultadoOptimo, ...] = field(default_factory=tuple)
    frontera: tuple[tuple[float, float], ...] = field(default_factory=tuple)
    instrumentos: tuple[str, ...] = field(default_factory=tuple)
    excluidos: dict[str, str] = field(default_factory=lambda: dict(EXCLUIDOS_ZONA_PELIGRO))
    aviso: str = AVISO_LAB


def laboratorio(retornos: pd.DataFrame, rf_anual: float = 0.0, n_sim_fragilidad: int = 200) -> ResultadoLaboratorio:
    """Corre la Zona B con Ledoit-Wolf obligatorio. Lanza SinShrinkage si no se puede."""
    cov, delta = covarianza_ledoit_wolf(retornos)     # obligatorio: si falla, no hay optimizacion
    mu = np.asarray(retornos.mean(axis=0), dtype=float)
    cols = list(retornos.columns)

    def opt_gmv(r):
        c, _ = covarianza_ledoit_wolf(r)
        return minima_varianza(c)

    def opt_sharpe(r):
        c, _ = covarianza_ledoit_wolf(r)
        return maxima_sharpe(np.asarray(r.mean(axis=0)), c, rf_anual)

    def opt_rp(r):
        c, _ = covarianza_ledoit_wolf(r)
        return risk_budgeting(c)

    definiciones = [
        ("Minima varianza (GMV)", opt_gmv, minima_varianza(cov)),
        ("Maxima Sharpe (tangente)", opt_sharpe, maxima_sharpe(mu, cov, rf_anual)),
        ("Risk parity (riesgo repartido)", opt_rp, risk_budgeting(cov)),
    ]

    optimos = []
    for nombre, optimizador, w in definiciones:
        m = _metricas(w, mu, cov, rf_anual)
        frag = fragilidad_optimo(retornos, optimizador, w, n_sim=n_sim_fragilidad)
        turnover = frag["turnover_medio"]
        pesos = {c: float(round(wi, 4)) for c, wi in zip(cols, w)}
        top = max(pesos, key=pesos.get)
        frase = (
            f"{nombre}: retorno {m['retorno_anual']*100:.1f}%/año, vol {m['vol_anual']*100:.1f}%, "
            f"Sharpe {m['sharpe']:.2f}. Mayor peso en '{top}' ({pesos[top]*100:.0f}%)."
        )
        if turnover is not None:
            frase += (f" FRAGILIDAD: ante pequenos cambios en los datos, ~{turnover*100:.0f}% "
                      f"de la cartera 'optima' se reordena. {'Poco fiable.' if turnover > 0.25 else 'Relativamente estable.'}")
        frase += f" [{AVISO_LAB}]"
        optimos.append(ResultadoOptimo(
            nombre=nombre, pesos=pesos, retorno_anual=m["retorno_anual"],
            vol_anual=m["vol_anual"], sharpe=m["sharpe"], turnover_medio=turnover, frase=frase,
        ))

    frontera = tuple(frontera_eficiente(mu, cov))
    return ResultadoLaboratorio(
        shrink_intensidad=delta, optimos=tuple(optimos), frontera=frontera,
        instrumentos=tuple(cols),
    )
