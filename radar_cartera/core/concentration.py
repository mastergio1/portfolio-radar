"""Dimension 1 — Concentracion. Pregunta: cuanto depende de una sola apuesta.

Tecnicas: HHI (indice de Herfindahl-Hirschman), numero efectivo de posiciones,
mayor peso. Datos minimos: solo los pesos. Es la unica dimension del heptagono
que no necesita historia de precios, por eso siempre es calculable.

Diagnostica, no prescribe: describe la concentracion, no dice que hacer con ella.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from radar_cartera.core.fragility import Confianza


@dataclass(frozen=True)
class ResultadoConcentracion:
    hhi: float                    # sum(w^2), en [1/n, 1]
    numero_efectivo: float        # 1 / HHI  (posiciones "equivalentes")
    mayor_peso: float             # peso de la posicion mas grande, en [0, 1]
    instrumento_mayor: str
    score_0_100: float            # 100 * HHI  (mayor = mas concentrado = mas riesgo)
    banda: str                    # "bajo" / "medio" / "alto"
    confianza: Confianza
    frase: str


def _banda(score: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad. El numero efectivo
    # de posiciones equivalentes hace de guia: >5 bajo, 2.5-5 medio, <2.5 alto.
    if score < 20:      # numero efectivo > 5
        return "bajo"
    if score < 40:      # numero efectivo entre 2.5 y 5
        return "medio"
    return "alto"       # numero efectivo < 2.5


def calcular(pesos: pd.Series) -> ResultadoConcentracion:
    """Calcula la concentracion a partir de los pesos (deben sumar ~1)."""
    w = pesos.astype(float)
    total = w.sum()
    if not np.isclose(total, 1.0, atol=1e-6):
        w = w / total  # renormaliza de forma defensiva

    hhi = float((w ** 2).sum())
    numero_efectivo = 1.0 / hhi
    mayor_peso = float(w.max())
    instrumento_mayor = str(w.idxmax())
    score = 100.0 * hhi
    banda = _banda(score)

    # Concentracion siempre es calculable (solo pesos); nunca es fragil por datos.
    confianza = Confianza(fragil=False, calculable=True)

    frase = (
        f"Concentracion {banda}: la cartera se comporta como {numero_efectivo:.1f} "
        f"posiciones equivalentes. La mayor apuesta es '{instrumento_mayor}' "
        f"con {mayor_peso * 100:.0f}% del total."
    )

    return ResultadoConcentracion(
        hhi=hhi,
        numero_efectivo=numero_efectivo,
        mayor_peso=mayor_peso,
        instrumento_mayor=instrumento_mayor,
        score_0_100=score,
        banda=banda,
        confianza=confianza,
        frase=frase,
    )
