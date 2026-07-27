"""Monte Carlo de trayectorias (tecnica de la dimension 5 del spec).

Simula rangos de trayectorias futuras consistentes con la historia de la cartera,
por bootstrap de sus retornos diarios. Determinista (semilla fija).

IMPORTANTE — encuadre: esto es una SIMULACION EDUCATIVA de dispersion de riesgo,
NO una prediccion de rentabilidad. El mensaje es el ANCHO del abanico (cuanto
pueden separarse los caminos), no su centro. Se marca baja confianza con poca
historia: proyectar a un ano desde pocos meses de datos es fragil por definicion.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from radar_cartera.core.fragility import Confianza, evaluar_por_observaciones

SEMILLA = 987654
N_SIM = 2000
HORIZONTE = 252            # ~1 ano bursatil
N_VISIBLES = 10            # caminos individuales que se dibujan (spaghetti)
PERCENTILES = (5, 25, 50, 75, 95)


@dataclass(frozen=True)
class ResultadoProyeccion:
    t: np.ndarray = field(default_factory=lambda: np.array([]))       # 0..H
    bandas: dict[int, np.ndarray] = field(default_factory=dict)       # percentil -> curva
    caminos: np.ndarray = field(default_factory=lambda: np.array([])) # (N_VISIBLES, H+1)
    terminal_p5: float | None = None
    terminal_p50: float | None = None
    terminal_p95: float | None = None
    horizonte: int = HORIZONTE
    confianza: Confianza | None = None


def montecarlo_trayectorias(
    retorno_cartera: np.ndarray,
    horizonte: int = HORIZONTE,
    n_sim: int = N_SIM,
    capital: float = 1.0,
) -> ResultadoProyeccion:
    r = np.asarray(retorno_cartera, dtype=float)
    conf = evaluar_por_observaciones(r.size)
    if not conf.calculable:
        return ResultadoProyeccion(confianza=conf)

    # Se centra en cero rentabilidad (se quita la deriva historica) para que el
    # abanico muestre SOLO el riesgo de dispersion, no una prediccion de retorno.
    r0 = r - r.mean()
    rng = np.random.default_rng(SEMILLA)
    idx = rng.integers(0, r0.size, size=(n_sim, horizonte))
    muestras = r0[idx]
    caminos = capital * np.cumprod(1.0 + muestras, axis=1)
    caminos = np.hstack([np.full((n_sim, 1), capital), caminos])   # t=0 en el capital

    bandas = {p: np.percentile(caminos, p, axis=0) for p in PERCENTILES}
    t = np.arange(horizonte + 1)
    return ResultadoProyeccion(
        t=t,
        bandas=bandas,
        caminos=caminos[:N_VISIBLES],
        terminal_p5=float(bandas[5][-1]),
        terminal_p50=float(bandas[50][-1]),
        terminal_p95=float(bandas[95][-1]),
        horizonte=horizonte,
        confianza=conf,
    )
