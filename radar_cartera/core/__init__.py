"""Nucleo cuantitativo determinista. Calcula TODO, incluida la fragilidad.

Fase 1: dimension 1 (Concentracion) y dimension 2 (Diversificacion real).
Fase 2: dimension 3 (Riesgo de cola) y dimension 5 (Riesgo de secuencia).
Fase 3: dimension 4 (Resistencia a shocks), 6 (Exposicion a factores) y
        7 (Riesgo cambiario).
Ningun calculo de este paquete usa un LLM (principio innegociable 2).
"""

from radar_cartera.core import (
    concentration,
    currency_risk,
    diversification,
    factor_exposure,
    fragility,
    sequence_risk,
    shock_resistance,
    tail_risk,
)

__all__ = [
    "concentration",
    "currency_risk",
    "diversification",
    "factor_exposure",
    "fragility",
    "sequence_risk",
    "shock_resistance",
    "tail_risk",
]
