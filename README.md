# portfolio-radar

Herramientas ligeras de datos de mercado para seguimiento de carteras.

## Uso rápido

Describe lo que tienes en un CSV:

```csv
symbol,quantity,cost_basis
AAPL,25,310.50
IBM,40,198.20
QQQ,15,640.00
BTC/USD,0.5,58000
```

Y valóralo contra el mercado real:

```bash
python -m portfolio_radar portfolio holdings.csv
```

```
SYMBOL           QTY        COST        LAST          VALUE          P&L     P&L%          DAY     DAY%   WEIGHT
----------------------------------------------------------------------------------------------------------------
AAPL              25      310.50      338.19      8,454.75      +692.25   +8.92%       -47.25   -0.56%  +14.23%
IBM               40      198.20      226.44      9,057.60    +1,129.60  +14.25%       -44.40   -0.49%  +15.25%
QQQ               15      640.00      661.63      9,924.45      +324.45   +3.38%      -207.90   -2.05%  +16.71%
BTC/USD          0.5   58,000.00   63,927.57     31,963.78    +2,963.78  +10.22%        +6.28   +0.02%  +53.81%
----------------------------------------------------------------------------------------------------------------
TOTAL                  54,290.50                 59,400.58    +5,110.08   +9.41%      -293.26   -0.49% +100.00%
```

`cost_basis` es el precio pagado **por unidad**. Se acepta también JSON, y
nombres de columna alternativos (`ticker`, `shares`, `price`). Se asume una
sola moneda: mezclar divisas requeriría conversión FX, que esto no hace.

Una posición que no se pueda valorar no tumba el informe — se lista aparte al
final y los totales la excluyen.

## CLI

```bash
# Valorar la cartera, con los 2 mayores movimientos de cada extremo
python -m portfolio_radar portfolio holdings.csv --movers 2 --show-provider

# Consultar símbolos sueltos
python -m portfolio_radar quote AAPL IBM BTC/USD --days 30 --verbose

# Comprobar qué proveedores funcionan
python -m portfolio_radar doctor

# Gestionar el caché
python -m portfolio_radar cache
python -m portfolio_radar cache --clear
```

`doctor` hace una petición real a cada proveedor y reporta cuáles sirven datos,
cuáles necesitan clave y cuáles fallan. Es el primer comando que conviene
ejecutar tras instalar.

Opciones comunes: `--refresh` (ignora el caché), `--no-cache`, `--provider`.

## Como librería

```python
from portfolio_radar import MarketData, Portfolio

bars, provider = MarketData().daily("IBM")
print(f"{len(bars)} barras vía {provider}; último cierre {bars[-1].close}")

valuation = Portfolio.load("holdings.csv").value()
print(f"Valor {valuation.market_value:,.2f}  P&L {valuation.pnl:+,.2f}")
for position in valuation.by_day_change():
    print(position.symbol, position.day_change_pct)
```

Los tickers se traducen a la convención de cada proveedor automáticamente
(`BRK.B` → `brk-b.us` en Stooq, `AAPL` en el resto).

## Caché

Los datos de cierre cambian una vez al día, pero las cuotas gratuitas son
ajustadas — Twelve Data permite unas 8 peticiones por minuto, así que una
cartera de doce posiciones agota el margen del minuto en una sola pasada. El
caché en disco convierte las ejecuciones repetidas en cero peticiones:

```
1ª ejecución (caché frío)    1.33s
2ª ejecución (caché caliente) 0.18s
```

Entradas en JSON bajo `~/.cache/portfolio-radar` (o `PORTFOLIO_RADAR_CACHE`),
con 12 horas de validez. Fáciles de inspeccionar o borrar a mano.

## Proveedores

Se intentan en este orden; el primero que pueda servir la petición gana.

| Orden | Proveedor | Clave | Cuota gratuita | Cobertura |
|---|---|---|---|---|
| 1 | **Twelve Data** | opcional | ~800/día | Acciones, ETFs, índices, divisas, cripto, internacional. |
| 2 | **Tiingo** | requerida | ~1000/día | Acciones y ETFs. Único con precios ajustados. |
| 3 | **Alpha Vantage** | opcional | ~25/día | Acciones y ETFs. |
| 4 | **Stooq** | no requiere | sin límite | Amplia, pero **deniega descargas a 2026-07-29** (ver abajo). |

Stooq va al final a pesar de no requerir clave: medido, tenerlo primero costaba
**1,23s por símbolo** para un fallo garantizado — 19 segundos desperdiciados en
una cartera de 15 posiciones.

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

El manejo del desafío funciona: `/__verify` devuelve `ok` y entrega la cookie
`auth`. **Pero Stooq responde después con `Access denied` de todas formas.**

#### Estado a 2026-07-29: Stooq no sirve descargas

Comprobado en tres escenarios independientes, todos con el mismo resultado:

| Escenario | Resultado |
|---|---|
| Red de nube, cliente Python | `Access denied` |
| Conexión residencial, cliente Python (PoW resuelto, cookie `auth`) | `Access denied` |
| Conexión residencial, **navegador real con JavaScript** | descarga `error.txt` con `Access denied` |

El tercer caso es el decisivo: si un navegador normal tampoco obtiene datos,
esto no es un defecto del cliente ni un bloqueo por rango de IP — es política
del servidor de Stooq, posiblemente por exigir cuenta registrada.

**En la práctica: `--provider stooq` va a fallar.** Usa la cadena por defecto,
que resuelve por Twelve Data:

```bash
python -m portfolio_radar quote AAPL MSFT --verbose
```

Stooq se mantiene al final de la cadena porque no requiere clave ni cuota, y
volverá a funcionar solo si esa política cambia. El proyecto no intenta
esquivarla: la negativa es una decisión de acceso de Stooq y se respeta.

Para volver a verificar el estado en el futuro:

```bash
python3 -c "
from portfolio_radar import StooqClient, StooqAccessDenied
try:
    bars = StooqClient().daily('aapl.us')
    print(f'Stooq volvió a funcionar: {len(bars)} barras')
except StooqAccessDenied as e:
    print('Stooq sigue denegando:', e)
"
```

## Tests

```bash
pip install -r requirements.txt

# Todo (incluye red)
python -m unittest discover -s tests -v

# Solo unitarios, sin red
python -m unittest tests.test_stooq_unit tests.test_providers_unit \
  tests.test_twelvedata_unit tests.test_tiingo_unit \
  tests.test_cache_unit tests.test_portfolio_unit -v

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
