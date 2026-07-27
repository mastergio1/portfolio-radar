"""Nucleo cuantitativo determinista. Calcula TODO, incluida la fragilidad.

Fase 1: dimension 1 (Concentracion) y dimension 2 (Diversificacion real).
Fase 2: dimension 3 (Riesgo de cola) y dimension 5 (Riesgo de secuencia).
Ningun calculo de este paquete usa un LLM (principio innegociable 2).
"""

from radar_cartera.core import (
    concentration,
    diversification,
    fragility,
    sequence_risk,
    tail_risk,
)

__all__ = [
    "concentration",
    "diversification",
    "fragility",
    "sequence_risk",
    "tail_risk",
]
