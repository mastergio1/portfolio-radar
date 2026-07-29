"""Pruebas de los packs de mercado (principio 4) y el gate de Fase 0 (bloqueante)."""

from __future__ import annotations

import pytest

from radar_cartera import packs


def test_pack_sintetico_pasa_fase0():
    p = packs.obtener_pack("sintetico")
    assert p.es_sintetico
    p.verificar_fase0()                       # no levanta: datos sinteticos, exentos


def test_plantilla_real_sin_licencia_bloquea_fase0():
    p = packs.obtener_pack("cl-bolsa")
    assert not p.es_sintetico
    with pytest.raises(packs.Fase0NoSuperada):
        p.verificar_fase0()


def test_pack_real_verificado_y_comercial_pasa():
    lic = packs.Licencia(fuente="X", url="u", uso_comercial=True,
                         atribucion_requerida=True, verificada=True)
    p = packs.Pack(id="x", nombre="X", mercado="M", moneda_base="USD",
                   licencia=lic, nota_regulatoria=packs.NOTA_CL, es_sintetico=False)
    p.verificar_fase0()                       # verificada + uso comercial -> pasa


def test_pack_real_verificado_pero_no_comercial_bloquea():
    lic = packs.Licencia(fuente="X", url="u", uso_comercial=False,
                         atribucion_requerida=False, verificada=True)
    p = packs.Pack(id="x", nombre="X", mercado="M", moneda_base="USD",
                   licencia=lic, nota_regulatoria=packs.NOTA_CL, es_sintetico=False)
    with pytest.raises(packs.Fase0NoSuperada):
        p.verificar_fase0()


def test_obtener_pack_desconocido():
    with pytest.raises(KeyError):
        packs.obtener_pack("no-existe")


def test_estado_licencia_texto():
    assert "SIN VERIFICAR" in packs.obtener_pack("cl-bolsa").licencia.estado
    assert "uso comercial permitido" in packs.obtener_pack("sintetico").licencia.estado


def test_encabezado_incluye_nota_regulatoria():
    txt = packs.encabezado_pack(packs.obtener_pack("sintetico"))
    assert "CMF" in txt and "Ley 21.314" in txt
    assert "DATOS SINTETICOS" in txt
