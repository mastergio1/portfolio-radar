"""Pruebas de las fuentes de datos (Stooq, BCCh). Parsing offline con fixtures;
el fetcher se inyecta, sin red."""

from __future__ import annotations

import json

import pytest

from radar_cartera import datasources as ds

CSV_STOOQ = """Date,Open,High,Low,Close,Volume
2023-01-03,125.0,127.0,124.0,126.0,1000
2023-01-04,126.0,128.0,125.0,127.5,1100
2023-01-05,127.5,128.0,126.0,127.0,900
"""

JSON_BCCH = json.dumps({
    "Codigo": 0,
    "Series": {"Obs": [
        {"indexDateString": "03-01-2023", "value": "812,50"},
        {"indexDateString": "04-01-2023", "value": "810,00"},
        {"indexDateString": "05-01-2023", "value": "NaN"},
    ]},
})


# ----------------------------- Stooq -----------------------------

def test_parse_stooq_csv():
    s = ds.parse_stooq_csv(CSV_STOOQ)
    assert len(s) == 3
    assert s.iloc[0] == 126.0 and s.iloc[-1] == 127.0


def test_parse_stooq_sin_datos():
    assert ds.parse_stooq_csv("N/D").empty
    assert ds.parse_stooq_csv("").empty


def test_stooq_precios_con_fetcher_inyectado():
    df = ds.stooq_precios(["aapl.us", "msft.us"], cargador=lambda url: CSV_STOOQ)
    assert list(df.columns) == ["aapl.us", "msft.us"]
    assert len(df) == 3
    assert df["aapl.us"].iloc[0] == 126.0


def test_stooq_precios_ticker_sin_datos_falla():
    with pytest.raises(ds.ErrorFuente):
        ds.stooq_precios(["malo.us"], cargador=lambda url: "N/D")


# ----------------------------- Banco Central de Chile -----------------------------

def test_parse_bcch_json():
    payload = json.loads(JSON_BCCH)
    s = ds.parse_bcch_json(payload)
    assert len(s) == 2                         # el 'NaN' se descarta
    assert s.iloc[0] == pytest.approx(812.50)  # coma decimal -> punto


def test_bcch_serie_error_codigo():
    payload = json.dumps({"Codigo": 1, "Descripcion": "credenciales invalidas"})
    with pytest.raises(ds.ErrorFuente):
        ds.bcch_serie("F073", "u", "p", cargador=lambda url: payload)


def test_bcch_serie_ok_con_fetcher_inyectado():
    s = ds.bcch_serie("F073", "u", "p", cargador=lambda url: JSON_BCCH)
    assert len(s) == 2 and s.iloc[1] == pytest.approx(810.0)
