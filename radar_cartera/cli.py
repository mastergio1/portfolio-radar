"""Interfaz de linea de comandos — Fases 1-2.

Uso:
  python -m radar_cartera.cli --cartera examples/cartera_concentrada.csv \
      --moneda-base CLP [--precios examples/precios_concentrada.csv] \
      [--fx USD=950,EUR=1050] [--confianza 0.95] [--retiro-mensual 200000]

Concentracion (dim 1) se calcula siempre (solo pesos). Diversificacion (dim 2),
riesgo de cola (dim 3) y riesgo de secuencia (dim 5) requieren --precios; sin
precios se declaran "sin dato" en vez de inventar.

El riesgo de secuencia mide el sequence-of-returns risk solo si se declara un
--retiro-mensual; sin flujos se reduce a max drawdown y se dice (spec v2, cambio G).
"""

from __future__ import annotations

import argparse
import sys

from radar_cartera.core import concentration, diversification, sequence_risk, tail_risk
from radar_cartera.core.fragility import Confianza
from radar_cartera.data import (
    DatosInsuficientes,
    cargar_cartera,
    cargar_retornos_desde_precios,
    retornos_cartera,
)
from radar_cartera.report import informe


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


def _sin_dato_div(motivo: str) -> diversification.ResultadoDiversificacion:
    conf = Confianza(fragil=True, calculable=False, motivos=(motivo,))
    return diversification.ResultadoDiversificacion(
        None, None, None, None, None, conf.etiqueta, conf,
        f"Diversificacion real: sin dato ({motivo}).",
    )


def _sin_dato_tail(motivo: str) -> tail_risk.ResultadoRiesgoCola:
    conf = Confianza(fragil=True, calculable=False, motivos=(motivo,))
    return tail_risk.ResultadoRiesgoCola(
        0.95, None, None, None, None, None, None, None, None,
        conf.etiqueta, conf, f"Riesgo de cola: sin dato ({motivo}).",
    )


def _sin_dato_seq(motivo: str) -> sequence_risk.ResultadoRiesgoSecuencia:
    conf = Confianza(fragil=True, calculable=False, motivos=(motivo,))
    return sequence_risk.ResultadoRiesgoSecuencia(
        None, None, None, False, None, None, None, None, None,
        None, conf.etiqueta, conf, f"Riesgo de secuencia: sin dato ({motivo}).",
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="radar_cartera",
        description="Radar de Cartera (Fases 1-2). DIAGNOSTICO EDUCATIVO, NO consejo de inversion.",
    )
    p.add_argument("--cartera", required=True, help="CSV con columnas instrumento, monto [, moneda]")
    p.add_argument("--moneda-base", required=True, help="Moneda base, p. ej. CLP")
    p.add_argument("--precios", help="CSV de precios (fecha + una columna por instrumento)")
    p.add_argument("--fx", help="Tipos de cambio spot a la base, p. ej. USD=950,EUR=1050")
    p.add_argument("--confianza", type=float, default=0.95, help="Nivel de confianza del VaR/CVaR (0-1)")
    p.add_argument("--retiro-mensual", type=float, default=0.0,
                   help="Retiro mensual en moneda base para medir sequence-of-returns risk")
    args = p.parse_args(argv)

    if not (0.5 < args.confianza < 1.0):
        print("ERROR: --confianza debe estar entre 0.5 y 1.0", file=sys.stderr)
        return 2

    try:
        cartera = cargar_cartera(args.cartera, args.moneda_base)
        fx = _parse_fx(args.fx)
        pesos = cartera.pesos(fx)
        capital_base = float(cartera.montos_en_base(fx).sum())
    except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
        print(f"ERROR de datos: {e}", file=sys.stderr)
        return 2

    conc = concentration.calcular(pesos)

    if not args.precios:
        motivo = "No se entrego CSV de precios (--precios); requiere series de retornos."
        div = _sin_dato_div(motivo)
        tail = _sin_dato_tail(motivo)
        seq = _sin_dato_seq(motivo)
    else:
        try:
            ret = cargar_retornos_desde_precios(args.precios, cartera.instrumentos)
            div = diversification.calcular(ret.df, ret.n_obs)
            r_cartera = retornos_cartera(ret, pesos)
            tail = tail_risk.calcular(r_cartera, ret.n_obs, args.confianza)
            seq = sequence_risk.calcular(
                r_cartera, ret.n_obs,
                capital_base=capital_base,
                retiro_mensual=args.retiro_mensual,
            )
        except (DatosInsuficientes, ValueError, FileNotFoundError) as e:
            div = _sin_dato_div(str(e))
            tail = _sin_dato_tail(str(e))
            seq = _sin_dato_seq(str(e))

    print(informe(cartera.moneda_base, conc, div, tail, seq))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
