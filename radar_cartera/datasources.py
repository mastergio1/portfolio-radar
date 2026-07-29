"""Fuentes de datos reales para los packs de mercado.

- Stooq: precios historicos por CSV (uso personal/prototipo; ver packs.py). Cobertura
  amplia, sin API key.
- Banco Central de Chile (API BDE): series oficiales (Dolar Observado USD/CLP, tasas).
  Requiere registro (usuario/clave) y aceptar los terminos del BCCh.

Diseno testeable: cada loader recibe un 'cargador' inyectable (una funcion que dado un
URL devuelve texto). Por defecto usa urllib (stdlib, respeta HTTPS_PROXY). Asi el parsing
se prueba offline con fixtures, sin red.

NOTA DE ENTORNO: en este sandbox el egreso a sitios financieros esta denegado por
politica del proxy; estos loaders corren en el entorno del usuario (Mac/servidor).
"""

from __future__ import annotations

import io
import urllib.parse
import urllib.request
from collections.abc import Callable

import pandas as pd


class ErrorFuente(Exception):
    """Fallo al obtener o parsear datos de una fuente externa."""


def _cargar_url(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "radar-cartera/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:  # red, proxy, HTTP
        raise ErrorFuente(f"No se pudo obtener {url}: {e}") from e


# --------------------------- Stooq (precios) ---------------------------

def parse_stooq_csv(texto: str) -> pd.Series:
    """Parsea el CSV de Stooq (Date,Open,High,Low,Close,Volume) a una serie de cierres
    indexada por fecha. Devuelve serie vacia si Stooq responde 'N/D' o sin datos."""
    texto = texto.strip()
    if not texto or texto.upper().startswith("N/D") or "\n" not in texto:
        return pd.Series(dtype=float)
    df = pd.read_csv(io.StringIO(texto))
    cols = {c.lower(): c for c in df.columns}
    if "date" not in cols or "close" not in cols:
        raise ErrorFuente(f"CSV de Stooq inesperado (columnas: {list(df.columns)}).")
    s = pd.Series(
        pd.to_numeric(df[cols["close"]], errors="coerce").values,
        index=pd.to_datetime(df[cols["date"]], errors="coerce"),
    ).dropna()
    s.index.name = "fecha"
    return s


def stooq_precios(
    tickers: list[str],
    desde: str | None = None,
    hasta: str | None = None,
    cargador: Callable[[str], str] = _cargar_url,
) -> pd.DataFrame:
    """Descarga cierres diarios de Stooq para varios tickers -> DataFrame (fecha x ticker).

    Los tickers van en formato Stooq (p. ej. 'aapl.us', 'spy.us'). Fechas 'YYYY-MM-DD'.
    """
    series: dict[str, pd.Series] = {}
    for t in tickers:
        params = {"s": t.lower(), "i": "d"}
        if desde:
            params["d1"] = desde.replace("-", "")
        if hasta:
            params["d2"] = hasta.replace("-", "")
        url = "https://stooq.com/q/d/l/?" + urllib.parse.urlencode(params)
        s = parse_stooq_csv(cargador(url))
        if s.empty:
            raise ErrorFuente(f"Stooq no devolvio datos para '{t}'. ¿Ticker correcto?")
        series[t] = s
    df = pd.DataFrame(series).sort_index()
    return df


# --------------------------- Banco Central de Chile (API BDE) ---------------------------

# Serie del Dolar Observado (USD/CLP). El codigo se pasa como parametro; este es el
# habitual, pero se deja configurable para no depender de un valor fijo.
SERIE_DOLAR_OBSERVADO = "F073.TCO.PRE.Z.D"


def parse_bcch_json(payload: dict) -> pd.Series:
    """Parsea la respuesta JSON del API BDE del BCCh a una serie (fecha -> valor)."""
    series = payload.get("Series") or {}
    obs = series.get("Obs") or payload.get("Obs") or []
    fechas, valores = [], []
    for o in obs:
        v = o.get("value")
        if v in (None, "", "NaN"):
            continue
        try:
            valores.append(float(str(v).replace(",", ".")))
        except ValueError:
            continue
        fechas.append(o.get("indexDateString") or o.get("date"))
    s = pd.Series(valores, index=pd.to_datetime(fechas, dayfirst=True, errors="coerce")).dropna()
    s.index.name = "fecha"
    return s.sort_index()


def bcch_serie(
    serie_id: str,
    usuario: str,
    clave: str,
    desde: str | None = None,
    hasta: str | None = None,
    cargador: Callable[[str], str] = _cargar_url,
) -> pd.Series:
    """Descarga una serie del API BDE del BCCh. Requiere credenciales (registro previo).

    Ej: bcch_serie(SERIE_DOLAR_OBSERVADO, usuario, clave, '2023-01-01', '2024-12-31').
    """
    import json

    base = "https://si3.bcentral.cl/SieteRestWS/SieteRestWS.ashx"
    params = {"user": usuario, "pass": clave, "function": "GetSeries",
              "timeseries": serie_id, "locale": "es-CL"}
    if desde:
        params["firstdate"] = desde
    if hasta:
        params["lastdate"] = hasta
    url = base + "?" + urllib.parse.urlencode(params)
    payload = json.loads(cargador(url))
    codigo = payload.get("Codigo")
    if codigo not in (None, 0):
        raise ErrorFuente(f"BCCh devolvio codigo {codigo}: {payload.get('Descripcion')}")
    return parse_bcch_json(payload)
