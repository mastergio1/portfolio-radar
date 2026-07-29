"""Pruebas del storage (SQLite): usuarios, credenciales, historial y plan."""

from __future__ import annotations

import pytest

from radar_cartera.storage import Almacen, ErrorAlmacen


@pytest.fixture()
def db(tmp_path):
    return Almacen(str(tmp_path / "t.db"))


def test_crear_y_verificar_usuario(db):
    u = db.crear_usuario("Ana@Correo.CL", "clave-larga-123")
    assert u.email == "ana@correo.cl"                 # normalizado a minúsculas
    assert u.plan == "gratis" and not u.es_pago
    ok = db.verificar_credenciales("ana@correo.cl", "clave-larga-123")
    assert ok is not None and ok.id == u.id
    assert db.verificar_credenciales("ana@correo.cl", "mala") is None


def test_clave_no_se_guarda_en_claro(db):
    db.crear_usuario("ana@correo.cl", "clave-larga-123")
    import sqlite3
    con = sqlite3.connect(db.ruta)
    (hash_,) = con.execute("SELECT clave_hash FROM usuarios").fetchone()
    assert "clave-larga-123" not in hash_             # es un hash, no la clave


def test_email_duplicado(db):
    db.crear_usuario("ana@correo.cl", "clave-larga-123")
    with pytest.raises(ErrorAlmacen):
        db.crear_usuario("ana@correo.cl", "otra-clave-123")


def test_validaciones(db):
    with pytest.raises(ErrorAlmacen):
        db.crear_usuario("no-email", "clave-larga-123")
    with pytest.raises(ErrorAlmacen):
        db.crear_usuario("ana@correo.cl", "corta")


def test_historial_por_usuario(db):
    u = db.crear_usuario("ana@correo.cl", "clave-larga-123")
    otro = db.crear_usuario("beto@correo.cl", "clave-larga-123")
    resumen = [{"num": 1, "nombre": "Concentración", "banda": "alto", "score": 73.0}]
    aid = db.guardar_analisis(u.id, "CLP", "Foco: concentración.", resumen)
    db.guardar_analisis(otro.id, "USD", "Otro.", resumen)
    # Cada usuario ve solo lo suyo.
    lista = db.listar_analisis(u.id)
    assert len(lista) == 1 and lista[0]["moneda_base"] == "CLP"
    item = db.obtener_analisis(aid, u.id)
    assert item["titular"].startswith("Foco")
    assert item["resumen"][0]["banda"] == "alto"
    # No puede leer el análisis de otro usuario.
    assert db.obtener_analisis(aid, otro.id) is None


def test_actualizar_plan(db):
    u = db.crear_usuario("ana@correo.cl", "clave-larga-123")
    db.actualizar_plan(u.id, "pago")
    assert db.obtener_usuario(u.id).es_pago
    with pytest.raises(ErrorAlmacen):
        db.actualizar_plan(u.id, "platino")
