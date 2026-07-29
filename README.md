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

## CLI

```bash
python -m portfolio_radar AAPL IBM QQQ BTC/USD --days 30
python -m portfolio_radar AAPL --provider stooq --verbose
```

## Proveedores

Se intentan en este orden; el primero que pueda servir la petición gana.

| Proveedor | Clave | Cuota gratuita | Cobertura |
|---|---|---|---|
| **Stooq** | no requiere | sin límite | Amplia (incl. Europa, índices). Bloquea IPs de centros de datos. |
| **Twelve Data** | opcional | ~800/día | Acciones, ETFs, índices, divisas, cripto, internacional. |
| **Tiingo** | requerida | ~1000/día | Acciones y ETFs. Único con precios ajustados. |
| **Alpha Vantage** | opcional | ~25/día | Acciones y ETFs. |

```bash
export TWELVEDATA_API_KEY=tu_clave      # recomendado
export TIINGO_API_KEY=tu_clave
export ALPHAVANTAGE_API_KEY=tu_clave
```

Un proveedor sin clave configurada se salta solo (`ProviderUnavailable`), sin
llegar a hacer petición. Sin ninguna clave, las de tipo `demo` incorporadas
cubren unos pocos símbolos de muestra (`AAPL`, `QQQ`, `BTC/USD`, `EUR/USD` en
Twelve Data; `IBM`, `MSFT` en Alpha Vantage), suficiente para que los tests
corran sin credenciales.

### Precios ajustados

Tiingo es el único proveedor aquí que devuelve precios ajustados por splits y
dividendos, que es lo que normalmente quieres para medir rendimiento en
ventanas largas:

```python
from portfolio_radar import TiingoClient

bars = TiingoClient(adjusted=True).daily("AAPL")
```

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
proveedor".

Ese bloqueo es una decisión de acceso de Stooq y el proyecto no intenta
esquivarla. La vía soportada es simplemente ejecutar el código desde una red
que Stooq sí atiende — típicamente tu propia máquina. Ahí Stooq funciona sin
clave ni cuota, y por eso encabeza la cadena. En CI o en servidores en la nube,
la cadena cae a Twelve Data, Tiingo o Alpha Vantage sin que cambies nada.

#### Correr Stooq desde macOS

```bash
# 1. Clonar y situarse en la rama
git clone https://github.com/mastergio1/portfolio-radar.git
cd portfolio-radar
git checkout claude/stooq-real-data-test-inp4x4

# 2. Entorno virtual (macOS trae Python 3; requiere 3.9+)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Pedir datos a Stooq explícitamente
python -m portfolio_radar AAPL MSFT --provider stooq --verbose
```

Si tu red está permitida verás `stooq` en la columna de proveedor:

```
AAPL       stooq          21 bars  2026-06-29 -> 2026-07-29  close 338.07  (+3.52% over window)
```

La primera petición tarda un instante de más: el cliente resuelve el
proof-of-work y guarda la cookie `auth`, que luego reutiliza en la misma
sesión.

Si en cambio ves `StooqAccessDenied`, tu salida a internet también está en un
rango bloqueado (pasa con algunas VPN corporativas y con VPN comerciales).
Desactiva la VPN y reintenta, o quita `--provider stooq` para dejar que la
cadena caiga a otro proveedor.

Comprobar sólo la conectividad, sin la CLI:

```bash
python3 -c "
from portfolio_radar import StooqClient
bars = StooqClient().daily('aapl.us')
print(f'{len(bars)} barras, último cierre {bars[-1].close} el {bars[-1].date}')
"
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
