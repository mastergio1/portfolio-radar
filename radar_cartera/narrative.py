"""Fase 5 — Capa de redaccion / narrativa. El LLM NO calcula nada.

Diseno (principio innegociable 2):
- El nucleo ya calculo todos los numeros y las banderas de fragilidad.
- Aqui se arma un BRIEFING con esos numeros y banderas (nunca los datos crudos) y
  el LLM solo lo TRADUCE a lenguaje llano: un resumen y un "agente esceptico" que
  advierte donde el analisis es fragil.
- Guardarrailes: el LLM no puede inventar cifras (se validan contra el briefing) ni
  dar consejo de inversion (se detectan frases de recomendacion). Si algo falla, se
  cae al narrador determinista por plantillas.
- Sin API key o sin red, funciona igual: el narrador por plantillas es el defecto.

El aviso legal se agrega SIEMPRE, venga del LLM o de las plantillas.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

MODELO = "claude-opus-5"  # el mas capaz; la traduccion es simple pero se prioriza calidad

# Frases que delatan consejo de inversion (guardarrail duro). Diagnostica, no prescribe.
PATRONES_CONSEJO = [
    r"\bdeber[íi]as?\s+(comprar|vender|invertir|mover)",
    r"\bte\s+recomiendo\b", r"\brecomendamos\b", r"\brecomiendo\b",
    r"\brecomendaci[óo]n\s+de\s+(compra|venta|inversi[óo]n)\b",
    r"\bconviene\s+(comprar|vender|invertir)\b",
    r"\bcompra\s+(ya|ahora|m[áa]s)\b", r"\bvende\s+(ya|ahora|todo)\b",
    r"\bmov[ée]\s+tu\s+plata\b", r"\bdeber[íi]a\s+(comprar|vender)\b",
]


@dataclass(frozen=True)
class Narrativa:
    titular: str
    resumen: str
    esceptico: tuple[str, ...] = field(default_factory=tuple)
    fuente: str = "plantilla"   # "plantilla" o "llm"


# --------------------------- Briefing (numeros + banderas) ---------------------------

def construir_briefing(moneda_base: str, dims: dict) -> dict:
    """Arma el paquete de numeros y banderas que se le entrega al LLM. Es la unica
    'verdad' que el LLM puede usar; no ve precios ni series."""
    ejes: list[dict] = []

    def eje(num, nombre, res, extra):
        conf = getattr(res, "confianza", None)
        ejes.append({
            "n": num, "dimension": nombre,
            "banda": res.banda, "score_0_100": _r(res.score_0_100),
            "confianza": (conf.etiqueta if conf is not None else "sin dato"),
            "fragil": (bool(conf.fragil) if conf is not None else True),
            "motivos_fragilidad": list(conf.motivos) if conf is not None else [],
            "metricas": {k: _r(v) for k, v in extra.items() if v is not None},
        })

    conc = dims["conc"]
    eje(1, "Concentracion", conc, {
        "mayor_peso_pct": _pct(conc.mayor_peso), "numero_efectivo": conc.numero_efectivo,
        "instrumento_mayor": conc.instrumento_mayor,
    })
    div = dims["div"]
    eje(2, "Diversificacion real", div, {
        "pc1_pct": _pct(div.frac_var_pc1), "correlacion_media": div.correlacion_media,
        "apuestas_independientes": div.n_apuestas_independientes,
    })
    if (tail := dims.get("tail")) is not None:
        eje(3, "Riesgo de cola", tail, {
            "vol_anual_pct": _pct(tail.vol_anualizada),
            "var_hist_pct": _pct(tail.var_historico), "cvar_pct": _pct(tail.cvar_historico),
        })
    if (sh := dims.get("shocks")) is not None:
        eje(4, "Resistencia a shocks", sh, {
            "peor_mes_pct": _pct(sh.peor_21d), "peor_dia_pct": _pct(sh.peor_1d),
        })
    if (seq := dims.get("seq")) is not None:
        m = {"max_drawdown_pct": _pct(seq.max_drawdown), "duracion_max_dias": seq.duracion_max_drawdown}
        if seq.con_flujos:
            m["prob_ruina_pct"] = _pct(seq.prob_ruina)
        eje(5, "Riesgo de secuencia", seq, m)
    if (fac := dims.get("factores")) is not None:
        m = {}
        if fac.beta_mercado is not None:
            m = {"beta_mercado": fac.beta_mercado, "r2_pct": _pct(fac.r2)}
        if fac.top_contribuyente:
            m["mayor_contribuyente_riesgo"] = fac.top_contribuyente
            m["contribucion_pct"] = _pct(fac.top_contribucion_pct)
        eje(6, "Exposicion a factores", fac, m)
    if (cur := dims.get("cur")) is not None:
        eje(7, "Riesgo cambiario", cur, {
            "exposicion_no_base_pct": _pct(cur.exposicion_no_base),
        })

    return {"moneda_base": moneda_base, "ejes": ejes}


# --------------------------- Narrador determinista (defecto/fallback) ---------------------------

def narrar_plantilla(briefing: dict) -> Narrativa:
    ejes = briefing["ejes"]
    calc = [e for e in ejes if e["confianza"] != "sin dato"]
    altos = [e for e in calc if e["banda"] == "alto"]
    medios = [e for e in calc if e["banda"] == "medio"]

    if altos:
        nombres = ", ".join(e["dimension"].lower() for e in altos)
        titular = f"Tu principal foco de riesgo esta en: {nombres}."
    elif medios:
        titular = "Riesgo moderado y repartido; sin un foco dominante."
    else:
        titular = "Perfil de riesgo bajo en las dimensiones evaluadas."

    # Resumen: se compone a partir del briefing (banda + metricas clave por eje).
    lineas = []
    for e in calc:
        met = e["metricas"]
        detalle = ""
        if e["n"] == 1 and "mayor_peso_pct" in met:
            detalle = f" (la mayor apuesta pesa {met['mayor_peso_pct']}%)"
        elif e["n"] == 3 and "vol_anual_pct" in met:
            detalle = f" (volatilidad ~{met['vol_anual_pct']}% anual)"
        elif e["n"] == 5 and "max_drawdown_pct" in met:
            detalle = f" (peor caida ~{met['max_drawdown_pct']}%)"
        elif e["n"] == 7 and "exposicion_no_base_pct" in met:
            detalle = f" ({met['exposicion_no_base_pct']}% fuera de {briefing['moneda_base']})"
        lineas.append(f"{e['dimension']}: {e['banda']}{detalle}.")
    resumen = ("En lenguaje simple, asi se ve tu cartera hoy. " + " ".join(lineas) +
               " Recorda: esto describe el riesgo, no te dice que hacer.")

    esceptico = _esceptico_desde_briefing(briefing)
    return Narrativa(titular=titular, resumen=resumen, esceptico=tuple(esceptico), fuente="plantilla")


def _esceptico_desde_briefing(briefing: dict) -> list[str]:
    """El angulo esceptico (obligatorio): donde el analisis miente, se rompe o es fragil.
    Se construye a partir de las banderas que calculo el nucleo."""
    puntos: list[str] = []
    for e in briefing["ejes"]:
        if e["confianza"] == "sin dato":
            puntos.append(f"{e['dimension']}: sin dato suficiente, no se calculo. "
                          + " ".join(e["motivos_fragilidad"]))
        elif e["fragil"] and e["motivos_fragilidad"]:
            puntos.append(f"{e['dimension']}: baja confianza. " + " ".join(e["motivos_fragilidad"]))
    puntos.append("Ningun numero predice el futuro: el desempeno pasado no garantiza el "
                  "resultado que viene.")
    puntos.append("Un score 0-100 es una guia, no una medida exacta; fijate en la banda "
                  "(bajo/medio/alto) mas que en el decimal.")
    return puntos


# --------------------------- Narrador con LLM (opcional) ---------------------------

SYSTEM_NARRADOR = (
    "Eres el redactor de 'Radar de Cartera', una herramienta de DIAGNOSTICO EDUCATIVO "
    "de riesgo. Reglas ABSOLUTAS:\n"
    "1) NUNCA calcules ni inventes numeros. Usa SOLO los numeros del briefing JSON; si un "
    "dato no esta, di que no esta.\n"
    "2) NUNCA des consejo de inversion: no digas comprar, vender, mantener, ni 'deberias', "
    "ni sugieras mover capital. Describe y educa.\n"
    "3) Lenguaje llano, para alguien sin formacion financiera. Frases cortas.\n"
    "4) Marca lo fragil como fragil, usando las banderas del briefing.\n"
    "Devuelve SOLO un JSON con: titular (string), resumen (string, 1 parrafo), "
    "esceptico (array de strings: donde el analisis es fragil o puede engañar)."
)

ESQUEMA_NARRATIVA = {
    "type": "object",
    "properties": {
        "titular": {"type": "string"},
        "resumen": {"type": "string"},
        "esceptico": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["titular", "resumen", "esceptico"],
    "additionalProperties": False,
}


def narrar_llm(briefing: dict) -> Narrativa:
    """Pide al LLM que traduzca el briefing. Lanza excepcion si no hay cliente/credenciales
    o si la salida no pasa los guardarrailes (el llamador cae a plantilla)."""
    import anthropic  # import perezoso: si no esta instalado, se usa plantilla

    cliente = anthropic.Anthropic()  # resuelve credenciales del entorno
    resp = cliente.messages.create(
        model=MODELO,
        max_tokens=2000,
        thinking={"type": "adaptive"},
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": ESQUEMA_NARRATIVA}},
        system=SYSTEM_NARRADOR,
        messages=[{"role": "user", "content":
                   "Briefing de la cartera (unicos numeros permitidos):\n" + json.dumps(briefing, ensure_ascii=False)}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("el modelo rechazo la solicitud")
    texto = next((b.text for b in resp.content if b.type == "text"), "")
    datos = json.loads(texto)

    titular = str(datos["titular"]); resumen = str(datos["resumen"])
    esceptico = [str(x) for x in datos["esceptico"]]

    permitidos = numeros_permitidos(briefing)
    for tramo in [titular, resumen, *esceptico]:
        if contiene_consejo(tramo):
            raise ValueError("la narrativa del LLM contiene lenguaje de consejo")
        malos = numeros_no_permitidos(tramo, permitidos)
        if malos:
            raise ValueError(f"la narrativa del LLM usa numeros fuera del briefing: {malos}")

    return Narrativa(titular=titular, resumen=resumen, esceptico=tuple(esceptico), fuente="llm")


# --------------------------- Guardarrailes (funciones puras, testeables) ---------------------------

def contiene_consejo(texto: str) -> bool:
    t = texto.lower()
    return any(re.search(p, t) for p in PATRONES_CONSEJO)


def numeros_permitidos(briefing: dict) -> set[float]:
    """Conjunto de numeros que el LLM puede mencionar: los del briefing (mas enteros
    chicos como conteos y años, que son seguros)."""
    permitidos: set[float] = set()

    def recorrer(x):
        if isinstance(x, dict):
            for v in x.values():
                recorrer(v)
        elif isinstance(x, list):
            for v in x:
                recorrer(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            permitidos.add(round(float(x), 1))

    recorrer(briefing)
    return permitidos


def numeros_no_permitidos(texto: str, permitidos: set[float], tol: float = 0.6) -> list[str]:
    """Numeros en el texto que no coinciden (dentro de tol) con ninguno permitido.
    Los enteros de 0 a 12 (conteos) y años 1990-2035 se consideran seguros."""
    malos = []
    for token in re.findall(r"-?\d+(?:[.,]\d+)?", texto):
        val = float(token.replace(",", "."))
        if 0 <= val <= 12 and val == int(val):
            continue
        if 1990 <= val <= 2035 and val == int(val):
            continue
        if any(abs(val - p) <= tol for p in permitidos):
            continue
        malos.append(token)
    return malos


# --------------------------- Orquestador ---------------------------

def generar_narrativa(moneda_base: str, dims: dict, usar_llm: bool = False) -> Narrativa:
    briefing = construir_briefing(moneda_base, dims)
    if usar_llm:
        try:
            return narrar_llm(briefing)
        except Exception:
            # Cualquier fallo (sin credenciales, sin red, guardarrail) -> plantilla.
            pass
    return narrar_plantilla(briefing)


# --------------------------- util ---------------------------

def _r(v):
    return round(v, 2) if isinstance(v, float) else v


def _pct(v):
    return round(v * 100, 1) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
