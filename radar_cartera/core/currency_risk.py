"""Dimension 7 — Riesgo cambiario (nueva en v2). Pregunta: cuanto de mi riesgo es el dolar.

Para el usuario chileno una cartera con fuerte peso en activos USD tiene un riesgo
dolar que puede dominar todo lo demas. El eje lo pone a la vista; es diagnostico,
no dice "cubrete".

Dos niveles:
- Exposicion por moneda: se calcula solo con los pesos y la moneda de cada posicion.
  Siempre disponible (como la concentracion).
- Descomposicion de varianza FX: cuanto de la varianza del retorno en moneda base
  viene del tipo de cambio. Requiere las series FX; si faltan, se declara "sin dato"
  y la exposicion igual se reporta.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from radar_cartera.core.fragility import Confianza


@dataclass(frozen=True)
class ResultadoRiesgoCambiario:
    exposicion_por_moneda: dict[str, float] = field(default_factory=dict)
    exposicion_no_base: float = 0.0                 # fraccion en monedas distintas de la base
    contribucion_fx_a_varianza: float | None = None  # fraccion de la varianza por FX
    score_0_100: float | None = None
    banda: str = "sin dato"
    confianza: Confianza | None = None
    frase: str = ""


def _banda(exp_no_base: float) -> str:
    # Bandas educativas heuristicas, NO umbrales de seguridad.
    if exp_no_base < 0.15:
        return "bajo"
    if exp_no_base < 0.40:
        return "medio"
    return "alto"


def calcular(
    exposicion: pd.Series,
    moneda_base: str,
    componente_fx: pd.Series | None = None,
    retorno_base: pd.Series | None = None,
) -> ResultadoRiesgoCambiario:
    """
    exposicion: participacion por moneda (suma 1), en moneda base.
    componente_fx / retorno_base: opcionales, para descomponer la varianza (si hay
    series FX). componente_fx es la parte del retorno de la cartera atribuible al
    movimiento del tipo de cambio.
    """
    exp = {str(k).upper(): float(v) for k, v in exposicion.items()}
    base = moneda_base.upper()
    exp_no_base = float(sum(v for k, v in exp.items() if k != base))

    score = float(min(100.0, exp_no_base * 100.0))
    banda = _banda(exp_no_base)

    contrib_fx = None
    motivos: list[str] = []
    if componente_fx is not None and retorno_base is not None and len(retorno_base) > 2:
        var_total = float(np.var(retorno_base.to_numpy(), ddof=1))
        if var_total > 0:
            fx = componente_fx.to_numpy()
            base_r = retorno_base.to_numpy()
            var_fx = float(np.var(fx, ddof=1))
            cov_fx = float(np.cov(fx, base_r, ddof=1)[0, 1])
            # Contribucion marginal del FX a la varianza total: (Var(fx)+Cov(fx,local))/Var(total)
            # = (Cov(fx, total))/Var(total).
            contrib_fx = float(cov_fx / var_total)
    else:
        motivos.append("sin series FX: no se descompone la varianza; solo se reporta la exposicion.")

    confianza = Confianza(fragil=bool(motivos), calculable=True, motivos=tuple(motivos))

    detalle_exp = ", ".join(f"{k} {v*100:.0f}%" for k, v in sorted(exp.items(), key=lambda x: -x[1]))
    frase = (
        f"Riesgo cambiario {banda}: {exp_no_base*100:.0f}% de la cartera esta en monedas "
        f"distintas de {base} ({detalle_exp})."
    )
    if contrib_fx is not None:
        pct = contrib_fx * 100
        if contrib_fx > 0.05:
            frase += f" El tipo de cambio SUMA ~{pct:.0f}% a la varianza (amplifica el riesgo)."
        elif contrib_fx < -0.05:
            frase += (f" El tipo de cambio AMORTIGUA la varianza (~{pct:.0f}%): se mueve al "
                      "reves que la cartera.")
        else:
            frase += " El tipo de cambio se mueve casi independiente de la cartera (~0% de la varianza)."
    else:
        frase += " (Entrega series FX para medir cuanto de la varianza viene del tipo de cambio.)"

    return ResultadoRiesgoCambiario(
        exposicion_por_moneda=exp,
        exposicion_no_base=exp_no_base,
        contribucion_fx_a_varianza=contrib_fx,
        score_0_100=score,
        banda=banda,
        confianza=confianza,
        frase=frase,
    )
