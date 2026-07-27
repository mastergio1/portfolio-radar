"""Nucleo cuantitativo determinista. Calcula TODO, incluida la fragilidad.

Fase 1: dimension 1 (Concentracion) y dimension 2 (Diversificacion real).
Ningun calculo de este paquete usa un LLM (principio innegociable 2).
"""

from radar_cartera.core import concentration, diversification, fragility

__all__ = ["concentration", "diversification", "fragility"]
