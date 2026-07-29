"""Pruebas de la web app (Flask). Se saltan si flask no esta instalado (dep opcional)."""

from __future__ import annotations

import io

import pytest

flask = pytest.importorskip("flask", reason="flask es dependencia opcional de la web")

from radar_cartera.storage import Almacen
from radar_cartera.webapp import crear_app


@pytest.fixture()
def app(tmp_path):
    # DB temporal por test: nunca toca radar.db del repo.
    return crear_app(almacen=Almacen(str(tmp_path / "test.db")))


@pytest.fixture()
def cliente(app):
    return app.test_client()


def _subir(ruta: str):
    return (io.BytesIO(open(ruta, "rb").read()), ruta.split("/")[-1])


def _registrar(cliente, email="ana@correo.cl", clave="clave-larga-123"):
    return cliente.post("/registro", data={"email": email, "clave": clave})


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


# ------------------------------- cuentas -------------------------------

def test_registro_inicia_sesion(cliente):
    r = _registrar(cliente)
    assert r.status_code == 302                     # redirige al inicio
    r = cliente.get("/")
    assert b"ana@correo.cl" in r.data               # la nav muestra el email
    assert b"Historial" in r.data


def test_registro_email_duplicado_falla(cliente):
    _registrar(cliente)
    r = _registrar(cliente)
    assert r.status_code == 400
    assert "ya está registrado".encode() in r.data


def test_login_credenciales_malas_es_401(cliente):
    _registrar(cliente)
    cliente.get("/logout")
    r = cliente.post("/login", data={"email": "ana@correo.cl", "clave": "otra-clave-mala"})
    assert r.status_code == 401


def test_historial_requiere_sesion(cliente):
    r = cliente.get("/historial")
    assert r.status_code == 302                     # sin sesión -> a /login


def test_analisis_se_guarda_en_historial(cliente):
    _registrar(cliente)
    cliente.post("/analizar", data={
        "cartera": _subir("examples/cartera_concentrada.csv"),
        "precios": _subir("examples/precios_concentrada.csv"),
        "moneda_base": "CLP",
    }, content_type="multipart/form-data")
    r = cliente.get("/historial")
    assert r.status_code == 200
    assert b"CLP" in r.data
    assert b"ver" in r.data                          # hay al menos una fila con enlace


def test_analisis_anonimo_no_se_guarda(cliente):
    # Sin sesión, el análisis corre igual pero no se persiste.
    r = cliente.post("/analizar", data={
        "cartera": _subir("examples/cartera_concentrada.csv"),
        "precios": _subir("examples/precios_concentrada.csv"),
        "moneda_base": "CLP",
    }, content_type="multipart/form-data")
    assert r.status_code == 200                      # el análisis sí se muestra


# ------------------------- gate de suscripción -------------------------

def test_pack_premium_bloqueado_para_gratis(app, monkeypatch):
    # Convertimos el pack sintético en "premium" (requiere_plan=pago) para ejercitar el gate.
    from dataclasses import replace

    import radar_cartera.webapp as webapp
    premium = replace(webapp.obtener_pack("sintetico"), requiere_plan="pago")
    monkeypatch.setattr(webapp, "obtener_pack", lambda pid: premium)
    c = app.test_client()
    _registrar(c)                                    # usuario plan gratis
    r = c.post("/analizar", data={
        "cartera": _subir("examples/cartera_concentrada.csv"),
        "precios": _subir("examples/precios_concentrada.csv"),
        "moneda_base": "CLP", "pack": "sintetico",
    }, content_type="multipart/form-data")
    assert r.status_code == 402                       # Payment Required
    assert b"plan de pago" in r.data.lower()


def test_upgrade_activa_plan_de_pago(cliente):
    _registrar(cliente)
    r = cliente.post("/upgrade")
    assert r.status_code == 200
    assert b"activado" in r.data.lower()
    r = cliente.get("/")
    assert b"pago" in r.data                          # la nav muestra el plan de pago
