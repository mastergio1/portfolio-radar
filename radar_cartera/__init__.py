"""Radar de Cartera — analista cuantitativo de bolsillo.

HERRAMIENTA DE DIAGNOSTICO Y EDUCACION. NO ES CONSEJO DE INVERSION.
No recomienda comprar, vender ni mantener. Describe el perfil de riesgo de una
cartera con fines educativos. Las decisiones de inversion son responsabilidad
exclusiva de cada persona, idealmente con un asesor registrado ante la CMF.

Fase 1: entrada (cartera + moneda base) + dimension 1 (Concentracion) y
dimension 2 (Diversificacion real). Todos los calculos son deterministas.
"""

from radar_cartera.disclaimer import AVISO_CORTO, AVISO_LARGO

__version__ = "0.1.0"  # Fase 1

__all__ = ["AVISO_CORTO", "AVISO_LARGO", "__version__"]
