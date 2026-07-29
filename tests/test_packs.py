"""Pruebas de los packs de mercado (principio 4) y el gate de Fase 0 (bloqueante)."""

from __future__ import annotations

import pytest

from radar_cartera import packs


def test_pack_sintetico_pasa_fase0():
    p = packs.obtener_pack("sintetico")
    assert p.es_sintetico
    p.verificar_fase0()                       # exento: datos sinteticos
    p.verificar_fase0(comercial=True)


def test_stooq_pasa_prototipo_pero_bloquea_comercial():
    p = packs.obtener_pack("stooq")
    p.verificar_fase0(comercial=False)        # uso personal / prototipo: OK
    with pytest.raises(packs.Fase0NoSuperada):
        p.verificar_fase0(comercial=True)     # comercial NO concedido -> bloquea


def test_bcch_sin_verificar_bloquea_siempre():
    p = packs.obtener_pack("bcch-fx")
    assert not p.licencia.verificada
    with pytest.raises(packs.Fase0NoSuperada):
        p.verificar_fase0(comercial=False)
    with pytest.raises(packs.Fase0NoSuperada):
        p.verificar_fase0(comercial=True)


def test_pack_real_verificado_y_comercial_pasa():
    lic = packs.Licencia(fuente="X", url="u", uso_comercial=True, uso_personal=True,
                         atribucion_requerida=True, verificada=True)
    p = packs.Pack(id="x", nombre="X", mercado="M", moneda_base="USD",
                   licencia=lic, nota_regulatoria=packs.NOTA_CL)
    p.verificar_fase0(comercial=True)         # verificada + comercial -> pasa


def test_pack_sin_uso_personal_bloquea_prototipo():
    lic = packs.Licencia(fuente="X", url="u", uso_comercial=False, uso_personal=False,
                         atribucion_requerida=False, verificada=True)
    p = packs.Pack(id="x", nombre="X", mercado="M", moneda_base="USD",
                   licencia=lic, nota_regulatoria=packs.NOTA_CL)
    with pytest.raises(packs.Fase0NoSuperada):
        p.verificar_fase0(comercial=False)


def test_obtener_pack_desconocido():
    with pytest.raises(KeyError):
        packs.obtener_pack("no-existe")


def test_registro_y_encabezado():
    assert set(packs.packs_disponibles()) >= {"sintetico", "stooq", "bcch-fx"}
    txt = packs.encabezado_pack(packs.obtener_pack("stooq"))
    assert "CMF" in txt and "Ley 21.314" in txt
    assert "Stooq" in txt
