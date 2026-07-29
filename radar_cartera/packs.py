"""Packs de mercado (principio innegociable 4) + Fase 0 (licencia bloqueante).

El nucleo es universal; lo local va en 'packs' enchufables: fuente de datos, factores
que importan en ese mercado y su nota regulatoria.

FASE 0 (regla bloqueante del spec): antes de usar una fuente de precios REAL hay que
verificar sus terminos. Si no permite uso comercial (o no se confirmo), se detiene y se
reporta. Esa regla se encoda aqui como un gate: un pack real sin licencia verificada
levanta Fase0NoSuperada y no se puede usar para analisis.

Los datos de ejemplo son SINTETICOS (no precios reales) y por eso quedan exentos del
gate: no son una fuente de mercado, solo prueba offline y se etiquetan como tales.
"""

from __future__ import annotations

from dataclasses import dataclass


class Fase0NoSuperada(Exception):
    """La fuente de precios del pack no tiene licencia verificada / uso comercial."""


@dataclass(frozen=True)
class Licencia:
    fuente: str
    url: str
    uso_comercial: bool | None      # None = desconocido / sin confirmar
    atribucion_requerida: bool
    verificada: bool                # Fase 0: alguien confirmo los terminos por escrito
    nota: str = ""

    @property
    def estado(self) -> str:
        if not self.verificada:
            return "SIN VERIFICAR (Fase 0 no superada)"
        if self.uso_comercial is True:
            return "verificada · uso comercial permitido" + (
                " · atribucion requerida" if self.atribucion_requerida else "")
        if self.uso_comercial is False:
            return "verificada · uso comercial NO permitido"
        return "verificada · uso comercial no confirmado"


@dataclass(frozen=True)
class NotaRegulatoria:
    jurisdiccion: str
    texto: str


@dataclass(frozen=True)
class Pack:
    id: str
    nombre: str
    mercado: str
    moneda_base: str
    licencia: Licencia
    nota_regulatoria: NotaRegulatoria
    es_sintetico: bool = False

    def verificar_fase0(self) -> None:
        """Gate bloqueante. Los packs sinteticos (datos no reales) estan exentos."""
        if self.es_sintetico:
            return
        if not self.licencia.verificada:
            raise Fase0NoSuperada(
                f"Pack '{self.id}': licencia de datos SIN VERIFICAR. Fase 0 es bloqueante: "
                "hay que confirmar los terminos de la fuente antes de usarla. Se detiene."
            )
        if self.licencia.uso_comercial is not True:
            raise Fase0NoSuperada(
                f"Pack '{self.id}': la fuente '{self.licencia.fuente}' no permite (o no "
                "confirma) uso comercial. Se detiene y se reporta."
            )


# --------------------------- Nota regulatoria de Chile ---------------------------

NOTA_CL = NotaRegulatoria(
    jurisdiccion="Chile",
    texto=("En Chile, recomendar inversion en instrumentos financieros de forma habitual "
           "exige registro en la CMF (Ley 21.314 / Ley Fintec). Esta herramienta se mantiene "
           "del lado del diagnostico: describe y educa, no recomienda."),
)


# --------------------------- Pack de prueba (sintetico) ---------------------------

PACK_SINTETICO = Pack(
    id="sintetico",
    nombre="Pack de prueba (datos sinteticos)",
    mercado="Generico / offline",
    moneda_base="CLP",
    es_sintetico=True,
    licencia=Licencia(
        fuente="Datos generados por examples/generar_datos.py (semilla fija)",
        url="(local)",
        uso_comercial=True,          # los generamos nosotros
        atribucion_requerida=False,
        verificada=True,
        nota="NO son precios reales. Solo para prueba offline y verificacion a ojo.",
    ),
    nota_regulatoria=NOTA_CL,
)


# --------------------------- Plantilla de pack REAL (desactivada) ---------------------------
# Ejemplo de como se declararia un pack con fuente real. Queda DESACTIVADO (verificada
# =False) a proposito: no afirmamos terminos de licencia de terceros sin confirmarlos por
# escrito. Al superar la Fase 0 para esta fuente, poner verificada=True y uso_comercial
# segun corresponda; recien ahi el gate lo dejara usarse.
PACK_CL_PLANTILLA = Pack(
    id="cl-bolsa",
    nombre="Bolsa de Santiago (PLANTILLA — Fase 0 pendiente)",
    mercado="Chile (renta variable)",
    moneda_base="CLP",
    es_sintetico=False,
    licencia=Licencia(
        fuente="(definir fuente publica de precios CL)",
        url="(definir)",
        uso_comercial=None,          # sin confirmar
        atribucion_requerida=False,
        verificada=False,            # <-- Fase 0 NO superada: el gate bloquea el uso
        nota="Plantilla. Verificar terminos de la fuente antes de habilitar.",
    ),
    nota_regulatoria=NOTA_CL,
)


_REGISTRO: dict[str, Pack] = {p.id: p for p in (PACK_SINTETICO, PACK_CL_PLANTILLA)}


def packs_disponibles() -> list[str]:
    return list(_REGISTRO)


def obtener_pack(pack_id: str) -> Pack:
    if pack_id not in _REGISTRO:
        raise KeyError(f"Pack '{pack_id}' no existe. Disponibles: {packs_disponibles()}")
    return _REGISTRO[pack_id]


def encabezado_pack(pack: Pack) -> str:
    """Bloque de texto con el pack, su licencia y su nota regulatoria (para el informe)."""
    marca = " [DATOS SINTETICOS]" if pack.es_sintetico else ""
    return "\n".join([
        f"PACK DE MERCADO: {pack.nombre}{marca}",
        f"  Mercado: {pack.mercado} · Moneda base: {pack.moneda_base}",
        f"  Fuente de datos: {pack.licencia.fuente}",
        f"  Licencia: {pack.licencia.estado}",
        (f"  {pack.licencia.nota}" if pack.licencia.nota else ""),
        f"  Nota regulatoria ({pack.nota_regulatoria.jurisdiccion}): {pack.nota_regulatoria.texto}",
    ])
