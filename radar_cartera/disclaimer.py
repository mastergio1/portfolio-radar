"""Avisos legales. Principio innegociable 1: no es consejo de inversion.

El aviso debe aparecer en TODA salida de la herramienta. Este modulo centraliza
el texto para que ninguna vista pueda olvidarlo.
"""

AVISO_CORTO = (
    "DIAGNOSTICO EDUCATIVO. NO ES CONSEJO DE INVERSION. "
    "No recomienda comprar ni vender."
)

AVISO_LARGO = (
    "AVISO — LEASE PRIMERO\n"
    "Radar de Cartera es una herramienta de diagnostico y educacion financiera. "
    "NO es consejo de inversion. No recomienda comprar, vender ni mantener ningun "
    "instrumento, ni sugiere mover capital. Describe el perfil de riesgo de una "
    "cartera con fines educativos. Las decisiones de inversion son responsabilidad "
    "exclusiva de cada persona, idealmente con un asesor registrado ante la CMF. "
    "El desempeno pasado no predice el futuro.\n"
    "(En Chile, recomendar inversion en instrumentos financieros de forma habitual "
    "exige registro en la CMF — Ley 21.314 / Ley Fintec.)"
)


def banner(ancho: int = 78) -> str:
    """Devuelve el aviso largo enmarcado, para encabezar una salida de consola."""
    linea = "=" * ancho
    cuerpo = []
    for parrafo in AVISO_LARGO.split("\n"):
        cuerpo.extend(_envolver(parrafo, ancho - 4))
    interior = "\n".join(f"| {l.ljust(ancho - 4)} |" for l in cuerpo)
    return f"{linea}\n{interior}\n{linea}"


def _envolver(texto: str, ancho: int) -> list[str]:
    palabras = texto.split()
    if not palabras:
        return [""]
    lineas, actual = [], palabras[0]
    for palabra in palabras[1:]:
        if len(actual) + 1 + len(palabra) <= ancho:
            actual += " " + palabra
        else:
            lineas.append(actual)
            actual = palabra
    lineas.append(actual)
    return lineas
