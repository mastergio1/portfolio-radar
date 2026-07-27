"""Fragilidad computada por el nucleo (spec v2, cambio A).

Evaluar si un numero es fragil es una decision cuantitativa. La produce el codigo,
no el LLM. La capa de redaccion solo traduce estas banderas a prosa; nunca decide
que es fragil ni omite una bandera.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Umbrales del contrato de datos (spec 4bis). Se centralizan aqui para que la
# regla sea auditable y reproducible.
OBS_MINIMAS_CALCULO = 60      # bajo esto: "sin dato suficiente", no se calcula
OBS_MINIMAS_CONFIABLE = 252   # bajo esto (pero >=60): baja confianza


@dataclass(frozen=True)
class Confianza:
    """Resultado de confianza de una metrica: valor + bandera + motivo(s)."""

    fragil: bool
    calculable: bool
    motivos: tuple[str, ...] = field(default_factory=tuple)

    @property
    def etiqueta(self) -> str:
        if not self.calculable:
            return "sin dato"
        return "baja confianza" if self.fragil else "confianza normal"


def evaluar_por_observaciones(n_obs: int) -> Confianza:
    """Confianza segun el numero de observaciones disponibles."""
    if n_obs < OBS_MINIMAS_CALCULO:
        return Confianza(
            fragil=True,
            calculable=False,
            motivos=(
                f"solo {n_obs} observaciones; se requieren >= {OBS_MINIMAS_CALCULO} "
                "para calcular. No se rellena con un numero inventado.",
            ),
        )
    if n_obs < OBS_MINIMAS_CONFIABLE:
        return Confianza(
            fragil=True,
            calculable=True,
            motivos=(
                f"{n_obs} observaciones; por debajo de {OBS_MINIMAS_CONFIABLE} la "
                "cifra es endeble y se marca como baja confianza.",
            ),
        )
    return Confianza(fragil=False, calculable=True)


def combinar(*confianzas: Confianza) -> Confianza:
    """Combina varias banderas: no calculable si alguna no lo es; fragil si alguna lo es."""
    calculable = all(c.calculable for c in confianzas)
    fragil = any(c.fragil for c in confianzas)
    motivos: tuple[str, ...] = ()
    for c in confianzas:
        motivos += c.motivos
    return Confianza(fragil=fragil, calculable=calculable, motivos=motivos)
