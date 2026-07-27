"""Capa de redaccion (spec v2, cambio B): plantillas deterministas.

NO hay LLM: el informe se arma con plantillas a partir de los numeros y banderas
que ya calculo el nucleo. La pasada LLM opcional para pulir lenguaje se reserva para
la Fase 5. Esta capa nunca calcula ni decide fragilidad; solo traduce.

Todo informe se encabeza con el aviso (principio innegociable 1).
"""

from __future__ import annotations

from radar_cartera.core.concentration import ResultadoConcentracion
from radar_cartera.core.diversification import ResultadoDiversificacion
from radar_cartera.core.sequence_risk import ResultadoRiesgoSecuencia
from radar_cartera.core.tail_risk import ResultadoRiesgoCola
from radar_cartera.disclaimer import AVISO_CORTO, banner


def _barra(score: float | None, ancho: int = 20) -> str:
    if score is None:
        return "·" * ancho + "  (sin dato)"
    llenos = int(round((score / 100.0) * ancho))
    return "█" * llenos + "░" * (ancho - llenos) + f"  {score:5.1f}/100"


def _eje(num: int, nombre: str, banda: str, score: float | None, confianza, frase: str) -> list[str]:
    return [
        f"{num}. {nombre:<22}[{banda:^8}]  {_barra(score)}",
        f"   confianza: {confianza.etiqueta}",
        f"   {frase}",
        "",
    ]


def informe(
    moneda_base: str,
    conc: ResultadoConcentracion,
    div: ResultadoDiversificacion,
    tail: ResultadoRiesgoCola | None = None,
    seq: ResultadoRiesgoSecuencia | None = None,
) -> str:
    lineas: list[str] = []
    lineas.append(banner())
    lineas.append("")
    lineas.append("RADAR DE CARTERA — Informe (Fases 1-2)")
    lineas.append(f"Moneda base: {moneda_base}")
    lineas.append("")
    lineas.append("EJES DE RIESGO (mayor = mas riesgo)")
    lineas.append("-" * 62)

    lineas += _eje(1, "Concentracion", conc.banda, conc.score_0_100, conc.confianza, conc.frase)
    lineas += _eje(2, "Diversificacion real", div.banda, div.score_0_100, div.confianza, div.frase)
    if tail is not None:
        lineas += _eje(3, "Riesgo de cola", tail.banda, tail.score_0_100, tail.confianza, tail.frase)
    if seq is not None:
        lineas += _eje(5, "Riesgo de secuencia", seq.banda, seq.score_0_100, seq.confianza, seq.frase)

    # Detalle numerico (honestidad: se muestran los numeros crudos junto a la banda).
    lineas.append("DETALLE")
    lineas.append("-" * 62)
    lineas.append(
        f"  [1] HHI={conc.hhi:.4f}  n_efectivo={conc.numero_efectivo:.2f}  "
        f"mayor_peso={conc.mayor_peso*100:.1f}% ({conc.instrumento_mayor})"
    )
    if div.confianza.calculable:
        lineas.append(
            f"  [2] PC1={div.frac_var_pc1*100:.1f}%  corr_media={div.correlacion_media:.3f}  "
            f"ratio_div={div.ratio_diversificacion:.2f}  apuestas_indep={div.n_apuestas_independientes:.2f}"
        )
    else:
        lineas.append("  [2] Diversificacion: sin dato suficiente (ver motivo arriba).")

    if tail is not None:
        if tail.confianza.calculable:
            c = tail.confianza_nivel
            lineas.append(
                f"  [3] vol_anual={tail.vol_anualizada*100:.1f}%  ewma={tail.vol_ewma_anualizada*100:.1f}%  "
                f"VaR{c*100:.0f}(hist/param/MC)={tail.var_historico*100:.2f}/"
                f"{tail.var_parametrico*100:.2f}/{tail.var_montecarlo*100:.2f}%  "
                f"CVaR={tail.cvar_historico*100:.2f}%  "
                f"IC_VaR=[{tail.var_ic_bootstrap[0]*100:.2f},{tail.var_ic_bootstrap[1]*100:.2f}]%"
            )
        else:
            lineas.append("  [3] Riesgo de cola: sin dato suficiente (ver motivo arriba).")

    if seq is not None:
        if seq.confianza.calculable:
            base = (
                f"  [5] max_drawdown={seq.max_drawdown*100:.1f}%  "
                f"duracion_max={seq.duracion_max_drawdown}d  dd_actual={seq.drawdown_actual*100:.1f}%"
            )
            if seq.con_flujos:
                base += (
                    f"  prob_ruina={seq.prob_ruina*100:.1f}%  "
                    f"terminal(p5/p50/p95)={seq.terminal_p5:,.0f}/{seq.terminal_p50:,.0f}/{seq.terminal_p95:,.0f}"
                )
            lineas.append(base)
        else:
            lineas.append("  [5] Riesgo de secuencia: sin dato suficiente (ver motivo arriba).")

    lineas.append("")
    lineas.append("Nota: dimensiones 4, 6 y 7 (shocks, factores, riesgo cambiario) llegan en Fase 3.")
    lineas.append("")
    lineas.append(f">> {AVISO_CORTO}")
    return "\n".join(lineas)


# Alias de compatibilidad (Fase 1).
def informe_fase1(moneda_base, conc, div) -> str:
    return informe(moneda_base, conc, div)
