# portfolio-radar

Herramientas ligeras de datos de mercado para seguimiento de carteras.

## Cliente de Stooq

`portfolio_radar.StooqClient` descarga datos reales de fin de día (OHLCV) desde
[Stooq](https://stooq.com) vía su endpoint CSV `/q/d/l/`.

Los endpoints de descarga de Stooq están detrás de un desafío anti-bot de
*proof-of-work*: la primera respuesta a una sesión nueva es una página HTML que
pide encontrar un entero `n` tal que `SHA-256(c + n)` empiece con `d` ceros, y
enviar `c` y `n` por POST a `/__verify`. El cliente reproduce ese flujo en
Python puro, sin navegador headless.

```python
from datetime import date, timedelta
from portfolio_radar import StooqClient

client = StooqClient()
bars = client.daily("aapl.us", start=date.today() - timedelta(days=30))
print(bars[-1].date, bars[-1].close)
```

## Tests

```bash
pip install -r requirements.txt

# Unitarios, sin red
python -m unittest tests.test_stooq_unit -v

# Integración con datos REALES de Stooq
python -m tests.test_stooq_real
```

### Nota sobre el acceso a la red

Stooq bloquea las descargas desde rangos de IP de centros de datos y nube. Con
una IP bloqueada, el desafío proof-of-work se resuelve correctamente (`/__verify`
devuelve `ok` y entrega la cookie `auth`), pero el endpoint CSV responde con
`Access denied` o con una página HTML señuelo de "página no existe" en lugar de
los datos.

El cliente detecta ambos casos y lanza `StooqAccessDenied`; el test de
integración lo reporta como *skip* con el motivo, en vez de como un fallo, ya
que refleja una limitación de red y no un defecto del código. Desde una IP
residencial o no bloqueada, el mismo test descarga y valida datos reales.
