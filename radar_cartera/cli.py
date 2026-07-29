"""Interfaz de linea de comandos — Fases 1-3.

Uso:
  python -m radar_cartera.cli --cartera examples/cartera_concentrada.csv \
      --moneda-base CLP --precios examples/precios_concentrada.csv \
      [--factores examples/factores_concentrada.csv] [--fx USD=950] \
      [--confianza 0.95] [--retiro-mensual 200000] [--html salida.html]

Dimensiones y sus datos minimos:
  1 Concentracion        -> solo pesos (siempre)
  2 Diversificacion real -> --precios
  3 Riesgo de cola       -> --precios
  4 Resistencia a shocks -> --precios (+ --factores para escenarios de mercado)
  5 Riesgo de secuencia  -> --precios (+ --retiro-mensual para sequence-of-returns)
  6 Exposicion a factores-> --precios (+ --factores para beta/alpha/R^2)
  7 Riesgo cambiario     -> pesos+moneda (exposicion siempre); FX var: pendiente serie
Sin los datos requeridos, cada dimension se declara "sin dato" en vez de inventar.
"""

from __future__ import annotations

import argparse
import sys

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
from radar_cartera.packs import Fase0NoSuperada, encabezado_pack, obtener_pack
from radar_cartera.narrative import generar_narrativa
from radar_cartera.report import informe, informe_laboratorio
from radar_cartera.report_html import informe_html


def _parse_fx(texto: str | None) -> dict[str, float]:
    if not texto:
        return {}
    fx: dict[str, float] = {}
    for par in texto.split(","):
        par = par.strip()
        if not par:
            continue
        moneda, _, valor = par.partition("=")
        fx[moneda.strip().upper()] = float(valor)
    return fx


def _sin_dato(motivo: str) -> Confianza:
    return Confianza(fragil=True, calculable=False, motivos=(motivo,))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="radar_cartera",
        description="Radar de Cartera (Fases 1-3). DIAGNOSTICO EDUCATIVO, NO consejo de inversion.",
    )
    p.add_argument("--cartera", required=True, help="CSV con columnas instrumento, monto [, moneda]")
    p.add_argument("--moneda-base", help="Moneda base, p. ej. CLP (si no, la del --pack)")
    p.add_argument("--pack", help="Pack de mercado (fuente + nota regulatoria + Fase 0). "
                                  "Ej: sintetico, stooq. Ver packs.packs_disponibles()")
    p.add_argument("--desde", help="Fecha inicial YYYY-MM-DD (para packs con fuente en linea)")
    p.add_argument("--hasta", help="Fecha final YYYY-MM-DD (para packs con fuente en linea)")
    p.add_argument("--comercial", action="store_true",
                   help="Declara uso COMERCIAL: la Fase 0 exige licencia comercial de la fuente")
    p.add_argument("--precios", help="CSV de precios (fecha + una columna por instrumento)")
    p.add_argument("--factores", help="CSV de factores en retornos (fecha + columnas de factores)")
    p.add_argument("--fx", help="Tipos de cambio spot a la base, p. ej. USD=950,EUR=1050")
    p.add_argument("--fx-series", dest="fx_series",
                   help="CSV de series FX (fecha + una columna por moneda) para descomponer la "
                        "varianza del riesgo cambiario (dim 7). En prod, el pack bcch-fx.")
    p.add_argument("--confianza", type=float, default=0.95, help="Nivel de confianza del VaR/CVaR (0-1)")
    p.add_argument("--retiro-mensual", type=float, default=0.0,
                   help="Retiro mensual en moneda base para medir sequence-of-returns risk")
    p.add_argument("--html", help="Ruta para escribir el informe visual en HTML")
    p.add_argument("--llm", action="store_true",
                   help="Redacta la narrativa con Claude (si hay credenciales); si no, usa plantillas")
    p.add_argument("--laboratorio", action="store_true",
                   help="Zona B: optimizacion EDUCATIVA (frontera, GMV, max-Sharpe, risk parity). "
                        "No es consejo. Requiere --precios. Pendiente de gate legal.")
    args = p.parse_args(argv)

    if not (0.5 < args.confianza < 1.0):
        print("ERROR: --confianza debe estar entre 0.5 y 1.0", file=sys.stderr)
        return 2

    # Pack de mercado (opcional): Fase 0 bloqueante + nota regulatoria + moneda base.
    pack = None
    if args.pack:
        try:
            pack = obtener_pack(args.pack)
            pack.verificar_fase0(comercial=args.comercial)   # bloquea segun uso y licencia
        except KeyError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 2
        except Fase0NoSuperada as e:
            print(f"FASE 0 (BLOQUEANTE): {e}", file=sys.stderr)
            return 3
    moneda_base = args.moneda_base or (pack.moneda_base if pack else None)
    if not moneda_base:
        print("ERROR: falta --moneda-base (o --pack para tomarla del pack).", file=sys.stderr)
        return 2

    try:
        cartera = cargar_cartera(args.cartera, moneda_base)
        fx = _parse_fx(args.fx)
        pesos = cartera.pesos(fx)
        capital_base = float(cartera.montos_en_base(fx).sum())
        exposicion = exposicion_por_moneda(cartera, fx)
    except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
        print(f"ERROR de datos: {e}", file=sys.stderr)
        return 2

    conc = concentration.calcular(pesos)
    # Dimension 7: la exposicion por moneda se calcula siempre (solo pesos+moneda).
    cur = currency_risk.calcular(exposicion, cartera.moneda_base)

    div = tail = seq = shocks = factores_res = None
    series = None
    lab_res = None
    # Los precios vienen de --precios (CSV) o de un pack con fuente en linea (cargar_precios).
    fuente_pack = pack.cargar_precios if (pack and pack.cargar_precios) else None
    tiene_precios = bool(args.precios) or fuente_pack is not None
    if args.laboratorio and not tiene_precios:
        print("AVISO: --laboratorio requiere precios (--precios o un pack con fuente); se omite.", file=sys.stderr)
    if not tiene_precios:
        motivo = "No hay precios (--precios o --pack con fuente); requiere series de retornos."
        conf = _sin_dato(motivo)
        div = diversification.ResultadoDiversificacion(None, None, None, None, None, conf.etiqueta, conf, f"Diversificacion real: sin dato ({motivo}).")
        tail = tail_risk.ResultadoRiesgoCola(args.confianza, None, None, None, None, None, None, None, None, conf.etiqueta, conf, f"Riesgo de cola: sin dato ({motivo}).")
        seq = sequence_risk.ResultadoRiesgoSecuencia(None, None, None, False, None, None, None, None, None, None, conf.etiqueta, conf, f"Riesgo de secuencia: sin dato ({motivo}).")
        shocks = shock_resistance.ResultadoShocks(confianza=conf, banda=conf.etiqueta, frase=f"Resistencia a shocks: sin dato ({motivo}).")
        factores_res = factor_exposure.ResultadoFactores(confianza=conf, banda=conf.etiqueta, frase=f"Exposicion a factores: sin dato ({motivo}).")
    else:
        try:
            if args.precios:
                ret = cargar_retornos_desde_precios(args.precios, cartera.instrumentos)
            else:
                print(f"[descargando precios de '{pack.id}' para {cartera.instrumentos}...]", file=sys.stderr)
                precios_df = fuente_pack(cartera.instrumentos, args.desde, args.hasta)
                ret = retornos_desde_precios_df(precios_df, cartera.instrumentos)
            r_cartera = retornos_cartera(ret, pesos)
            div = diversification.calcular(ret.df, ret.n_obs)
            tail = tail_risk.calcular(r_cartera, ret.n_obs, args.confianza)
            seq = sequence_risk.calcular(r_cartera, ret.n_obs, capital_base=capital_base, retiro_mensual=args.retiro_mensual)

            factores_df = None
            if args.factores:
                try:
                    factores_df = cargar_factores(args.factores, r_cartera.index)
                except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
                    print(f"AVISO: factores no usados ({e})", file=sys.stderr)
            factores_res = factor_exposure.calcular(r_cartera, ret.df, pesos, ret.n_obs, factores_df)
            shocks = shock_resistance.calcular(r_cartera, ret.n_obs, beta_mercado=factores_res.beta_mercado)

            # Dim 7: si hay series FX, se descompone la varianza atribuible al tipo de cambio.
            fx_series = None
            if args.fx_series:
                try:
                    fx_series = cargar_fx_series(args.fx_series)
                except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
                    print(f"AVISO: series FX no usadas ({e})", file=sys.stderr)
            elif pack is not None and getattr(pack, "cargar_fx", None):
                try:
                    monedas = [m for m in exposicion.index if m != cartera.moneda_base]
                    fx_series = pack.cargar_fx(monedas, args.desde, args.hasta)
                except Exception as e:  # red/credenciales; el eje 7 sigue con solo exposicion
                    print(f"AVISO: FX del pack no disponible ({e})", file=sys.stderr)
            if fx_series:
                comp_fx = componente_fx_cartera(exposicion, fx_series, cartera.moneda_base, r_cartera.index)
                cur = currency_risk.calcular(exposicion, cartera.moneda_base,
                                             componente_fx=comp_fx, retorno_base=r_cartera)

            # Bundle de series para los graficos del informe visual (solo HTML).
            proy = projections.montecarlo_trayectorias(r_cartera.to_numpy())
            series = {
                "retorno": r_cartera.to_numpy(),
                "corr": ret.df.corr().to_numpy() if ret.df.shape[1] > 1 else None,
                "etiquetas": list(ret.df.columns),
                "proyeccion": proy,
            }

            if args.laboratorio:
                try:
                    lab_res = laboratorio(ret.df)
                except SinShrinkage as e:
                    print(f"AVISO: Laboratorio (Zona B) no disponible: {e}", file=sys.stderr)
        except (DatosInsuficientes, ValueError, FileNotFoundError, ErrorFuente) as e:
            conf = _sin_dato(str(e))
            div = diversification.ResultadoDiversificacion(None, None, None, None, None, conf.etiqueta, conf, f"Diversificacion real: sin dato ({e}).")
            tail = tail_risk.ResultadoRiesgoCola(args.confianza, None, None, None, None, None, None, None, None, conf.etiqueta, conf, f"Riesgo de cola: sin dato ({e}).")
            seq = sequence_risk.ResultadoRiesgoSecuencia(None, None, None, False, None, None, None, None, None, None, conf.etiqueta, conf, f"Riesgo de secuencia: sin dato ({e}).")
            shocks = shock_resistance.ResultadoShocks(confianza=conf, banda=conf.etiqueta, frase=f"Resistencia a shocks: sin dato ({e}).")
            factores_res = factor_exposure.ResultadoFactores(confianza=conf, banda=conf.etiqueta, frase=f"Exposicion a factores: sin dato ({e}).")

    dims = dict(conc=conc, div=div, tail=tail, shocks=shocks, seq=seq, factores=factores_res, cur=cur)
    narrativa = generar_narrativa(cartera.moneda_base, dims, usar_llm=args.llm)
    if pack is not None:
        print(encabezado_pack(pack))
        print()
    print(informe(cartera.moneda_base, narrativa=narrativa, **dims))
    if lab_res is not None:
        print(informe_laboratorio(lab_res))

    if args.html:
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(informe_html(cartera.moneda_base, series=series, narrativa=narrativa,
                                 laboratorio=lab_res, **dims))
        print(f"\n[informe visual escrito en {args.html}]", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
