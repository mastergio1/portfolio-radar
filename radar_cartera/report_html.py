"""Informe visual en HTML autocontenido (sin dependencias externas, sin JS de red).

Adopta la estetica de un panel cuantitativo moderno (tema oscuro, tarjetas, radar,
barras) PERO mantiene la mision: diagnostica, no recomienda. No hay optimizador, ni
"portafolio optimo", ni boton de rebalanceo, ni modelos de ML, ni datos en vivo:
eso contradiria los principios innegociables del proyecto.

La capa de redaccion no calcula nada: solo dibuja los numeros y banderas que ya
produjo el nucleo. El aviso legal encabeza y cierra el informe.
"""

from __future__ import annotations

import html
import math

import numpy as np

from radar_cartera import charts
from radar_cartera.disclaimer import AVISO_CORTO, AVISO_LARGO

COLOR_BANDA = {
    "bajo": "#34d399", "medio": "#fbbf24", "alto": "#f87171", "sin dato": "#6b7280",
}


def _c(texto: str) -> str:
    return html.escape(str(texto))


def _color(banda: str) -> str:
    return COLOR_BANDA.get(banda, "#6b7280")


def _radar_svg(ejes: list[dict]) -> str:
    """Radar heptagonal en SVG. Cada eje se dibuja a un radio proporcional a su score."""
    cx, cy, R = 210, 200, 150
    n = len(ejes)
    ang = lambda i: -math.pi / 2 + i * 2 * math.pi / n
    piezas: list[str] = []

    # Anillos de referencia (25/50/75/100).
    for frac in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(
            f"{cx + R*frac*math.cos(ang(i)):.1f},{cy + R*frac*math.sin(ang(i)):.1f}"
            for i in range(n)
        )
        piezas.append(f'<polygon points="{pts}" fill="none" stroke="#243044" stroke-width="1"/>')

    # Radios y etiquetas.
    for i, e in enumerate(ejes):
        x, y = cx + R * math.cos(ang(i)), cy + R * math.sin(ang(i))
        piezas.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="#243044" stroke-width="1"/>')
        lx, y_ = cx + (R + 26) * math.cos(ang(i)), cy + (R + 26) * math.sin(ang(i))
        anchor = "middle" if abs(lx - cx) < 20 else ("start" if lx > cx else "end")
        piezas.append(
            f'<text x="{lx:.1f}" y="{y_:.1f}" fill="#8b97a8" font-size="11" '
            f'text-anchor="{anchor}" dominant-baseline="middle">{_c(e["corto"])}</text>'
        )

    # Poligono de la cartera.
    pts, marcadores = [], []
    for i, e in enumerate(ejes):
        s = (e["score"] or 0.0) / 100.0
        x, y = cx + R * s * math.cos(ang(i)), cy + R * s * math.sin(ang(i))
        pts.append(f"{x:.1f},{y:.1f}")
        col = _color(e["banda"])
        marcadores.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{col}"/>')
    piezas.append(
        f'<polygon points="{" ".join(pts)}" fill="rgba(45,212,191,0.16)" '
        f'stroke="#2dd4bf" stroke-width="2"/>'
    )
    piezas += marcadores
    return (
        f'<svg viewBox="0 0 420 400" width="100%" height="auto" '
        f'role="img" aria-label="Radar de riesgo de 7 ejes">{"".join(piezas)}</svg>'
    )


def _barra(score: float | None, banda: str) -> str:
    if score is None:
        return ('<div class="bar"><div class="bar-fill" style="width:0%"></div>'
                '<span class="bar-lbl">sin dato</span></div>')
    col = _color(banda)
    return (f'<div class="bar"><div class="bar-fill" style="width:{score:.0f}%;background:{col}"></div>'
            f'<span class="bar-lbl">{score:.0f}/100</span></div>')


def _tarjeta(e: dict) -> str:
    col = _color(e["banda"])
    conf = e.get("confianza_etq", "—")
    conf_cls = "conf-fragil" if conf in ("baja confianza", "sin dato") else "conf-ok"
    return f"""
    <div class="card">
      <div class="card-head">
        <span class="num">{e['num']}</span>
        <span class="card-title">{_c(e['nombre'])}</span>
        <span class="chip" style="background:{col}1a;color:{col};border-color:{col}55">{_c(e['banda'])}</span>
      </div>
      {_barra(e['score'], e['banda'])}
      <p class="frase">{_c(e['frase'])}</p>
      <div class="conf {conf_cls}">confianza: {_c(conf)}</div>
    </div>"""


def _mini_barras(items: list[tuple[str, float]], unidad: str = "%") -> str:
    if not items:
        return ""
    maxv = max(abs(v) for _, v in items) or 1.0
    filas = []
    for etq, v in items:
        w = abs(v) / maxv * 100
        col = "#f87171" if v < 0 else "#60a5fa"
        filas.append(
            f'<div class="mb-row"><span class="mb-lbl">{_c(etq)}</span>'
            f'<div class="mb-track"><div class="mb-fill" style="width:{w:.0f}%;background:{col}"></div></div>'
            f'<span class="mb-val">{v:.1f}{unidad}</span></div>'
        )
    return '<div class="mini-barras">' + "".join(filas) + "</div>"


def _panel_detalle(dims: dict) -> str:
    tail = dims.get("tail")
    seq = dims.get("seq")
    fac = dims.get("factores")
    cur = dims.get("cur")
    bloques: list[str] = []

    if tail is not None and tail.confianza is not None and tail.confianza.calculable:
        c = int(tail.confianza_nivel * 100)
        items = [(f"VaR{c} histórico", tail.var_historico * 100),
                 (f"VaR{c} paramétrico", tail.var_parametrico * 100),
                 (f"VaR{c} Monte Carlo", tail.var_montecarlo * 100),
                 ("CVaR (cola)", tail.cvar_historico * 100)]
        bloques.append(f'<div class="detbox"><h3>Riesgo de cola — pérdidas diarias</h3>{_mini_barras(items)}</div>')

    if seq is not None and seq.confianza.calculable:
        extra = ""
        if seq.con_flujos:
            extra = (f'<p class="det-note">Con retiro mensual, reordenando la historia el '
                     f'capital final va de <b>{seq.terminal_p5:,.0f}</b> (p5) a '
                     f'<b>{seq.terminal_p95:,.0f}</b> (p95); prob. de ruina '
                     f'<b>{seq.prob_ruina*100:.1f}%</b>.</p>')
        items = [("Máx. drawdown", seq.max_drawdown * 100), ("Drawdown actual", seq.drawdown_actual * 100)]
        bloques.append(f'<div class="detbox"><h3>Riesgo de secuencia</h3>{_mini_barras(items)}{extra}</div>')

    if fac is not None and fac.confianza is not None and fac.confianza.calculable and fac.contribucion_riesgo:
        top = sorted(fac.contribucion_riesgo.items(), key=lambda x: -x[1])[:6]
        items = [(k, v * 100) for k, v in top]
        beta_txt = ""
        if fac.beta_mercado is not None:
            beta_txt = (f'<p class="det-note">Beta al mercado <b>{fac.beta_mercado:.2f}</b>, '
                        f'R² <b>{fac.r2*100:.0f}%</b>, alpha anual <b>{fac.alpha_anual*100:+.1f}%</b>.</p>')
        bloques.append(f'<div class="detbox"><h3>Contribución al riesgo por activo</h3>{beta_txt}{_mini_barras(items)}</div>')

    if cur is not None and cur.exposicion_por_moneda:
        items = [(k, v * 100) for k, v in sorted(cur.exposicion_por_moneda.items(), key=lambda x: -x[1])]
        bloques.append(f'<div class="detbox"><h3>Exposición por moneda</h3>{_mini_barras(items)}</div>')

    return '<div class="detalle-grid">' + "".join(bloques) + "</div>"


def _ejes(dims: dict) -> list[dict]:
    conc, div = dims["conc"], dims["div"]
    tail, shocks, seq = dims.get("tail"), dims.get("shocks"), dims.get("seq")
    fac, cur = dims.get("factores"), dims.get("cur")

    def d(num, nombre, corto, res):
        conf = getattr(res, "confianza", None)
        return {
            "num": num, "nombre": nombre, "corto": corto,
            "banda": res.banda, "score": res.score_0_100,
            "frase": res.frase,
            "confianza_etq": conf.etiqueta if conf is not None else "sin dato",
        }

    ejes = [d(1, "Concentración", "Concentr.", conc),
            d(2, "Diversificación real", "Diversif.", div)]
    if tail is not None:
        ejes.append(d(3, "Riesgo de cola", "Cola", tail))
    if shocks is not None:
        ejes.append(d(4, "Resistencia a shocks", "Shocks", shocks))
    if seq is not None:
        ejes.append(d(5, "Riesgo de secuencia", "Secuencia", seq))
    if fac is not None:
        ejes.append(d(6, "Exposición a factores", "Factores", fac))
    if cur is not None:
        ejes.append(d(7, "Riesgo cambiario", "Cambiario", cur))
    return ejes


def _grafico_card(titulo: str, svg: str, nota: str = "") -> str:
    nota_html = f'<p class="det-note">{_c(nota)}</p>' if nota else ""
    return f'<div class="detbox"><h3>{_c(titulo)}</h3>{svg}{nota_html}</div>'


def _panel_graficos(series: dict | None, dims: dict) -> str:
    if not series:
        return ""
    r = series.get("retorno")
    corr = series.get("corr")
    etiquetas = series.get("etiquetas")
    proy = series.get("proyeccion")
    tail = dims.get("tail")
    bloques: list[str] = []

    # Monte Carlo destacado (a lo ancho): el grafico que engancha.
    if proy is not None and proy.confianza is not None and proy.confianza.calculable:
        nota = ("Simulación educativa por bootstrap de tu historia, centrada en 0% de "
                "rentabilidad para aislar el RIESGO de dispersión — NO es una predicción "
                "de retorno. El mensaje es el ANCHO del abanico: solo por el camino, a un "
                f"año el capital podría quedar entre {proy.terminal_p5:.2f}x (p5) y "
                f"{proy.terminal_p95:.2f}x (p95) aun sin ganancia ni pérdida esperada.")
        bloques.append(
            f'<div class="detbox wide"><h3>Monte Carlo · trayectorias a ~1 año</h3>'
            f'{charts.fan_montecarlo(proy)}<p class="det-note">{_c(nota)}</p></div>'
        )

    if r is not None and len(r) > 1 and tail is not None and tail.confianza is not None and tail.confianza.calculable:
        bloques.append(_grafico_card(
            "Distribución de retornos diarios",
            charts.histograma_retornos(r, tail.var_historico, tail.cvar_historico, tail.confianza_nivel),
            "En rojo, la cola de pérdidas más allá del VaR. La curva punteada es una normal de referencia: "
            "si el histograma tiene colas más gruesas que la curva, el riesgo real supera al del modelo normal.",
        ))
    if corr is not None and etiquetas is not None and len(etiquetas) > 1:
        bloques.append(_grafico_card(
            "Matriz de correlación",
            charts.heatmap_correlacion(np.asarray(corr), list(etiquetas)),
            "Rojo = se mueven juntos; azul = se mueven al revés. Mucho rojo fuera de la diagonal "
            "significa diversificación aparente.",
        ))
    if r is not None and len(r) > 1:
        bloques.append(_grafico_card("Curva de patrimonio (histórica)", charts.curva_patrimonio(r)))
        bloques.append(_grafico_card("Drawdown bajo el agua", charts.underwater_drawdown(r)))

    if not bloques:
        return ""
    return f'<div class="graficos"><h2>Análisis visual</h2><div class="detalle-grid">{"".join(bloques)}</div></div>'


def _panel_narrativa(narrativa) -> str:
    if narrativa is None:
        return ""
    esc = "".join(f"<li>{_c(p)}</li>" for p in narrativa.esceptico)
    fuente = f'<span class="narr-fuente">redacción: {_c(narrativa.fuente)}</span>' if narrativa.fuente else ""
    return f"""
    <div class="narrativa">
      <div class="narr-head"><h2>En lenguaje simple</h2>{fuente}</div>
      <p class="narr-titular">{_c(narrativa.titular)}</p>
      <p class="narr-resumen">{_c(narrativa.resumen)}</p>
      <details class="narr-esc"><summary>El escéptico · dónde el análisis es frágil</summary>
        <ul>{esc}</ul>
      </details>
    </div>"""


def _panel_laboratorio(lab) -> str:
    if lab is None:
        return ""
    marcados = [(o.nombre, o.vol_anual, o.retorno_anual) for o in lab.optimos]
    frontera_svg = charts.frontera_eficiente(list(lab.frontera), marcados)
    filas = ""
    for o in lab.optimos:
        top = max(o.pesos, key=o.pesos.get)
        frag = "—" if o.turnover_medio is None else f"{o.turnover_medio*100:.0f}%"
        alerta = "frag-alta" if (o.turnover_medio or 0) > 0.25 else "frag-ok"
        filas += (f"<tr><td>{_c(o.nombre)}</td><td>{o.retorno_anual*100:.1f}%</td>"
                  f"<td>{o.vol_anual*100:.1f}%</td><td>{o.sharpe:.2f}</td>"
                  f"<td>{_c(top)} {o.pesos[top]*100:.0f}%</td>"
                  f'<td class="{alerta}">{frag}</td></tr>')
    excl = "".join(f"<li><b>{_c(k)}</b>: {_c(v)}</li>" for k, v in lab.excluidos.items())
    return f"""
    <div class="lab">
      <div class="lab-aviso">🧪 EL LABORATORIO · {_c(lab.aviso)}</div>
      <h2>Optimización educativa (Zona B)</h2>
      <p class="det-note">Estas carteras son un «¿qué pasaría si…?» para entender conceptos,
      NO una instrucción. Covarianza con shrinkage de Ledoit-Wolf obligatorio
      (intensidad {lab.shrink_intensidad:.2f}). La columna <b>fragilidad</b> mide cuánto se
      reordena la «cartera óptima» ante pequeños cambios en los datos — alta = poco fiable.</p>
      <div class="detalle-grid">
        <div class="detbox"><h3>Frontera eficiente (Markowitz)</h3>{frontera_svg}
          <p class="det-note">Simulación educativa. Cada punto es una cartera; los marcadores
          son GMV, máx-Sharpe y risk parity. No señala qué comprar.</p></div>
        <div class="detbox"><h3>Carteras simuladas</h3>
          <table class="lab-tabla"><thead><tr><th>Cartera</th><th>Ret/año</th><th>Vol</th>
          <th>Sharpe</th><th>Mayor peso</th><th>Fragilidad</th></tr></thead><tbody>{filas}</tbody></table>
          <p class="det-note">Excluido a propósito (zona de peligro):</p>
          <ul class="lab-excl">{excl}</ul>
          <p class="det-note"><b>Gate legal:</b> zona pendiente de revisión legal antes de uso en producción.</p>
        </div>
      </div>
    </div>"""


_BOTON_DESCARGA = """
<button id="dl-btn" title="Descargar este informe (HTML autocontenido)">⬇ Descargar informe</button>
<script>
(function(){
  var b = document.getElementById('dl-btn');
  if (!b) return;
  b.addEventListener('click', function(){
    b.remove();  // no incluir el propio boton en el archivo descargado
    var html = '<!doctype html>\\n' + document.documentElement.outerHTML;
    var blob = new Blob([html], {type: 'text/html'});
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'radar-cartera-informe.html';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function(){ URL.revokeObjectURL(a.href); }, 1000);
  });
})();
</script>"""


def informe_html(moneda_base: str, series: dict | None = None, narrativa=None, laboratorio=None,
                 encabezado_pack: str | None = None, avisos: list[str] | None = None,
                 boton_descarga: bool = False, **dims) -> str:
    ejes = _ejes(dims)
    radar = _radar_svg(ejes)
    tarjetas = "".join(_tarjeta(e) for e in ejes)
    narrativa_html = _panel_narrativa(narrativa)
    graficos = _panel_graficos(series, dims)
    laboratorio_html = _panel_laboratorio(laboratorio)
    detalle = _panel_detalle(dims)
    aviso_largo = _c(AVISO_LARGO).replace("\n", "<br>")
    pack_html = f'<div class="pack">{encabezado_pack}</div>' if encabezado_pack else ""
    avisos_html = ""
    if avisos:
        items = "".join(f"<li>{_c(a)}</li>" for a in avisos)
        avisos_html = f'<div class="avisos"><b>Avisos del análisis:</b><ul>{items}</ul></div>'
    # Boton flotante de descarga (solo en la web; el informe ya es autocontenido).
    descarga_html = _BOTON_DESCARGA if boton_descarga else ""

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Radar de Cartera — Informe</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0b0f17; color: #e5e9f0; line-height: 1.5; padding: 20px; }}
  .wrap {{ max-width: 1100px; margin: 0 auto; }}
  .aviso {{ background: #1a1207; border: 1px solid #7c5e10; border-radius: 12px;
    padding: 14px 16px; font-size: 12.5px; color: #f4d58d; margin-bottom: 20px; }}
  .aviso b {{ color: #fbbf24; }}
  .pack {{ background: #101a2b; border: 1px solid #22304a; border-radius: 12px;
    padding: 12px 16px; font-size: 11.5px; color: #9fb0c3; margin-bottom: 14px; }}
  .avisos {{ background: #16130a; border: 1px solid #4a3d13; border-radius: 12px;
    padding: 10px 16px; font-size: 12px; color: #d9c58a; margin-bottom: 16px; }}
  .avisos ul {{ margin: 6px 0 0 18px; }}
  .avisos b {{ color: #f4d58d; }}
  header {{ display: flex; align-items: baseline; justify-content: space-between;
    flex-wrap: wrap; gap: 10px; margin-bottom: 18px; }}
  h1 {{ font-size: 22px; font-weight: 650; letter-spacing: .2px; }}
  h1 span {{ color: #2dd4bf; }}
  .meta {{ color: #8b97a8; font-size: 13px; }}
  .badge {{ background: #12332e; color: #2dd4bf; border: 1px solid #2dd4bf55;
    padding: 4px 10px; border-radius: 999px; font-size: 11.5px; font-weight: 600; }}
  .top {{ display: grid; grid-template-columns: 420px 1fr; gap: 18px; margin-bottom: 18px; }}
  .radar-panel {{ background: #131926; border: 1px solid #1f2937; border-radius: 16px; padding: 14px; }}
  .radar-panel h2, .cards h2, .detalle h2 {{ font-size: 13px; color: #8b97a8; font-weight: 600;
    text-transform: uppercase; letter-spacing: .6px; margin-bottom: 8px; }}
  .cards {{ display: flex; flex-direction: column; }}
  .card-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .card {{ background: #131926; border: 1px solid #1f2937; border-radius: 14px; padding: 13px 14px; }}
  .card-head {{ display: flex; align-items: center; gap: 8px; margin-bottom: 9px; }}
  .num {{ width: 22px; height: 22px; border-radius: 6px; background: #1c2636; color: #8b97a8;
    font-size: 12px; font-weight: 700; display: grid; place-items: center; flex: none; }}
  .card-title {{ font-size: 14px; font-weight: 600; flex: 1; }}
  .chip {{ font-size: 11px; font-weight: 700; padding: 2px 9px; border-radius: 999px;
    border: 1px solid; text-transform: uppercase; letter-spacing: .4px; }}
  .bar {{ position: relative; height: 20px; background: #0e1420; border-radius: 6px;
    overflow: hidden; margin-bottom: 9px; }}
  .bar-fill {{ height: 100%; border-radius: 6px; transition: width .3s; }}
  .bar-lbl {{ position: absolute; right: 8px; top: 0; line-height: 20px; font-size: 11px;
    color: #cbd5e1; font-variant-numeric: tabular-nums; }}
  .frase {{ font-size: 12.5px; color: #c3ccd9; margin-bottom: 8px; }}
  .conf {{ font-size: 11px; font-weight: 600; }}
  .conf-ok {{ color: #34d399; }}
  .conf-fragil {{ color: #fbbf24; }}
  .detalle, .graficos {{ margin-top: 18px; }}
  .graficos h2 {{ font-size: 13px; color: #8b97a8; font-weight: 600; text-transform: uppercase;
    letter-spacing: .6px; margin-bottom: 8px; }}
  .detalle-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; align-items: start; }}
  .detbox.wide {{ grid-column: 1 / -1; }}
  .detbox {{ background: #131926; border: 1px solid #1f2937; border-radius: 14px; padding: 14px; }}
  .detbox h3 {{ font-size: 13px; font-weight: 600; margin-bottom: 10px; color: #e5e9f0; }}
  .det-note {{ font-size: 12px; color: #9fb0c3; margin: 8px 0; }}
  .det-note b {{ color: #e5e9f0; }}
  .mb-row {{ display: flex; align-items: center; gap: 8px; margin-bottom: 7px; font-size: 12px; }}
  .mb-lbl {{ width: 120px; color: #9fb0c3; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .mb-track {{ flex: 1; height: 10px; background: #0e1420; border-radius: 5px; overflow: hidden; }}
  .mb-fill {{ height: 100%; border-radius: 5px; }}
  .mb-val {{ width: 62px; text-align: right; color: #cbd5e1; font-variant-numeric: tabular-nums; }}
  .narrativa {{ background: linear-gradient(180deg,#101a2b,#131926); border: 1px solid #22304a;
    border-radius: 16px; padding: 16px 18px; margin-bottom: 18px; }}
  .narr-head {{ display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }}
  .narr-head h2 {{ font-size: 13px; color: #2dd4bf; font-weight: 700; text-transform: uppercase; letter-spacing: .6px; }}
  .narr-fuente {{ font-size: 11px; color: #6b7688; }}
  .narr-titular {{ font-size: 16px; font-weight: 650; margin: 8px 0 6px; color: #e5e9f0; }}
  .narr-resumen {{ font-size: 13.5px; color: #c3ccd9; }}
  .narr-esc {{ margin-top: 10px; }}
  .narr-esc summary {{ cursor: pointer; font-size: 12px; font-weight: 600; color: #fbbf24; }}
  .narr-esc ul {{ margin: 8px 0 0 18px; }}
  .narr-esc li {{ font-size: 12px; color: #9fb0c3; margin-bottom: 4px; }}
  .lab {{ margin-top: 18px; border: 1px dashed #7c5e10; border-radius: 16px; padding: 4px 16px 16px; }}
  .lab h2 {{ font-size: 13px; color: #8b97a8; font-weight: 600; text-transform: uppercase; letter-spacing: .6px; margin: 10px 0 8px; }}
  .lab-aviso {{ background: #1a1207; color: #fbbf24; border-radius: 0 0 10px 10px; padding: 6px 12px;
    font-size: 11.5px; font-weight: 700; margin: 0 -16px 6px; text-align: center; }}
  .lab-tabla {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 4px; }}
  .lab-tabla th {{ color: #8b97a8; text-align: left; font-weight: 600; padding: 4px 6px; border-bottom: 1px solid #22304a; }}
  .lab-tabla td {{ padding: 4px 6px; border-bottom: 1px solid #161f2e; color: #cbd5e1; }}
  .frag-alta {{ color: #f87171; font-weight: 700; }}
  .frag-ok {{ color: #34d399; }}
  .lab-excl {{ margin: 4px 0 0 16px; }}
  .lab-excl li {{ font-size: 11.5px; color: #9fb0c3; margin-bottom: 3px; }}
  footer {{ margin-top: 22px; padding-top: 14px; border-top: 1px solid #1f2937;
    color: #6b7688; font-size: 11.5px; text-align: center; }}
  #dl-btn {{ position: fixed; right: 18px; bottom: 18px; z-index: 40; background: #2dd4bf;
    color: #06231f; border: none; border-radius: 999px; padding: 11px 18px; font-size: 13.5px;
    font-weight: 700; cursor: pointer; box-shadow: 0 6px 20px rgba(0,0,0,.45); font-family: inherit; }}
  #dl-btn:hover {{ background: #34e0cb; }}
  @media print {{ #dl-btn {{ display: none; }} }}
  @media (max-width: 820px) {{
    .top {{ grid-template-columns: 1fr; }}
    .card-grid, .detalle-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="aviso"><b>DIAGNÓSTICO EDUCATIVO. NO ES CONSEJO DE INVERSIÓN.</b><br>{aviso_largo}</div>
  {pack_html}
  {avisos_html}

  <header>
    <div>
      <h1>Radar de <span>Cartera</span></h1>
      <div class="meta">Informe de riesgo · Fases 1-3 · moneda base {_c(moneda_base)}</div>
    </div>
    <span class="badge">7 ejes diagnósticos</span>
  </header>

  {narrativa_html}

  <div class="top">
    <div class="radar-panel">
      <h2>Radar de riesgo · 7 ejes</h2>
      {radar}
    </div>
    <div class="cards">
      <h2>Ejes (mayor = más riesgo)</h2>
      <div class="card-grid">{tarjetas}</div>
    </div>
  </div>

  {graficos}

  {laboratorio_html}

  <div class="detalle">
    <h2>Detalle cuantitativo</h2>
    {detalle}
  </div>

  <footer>{_c(AVISO_CORTO)} · Cálculos deterministas (numpy/pandas/scipy) · datos de ejemplo sintéticos</footer>
</div>
{descarga_html}
</body>
</html>"""
