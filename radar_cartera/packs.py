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

from collections.abc import Callable
from dataclasses import dataclass, field


class Fase0NoSuperada(Exception):
    """La fuente de datos del pack no supera la Fase 0 para el uso solicitado."""


@dataclass(frozen=True)
class Licencia:
    fuente: str
    url: str
    uso_comercial: bool | None      # None = desconocido / sin confirmar
    atribucion_requerida: bool
    verificada: bool                # Fase 0: alguien confirmo los terminos por escrito
    uso_personal: bool | None = True  # ¿permite uso personal / prototipo no comercial?
    nota: str = ""

    @property
    def estado(self) -> str:
        if not self.verificada:
            return "SIN VERIFICAR (Fase 0 no superada)"
        partes = []
        partes.append("uso personal " + ("OK" if self.uso_personal else "NO"))
        if self.uso_comercial is True:
            partes.append("comercial OK" + (" (atribucion)" if self.atribucion_requerida else ""))
        elif self.uso_comercial is False:
            partes.append("comercial NO")
        else:
            partes.append("comercial no confirmado")
        return "verificada · " + " · ".join(partes)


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
    # Suscripción: si es "pago", la web exige un usuario con plan de pago para usarlo.
    # Es distinto de la Fase 0 (Fase 0 = dato con licencia; plan = usuario habilitado).
    requiere_plan: str | None = None
    # Loader de precios opcional: (tickers, desde, hasta) -> DataFrame (fecha x ticker).
    cargar_precios: Callable | None = field(default=None, compare=False)
    # Loader de series FX opcional: (monedas, desde, hasta) -> dict moneda -> Series.
    cargar_fx: Callable | None = field(default=None, compare=False)

    def verificar_fase0(self, comercial: bool = False) -> None:
        """Gate bloqueante segun el uso solicitado. Los packs sinteticos estan exentos.

        comercial=False (defecto): uso personal / prototipo educativo.
        comercial=True: producto comercial (retail de pago).
        """
        if self.es_sintetico:
            return
        if not self.licencia.verificada:
            raise Fase0NoSuperada(
                f"Pack '{self.id}': licencia de datos SIN VERIFICAR. Fase 0 es bloqueante: "
                "hay que confirmar los terminos de la fuente antes de usarla. Se detiene."
            )
        if comercial and self.licencia.uso_comercial is not True:
            raise Fase0NoSuperada(
                f"Pack '{self.id}': la fuente '{self.licencia.fuente}' no permite (o no "
                "confirma) USO COMERCIAL. Para el producto de pago hay que licenciar una "
                "fuente comercial. Se detiene y se reporta."
            )
        if not comercial and self.licencia.uso_personal is False:
            raise Fase0NoSuperada(
                f"Pack '{self.id}': la fuente '{self.licencia.fuente}' no permite ni uso "
                "personal. Se detiene."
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


# --------------------------- Pack Stooq (precios, prototipo NO comercial) ---------------------------
# Fase 0 documentada de forma CONSERVADORA: Stooq ofrece descarga libre de datos para uso
# personal; sus terminos NO conceden uso comercial ni redistribucion. Por eso: uso_personal
# =True, uso_comercial=False. Sirve para prototipar/validar el motor con datos reales; para
# el producto de pago hay que migrar a una fuente con licencia comercial.
def _cargar_precios_stooq(tickers, desde=None, hasta=None):
    from radar_cartera.datasources import stooq_precios
    return stooq_precios(list(tickers), desde=desde, hasta=hasta)


PACK_STOOQ = Pack(
    id="stooq",
    nombre="Stooq (precios historicos)",
    mercado="Global (acciones, ETF, indices, FX, cripto)",
    moneda_base="USD",
    es_sintetico=False,
    licencia=Licencia(
        fuente="Stooq.com (descarga CSV publica)",
        url="https://stooq.com/terms.html",
        uso_personal=True,
        uso_comercial=False,          # terminos comerciales NO concedidos -> gate bloquea comercial
        atribucion_requerida=False,
        verificada=True,
        nota=("Uso personal / prototipo. Los terminos NO conceden uso comercial ni "
              "redistribucion: para el producto de pago, licenciar una fuente comercial."),
    ),
    nota_regulatoria=NOTA_CL,
    cargar_precios=_cargar_precios_stooq,
)


# --------------------------- Pack BCCh FX (oficial, Fase 0 pendiente) ---------------------------
# Fuente oficial del Dolar Observado (USD/CLP) y macro. El loader existe (datasources.
# bcch_serie) pero requiere: (1) registro y credenciales del BCCh, (2) confirmar por escrito
# la clausula de reuso de terms_es.htm. Hasta entonces verificada=False: el gate lo bloquea.
def _cargar_fx_bcch(monedas, desde=None, hasta=None):
    """Trae USD/CLP (Dolar Observado) del BCCh. Credenciales via BCCH_USER / BCCH_PASS.
    Solo corre si se supera la Fase 0 (verificada=True). Listo para activar."""
    import os

    from radar_cartera.datasources import SERIE_DOLAR_OBSERVADO, bcch_serie
    usuario, clave = os.environ.get("BCCH_USER"), os.environ.get("BCCH_PASS")
    if not (usuario and clave):
        raise RuntimeError("Faltan credenciales BCCH_USER / BCCH_PASS (registro en el BCCh).")
    out = {}
    if "USD" in {m.upper() for m in monedas}:
        out["USD"] = bcch_serie(SERIE_DOLAR_OBSERVADO, usuario, clave, desde, hasta)
    return out
PACK_BCCH_FX = Pack(
    id="bcch-fx",
    nombre="Banco Central de Chile — API BDE (FX/macro) [Fase 0 pendiente]",
    mercado="Chile (tipo de cambio y macro oficiales)",
    moneda_base="CLP",
    es_sintetico=False,
    licencia=Licencia(
        fuente="Banco Central de Chile, API BDE (Dolar Observado, tasas)",
        url="https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/terms_es.htm",
        uso_personal=None,
        uso_comercial=None,
        atribucion_requerida=True,     # habitual en datos oficiales; confirmar
        verificada=False,              # <-- pendiente: leer terminos + registrar credenciales
        nota=("Requiere registro (usuario/clave) y aceptar los terminos del BCCh. Confirmar "
              "la clausula de reuso antes de habilitar. Loader: datasources.bcch_serie."),
    ),
    nota_regulatoria=NOTA_CL,
    cargar_fx=_cargar_fx_bcch,     # listo; el gate lo bloquea hasta verificada=True
)


_REGISTRO: dict[str, Pack] = {
    p.id: p for p in (PACK_SINTETICO, PACK_STOOQ, PACK_BCCH_FX)
}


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
