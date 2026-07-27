"""Dimension 5 — Riesgo de secuencia. Pregunta: el camino arruina aunque el final sea bueno.

Tecnicas: maximo drawdown, duracion del drawdown, sequence-of-returns risk (SOLO si
hay flujos), Monte Carlo de trayectorias. Datos minimos: series de retornos (+ flujos).

Cambio v2 (G): sin aportes/retiros, el orden de los retornos NO cambia el valor final;
el "sequence risk" propiamente tal requiere flujos. Sin flujos, esta dimension se
reduce a max drawdown y se dice explicitamente. Con un retiro periodico, el nucleo
demuestra el efecto reordenando la MISMA muestra de retornos: la dispersion del
resultado terminal (y la probabilidad de ruina) es el riesgo de secuencia.

Todo determinista: el Monte Carlo usa semilla fija.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from radar_cartera.core.fragility import Confianza, combinar, evaluar_por_observaciones

DIAS_MES = 21
SEMILLA_MC = 24680
N_SIM_SECUENCIA = 5_000


@dataclass(frozen=True)
class ResultadoRiesgoSecuencia:
    max_drawdown: float | None            # magnitud positiva de la mayor caida
    duracion_max_drawdown: int | None     # dias bajo el agua mas largos
    drawdown_actual: float | None
    con_flujos: bool
    # Campos de sequence-of-returns risk (solo si con_flujos):
    prob_ruina: float | None
    terminal_p5: float | None
    terminal_p50: float | None
    terminal_p95: float | None
    dispersion_secuencia: float | None    # (p95-p5)/p50 del terminal por reordenamiento
    score_0_100: float | None
    banda: str
    confianza: Confianza
    frase: str


def _banda(maxdd: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad.
    if maxdd < 0.15:
        return "bajo"
    if maxdd < 0.35:
        return "medio"
    return "alto"


def _drawdown(riqueza: np.ndarray) -> tuple[float, int, float]:
    """Devuelve (max_drawdown positivo, duracion maxima bajo el agua, drawdown actual)."""
    pico = np.maximum.accumulate(riqueza)
    dd = riqueza / pico - 1.0
    max_dd = float(-dd.min())
    drawdown_actual = float(-dd[-1])

    # Duracion maxima bajo el agua: racha mas larga con riqueza < pico previo.
    bajo_agua = riqueza < pico
    dur_max = dur = 0
    for b in bajo_agua:
        dur = dur + 1 if b else 0
        dur_max = max(dur_max, dur)
    return max_dd, int(dur_max), drawdown_actual


def _simular_secuencia_con_flujos(
    r: np.ndarray, capital: float, retiro_mensual: float
) -> dict[str, float]:
    """Reordena la MISMA muestra de retornos muchas veces, aplicando el retiro cada
    mes. Sin flujos todos los ordenes dan el mismo terminal; con flujos, la dispersion
    del terminal ES el riesgo de secuencia."""
    rng = np.random.default_rng(SEMILLA_MC)
    n = r.size
    terminales = np.empty(N_SIM_SECUENCIA)
    ruinas = 0
    for s in range(N_SIM_SECUENCIA):
        orden = rng.permutation(n)
        w = capital
        arruinado = False
        for i, t in enumerate(orden):
            w *= (1.0 + r[t])
            if (i + 1) % DIAS_MES == 0:
                w -= retiro_mensual
            if w <= 0:
                arruinado = True
                w = 0.0
                break
        terminales[s] = w
        ruinas += int(arruinado)
    p5, p50, p95 = np.quantile(terminales, [0.05, 0.50, 0.95])
    dispersion = float((p95 - p5) / p50) if p50 > 0 else float("inf")
    return {
        "prob_ruina": ruinas / N_SIM_SECUENCIA,
        "terminal_p5": float(p5),
        "terminal_p50": float(p50),
        "terminal_p95": float(p95),
        "dispersion": dispersion,
    }


def calcular(
    retorno_cartera: pd.Series,
    n_obs: int,
    capital_base: float | None = None,
    retiro_mensual: float = 0.0,
) -> ResultadoRiesgoSecuencia:
    conf_obs = evaluar_por_observaciones(n_obs)
    if not conf_obs.calculable:
        return ResultadoRiesgoSecuencia(
            None, None, None, retiro_mensual > 0, None, None, None, None, None,
            None, conf_obs.etiqueta, conf_obs,
            "Riesgo de secuencia: sin dato suficiente. " + " ".join(conf_obs.motivos),
        )

    r = retorno_cartera.to_numpy(dtype=float)
    riqueza = np.cumprod(1.0 + r)
    max_dd, dur_max, dd_actual = _drawdown(riqueza)

    score = float(min(100.0, max_dd / 0.60 * 100.0))
    banda = _banda(max_dd)

    con_flujos = retiro_mensual > 0 and capital_base is not None and capital_base > 0

    frase = (
        f"Riesgo de secuencia {banda}: la peor caida desde un maximo (max drawdown) "
        f"fue {max_dd*100:.1f}%, con hasta {dur_max} dias bajo el agua."
    )

    sec: dict[str, float] | None = None
    if con_flujos:
        sec = _simular_secuencia_con_flujos(r, float(capital_base), float(retiro_mensual))
        frase += (
            f" Con un retiro mensual de {retiro_mensual:,.0f}, el ORDEN de los retornos "
            f"importa: reordenando la misma historia, el capital final va de "
            f"{sec['terminal_p5']:,.0f} (p5) a {sec['terminal_p95']:,.0f} (p95) "
            f"y la probabilidad de quedar en cero es {sec['prob_ruina']*100:.1f}%."
        )
    else:
        frase += (
            " Sin flujos declarados, el orden de los retornos no cambia el resultado "
            "final: el riesgo de secuencia se reduce a esta caida maxima. "
            "(Declara un retiro mensual para medir el sequence-of-returns risk.)"
        )

    if conf_obs.fragil and conf_obs.motivos:
        frase += " [baja confianza: " + " ".join(conf_obs.motivos) + "]"

    return ResultadoRiesgoSecuencia(
        max_drawdown=max_dd,
        duracion_max_drawdown=dur_max,
        drawdown_actual=dd_actual,
        con_flujos=con_flujos,
        prob_ruina=(sec["prob_ruina"] if sec else None),
        terminal_p5=(sec["terminal_p5"] if sec else None),
        terminal_p50=(sec["terminal_p50"] if sec else None),
        terminal_p95=(sec["terminal_p95"] if sec else None),
        dispersion_secuencia=(sec["dispersion"] if sec else None),
        score_0_100=score,
        banda=banda,
        confianza=conf_obs,
        frase=frase,
    )
