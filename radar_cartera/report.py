"""Capa de redaccion (spec v2, cambio B): plantillas deterministas.

NO hay LLM: el informe se arma con plantillas a partir de los numeros y banderas
que ya calculo el nucleo. La pasada LLM opcional para pulir lenguaje se reserva para
la Fase 5. Esta capa nunca calcula ni decide fragilidad; solo traduce.

Todo informe se encabeza con el aviso (principio innegociable 1).
"""

from __future__ import annotations

from radar_cartera.core.concentration import ResultadoConcentracion
from radar_cartera.core.currency_risk import ResultadoRiesgoCambiario
from radar_cartera.core.diversification import ResultadoDiversificacion
from radar_cartera.core.factor_exposure import ResultadoFactores
from radar_cartera.core.sequence_risk import ResultadoRiesgoSecuencia
from radar_cartera.core.shock_resistance import ResultadoShocks
from radar_cartera.core.tail_risk import ResultadoRiesgoCola
from radar_cartera.disclaimer import AVISO_CORTO, banner


def _barra(score: float | None, ancho: int = 20) -> str:
    if score is None:
        return "·" * ancho + "  (sin dato)"
    llenos = int(round((score / 100.0) * ancho))
    return "█" * llenos + "░" * (ancho - llenos) + f"  {score:5.1f}/100"


def _eje(num: int, nombre: str, banda: str, score: float | None, confianza, frase: str) -> list[str]:
    etiqueta = confianza.etiqueta if confianza is not None else "sin dato"
    return [
        f"{num}. {nombre:<23}[{banda:^8}]  {_barra(score)}",
        f"   confianza: {etiqueta}",
        f"   {frase}",
        "",
    ]


def informe(
    moneda_base: str,
    conc: ResultadoConcentracion,
    div: ResultadoDiversificacion,
    tail: ResultadoRiesgoCola | None = None,
    shocks: ResultadoShocks | None = None,
    seq: ResultadoRiesgoSecuencia | None = None,
    factores: ResultadoFactores | None = None,
    cur: ResultadoRiesgoCambiario | None = None,
    narrativa=None,
) -> str:
    L: list[str] = [banner(), "", "RADAR DE CARTERA — Informe (Fases 1-3)",
                    f"Moneda base: {moneda_base}", ""]

    if narrativa is not None:
        L += ["EN LENGUAJE SIMPLE" + (f"  (redaccion: {narrativa.fuente})" if narrativa.fuente else ""),
              "-" * 64, narrativa.titular, "", narrativa.resumen, "",
              "El esceptico (donde el analisis es fragil):"]
        L += [f"  - {p}" for p in narrativa.esceptico]
        L += [""]

    L += ["EJES DE RIESGO (mayor = mas riesgo)", "-" * 64]

    L += _eje(1, "Concentracion", conc.banda, conc.score_0_100, conc.confianza, conc.frase)
    L += _eje(2, "Diversificacion real", div.banda, div.score_0_100, div.confianza, div.frase)
    if tail is not None:
        L += _eje(3, "Riesgo de cola", tail.banda, tail.score_0_100, tail.confianza, tail.frase)
    if shocks is not None:
        L += _eje(4, "Resistencia a shocks", shocks.banda, shocks.score_0_100, shocks.confianza, shocks.frase)
    if seq is not None:
        L += _eje(5, "Riesgo de secuencia", seq.banda, seq.score_0_100, seq.confianza, seq.frase)
    if factores is not None:
        L += _eje(6, "Exposicion a factores", factores.banda, factores.score_0_100, factores.confianza, factores.frase)
    if cur is not None:
        L += _eje(7, "Riesgo cambiario", cur.banda, cur.score_0_100, cur.confianza, cur.frase)

    L.append("DETALLE")
    L.append("-" * 64)
    L.append(f"  [1] HHI={conc.hhi:.4f}  n_efectivo={conc.numero_efectivo:.2f}  "
             f"mayor_peso={conc.mayor_peso*100:.1f}% ({conc.instrumento_mayor})")
    if div.confianza.calculable:
        L.append(f"  [2] PC1={div.frac_var_pc1*100:.1f}%  corr_media={div.correlacion_media:.3f}  "
                 f"ratio_div={div.ratio_diversificacion:.2f}  apuestas_indep={div.n_apuestas_independientes:.2f}")
    if tail is not None and tail.confianza.calculable:
        c = tail.confianza_nivel
        L.append(f"  [3] vol_anual={tail.vol_anualizada*100:.1f}%  ewma={tail.vol_ewma_anualizada*100:.1f}%  "
                 f"VaR{c*100:.0f}(hist/param/MC)={tail.var_historico*100:.2f}/{tail.var_parametrico*100:.2f}/"
                 f"{tail.var_montecarlo*100:.2f}%  CVaR={tail.cvar_historico*100:.2f}%")
    if shocks is not None and shocks.confianza is not None and shocks.confianza.calculable:
        crisis = "  ".join(f"{k}={v}" for k, v in shocks.crisis_historicas.items())
        L.append(f"  [4] peor_1d={shocks.peor_1d*100:.1f}%  peor_21d={shocks.peor_21d*100:.1f}%")
        L.append(f"      crisis: {crisis}")
    if seq is not None and seq.confianza.calculable:
        base = (f"  [5] max_drawdown={seq.max_drawdown*100:.1f}%  duracion_max={seq.duracion_max_drawdown}d  "
                f"dd_actual={seq.drawdown_actual*100:.1f}%")
        if seq.con_flujos:
            base += (f"  prob_ruina={seq.prob_ruina*100:.1f}%  "
                     f"terminal(p5/p50/p95)={seq.terminal_p5:,.0f}/{seq.terminal_p50:,.0f}/{seq.terminal_p95:,.0f}")
        L.append(base)
    if factores is not None and factores.confianza is not None and factores.confianza.calculable:
        if factores.beta_mercado is not None:
            L.append(f"  [6] beta_mkt={factores.beta_mercado:.2f}  alpha_anual={factores.alpha_anual*100:+.1f}%  "
                     f"R2={factores.r2*100:.0f}%  tracking_error={factores.tracking_error_anual*100:.1f}%")
        top3 = sorted(factores.contribucion_riesgo.items(), key=lambda x: -x[1])[:3]
        L.append("      contrib. al riesgo: " + ", ".join(f"{k} {v*100:.0f}%" for k, v in top3))
    if cur is not None:
        L.append(f"  [7] exposicion_no_base={cur.exposicion_no_base*100:.0f}%  " +
                 "  ".join(f"{k}={v*100:.0f}%" for k, v in sorted(cur.exposicion_por_moneda.items(), key=lambda x: -x[1])))

    L += ["", f">> {AVISO_CORTO}"]
    return "\n".join(L)


def informe_laboratorio(lab) -> str:
    """Seccion del Laboratorio (Zona B). Opt-in. Simulacion educativa, no consejo."""
    L = ["", "=" * 64,
         "EL LABORATORIO — Zona B (SIMULACION EDUCATIVA, NO ES CONSEJO)",
         "=" * 64,
         f">> {lab.aviso}",
         "Estas carteras son un '¿que pasaria si...?' para entender conceptos, NO una",
         "instruccion. Covarianza con shrinkage de Ledoit-Wolf obligatorio "
         f"(intensidad={lab.shrink_intensidad:.2f}).", ""]
    for o in lab.optimos:
        L.append(f"- {o.frase}")
    L += ["", "Excluido a proposito (zona de peligro):"]
    for k, v in lab.excluidos.items():
        L.append(f"  · {k}: {v}")
    L += ["", "Nota: la fragilidad (turnover) mide cuanto se reordena la 'cartera optima'",
          "ante pequenos cambios en los datos. Turnover alto = solucion poco fiable.",
          "GATE LEGAL: zona pendiente de revision legal antes de uso en produccion.",
          f">> {lab.aviso}"]
    return "\n".join(L)


# Alias de compatibilidad (Fases 1-2).
def informe_fase1(moneda_base, conc, div) -> str:
    return informe(moneda_base, conc, div)
