# portfolio-radar

Herramientas ligeras de datos de mercado para seguimiento de carteras.

## Uso

`MarketData` obtiene datos reales de fin de día (OHLCV) sin atarte a un solo
proveedor: los intenta en orden y, si uno no puede servir la petición (bloqueo
de red, límite de tasa, falta de clave), pasa automáticamente al siguiente.

```python
from datetime import date, timedelta
from portfolio_radar import MarketData

md = MarketData()
bars, provider = md.daily("IBM", start=date.today() - timedelta(days=30))
print(f"{len(bars)} barras vía {provider}; último cierre {bars[-1].close}")
```

Los tickers se traducen a la convención de cada proveedor automáticamente
(`IBM` → `ibm.us` en Stooq, `AAPL` en Alpha Vantage).

## Proveedores

| Proveedor | Clave | Notas |
|---|---|---|
| **Stooq** | no requiere | CSV gratuito. Resuelve su desafío anti-bot de proof-of-work. Bloquea IPs de centros de datos. |
| **Alpha Vantage** | opcional | API JSON documentada. Funciona desde redes de nube. |

### Stooq

Los endpoints de descarga de Stooq están detrás de un desafío anti-bot de
*proof-of-work*: la primera respuesta a una sesión nueva es una página HTML que
pide encontrar un entero `n` tal que `SHA-256(c + n)` empiece con `d` ceros, y
enviar `c` y `n` por POST a `/__verify`. `StooqClient` reproduce ese flujo en
Python puro, sin navegador headless.

Aun así, **Stooq bloquea las descargas desde rangos de IP de centros de datos y
nube**. Con una IP bloqueada el desafío se resuelve correctamente (`/__verify`
devuelve `ok` y entrega la cookie `auth`), pero el endpoint CSV responde con
`Access denied` o con una página HTML señuelo. El cliente detecta ambos casos y
lanza `StooqAccessDenied`, que `MarketData` trata como "prueba el siguiente
proveedor". Desde una IP residencial, Stooq funciona y se usa como primera
opción por no requerir clave ni tener cuota.

### Alpha Vantage

Funciona desde cualquier red. La clave `demo` incorporada solo sirve unos
símbolos de muestra (`IBM`, `MSFT`); para cualquier otro ticker consigue una
clave gratuita y expórtala:

```bash
export ALPHAVANTAGE_API_KEY=tu_clave
```

## Tests

```bash
pip install -r requirements.txt

# Todo (incluye red)
python -m unittest discover -s tests -v

# Solo unitarios, sin red
python -m unittest tests.test_stooq_unit tests.test_providers_unit -v

# Integración con datos REALES, con resumen legible
python -m tests.test_real_data
```

El test de integración valida frescura, consistencia OHLC, orden y unicidad de
fechas, respeto del rango pedido y plausibilidad de los movimientos de precio.
Por defecto usa símbolos que cubre la clave `demo`; con una clave propia puedes
apuntar a otros:

```bash
RADAR_TEST_SYMBOLS=AAPL,SPY ALPHAVANTAGE_API_KEY=tu_clave python -m tests.test_real_data
```
