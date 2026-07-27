"""Capa de redaccion (spec v2, cambio B): plantillas deterministas.

En Fase 1 NO hay LLM: el informe se arma con plantillas a partir de los numeros y
banderas que ya calculo el nucleo. La pasada LLM opcional para pulir lenguaje se
reserva para la Fase 5. Esta capa nunca calcula ni decide fragilidad; solo traduce.

Todo informe se encabeza con el aviso (principio innegociable 1).
"""

from __future__ import annotations

from radar_cartera.core.concentration import ResultadoConcentracion
from radar_cartera.core.diversification import ResultadoDiversificacion
from radar_cartera.disclaimer import AVISO_CORTO, banner


def _barra(score: float | None, ancho: int = 20) -> str:
    if score is None:
        return "·" * ancho + "  (sin dato)"
    llenos = int(round((score / 100.0) * ancho))
    return "█" * llenos + "░" * (ancho - llenos) + f"  {score:5.1f}/100"


def informe_fase1(
    moneda_base: str,
    conc: ResultadoConcentracion,
    div: ResultadoDiversificacion,
) -> str:
    lineas: list[str] = []
    lineas.append(banner())
    lineas.append("")
    lineas.append("RADAR DE CARTERA — Informe Fase 1 (Concentracion + Diversificacion real)")
    lineas.append(f"Moneda base: {moneda_base}")
    lineas.append("")
    lineas.append("EJES DE RIESGO (mayor = mas riesgo)")
    lineas.append("-" * 60)

    lineas.append(f"1. Concentracion       [{conc.banda:^6}]  {_barra(conc.score_0_100)}")
    lineas.append(f"   confianza: {conc.confianza.etiqueta}")
    lineas.append(f"   {conc.frase}")
    lineas.append("")

    div_score = div.score_0_100
    lineas.append(f"2. Diversificacion real[{div.banda:^6}]  {_barra(div_score)}")
    lineas.append(f"   confianza: {div.confianza.etiqueta}")
    lineas.append(f"   {div.frase}")
    lineas.append("")

    # Detalle numerico (honestidad: se muestran los numeros crudos junto a la banda).
    lineas.append("DETALLE")
    lineas.append("-" * 60)
    lineas.append(
        f"  HHI={conc.hhi:.4f}  n_efectivo={conc.numero_efectivo:.2f}  "
        f"mayor_peso={conc.mayor_peso*100:.1f}% ({conc.instrumento_mayor})"
    )
    if div.confianza.calculable:
        lineas.append(
            f"  PC1={div.frac_var_pc1*100:.1f}%  corr_media={div.correlacion_media:.3f}  "
            f"ratio_div={div.ratio_diversificacion:.2f}  "
            f"apuestas_indep={div.n_apuestas_independientes:.2f}"
        )
    else:
        lineas.append("  Diversificacion: sin dato suficiente (ver motivo arriba).")
    lineas.append("")
    lineas.append(f">> {AVISO_CORTO}")
    return "\n".join(lineas)
