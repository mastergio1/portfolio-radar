"""Pruebas de la web app (Flask). Se saltan si flask no esta instalado (dep opcional)."""

from __future__ import annotations

import io

import pytest

flask = pytest.importorskip("flask", reason="flask es dependencia opcional de la web")

from radar_cartera.webapp import crear_app


@pytest.fixture()
def cliente():
    return crear_app().test_client()


def _subir(ruta: str):
    return (io.BytesIO(open(ruta, "rb").read()), ruta.split("/")[-1])


def test_form_inicial(cliente):
    r = cliente.get("/")
    assert r.status_code == 200
    assert b"Analizar mi cartera" in r.data
    assert b"NO es consejo de inversi" in r.data     # disclaimer visible


def test_salud_para_healthcheck(cliente):
    r = cliente.get("/salud")
    assert r.status_code == 200
    datos = r.get_json()
    assert datos["estado"] == "ok"
    assert "sintetico" in datos["packs"]


def test_analisis_con_precios_propios_renderiza_radar(cliente):
    data = {
        "cartera": _subir("examples/cartera_concentrada.csv"),
        "precios": _subir("examples/precios_concentrada.csv"),
        "moneda_base": "CLP",
        "confianza": "0.95",
    }
    r = cliente.post("/analizar", data=data, content_type="multipart/form-data")
    assert r.status_code == 200
    assert b"<svg" in r.data                          # el radar SVG se dibujo
    assert b"NO ES CONSEJO DE INVERSI" in r.data      # disclaimer tambien en el informe


def test_falta_cartera_es_400(cliente):
    r = cliente.post("/analizar", data={"pack": ""}, content_type="multipart/form-data")
    assert r.status_code == 400


def test_fase0_stooq_comercial_es_403(cliente):
    data = {
        "cartera": _subir("examples/cartera_stooq.csv"),
        "pack": "stooq",
        "comercial": "on",
    }
    r = cliente.post("/analizar", data=data, content_type="multipart/form-data")
    assert r.status_code == 403
    assert b"Fase 0" in r.data


def test_fase0_pack_no_verificado_es_403(cliente):
    data = {
        "cartera": _subir("examples/cartera_concentrada.csv"),
        "pack": "bcch-fx",
        "moneda_base": "CLP",
    }
    r = cliente.post("/analizar", data=data, content_type="multipart/form-data")
    assert r.status_code == 403
    assert b"SIN VERIFICAR" in r.data
