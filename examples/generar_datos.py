"""Genera datos de ejemplo DETERMINISTAS para verificar la Fase 1 a ojo.

Son series sinteticas (no precios reales) con semilla fija, solo para prueba
offline. La fuente de precios real, con licencia verificada, es tarea de la Fase 0.

Produce:
  - cartera_concentrada.csv  (85% en una posicion; activos muy correlacionados)
  - precios_concentrada.csv
  - cartera_diversificada.csv (8 posiciones parejas; activos poco correlacionados)
  - precios_diversificada.csv
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

DIR = os.path.dirname(os.path.abspath(__file__))
N_DIAS = 300
FECHA_INI = "2023-01-02"


def _precios_desde_retornos(retornos: np.ndarray, cols: list[str]) -> pd.DataFrame:
    precios = 100.0 * np.cumprod(1.0 + retornos, axis=0)
    fechas = pd.bdate_range(FECHA_INI, periods=retornos.shape[0])
    df = pd.DataFrame(precios, columns=cols)
    df.insert(0, "fecha", fechas.strftime("%Y-%m-%d"))
    return df


def _guardar_factores(mercado: np.ndarray, nombre: str) -> None:
    """Guarda el factor de mercado alineado a las fechas de los RETORNOS.

    Los retornos cargados desde precios pierden la primera fecha (pct_change), asi
    que el factor se alinea a fechas[1:] con mercado[1:] para que la beta CAPM
    recupere las betas verdaderas al verificar a ojo.
    """
    fechas = pd.bdate_range(FECHA_INI, periods=len(mercado))
    df = pd.DataFrame({"fecha": fechas[1:].strftime("%Y-%m-%d"), "MERCADO": mercado[1:]})
    df.to_csv(os.path.join(DIR, nombre), index=False)


def caso_concentrado(rng: np.random.Generator) -> None:
    cols = ["ACCION_A", "ACCION_B", "ACCION_C", "BONO_D"]
    # Un solo factor de mercado domina: betas altas, ruido idiosincratico bajo.
    mercado = rng.normal(0.0004, 0.012, N_DIAS)
    betas = np.array([1.2, 1.1, 1.0, 0.9])
    idio = rng.normal(0.0, 0.003, (N_DIAS, len(cols)))
    retornos = mercado[:, None] * betas[None, :] + idio
    _precios_desde_retornos(retornos, cols).to_csv(
        os.path.join(DIR, "precios_concentrada.csv"), index=False
    )
    _guardar_factores(mercado, "factores_concentrada.csv")
    # 85% en una sola posicion.
    cartera = pd.DataFrame(
        {
            "instrumento": cols,
            "monto": [8_500_000, 700_000, 500_000, 300_000],
            "moneda": ["CLP", "CLP", "CLP", "CLP"],
        }
    )
    cartera.to_csv(os.path.join(DIR, "cartera_concentrada.csv"), index=False)


def caso_diversificado(rng: np.random.Generator) -> None:
    cols = [
        "ACCIONES_CL", "ACCIONES_US", "ACCIONES_EM", "BONOS_LARGO",
        "BONOS_CORTO", "ORO", "INMOBILIARIO", "COMMODITIES",
    ]
    n = len(cols)
    mercado = rng.normal(0.0003, 0.010, N_DIAS)
    # Betas bajas y dispares: cada activo responde poco al factor comun y tiene
    # bastante vida propia -> baja correlacion, diversificacion real.
    betas = np.array([0.5, 0.6, 0.55, -0.2, -0.1, -0.3, 0.4, 0.25])
    idio = rng.normal(0.0, 0.011, (N_DIAS, n))
    retornos = mercado[:, None] * betas[None, :] + idio
    _precios_desde_retornos(retornos, cols).to_csv(
        os.path.join(DIR, "precios_diversificada.csv"), index=False
    )
    _guardar_factores(mercado, "factores_diversificada.csv")

    # Serie FX sintetica USDCLP (nivel: CLP por 1 USD) para ejercitar la descomposicion
    # de varianza del eje 7. Camino aleatorio suave alrededor de 900.
    fechas = pd.bdate_range(FECHA_INI, periods=N_DIAS)
    fx_ret = rng.normal(0.0, 0.006, N_DIAS)         # ~9.5% vol anual, tipico USDCLP
    usdclp = 900.0 * np.cumprod(1.0 + fx_ret)
    pd.DataFrame({"fecha": fechas[1:].strftime("%Y-%m-%d"), "USD": usdclp[1:]}).to_csv(
        os.path.join(DIR, "fx_diversificada.csv"), index=False
    )
    # Pesos parejos (mezcla de monedas para ejercitar la conversion a base CLP).
    cartera = pd.DataFrame(
        {
            "instrumento": cols,
            "monto": [1200, 1300, 1100, 1300, 1200, 1000, 1100, 900],
            "moneda": ["CLP", "USD", "USD", "CLP", "CLP", "USD", "CLP", "USD"],
        }
    )
    # Nota: montos pequenos en USD y grandes en CLP; el CLI convierte con --fx.
    cartera.loc[cartera["moneda"] == "CLP", "monto"] *= 1000
    cartera.to_csv(os.path.join(DIR, "cartera_diversificada.csv"), index=False)


def main() -> None:
    rng = np.random.default_rng(42)  # semilla fija: datos reproducibles
    caso_concentrado(rng)
    caso_diversificado(rng)
    print("Datos de ejemplo generados en", DIR)


if __name__ == "__main__":
    main()
