"""Graficos en SVG autocontenido (sin JS, sin librerias de red).

Funciones puras: reciben numeros que ya calculo el nucleo y devuelven un <svg>.
No calculan riesgo ni deciden nada; solo dibujan. Paleta consistente con el informe.
"""

from __future__ import annotations

import html

import numpy as np

TEAL = "#2dd4bf"
BLUE = "#60a5fa"
RED = "#f87171"
GREEN = "#34d399"
AMBER = "#fbbf24"
GRID = "#243044"
MUTED = "#8b97a8"
TEXT = "#cbd5e1"


def _c(t) -> str:
    return html.escape(str(t))


def _svg(cuerpo: str, w: int = 380, h: int = 200, etq: str = "") -> str:
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" height="auto" '
            f'preserveAspectRatio="xMidYMid meet" role="img" aria-label="{_c(etq)}">{cuerpo}</svg>')


def _lin(v, lo, hi, a, b):
    if hi == lo:
        return (a + b) / 2
    return a + (v - lo) * (b - a) / (hi - lo)


# --------------------------- Fan chart Monte Carlo ---------------------------

def fan_montecarlo(proj) -> str:
    """Abanico de trayectorias: banda p5-p95, banda p25-p75, mediana y algunos caminos."""
    if proj is None or proj.confianza is None or not proj.confianza.calculable:
        return _placeholder("Monte Carlo: sin dato suficiente")

    w, h = 380, 210
    pl, pr, pt, pb = 40, 12, 14, 24
    t = proj.t
    todos = np.concatenate([proj.bandas[5], proj.bandas[95]])
    lo, hi = float(todos.min()), float(todos.max())
    x = lambda i: _lin(i, t[0], t[-1], pl, w - pr)
    y = lambda v: _lin(v, lo, hi, h - pb, pt)

    def banda(p_lo, p_hi, fill):
        arriba = " ".join(f"{x(t[i]):.1f},{y(proj.bandas[p_hi][i]):.1f}" for i in range(len(t)))
        abajo = " ".join(f"{x(t[i]):.1f},{y(proj.bandas[p_lo][i]):.1f}" for i in range(len(t) - 1, -1, -1))
        return f'<polygon points="{arriba} {abajo}" fill="{fill}" stroke="none"/>'

    piezas = [_marco(w, h, pl, pr, pt, pb)]
    # Lineas de referencia horizontales (multiplos del capital).
    for mult in _ticks(lo, hi):
        yy = y(mult)
        piezas.append(f'<line x1="{pl}" y1="{yy:.1f}" x2="{w-pr}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        piezas.append(f'<text x="{pl-5}" y="{yy+3:.1f}" fill="{MUTED}" font-size="9" text-anchor="end">{mult:.2f}x</text>')

    piezas.append(banda(5, 95, "rgba(45,212,191,0.12)"))
    piezas.append(banda(25, 75, "rgba(45,212,191,0.22)"))
    # Caminos individuales tenues.
    for cam in proj.caminos:
        pts = " ".join(f"{x(t[i]):.1f},{y(cam[i]):.1f}" for i in range(len(t)))
        piezas.append(f'<polyline points="{pts}" fill="none" stroke="{TEAL}" stroke-width="0.5" opacity="0.35"/>')
    # Mediana.
    med = " ".join(f"{x(t[i]):.1f},{y(proj.bandas[50][i]):.1f}" for i in range(len(t)))
    piezas.append(f'<polyline points="{med}" fill="none" stroke="{TEAL}" stroke-width="2"/>')

    # Etiquetas terminales p5/p50/p95.
    for p, col in ((95, GREEN), (50, TEAL), (5, RED)):
        yy = y(proj.bandas[p][-1])
        piezas.append(f'<text x="{w-pr-2}" y="{yy-3:.1f}" fill="{col}" font-size="9" '
                      f'text-anchor="end">p{p} {proj.bandas[p][-1]:.2f}x</text>')
    piezas.append(f'<text x="{pl}" y="{h-6}" fill="{MUTED}" font-size="9">0</text>')
    piezas.append(f'<text x="{w-pr}" y="{h-6}" fill="{MUTED}" font-size="9" text-anchor="end">~1 año</text>')
    return _svg("".join(piezas), w, h, "Simulacion Monte Carlo de trayectorias")


# --------------------------- Distribucion de retornos ---------------------------

def histograma_retornos(r: np.ndarray, var: float, cvar: float, conf: float) -> str:
    """Histograma de retornos diarios con VaR y CVaR marcados y curva normal de referencia."""
    r = np.asarray(r, dtype=float)
    if r.size < 2:
        return _placeholder("Distribucion: sin dato")
    w, h = 380, 210
    pl, pr, pt, pb = 30, 12, 14, 24
    nbins = 41
    cuentas, bordes = np.histogram(r, bins=nbins)
    lo, hi = float(bordes[0]), float(bordes[-1])
    cmax = float(cuentas.max()) or 1.0
    x = lambda v: _lin(v, lo, hi, pl, w - pr)
    y = lambda v: _lin(v, 0, cmax, h - pb, pt)

    piezas = [_marco(w, h, pl, pr, pt, pb)]
    for i in range(nbins):
        x0, x1 = x(bordes[i]), x(bordes[i + 1])
        yy = y(cuentas[i])
        centro = (bordes[i] + bordes[i + 1]) / 2
        col = RED if centro <= -var else "#33507a"
        piezas.append(f'<rect x="{x0:.1f}" y="{yy:.1f}" width="{max(x1-x0-1,0.5):.1f}" '
                      f'height="{h-pb-yy:.1f}" fill="{col}"/>')

    # Curva normal de referencia escalada.
    mu, sigma = float(r.mean()), float(r.std(ddof=1))
    if sigma > 0:
        ancho_bin = (hi - lo) / nbins
        xs = np.linspace(lo, hi, 120)
        pdf = np.exp(-0.5 * ((xs - mu) / sigma) ** 2) / (sigma * np.sqrt(2 * np.pi))
        escala = r.size * ancho_bin
        pts = " ".join(f"{x(xv):.1f},{y(pv*escala):.1f}" for xv, pv in zip(xs, pdf))
        piezas.append(f'<polyline points="{pts}" fill="none" stroke="{MUTED}" stroke-width="1.2" stroke-dasharray="3,2"/>')

    # Lineas VaR y CVaR.
    xv = x(-var)
    piezas.append(f'<line x1="{xv:.1f}" y1="{pt}" x2="{xv:.1f}" y2="{h-pb}" stroke="{AMBER}" stroke-width="1.5"/>')
    piezas.append(f'<text x="{xv:.1f}" y="{pt+9}" fill="{AMBER}" font-size="9" text-anchor="middle">VaR {var*100:.1f}%</text>')
    xc = x(-cvar)
    piezas.append(f'<line x1="{xc:.1f}" y1="{pt}" x2="{xc:.1f}" y2="{h-pb}" stroke="{RED}" stroke-width="1.5" stroke-dasharray="2,2"/>')
    piezas.append(f'<text x="{xc:.1f}" y="{h-pb+11}" fill="{RED}" font-size="9" text-anchor="middle">CVaR {cvar*100:.1f}%</text>')
    piezas.append(f'<text x="{pl}" y="{h-6}" fill="{MUTED}" font-size="9">{lo*100:.1f}%</text>')
    piezas.append(f'<text x="{w-pr}" y="{h-6}" fill="{MUTED}" font-size="9" text-anchor="end">{hi*100:.1f}%</text>')
    return _svg("".join(piezas), w, h, "Distribucion de retornos diarios")


# --------------------------- Heatmap de correlacion ---------------------------

def heatmap_correlacion(corr: np.ndarray, etiquetas: list[str]) -> str:
    k = len(etiquetas)
    if k < 2:
        return _placeholder("Correlacion: una sola posicion")
    lado = min(30, int(300 / k))
    ml, mt = 74, 20
    w = ml + lado * k + 10
    h = mt + lado * k + 60
    piezas = []
    for i in range(k):
        for j in range(k):
            c = float(corr[i, j])
            piezas.append(f'<rect x="{ml+j*lado}" y="{mt+i*lado}" width="{lado-1}" height="{lado-1}" '
                          f'fill="{_color_corr(c)}"/>')
        piezas.append(f'<text x="{ml-4}" y="{mt+i*lado+lado/2+3:.1f}" fill="{MUTED}" font-size="8" '
                      f'text-anchor="end">{_c(_corto(etiquetas[i]))}</text>')
        piezas.append(f'<text x="{ml+i*lado+lado/2:.1f}" y="{mt+k*lado+12}" fill="{MUTED}" font-size="8" '
                      f'text-anchor="middle" transform="rotate(45 {ml+i*lado+lado/2:.1f} {mt+k*lado+12})">{_c(_corto(etiquetas[i]))}</text>')
    # Leyenda de escala.
    ly = mt + k * lado + 34
    for n, frac in enumerate(np.linspace(0, 1, 40)):
        c = -1 + 2 * frac
        piezas.append(f'<rect x="{ml+n*3}" y="{ly}" width="3" height="8" fill="{_color_corr(c)}"/>')
    piezas.append(f'<text x="{ml}" y="{ly+20}" fill="{MUTED}" font-size="8">-1</text>')
    piezas.append(f'<text x="{ml+120}" y="{ly+20}" fill="{MUTED}" font-size="8" text-anchor="end">+1 correlacion</text>')
    return _svg("".join(piezas), w, h, "Matriz de correlacion")


# --------------------------- Curva de patrimonio y drawdown ---------------------------

def curva_patrimonio(retorno: np.ndarray) -> str:
    r = np.asarray(retorno, dtype=float)
    if r.size < 2:
        return _placeholder("Patrimonio: sin dato")
    wealth = np.cumprod(1.0 + r)
    w, h, pl, pr, pt, pb = 380, 150, 34, 10, 12, 18
    lo, hi = float(wealth.min()), float(wealth.max())
    x = lambda i: _lin(i, 0, len(wealth) - 1, pl, w - pr)
    y = lambda v: _lin(v, lo, hi, h - pb, pt)
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(wealth))
    area = f"{pl},{h-pb} " + pts + f" {w-pr},{h-pb}"
    piezas = [_marco(w, h, pl, pr, pt, pb),
              f'<polygon points="{area}" fill="rgba(45,212,191,0.12)"/>',
              f'<polyline points="{pts}" fill="none" stroke="{TEAL}" stroke-width="1.8"/>',
              f'<text x="{pl-4}" y="{y(hi)+3:.1f}" fill="{MUTED}" font-size="9" text-anchor="end">{hi:.2f}x</text>',
              f'<text x="{pl-4}" y="{y(lo)+3:.1f}" fill="{MUTED}" font-size="9" text-anchor="end">{lo:.2f}x</text>']
    return _svg("".join(piezas), w, h, "Curva de patrimonio")


def underwater_drawdown(retorno: np.ndarray) -> str:
    r = np.asarray(retorno, dtype=float)
    if r.size < 2:
        return _placeholder("Drawdown: sin dato")
    wealth = np.cumprod(1.0 + r)
    dd = wealth / np.maximum.accumulate(wealth) - 1.0
    w, h, pl, pr, pt, pb = 380, 150, 34, 10, 12, 18
    lo = float(dd.min())
    x = lambda i: _lin(i, 0, len(dd) - 1, pl, w - pr)
    y = lambda v: _lin(v, lo, 0, h - pb, pt)
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(dd))
    area = f"{pl},{y(0):.1f} " + pts + f" {w-pr},{y(0):.1f}"
    piezas = [_marco(w, h, pl, pr, pt, pb),
              f'<polygon points="{area}" fill="rgba(248,113,113,0.20)"/>',
              f'<polyline points="{pts}" fill="none" stroke="{RED}" stroke-width="1.5"/>',
              f'<line x1="{pl}" y1="{y(0):.1f}" x2="{w-pr}" y2="{y(0):.1f}" stroke="{GRID}" stroke-width="1"/>',
              f'<text x="{pl-4}" y="{y(lo)+3:.1f}" fill="{MUTED}" font-size="9" text-anchor="end">{lo*100:.0f}%</text>']
    return _svg("".join(piezas), w, h, "Drawdown bajo el agua")


# --------------------------- Frontera eficiente (Zona B, educativa) ---------------------------

def frontera_eficiente(puntos, marcados=None) -> str:
    """Curva de la frontera eficiente (vol vs retorno) con carteras marcadas.
    marcados: lista de (nombre, vol, ret). Es una simulacion educativa, no una guia."""
    if not puntos or len(puntos) < 2:
        return _placeholder("Frontera: sin dato")
    marcados = marcados or []
    w, h = 380, 220
    pl, pr, pt, pb = 44, 12, 14, 30
    vols = [p[0] for p in puntos] + [m[1] for m in marcados]
    rets = [p[1] for p in puntos] + [m[2] for m in marcados]
    vlo, vhi = min(vols), max(vols)
    rlo, rhi = min(rets), max(rets)
    x = lambda v: _lin(v, vlo, vhi, pl, w - pr)
    y = lambda v: _lin(v, rlo, rhi, h - pb, pt)

    piezas = [_marco(w, h, pl, pr, pt, pb)]
    # Eje 0% de retorno si esta en rango.
    if rlo < 0 < rhi:
        y0 = y(0.0)
        piezas.append(f'<line x1="{pl}" y1="{y0:.1f}" x2="{w-pr}" y2="{y0:.1f}" stroke="{GRID}" stroke-width="1" stroke-dasharray="3,2"/>')
    pts = " ".join(f"{x(v):.1f},{y(r):.1f}" for v, r in puntos)
    piezas.append(f'<polyline points="{pts}" fill="none" stroke="{TEAL}" stroke-width="2"/>')

    col = {"Minima varianza (GMV)": GREEN, "Maxima Sharpe (tangente)": AMBER,
           "Risk parity (riesgo repartido)": BLUE}
    for nombre, v, r in marcados:
        c = col.get(nombre, MUTED)
        piezas.append(f'<circle cx="{x(v):.1f}" cy="{y(r):.1f}" r="4.5" fill="{c}"/>')
        corto = nombre.split(" (")[0]
        piezas.append(f'<text x="{x(v):.1f}" y="{y(r)-8:.1f}" fill="{c}" font-size="8" text-anchor="middle">{_c(corto)}</text>')

    piezas.append(f'<text x="{(pl+w-pr)/2:.0f}" y="{h-6}" fill="{MUTED}" font-size="9" text-anchor="middle">volatilidad anual →</text>')
    piezas.append(f'<text x="{pl-6}" y="{y(rhi)+3:.1f}" fill="{MUTED}" font-size="9" text-anchor="end">{rhi*100:.0f}%</text>')
    piezas.append(f'<text x="{pl-6}" y="{y(rlo)+3:.1f}" fill="{MUTED}" font-size="9" text-anchor="end">{rlo*100:.0f}%</text>')
    return _svg("".join(piezas), w, h, "Frontera eficiente (simulacion educativa)")


# --------------------------- Auxiliares ---------------------------

def _marco(w, h, pl, pr, pt, pb) -> str:
    return (f'<rect x="{pl}" y="{pt}" width="{w-pl-pr}" height="{h-pt-pb}" '
            f'fill="#0e1420" stroke="{GRID}" stroke-width="1" rx="4"/>')


def _placeholder(txt: str) -> str:
    return _svg(f'<rect x="1" y="1" width="378" height="118" fill="#0e1420" stroke="{GRID}" rx="6"/>'
                f'<text x="190" y="64" fill="{MUTED}" font-size="12" text-anchor="middle">{_c(txt)}</text>',
                380, 120, txt)


def _ticks(lo, hi):
    paso = max(round((hi - lo) / 4, 2), 0.05)
    v = round(lo / paso) * paso
    out = []
    while v <= hi:
        if v >= lo:
            out.append(round(v, 2))
        v += paso
    return out or [round((lo + hi) / 2, 2)]


def _corto(s: str) -> str:
    # Para etiquetas que comparten prefijo (ACCIONES_CL, ACCIONES_US...), se conserva
    # el sufijo distintivo tras el ultimo guion bajo en vez de truncar por delante.
    if "_" in s:
        s = s.rsplit("_", 1)[-1]
    return s if len(s) <= 9 else s[:8] + "…"


def _color_corr(c: float) -> str:
    c = max(-1.0, min(1.0, c))
    if c >= 0:
        r, g, b = 255, int(255 - 120 * c), int(255 - 140 * c)   # blanco -> rojo
    else:
        r, g, b = int(255 + 195 * c), int(255 + 90 * c), 255     # blanco -> azul
    return f"rgb({r},{g},{b})"
