"""Carga de la cartera y de las series de precios. Contrato de datos (spec v2 4bis).

La moneda base es una decision explicita del usuario, no un supuesto oculto:
- Para los pesos: los montos en otra moneda se convierten a la base con un tipo de
  cambio spot antes de calcular participaciones.
- Para los retornos: los precios en otra moneda se convierten a la base con la
  serie FX alineada por fecha, ANTES de calcular retornos.

Nada se rellena por interpolacion silenciosa. Los dias no comunes entre calendarios
se descartan de forma explicita y se reportan.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


class DatosInsuficientes(Exception):
    """Se levanta cuando faltan datos para cumplir el contrato (no se inventa nada)."""


@dataclass(frozen=True)
class Posicion:
    instrumento: str
    monto: float          # en la moneda original de la posicion
    moneda: str           # ISO, p. ej. "CLP", "USD"


@dataclass(frozen=True)
class Cartera:
    posiciones: tuple[Posicion, ...]
    moneda_base: str

    @property
    def instrumentos(self) -> list[str]:
        return [p.instrumento for p in self.posiciones]

    def montos_en_base(self, fx_spot: dict[str, float] | None = None) -> pd.Series:
        """Monto de cada posicion convertido a la moneda base.

        fx_spot: unidades de moneda base por 1 unidad de la moneda de la posicion,
        p. ej. {"USD": 950.0} si la base es CLP y 1 USD = 950 CLP. La base siempre
        vale 1. Si una moneda distinta de la base no tiene tipo de cambio, es un
        error explicito: no se asume paridad.
        """
        fx_spot = dict(fx_spot or {})
        fx_spot.setdefault(self.moneda_base, 1.0)
        valores = {}
        for p in self.posiciones:
            if p.moneda not in fx_spot:
                raise DatosInsuficientes(
                    f"Falta tipo de cambio spot {p.moneda}->{self.moneda_base} "
                    f"para '{p.instrumento}'. No se asume paridad."
                )
            valores[p.instrumento] = p.monto * fx_spot[p.moneda]
        return pd.Series(valores, dtype=float)

    def pesos(self, fx_spot: dict[str, float] | None = None) -> pd.Series:
        """Participacion de cada instrumento (suma 1), calculada en moneda base."""
        montos = self.montos_en_base(fx_spot)
        total = montos.sum()
        if total <= 0:
            raise DatosInsuficientes("El valor total de la cartera no es positivo.")
        return montos / total


def cargar_cartera(ruta_csv: str, moneda_base: str) -> Cartera:
    """Lee una cartera desde CSV.

    Columnas requeridas: instrumento, monto. Columna opcional: moneda
    (si falta, se asume la moneda base para todas las posiciones y se documenta
    que no hubo conversion). Filas con monto no positivo se rechazan.
    """
    df = pd.read_csv(ruta_csv)
    df.columns = [c.strip().lower() for c in df.columns]
    faltantes = {"instrumento", "monto"} - set(df.columns)
    if faltantes:
        raise DatosInsuficientes(
            f"El CSV de cartera debe tener columnas {sorted(faltantes)} (min: instrumento, monto)."
        )
    if "moneda" not in df.columns:
        df["moneda"] = moneda_base

    df["instrumento"] = df["instrumento"].astype(str).str.strip()
    df["moneda"] = df["moneda"].astype(str).str.strip().str.upper()
    df["monto"] = pd.to_numeric(df["monto"], errors="coerce")

    if df["monto"].isna().any():
        malas = df.loc[df["monto"].isna(), "instrumento"].tolist()
        raise DatosInsuficientes(f"Montos no numericos en: {malas}")
    if (df["monto"] <= 0).any():
        malas = df.loc[df["monto"] <= 0, "instrumento"].tolist()
        raise DatosInsuficientes(f"Montos no positivos en: {malas}")
    if df["instrumento"].duplicated().any():
        dups = df.loc[df["instrumento"].duplicated(), "instrumento"].tolist()
        raise DatosInsuficientes(f"Instrumentos duplicados: {dups}")

    posiciones = tuple(
        Posicion(r.instrumento, float(r.monto), r.moneda) for r in df.itertuples()
    )
    return Cartera(posiciones=posiciones, moneda_base=moneda_base.strip().upper())


@dataclass(frozen=True)
class Retornos:
    """Retornos diarios en moneda base, ya alineados por fechas comunes."""

    df: pd.DataFrame            # columnas = instrumentos, index = fechas
    n_obs: int
    fechas_descartadas: int     # dias descartados por no ser comunes a todos

    @property
    def instrumentos(self) -> list[str]:
        return list(self.df.columns)


def cargar_retornos_desde_precios(
    ruta_csv: str,
    instrumentos: list[str],
) -> Retornos:
    """Lee un CSV de precios (fecha + una columna por instrumento) y calcula
    retornos diarios simples, usando solo fechas comunes a todos los instrumentos.

    Supuesto de Fase 1: los precios ya vienen expresados en la moneda base. La
    conversion FX de las series (spec 4bis / dimension 7) se activa en Fase 3;
    aqui se documenta el supuesto en vez de esconderlo.
    """
    df = pd.read_csv(ruta_csv)
    df.columns = [c.strip() for c in df.columns]
    col_fecha = df.columns[0]
    df[col_fecha] = pd.to_datetime(df[col_fecha], errors="coerce")
    if df[col_fecha].isna().any():
        raise DatosInsuficientes("Hay fechas no parseables en el CSV de precios.")
    df = df.set_index(col_fecha).sort_index()
    return retornos_desde_precios_df(df, instrumentos)


def retornos_desde_precios_df(precios_df: pd.DataFrame, instrumentos: list[str]) -> Retornos:
    """Calcula retornos diarios desde un DataFrame de precios (index=fecha, columnas=
    instrumentos), usando solo fechas comunes a todos. No interpola. Es el nucleo comun
    para CSV y para las fuentes de datos (packs)."""
    faltan = [i for i in instrumentos if i not in precios_df.columns]
    if faltan:
        raise DatosInsuficientes(
            f"Los precios no tienen columnas para: {faltan}. "
            "Estas dimensiones se marcaran como 'sin dato' en el informe."
        )
    precios = precios_df[instrumentos].apply(pd.to_numeric, errors="coerce")
    filas_totales = len(precios)
    precios_comunes = precios.dropna(how="any")     # solo fechas con precio para TODOS
    descartadas = filas_totales - len(precios_comunes)
    retornos = precios_comunes.pct_change().dropna(how="any")
    return Retornos(df=retornos, n_obs=len(retornos), fechas_descartadas=int(descartadas))


def retornos_cartera(retornos: Retornos, pesos: pd.Series) -> pd.Series:
    """Retorno diario de la cartera: combinacion ponderada de los retornos por activo.

    Los pesos se alinean a las columnas con datos y se renormalizan sobre ellas
    (si algun instrumento no tiene serie de precios, no puede pesar en el retorno).
    Es el insumo de las dimensiones 3 (cola) y 5 (secuencia), que miran el
    comportamiento del portafolio como un todo.
    """
    cols = retornos.instrumentos
    w = pesos.reindex(cols)
    if w.isna().any():
        faltan = w.index[w.isna()].tolist()
        raise DatosInsuficientes(
            f"Faltan retornos para {faltan}; no se puede formar el retorno de la cartera."
        )
    total = w.sum()
    if total <= 0:
        raise DatosInsuficientes("Los pesos de los instrumentos con datos no son positivos.")
    w = w / total  # renormaliza sobre los instrumentos con datos
    serie = retornos.df[cols].to_numpy() @ w.to_numpy()
    return pd.Series(serie, index=retornos.df.index, name="cartera")


def cargar_factores(ruta_csv: str, index_alinear: pd.Index) -> pd.DataFrame:
    """Lee un CSV de factores (fecha + una columna por factor, en RETORNOS diarios)
    y lo alinea a las fechas de los retornos de la cartera (interseccion, sin rellenar).

    Es el insumo de las dimensiones 4 (shocks) y 6 (factores).
    """
    df = pd.read_csv(ruta_csv)
    df.columns = [c.strip() for c in df.columns]
    col_fecha = df.columns[0]
    df[col_fecha] = pd.to_datetime(df[col_fecha], errors="coerce")
    if df[col_fecha].isna().any():
        raise DatosInsuficientes("Hay fechas no parseables en el CSV de factores.")
    df = df.set_index(col_fecha).sort_index()
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    alineado = df.reindex(index_alinear).dropna(how="any")
    if alineado.empty:
        raise DatosInsuficientes(
            "Los factores no comparten fechas con los retornos de la cartera."
        )
    return alineado


def cargar_fx_series(ruta_csv: str) -> dict[str, pd.Series]:
    """Lee un CSV de series FX (fecha + una columna por moneda, valor = unidades de moneda
    base por 1 unidad de esa moneda) -> dict moneda -> serie de niveles indexada por fecha.

    Es el insumo para la descomposicion de varianza del riesgo cambiario (dimension 7).
    """
    df = pd.read_csv(ruta_csv)
    df.columns = [c.strip() for c in df.columns]
    col_fecha = df.columns[0]
    df[col_fecha] = pd.to_datetime(df[col_fecha], errors="coerce")
    if df[col_fecha].isna().any():
        raise DatosInsuficientes("Hay fechas no parseables en el CSV de FX.")
    df = df.set_index(col_fecha).sort_index()
    series: dict[str, pd.Series] = {}
    for col in df.columns:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        s.index.name = "fecha"
        series[col.strip().upper()] = s
    return series


def componente_fx_cartera(
    exposicion: pd.Series,
    fx_series: dict[str, pd.Series],
    moneda_base: str,
    index: pd.Index,
) -> pd.Series:
    """Parte del retorno de la cartera atribuible al tipo de cambio.

    Para cada moneda distinta de la base con exposicion w_c, suma w_c * retorno del tipo de
    cambio de esa moneda (unidades de base por unidad de la moneda). Alineado al index de
    los retornos de la cartera; dias sin dato FX aportan 0. Es una aproximacion educativa
    que usa la exposicion como 'carga' cambiaria.
    """
    base = moneda_base.upper()
    comp = pd.Series(0.0, index=index)
    for c, w in exposicion.items():
        c = str(c).upper()
        if c == base or c not in fx_series:
            continue
        fx_ret = fx_series[c].sort_index().pct_change().reindex(index).fillna(0.0)
        comp = comp + float(w) * fx_ret
    return comp


def exposicion_por_moneda(cartera: Cartera, fx_spot: dict[str, float] | None = None) -> pd.Series:
    """Participacion de la cartera por moneda (suma 1), calculada en moneda base.

    Es la parte de la dimension 7 (riesgo cambiario) que se calcula solo con los
    pesos y la moneda de cada posicion: siempre disponible, como la concentracion.
    """
    montos = cartera.montos_en_base(fx_spot)
    monedas = pd.Series({p.instrumento: p.moneda for p in cartera.posiciones})
    por_moneda = montos.groupby(monedas).sum()
    return por_moneda / por_moneda.sum()
