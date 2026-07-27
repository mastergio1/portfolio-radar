"""Interfaz de linea de comandos — Fase 1.

Uso:
  python -m radar_cartera.cli --cartera examples/cartera_concentrada.csv \
      --moneda-base CLP [--precios examples/precios_concentrada.csv] \
      [--fx USD=950,EUR=1050]

Concentracion se calcula siempre (solo pesos). Diversificacion real requiere
--precios; sin precios se declara "sin dato" en vez de inventar.
"""

from __future__ import annotations

import argparse
import sys

from radar_cartera.core import concentration, diversification
from radar_cartera.core.fragility import Confianza
from radar_cartera.data import (
    DatosInsuficientes,
    cargar_cartera,
    cargar_retornos_desde_precios,
)
from radar_cartera.report import informe_fase1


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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="radar_cartera",
        description="Radar de Cartera (Fase 1). DIAGNOSTICO EDUCATIVO, NO consejo de inversion.",
    )
    p.add_argument("--cartera", required=True, help="CSV con columnas instrumento, monto [, moneda]")
    p.add_argument("--moneda-base", required=True, help="Moneda base, p. ej. CLP")
    p.add_argument("--precios", help="CSV de precios (fecha + una columna por instrumento)")
    p.add_argument("--fx", help="Tipos de cambio spot a la base, p. ej. USD=950,EUR=1050")
    args = p.parse_args(argv)

    try:
        cartera = cargar_cartera(args.cartera, args.moneda_base)
        pesos = cartera.pesos(_parse_fx(args.fx))
    except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
        print(f"ERROR de datos: {e}", file=sys.stderr)
        return 2

    conc = concentration.calcular(pesos)

    if args.precios:
        try:
            ret = cargar_retornos_desde_precios(args.precios, cartera.instrumentos)
            div = diversification.calcular(ret.df, ret.n_obs)
        except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
            # No calculable: se declara "sin dato" con el motivo, no se inventa.
            conf = Confianza(fragil=True, calculable=False, motivos=(str(e),))
            div = diversification.ResultadoDiversificacion(
                None, None, None, None, None, conf.etiqueta, conf,
                f"Diversificacion real: sin dato ({e}).",
            )
    else:
        conf = Confianza(
            fragil=True,
            calculable=False,
            motivos=("No se entrego CSV de precios (--precios); la diversificacion real "
                     "necesita series de retornos.",),
        )
        div = diversification.ResultadoDiversificacion(
            None, None, None, None, None, conf.etiqueta, conf,
            "Diversificacion real: sin dato (falta --precios).",
        )

    print(informe_fase1(cartera.moneda_base, conc, div))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
