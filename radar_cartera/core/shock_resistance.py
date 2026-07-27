"""Dimension 4 — Resistencia a shocks. Pregunta: como aguanta una crisis.

Tecnicas: stress historico (peores ventanas y crisis nombradas 2008/2020/2019-CL),
analisis de escenarios (shock de mercado via beta), betas a factores. Datos:
retornos de la cartera + betas a factores (dim 6).

Cambio v2 (E): una crisis nombrada solo se evalua si la historia disponible cubre
esas fechas. Un activo mas joven que la crisis se declara "sin dato" para ese
evento; no se extrapola ni se inventa.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from radar_cartera.core.fragility import Confianza, evaluar_por_observaciones

# Ventanas historicas de crisis (aproximadas). Un pack de mercado puede ajustarlas.
CRISIS = {
    "2008 (GFC)": ("2007-10-01", "2009-06-30"),
    "2020 (COVID)": ("2020-02-19", "2020-04-30"),
    "2019-CL (estallido)": ("2019-10-18", "2019-12-31"),
}
# Escenarios hipoteticos de shock instantaneo al mercado.
SHOCKS_MERCADO = {"Mercado -10%": -0.10, "Mercado -20%": -0.20, "Mercado -35%": -0.35}


@dataclass(frozen=True)
class ResultadoShocks:
    peor_1d: float | None = None
    peor_5d: float | None = None
    peor_21d: float | None = None
    escenarios_mercado: dict[str, float] = field(default_factory=dict)   # impacto estimado
    crisis_historicas: dict[str, str] = field(default_factory=dict)      # etiqueta -> resultado/"sin dato"
    score_0_100: float | None = None
    banda: str = "sin dato"
    confianza: Confianza | None = None
    frase: str = ""


def _banda(peor_21d: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad. Satura en 40%.
    if peor_21d < 0.10:
        return "bajo"
    if peor_21d < 0.25:
        return "medio"
    return "alto"


def _peor_ventana(r: np.ndarray, ventana: int) -> float:
    """Peor retorno acumulado en cualquier ventana movil de 'ventana' dias (perdida positiva)."""
    if r.size < ventana:
        return float("nan")
    riqueza = np.concatenate([[1.0], np.cumprod(1.0 + r)])
    peor = 0.0
    for i in range(len(riqueza) - ventana):
        acum = riqueza[i + ventana] / riqueza[i] - 1.0
        peor = min(peor, acum)
    return float(-peor)


def calcular(
    retorno_cartera: pd.Series,
    n_obs: int,
    beta_mercado: float | None = None,
) -> ResultadoShocks:
    conf_obs = evaluar_por_observaciones(n_obs)
    if not conf_obs.calculable:
        return ResultadoShocks(
            confianza=conf_obs, banda=conf_obs.etiqueta,
            frase="Resistencia a shocks: sin dato suficiente. " + " ".join(conf_obs.motivos),
        )

    r = retorno_cartera.to_numpy(dtype=float)
    peor_1d = _peor_ventana(r, 1)
    peor_5d = _peor_ventana(r, 5)
    peor_21d = _peor_ventana(r, 21)

    # Escenarios hipoteticos: si conocemos la beta al mercado, estimamos el impacto.
    escenarios: dict[str, float] = {}
    if beta_mercado is not None:
        for nombre, shock in SHOCKS_MERCADO.items():
            escenarios[nombre] = beta_mercado * shock

    # Crisis nombradas: solo si la historia cubre esas fechas (cambio v2 E).
    fecha_ini = retorno_cartera.index.min()
    fecha_fin = retorno_cartera.index.max()
    crisis: dict[str, str] = {}
    for etiqueta, (ini, fin) in CRISIS.items():
        ini_ts, fin_ts = pd.Timestamp(ini), pd.Timestamp(fin)
        if fecha_ini <= ini_ts and fecha_fin >= fin_ts:
            ventana = retorno_cartera[(retorno_cartera.index >= ini_ts) & (retorno_cartera.index <= fin_ts)]
            acum = float(np.prod(1.0 + ventana.to_numpy()) - 1.0)
            crisis[etiqueta] = f"{acum*100:+.1f}%"
        else:
            crisis[etiqueta] = "sin dato (la historia no cubre estas fechas)"

    score = float(min(100.0, peor_21d / 0.40 * 100.0)) if not np.isnan(peor_21d) else None
    banda = _banda(peor_21d) if score is not None else "sin dato"

    frase = (
        f"Resistencia a shocks {banda}: en la peor racha de ~1 mes la cartera cayo "
        f"{peor_21d*100:.1f}% (peor dia {peor_1d*100:.1f}%)."
    )
    if escenarios:
        s20 = escenarios.get("Mercado -20%")
        frase += f" Escenario hipotetico: si el mercado cae 20%, el impacto estimado es {s20*100:.1f}%."
    else:
        frase += " (Sin beta al mercado no se estiman escenarios de shock; entrega factores.)"
    sin_dato_crisis = [k for k, v in crisis.items() if v.startswith("sin dato")]
    if sin_dato_crisis:
        frase += f" Crisis no evaluables por falta de historia: {', '.join(sin_dato_crisis)}."

    return ResultadoShocks(
        peor_1d=peor_1d,
        peor_5d=peor_5d,
        peor_21d=peor_21d,
        escenarios_mercado=escenarios,
        crisis_historicas=crisis,
        score_0_100=score,
        banda=banda,
        confianza=conf_obs,
        frase=frase,
    )
