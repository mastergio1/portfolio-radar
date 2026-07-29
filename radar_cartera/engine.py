"""Motor compartido: el pipeline de analisis, sin CLI ni web.

`cli.main()` y la web app (`webapp.py`) llaman ambos a `analizar()`, asi que la
matematica de riesgo se calcula en UN solo lugar (principio 2: el numero lo hace
el nucleo determinista, nunca se duplica ni se delega).

Entrada: `ParametrosAnalisis` (rutas de CSV o buffers file-like que pandas.read_csv
acepte, mas opciones). Salida: `ResultadoAnalisis` con las 7 dimensiones, las series
para los graficos, la narrativa, el laboratorio (opcional) y los avisos recolectados
(en vez de imprimir a stderr, para que la web tambien los pueda mostrar).

Errores duros se levantan como excepciones tipadas para que cada frontera decida:
  - `ErrorParametros`  -> CLI exit 2 / HTTP 400
  - `Fase0NoSuperada`  -> CLI exit 3 / HTTP 403 (regla bloqueante del spec)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from radar_cartera.core import (
    concentration,
    currency_risk,
    diversification,
    factor_exposure,
    projections,
    sequence_risk,
    shock_resistance,
    tail_risk,
)
from radar_cartera.core.fragility import Confianza
from radar_cartera.data import (
    DatosInsuficientes,
    cargar_cartera,
    cargar_factores,
    cargar_fx_series,
    cargar_retornos_desde_precios,
    componente_fx_cartera,
    exposicion_por_moneda,
    retornos_cartera,
    retornos_desde_precios_df,
)
from radar_cartera.datasources import ErrorFuente
from radar_cartera.laboratory import SinShrinkage, laboratorio
from radar_cartera.narrative import generar_narrativa
from radar_cartera.packs import Fase0NoSuperada, Pack, obtener_pack


class ErrorParametros(Exception):
    """Parametros invalidos o datos de entrada que no se pueden cargar (frontera -> 2/400)."""


def parse_fx(texto: str | None) -> dict[str, float]:
    """'USD=950,EUR=1050' -> {'USD': 950.0, 'EUR': 1050.0}. Vacio -> {}."""
    if not texto:
        return {}
    fx: dict[str, float] = {}
    for par in texto.split(","):
        par = par.strip()
        if not par:
            continue
        moneda, _, valor = par.partition("=")
        try:
            fx[moneda.strip().upper()] = float(valor)
        except ValueError as e:
            raise ErrorParametros(f"Tipo de cambio invalido en '{par}': {e}") from e
    return fx


def _sin_dato(motivo: str) -> Confianza:
    return Confianza(fragil=True, calculable=False, motivos=(motivo,))


@dataclass
class ParametrosAnalisis:
    """Todo lo que el motor necesita. Las rutas pueden ser str o buffers file-like."""

    cartera: Any                      # ruta CSV o buffer (obligatorio)
    moneda_base: str | None = None    # si falta, se toma del pack
    pack_id: str | None = None
    desde: str | None = None
    hasta: str | None = None
    comercial: bool = False
    precios: Any | None = None        # ruta CSV o buffer
    factores: Any | None = None
    fx: dict[str, float] = field(default_factory=dict)
    fx_series: Any | None = None
    confianza: float = 0.95
    retiro_mensual: float = 0.0
    laboratorio: bool = False
    usar_llm: bool = False


@dataclass
class ResultadoAnalisis:
    moneda_base: str
    dims: dict[str, Any]
    series: dict[str, Any] | None
    narrativa: Any
    laboratorio: Any
    pack: Pack | None
    avisos: list[str]


def resolver_pack(pack_id: str | None, comercial: bool) -> Pack | None:
    """Carga el pack y aplica la Fase 0 (bloqueante). None si no se pide pack.

    Levanta ErrorParametros si el pack no existe y Fase0NoSuperada si el gate bloquea.
    """
    if not pack_id:
        return None
    try:
        pack = obtener_pack(pack_id)
    except KeyError as e:
        raise ErrorParametros(str(e)) from e
    pack.verificar_fase0(comercial=comercial)   # puede levantar Fase0NoSuperada
    return pack


def analizar(params: ParametrosAnalisis) -> ResultadoAnalisis:
    """Corre las 7 dimensiones + narrativa (+ laboratorio) y devuelve el resultado.

    No imprime nada: los avisos no fatales se recolectan en `resultado.avisos`.
    """
    avisos: list[str] = []

    if not (0.5 < params.confianza < 1.0):
        raise ErrorParametros("La confianza del VaR/CVaR debe estar entre 0.5 y 1.0.")

    pack = resolver_pack(params.pack_id, params.comercial)   # Fase 0 bloqueante
    moneda_base = params.moneda_base or (pack.moneda_base if pack else None)
    if not moneda_base:
        raise ErrorParametros("Falta la moneda base (indicala o elige un pack que la traiga).")

    try:
        cartera = cargar_cartera(params.cartera, moneda_base)
        pesos = cartera.pesos(params.fx)
        capital_base = float(cartera.montos_en_base(params.fx).sum())
        exposicion = exposicion_por_moneda(cartera, params.fx)
    except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
        raise ErrorParametros(f"No se pudo cargar la cartera: {e}") from e

    conc = concentration.calcular(pesos)
    # Dimension 7: la exposicion por moneda se calcula siempre (solo pesos + moneda).
    cur = currency_risk.calcular(exposicion, cartera.moneda_base)

    div = tail = seq = shocks = factores_res = None
    series = None
    lab_res = None
    fuente_pack = pack.cargar_precios if (pack and pack.cargar_precios) else None
    tiene_precios = bool(params.precios) or fuente_pack is not None

    if params.laboratorio and not tiene_precios:
        avisos.append("El laboratorio requiere precios (--precios o un pack con fuente); se omite.")

    if not tiene_precios:
        motivo = "No hay precios; se requieren series de retornos."
        div, tail, seq, shocks, factores_res = _dims_sin_dato(_sin_dato(motivo), motivo, params.confianza)
    else:
        try:
            if params.precios is not None:
                ret = cargar_retornos_desde_precios(params.precios, cartera.instrumentos)
            else:
                precios_df = fuente_pack(cartera.instrumentos, params.desde, params.hasta)
                ret = retornos_desde_precios_df(precios_df, cartera.instrumentos)
            r_cartera = retornos_cartera(ret, pesos)
            div = diversification.calcular(ret.df, ret.n_obs)
            tail = tail_risk.calcular(r_cartera, ret.n_obs, params.confianza)
            seq = sequence_risk.calcular(
                r_cartera, ret.n_obs, capital_base=capital_base, retiro_mensual=params.retiro_mensual,
            )

            factores_df = None
            if params.factores is not None:
                try:
                    factores_df = cargar_factores(params.factores, r_cartera.index)
                except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
                    avisos.append(f"Factores no usados: {e}")
            factores_res = factor_exposure.calcular(r_cartera, ret.df, pesos, ret.n_obs, factores_df)
            shocks = shock_resistance.calcular(r_cartera, ret.n_obs, beta_mercado=factores_res.beta_mercado)

            # Dim 7: si hay series FX, se descompone la varianza atribuible al tipo de cambio.
            fx_series = None
            if params.fx_series is not None:
                try:
                    fx_series = cargar_fx_series(params.fx_series)
                except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
                    avisos.append(f"Series FX no usadas: {e}")
            elif pack is not None and getattr(pack, "cargar_fx", None):
                try:
                    monedas = [m for m in exposicion.index if m != cartera.moneda_base]
                    fx_series = pack.cargar_fx(monedas, params.desde, params.hasta)
                except Exception as e:  # red/credenciales; el eje 7 sigue con solo exposicion
                    avisos.append(f"FX del pack no disponible: {e}")
            if fx_series:
                comp_fx = componente_fx_cartera(exposicion, fx_series, cartera.moneda_base, r_cartera.index)
                cur = currency_risk.calcular(
                    exposicion, cartera.moneda_base, componente_fx=comp_fx, retorno_base=r_cartera,
                )

            # Bundle de series para los graficos del informe visual (solo HTML).
            proy = projections.montecarlo_trayectorias(r_cartera.to_numpy())
            series = {
                "retorno": r_cartera.to_numpy(),
                "corr": ret.df.corr().to_numpy() if ret.df.shape[1] > 1 else None,
                "etiquetas": list(ret.df.columns),
                "proyeccion": proy,
            }

            if params.laboratorio:
                try:
                    lab_res = laboratorio(ret.df)
                except SinShrinkage as e:
                    avisos.append(f"Laboratorio (Zona B) no disponible: {e}")
        except (DatosInsuficientes, ValueError, FileNotFoundError, ErrorFuente) as e:
            div, tail, seq, shocks, factores_res = _dims_sin_dato(_sin_dato(str(e)), str(e), params.confianza)

    dims = dict(conc=conc, div=div, tail=tail, shocks=shocks, seq=seq, factores=factores_res, cur=cur)
    narrativa = generar_narrativa(cartera.moneda_base, dims, usar_llm=params.usar_llm)
    return ResultadoAnalisis(
        moneda_base=cartera.moneda_base,
        dims=dims,
        series=series,
        narrativa=narrativa,
        laboratorio=lab_res,
        pack=pack,
        avisos=avisos,
    )


def _dims_sin_dato(conf: Confianza, motivo: str, confianza: float):
    """Placeholders 'sin dato' para las dimensiones que necesitan precios."""
    div = diversification.ResultadoDiversificacion(
        None, None, None, None, None, conf.etiqueta, conf,
        f"Diversificacion real: sin dato ({motivo}).")
    tail = tail_risk.ResultadoRiesgoCola(
        confianza, None, None, None, None, None, None, None, None, conf.etiqueta, conf,
        f"Riesgo de cola: sin dato ({motivo}).")
    seq = sequence_risk.ResultadoRiesgoSecuencia(
        None, None, None, False, None, None, None, None, None, None, conf.etiqueta, conf,
        f"Riesgo de secuencia: sin dato ({motivo}).")
    shocks = shock_resistance.ResultadoShocks(
        confianza=conf, banda=conf.etiqueta, frase=f"Resistencia a shocks: sin dato ({motivo}).")
    factores_res = factor_exposure.ResultadoFactores(
        confianza=conf, banda=conf.etiqueta, frase=f"Exposicion a factores: sin dato ({motivo}).")
    return div, tail, seq, shocks, factores_res
