"""Dimension 2 — Diversificacion real. Pregunta: los activos son de verdad independientes.

Tecnicas: matriz de correlacion, PCA, ratio de diversificacion. Datos minimos:
series de retornos. Necesita historia de precios, asi que puede quedar "sin dato"
o "baja confianza" y se dice por que (spec 4bis).

Es un eje de RIESGO: mayor score = menos diversificacion real = mas riesgo. Un solo
factor que mueve casi todo (PC1 alto) significa que la diversificacion es aparente.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from radar_cartera.core.fragility import (
    Confianza,
    combinar,
    evaluar_por_observaciones,
)


@dataclass(frozen=True)
class ResultadoDiversificacion:
    frac_var_pc1: float | None          # fraccion de varianza en el 1er componente
    correlacion_media: float | None     # correlacion promedio entre pares
    ratio_diversificacion: float | None # DR de Choueifaty, >= 1
    n_apuestas_independientes: float | None  # numero efectivo de apuestas (entropia)
    score_0_100: float | None
    banda: str
    confianza: Confianza
    frase: str


def _banda(score: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad.
    if score < 40:      # el 1er factor explica menos del 40% de la varianza
        return "bajo"
    if score < 70:
        return "medio"
    return "alto"       # un solo factor mueve casi todo: diversificacion aparente


def calcular(retornos: pd.DataFrame, n_obs: int) -> ResultadoDiversificacion:
    """Calcula la diversificacion real a partir de los retornos en moneda base."""
    k = retornos.shape[1]

    # Caso de una sola posicion: no hay nada que diversificar. Es diagnostico, no falla.
    if k < 2:
        conf = Confianza(
            fragil=True,
            calculable=False,
            motivos=("La cartera tiene una sola posicion: no hay diversificacion que medir.",),
        )
        return ResultadoDiversificacion(
            None, None, None, None, None, conf.etiqueta, conf,
            "Diversificacion real: no aplica con una sola posicion.",
        )

    conf_obs = evaluar_por_observaciones(n_obs)

    # Fragilidad extra del contrato: pocas observaciones frente al numero de
    # instrumentos hace inestable la matriz de correlacion (spec 4bis).
    if conf_obs.calculable and n_obs < 2 * k:
        conf_rango = Confianza(
            fragil=True,
            calculable=True,
            motivos=(
                f"{n_obs} observaciones para {k} instrumentos; la matriz de "
                "correlacion es inestable con tan pocos datos por instrumento.",
            ),
        )
    else:
        conf_rango = Confianza(fragil=False, calculable=True)

    confianza = combinar(conf_obs, conf_rango)

    if not confianza.calculable:
        return ResultadoDiversificacion(
            None, None, None, None, None, confianza.etiqueta, confianza,
            "Diversificacion real: sin dato suficiente. " + " ".join(confianza.motivos),
        )

    # --- Calculos deterministas ---
    corr = retornos.corr().to_numpy()
    # Correlacion media entre pares distintos (triangulo superior).
    iu = np.triu_indices(k, k=1)
    correlacion_media = float(np.nanmean(corr[iu]))

    # PCA sobre la matriz de correlacion: fraccion de varianza del 1er componente.
    autovalores = np.linalg.eigvalsh(corr)
    autovalores = np.clip(autovalores[::-1], 0.0, None)  # de mayor a menor, sin negativos
    suma = autovalores.sum()
    frac_var_pc1 = float(autovalores[0] / suma) if suma > 0 else 1.0

    # Numero efectivo de apuestas independientes (entropia de los autovalores).
    p = autovalores / suma if suma > 0 else np.ones(k) / k
    p = p[p > 0]
    entropia = -np.sum(p * np.log(p))
    n_apuestas_independientes = float(np.exp(entropia))

    # Ratio de diversificacion de Choueifaty: (w'sigma) / vol(cartera).
    cov = retornos.cov().to_numpy()
    w = np.full(k, 1.0 / k)  # sin pesos por-retorno en Fase 1: se usa equiponderado
    sigmas = np.sqrt(np.diag(cov))
    vol_cartera = float(np.sqrt(w @ cov @ w))
    ratio_diversificacion = (
        float((w @ sigmas) / vol_cartera) if vol_cartera > 0 else 1.0
    )

    score = 100.0 * frac_var_pc1
    banda = _banda(score)

    frase = (
        f"Diversificacion {('baja' if banda == 'alto' else 'media' if banda == 'medio' else 'alta')}: "
        f"el factor dominante explica {frac_var_pc1 * 100:.0f}% del movimiento conjunto; "
        f"la cartera equivale a {n_apuestas_independientes:.1f} apuestas realmente "
        f"independientes (correlacion media {correlacion_media:.2f})."
    )
    if confianza.fragil:
        frase += " [baja confianza: " + " ".join(confianza.motivos) + "]"

    return ResultadoDiversificacion(
        frac_var_pc1=frac_var_pc1,
        correlacion_media=correlacion_media,
        ratio_diversificacion=ratio_diversificacion,
        n_apuestas_independientes=n_apuestas_independientes,
        score_0_100=score,
        banda=banda,
        confianza=confianza,
        frase=frase,
    )
