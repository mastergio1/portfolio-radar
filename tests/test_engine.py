"""Pruebas del motor compartido (engine.analizar) usado por CLI y web."""

from __future__ import annotations

import pytest

from radar_cartera.engine import (
    ErrorParametros,
    ParametrosAnalisis,
    analizar,
    parse_fx,
    resolver_pack,
)
from radar_cartera.packs import Fase0NoSuperada

CARTERA = "examples/cartera_concentrada.csv"
PRECIOS = "examples/precios_concentrada.csv"


def test_parse_fx_ok_y_error():
    assert parse_fx("USD=950,EUR=1050") == {"USD": 950.0, "EUR": 1050.0}
    assert parse_fx(None) == {}
    with pytest.raises(ErrorParametros):
        parse_fx("USD=abc")


def test_analizar_sin_precios_reporta_sin_dato():
    res = analizar(ParametrosAnalisis(cartera=CARTERA, moneda_base="CLP"))
    # Concentracion y cambiario siempre se calculan; las que necesitan precios: sin dato.
    assert res.dims["conc"].confianza.calculable
    assert not res.dims["div"].confianza.calculable
    assert res.series is None


def test_analizar_con_precios_calcula_las_siete():
    res = analizar(ParametrosAnalisis(cartera=CARTERA, moneda_base="CLP", precios=PRECIOS))
    assert res.dims["div"].confianza.calculable
    assert res.dims["tail"].confianza.calculable
    assert res.series is not None and "proyeccion" in res.series
    assert res.moneda_base == "CLP"


def test_confianza_fuera_de_rango_es_error_parametros():
    with pytest.raises(ErrorParametros):
        analizar(ParametrosAnalisis(cartera=CARTERA, moneda_base="CLP", confianza=1.5))


def test_falta_moneda_base_sin_pack_es_error():
    with pytest.raises(ErrorParametros):
        analizar(ParametrosAnalisis(cartera=CARTERA))


def test_pack_toma_su_moneda_base():
    # sintetico trae moneda_base CLP; no hace falta indicarla.
    res = analizar(ParametrosAnalisis(cartera=CARTERA, pack_id="sintetico"))
    assert res.moneda_base == "CLP"
    assert res.pack is not None and res.pack.es_sintetico


# --------------------------- Fase 0 (bloqueante) ---------------------------

def test_resolver_pack_inexistente():
    with pytest.raises(ErrorParametros):
        resolver_pack("no-existe", comercial=False)


def test_fase0_bloquea_pack_no_verificado():
    with pytest.raises(Fase0NoSuperada):
        resolver_pack("bcch-fx", comercial=False)      # verificada=False


def test_fase0_bloquea_stooq_comercial():
    # stooq permite uso personal pero NO comercial: el gate bloquea --comercial.
    resolver_pack("stooq", comercial=False)             # personal: OK
    with pytest.raises(Fase0NoSuperada):
        resolver_pack("stooq", comercial=True)          # comercial: bloqueado


def test_analizar_propaga_fase0():
    with pytest.raises(Fase0NoSuperada):
        analizar(ParametrosAnalisis(cartera=CARTERA, pack_id="bcch-fx"))
