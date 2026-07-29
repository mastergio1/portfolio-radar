"""Interfaz de linea de comandos — Fases 1-6.

Uso:
  python -m radar_cartera.cli --cartera examples/cartera_concentrada.csv \
      --moneda-base CLP --precios examples/precios_concentrada.csv \
      [--factores examples/factores_concentrada.csv] [--fx USD=950] \
      [--confianza 0.95] [--retiro-mensual 200000] [--html salida.html]

El calculo vive en `engine.analizar()` (compartido con la web app): la CLI solo
parsea flags, imprime y traduce errores a codigos de salida.

Dimensiones y sus datos minimos:
  1 Concentracion        -> solo pesos (siempre)
  2 Diversificacion real -> --precios
  3 Riesgo de cola       -> --precios
  4 Resistencia a shocks -> --precios (+ --factores para escenarios de mercado)
  5 Riesgo de secuencia  -> --precios (+ --retiro-mensual para sequence-of-returns)
  6 Exposicion a factores-> --precios (+ --factores para beta/alpha/R^2)
  7 Riesgo cambiario     -> pesos+moneda (exposicion siempre); FX var con --fx-series
Sin los datos requeridos, cada dimension se declara "sin dato" en vez de inventar.
"""

from __future__ import annotations

import argparse
import sys

from radar_cartera.engine import (
    ErrorParametros,
    ParametrosAnalisis,
    analizar,
    parse_fx,
)
from radar_cartera.packs import Fase0NoSuperada, encabezado_pack
from radar_cartera.report import informe, informe_laboratorio
from radar_cartera.report_html import informe_html


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="radar_cartera",
        description="Radar de Cartera (Fases 1-6). DIAGNOSTICO EDUCATIVO, NO consejo de inversion.",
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

    try:
        params = ParametrosAnalisis(
            cartera=args.cartera,
            moneda_base=args.moneda_base,
            pack_id=args.pack,
            desde=args.desde,
            hasta=args.hasta,
            comercial=args.comercial,
            precios=args.precios,
            factores=args.factores,
            fx=parse_fx(args.fx),
            fx_series=args.fx_series,
            confianza=args.confianza,
            retiro_mensual=args.retiro_mensual,
            laboratorio=args.laboratorio,
            usar_llm=args.llm,
        )
        res = analizar(params)
    except Fase0NoSuperada as e:
        print(f"FASE 0 (BLOQUEANTE): {e}", file=sys.stderr)
        return 3
    except ErrorParametros as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    for aviso in res.avisos:
        print(f"AVISO: {aviso}", file=sys.stderr)

    if res.pack is not None:
        print(encabezado_pack(res.pack))
        print()
    print(informe(res.moneda_base, narrativa=res.narrativa, **res.dims))
    if res.laboratorio is not None:
        print(informe_laboratorio(res.laboratorio))

    if args.html:
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(informe_html(res.moneda_base, series=res.series, narrativa=res.narrativa,
                                 laboratorio=res.laboratorio, **res.dims))
        print(f"\n[informe visual escrito en {args.html}]", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
