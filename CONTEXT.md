# portfolio-radar — Documento de contexto técnico

**Versión del documento:** 1.0
**Fecha:** 2026-07-30
**Rama:** `claude/stooq-real-data-test-inp4x4`
**Estado:** funcional, 107 pruebas en verde, sin dependencias de pago

---

## 1. Resumen ejecutivo

`portfolio-radar` es una herramienta de seguimiento de cartera que obtiene datos
reales de mercado de fin de día y los valora contra las posiciones que declara
el usuario.

El problema central que resuelve no es calcular una ganancia — eso es
aritmética — sino **obtener datos fiables de fuentes gratuitas, que son
individualmente poco fiables**. Los proveedores gratuitos imponen cuotas
estrechas, restringen símbolos, caen, y a veces dejan de servir datos por
completo. La arquitectura entera está organizada alrededor de esa realidad:
una cadena de proveedores con degradación automática, más una capa de caché
que hace viable el uso diario dentro de las cuotas.

| Métrica | Valor |
|---|---|
| Líneas de código (paquete) | 1.431 |
| Pruebas | 107 (101 sin red, 6 contra datos reales) |
| Dependencias externas | 1 (`requests`) |
| Python mínimo | 3.9 |
| Proveedores de datos | 4, encadenados |
| Coste operativo | 0 € |

---

## 2. Nivel de infraestructura

### 2.1 Entorno de ejecución

El proyecto es deliberadamente **sin infraestructura**: no hay servidor, base
de datos, contenedor ni servicio desplegado. Se ejecuta como un proceso local
de línea de comandos y termina.

| Componente | Elección | Motivo |
|---|---|---|
| Ejecución | Proceso CLI efímero | Los datos de cierre cambian una vez al día; un servicio permanente no aporta nada. |
| Persistencia | Ficheros JSON en disco | El único estado es el caché. Una base de datos sería desproporcionada. |
| Dependencias | Solo `requests` | Cada dependencia es superficie de fallo e instalación. `pandas` habría añadido ~50 MB sin necesidad real. |
| Configuración | Variables de entorno | Sin ficheros de configuración que gestionar ni sincronizar. |

Esta decisión tiene una consecuencia importante: **el proyecto se instala y
corre en cualquier máquina con Python en menos de un minuto**, sin permisos
especiales. Es lo que permite ejecutarlo desde el portátil del usuario, que
resultó ser un requisito real (§7.1).

### 2.2 Requisitos del sistema

```
Python  >= 3.9
requests >= 2.28
Disco    ~1 MB de código + ~5 KB por símbolo cacheado
Red      Salida HTTPS a los proveedores de datos
```

Verificado sobre Python 3.9 hasta 3.11. Todo el código usa
`from __future__ import annotations`, por lo que la sintaxis moderna de tipos
no rompe en 3.9.

### 2.3 Dependencias externas de red

El proyecto depende de servicios de terceros que **no controla**. Este es el
riesgo operativo dominante y está tratado explícitamente en el diseño.

| Servicio | Endpoint | Autenticación | Cuota gratuita |
|---|---|---|---|
| Twelve Data | `api.twelvedata.com` | Clave (opcional, `demo` limitada) | ~800/día, ~8/min |
| Tiingo | `api.tiingo.com` | Clave obligatoria | ~1.000/día |
| Alpha Vantage | `www.alphavantage.co` | Clave (opcional, `demo` limitada) | ~25/día |
| Stooq | `stooq.com` | Ninguna | Sin límite documentado |

**El límite por minuto de Twelve Data (≈8) es más restrictivo que el diario en
la práctica.** Una cartera de 12 posiciones agota el margen del minuto en una
sola ejecución. Esto es lo que justifica la capa de caché (§4.3), que no es una
optimización sino un requisito funcional.

### 2.4 Variables de entorno

| Variable | Efecto | Por defecto |
|---|---|---|
| `TWELVEDATA_API_KEY` | Clave de Twelve Data | `demo` (pocos símbolos) |
| `TIINGO_API_KEY` | Clave de Tiingo | vacía → proveedor se salta |
| `ALPHAVANTAGE_API_KEY` | Clave de Alpha Vantage | `demo` (pocos símbolos) |
| `PORTFOLIO_RADAR_CACHE` | Directorio del caché | `~/.cache/portfolio-radar` |
| `XDG_CACHE_HOME` | Base del caché si no hay override | `~/.cache` |
| `RADAR_TEST_SYMBOLS` | Símbolos del test de integración | `AAPL,IBM,QQQ,BTC/USD,EUR/USD` |

Un proveedor sin clave configurada se declara no disponible **sin llegar a
hacer petición**, y la cadena pasa al siguiente. No hay estado de error a
gestionar.

---

## 3. Nivel de datos

### 3.1 Modelo de dominio

El modelo es deliberadamente pequeño. Dos entidades de datos y dos de cartera.

```
Bar          una observación OHLCV de un día
Position     una tenencia: símbolo, cantidad, precio de compra
PositionValue  una Position valorada contra el último Bar
Valuation      la cartera entera valorada, más lo que no se pudo valorar
```

**`Bar`** (`models.py`) es la moneda común de todo el sistema. Todos los
proveedores, por distinto que sea su formato de origen, producen `Bar`. Esto es
lo que hace que sean intercambiables.

```python
@dataclass(frozen=True)
class Bar:
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float | None    # divisas e índices no siempre lo traen
```

Inmutable (`frozen=True`) por decisión: un dato de mercado ya publicado no debe
mutar dentro del proceso. Expone `is_valid`, que comprueba la coherencia
interna (`low <= open,close <= high`) — se usa en las pruebas contra datos
reales para detectar corrupción de origen.

### 3.2 Jerarquía de errores

La distinción entre estos dos tipos de error es la pieza que hace funcionar la
degradación automática:

```
MarketDataError            fallo real de datos (símbolo inexistente, respuesta corrupta)
└── ProviderUnavailable    este proveedor no puede servir: prueba el siguiente
```

- **`ProviderUnavailable`** → cuota agotada, falta clave, símbolo no cubierto
  por el plan, servicio denegando. La cadena continúa.
- **`MarketDataError`** a secas → el dato pedido no existe o vino corrupto.
  Se propaga.

Clasificar mal un error rompe el sistema en una de dos direcciones: o la cadena
se detiene ante un fallo recuperable, o enmascara un problema real probando
proveedores condenados a fallar igual. Cada cliente de proveedor tiene pruebas
específicas para esta clasificación.

### 3.3 Traducción de símbolos

Cada proveedor usa su propia convención. `MarketData.symbol_for()` centraliza
la traducción para que el usuario escriba siempre el ticker natural:

| Entrada | Stooq | Otros |
|---|---|---|
| `AAPL` | `aapl.us` | `AAPL` |
| `BRK.B` | `brk-b.us` | `BRK.B` |
| `^SPX` | `^SPX` | `^SPX` |
| `BTC/USD` | `BTC/USD` | `BTC/USD` |

El caso de las clases de acción (`BRK.B` → `brk-b.us`) era un fallo real
detectado y corregido durante la revisión.

---

## 4. Nivel de aplicación

### 4.1 Arquitectura

Tres capas, con dependencias en una sola dirección:

```
┌─────────────────────────────────────────────┐
│  Presentación        cli.py                 │
├─────────────────────────────────────────────┤
│  Dominio             portfolio.py           │
├─────────────────────────────────────────────┤
│  Acceso a datos      market.py + cache.py   │
│                      ├── twelvedata.py      │
│                      ├── tiingo.py          │
│                      ├── alphavantage.py    │
│                      └── stooq.py           │
├─────────────────────────────────────────────┤
│  Modelo              models.py              │
└─────────────────────────────────────────────┘
```

`portfolio.py` no sabe de dónde vienen los precios. `market.py` no sabe qué es
una cartera. Los clientes de proveedor no se conocen entre sí. Esta separación
es lo que permitió añadir Twelve Data y Tiingo sin tocar ninguna otra capa.

| Módulo | LOC | Responsabilidad |
|---|---|---|
| `models.py` | 38 | `Bar` y jerarquía de errores |
| `market.py` | 114 | Cadena de proveedores, caché, traducción de símbolos |
| `cache.py` | 176 | Persistencia en disco con TTL y versionado |
| `portfolio.py` | 268 | Carga de posiciones y valoración |
| `cli.py` | 236 | Subcomandos y formato de salida |
| `stooq.py` | 198 | Cliente Stooq + resolutor de proof-of-work |
| `tiingo.py` | 136 | Cliente Tiingo (incluye precios ajustados) |
| `twelvedata.py` | 114 | Cliente Twelve Data |
| `alphavantage.py` | 106 | Cliente Alpha Vantage |

### 4.2 Cadena de proveedores

`MarketData.daily()` recorre los proveedores en orden y devuelve el primero que
sirva la petición, junto con el nombre de quién la sirvió.

```
consulta símbolo
      │
      ├─→ ¿caché válido? ──sí──→ devolver (proveedor + "+cache")
      │        │no
      ▼        ▼
  twelvedata ──ProviderUnavailable──→ tiingo ──→ alphavantage ──→ stooq
      │                                                             │
      └────────── éxito: guardar en caché y devolver                │
                                                                    ▼
                                          todos fallaron: MarketDataError
                                          con el motivo de cada uno
```

**Orden y su justificación:**

1. **Twelve Data** — mayor cobertura (acciones, ETFs, índices, divisas, cripto)
   y la cuota gratuita más amplia.
2. **Tiingo** — cuota amplia; único con precios ajustados.
3. **Alpha Vantage** — cuota estrecha (~25/día), se reserva como red de
   seguridad.
4. **Stooq** — sin clave ni cuota, pero actualmente deniega descargas (§7.1).
   Va al final precisamente por eso.

Cuando todos fallan, el error acumula el motivo de **cada** proveedor. Un
mensaje que dice solo "no se pudieron obtener datos" obliga a depurar a ciegas;
uno que lista los cuatro motivos permite diagnosticar de un vistazo.

### 4.3 Capa de caché

Los datos de cierre cambian una vez al día, pero las cuotas se consumen en cada
ejecución. El caché convierte las ejecuciones repetidas en cero peticiones.

**Medido sobre una cartera de 4 posiciones:**

| Escenario | Tiempo | Peticiones |
|---|---|---|
| Caché frío | 1,34 s | 4 |
| Caché caliente | 0,14 s | 0 |

**Diseño:**

- **Formato:** un JSON por símbolo bajo `~/.cache/portfolio-radar`. Legible y
  borrable a mano, sin herramientas.
- **TTL:** 12 horas.
- **Cobertura de rango:** una entrada solo sirve una petición cuyo rango
  cubra realmente. Una entrada que empieza el día 3 no puede servir una
  petición desde el día 1 — se refresca.
- **Versionado:** cada entrada lleva `version`. Una entrada sin versión
  coincidente se descarta en lugar de malinterpretarse. Protege ante cambios
  futuros de formato y descartó entradas corruptas reales (§7.2).
- **Escritura atómica:** se escribe a un temporal con el PID en el nombre y se
  renombra. Un fallo a media escritura no deja una entrada rota, y dos
  procesos simultáneos no se pisan.
- **Degradación:** JSON corrupto, campos ausentes o directorio no escribible
  producen un fallo de caché, nunca una excepción. **El caché nunca puede
  tumbar la aplicación.**

### 4.4 Valoración de cartera

`Portfolio.value()` produce un `Valuation` con métricas a dos niveles.

**Por posición:** valor de mercado, coste, P&L absoluto y porcentual, variación
del día (absoluta y porcentual), peso en la cartera.

**Agregadas:** valor total, coste total, P&L total, variación del día. El
porcentaje diario de la cartera se calcula sobre el valor de **ayer**
(`valor_hoy − variación_día`), no sobre el de hoy — que es lo correcto y una
fuente habitual de error.

**Decisión de diseño central: los fallos se recogen, no se lanzan.**

Una posición que no se puede valorar se acumula en `Valuation.failures` y se
excluye de los totales; el resto del informe se emite igual. Con cuatro
proveedores de fiabilidad variable, un informe parcial con las fallas señaladas
es más útil que una excepción que no informa de nada.

---

## 5. Nivel de presentación

### 5.1 Interfaz

Tres subcomandos:

```bash
portfolio  <fichero>     valorar una cartera
quote      <símbolos>    consultar símbolos sueltos
cache                    inspeccionar o vaciar el caché
```

Opciones comunes: `--provider` (forzar uno), `--refresh` (ignorar caché),
`--no-cache` (ni leer ni escribir).

### 5.2 Formato de entrada

CSV, editable a mano o en hoja de cálculo:

```csv
symbol,quantity,cost_basis
AAPL,25,310.50
BTC/USD,0.5,58000
```

`cost_basis` es el precio pagado **por unidad**. También se acepta JSON.

El lector es deliberadamente tolerante: acepta alias de columna (`ticker`,
`shares`, `price`), separadores de millar, símbolo `$` inicial y líneas en
blanco. Un fichero escrito a mano no debería fallar por comodidades de formato.
Lo que sí rechaza con error explícito: cantidades no numéricas o negativas,
columnas ausentes, ficheros vacíos.

### 5.3 Formato de salida

```
SYMBOL           QTY        COST        LAST          VALUE          P&L     P&L%          DAY     DAY%   WEIGHT
----------------------------------------------------------------------------------------------------------------
AAPL              25      310.50      338.19      8,454.75      +692.25   +8.92%       -47.25   -0.56%  +14.22%
IBM               40      198.20      226.44      9,057.60    +1,129.60  +14.25%       -44.40   -0.49%  +15.24%
QQQ               15      640.00      661.73      9,925.95      +325.95   +3.40%      -206.40   -2.04%  +16.70%
BTC/USD          0.5   58,000.00   64,020.01     32,010.01    +3,010.01  +10.38%       +17.87   +0.06%  +53.85%
----------------------------------------------------------------------------------------------------------------
TOTAL                  54,290.50                 59,448.30    +5,157.80   +9.50%      -280.18   -0.47% +100.00%

Precios al 2026-07-30.
```

Columnas alineadas, signo explícito en ganancias y pérdidas, y una fecha de
corte visible — importante, porque los datos pueden venir del caché o de un
mercado cerrado. Los fallos van a `stderr`, separados del informe.

### 5.4 Códigos de salida

| Código | Significado |
|---|---|
| 0 | Todo valorado correctamente |
| 1 | Informe emitido, pero alguna posición falló |
| 2 | Error de entrada (fichero ausente o malformado) |

Distinguir 1 de 2 permite encadenar el comando en scripts: un 1 significa
"hay datos, revisa las fallas"; un 2 significa "ni siquiera se pudo empezar".

---

## 6. Casos de uso

### CU-1 · Revisión diaria de cartera

**Actor:** inversor particular
**Frecuencia:** diaria

```bash
python -m portfolio_radar portfolio holdings.csv
```

Devuelve valor actual, P&L y movimiento del día. Con el caché caliente responde
en ~0,15 s y sin consumir cuota, así que puede ejecutarse repetidamente sin
coste.

### CU-2 · Identificar qué se movió

**Actor:** inversor revisando un día volátil

```bash
python -m portfolio_radar portfolio holdings.csv --movers 3
```

Ordena las posiciones por variación diaria y muestra los tres mayores
movimientos de cada extremo. Responde a "¿qué me movió la cartera hoy?" sin
leer la tabla completa.

### CU-3 · Consultar un valor antes de comprar

**Actor:** inversor evaluando una posición nueva

```bash
python -m portfolio_radar quote NVDA --days 90 --verbose
```

Datos OHLCV diarios sin necesidad de tener el símbolo en cartera.

### CU-4 · Seguimiento multi-activo

**Actor:** inversor con cartera mixta

Una misma cartera puede mezclar acciones, ETFs, cripto y divisas. Las
cantidades fraccionarias están soportadas (`BTC/USD,0.5,58000`). La traducción
de símbolos y la selección de proveedor son transparentes.

**Limitación:** se asume una única moneda. Mezclar divisas requeriría
conversión FX, que no está implementada (§8).

### CU-5 · Integración programática

**Actor:** desarrollador construyendo sobre la herramienta

```python
from portfolio_radar import MarketData, Portfolio

bars, provider = MarketData().daily("IBM")
valuation = Portfolio.load("holdings.csv").value()

for position in valuation.by_day_change():
    print(position.symbol, position.day_change_pct)
```

Toda la funcionalidad está disponible como librería; la CLI es solo una capa de
presentación.

### CU-6 · Operación bajo cuota restringida

**Actor:** usuario sin claves de API

Con las claves `demo` incorporadas, el sistema funciona sobre un conjunto
reducido de símbolos. La cadena reparte la carga entre proveedores: si Twelve
Data no cubre un símbolo con la clave `demo`, Alpha Vantage puede hacerlo. Esto
permite evaluar la herramienta sin registrarse en ningún servicio.

### CU-7 · Diagnóstico de fallo de datos

**Actor:** usuario ante una posición sin valorar

```
No se pudo valorar 1 posición(es):
  NOEXISTE: no provider could serve 'NOEXISTE':
    twelvedata: ...
    tiingo: tiingo requires an API key; set TIINGO_API_KEY
    alphavantage: ...
    stooq: Stooq returned an HTML error page instead of CSV
```

El motivo de cada proveedor permite distinguir "el símbolo no existe" de "me
quedé sin cuota" de "me falta una clave" sin depurar código.

---

## 7. Hallazgos operativos

### 7.1 Stooq dejó de servir descargas

Stooq era el proveedor inicial y encabezaba la cadena. Su endpoint CSV está
protegido por un desafío anti-bot de *proof-of-work*: el servidor pide
encontrar un entero `n` tal que `SHA-256(c + n)` empiece por cuatro ceros, y
enviarlo a `/__verify`.

**Ese desafío se implementó correctamente y funciona:** `/__verify` devuelve
`ok` y entrega la cookie `auth`. Aun así, la descarga posterior responde
`Access denied`.

Se comprobó en tres escenarios independientes:

| Escenario | Resultado |
|---|---|
| Red de centro de datos, cliente Python | `Access denied` |
| Conexión residencial, cliente Python (PoW resuelto, cookie válida) | `Access denied` |
| Conexión residencial, **navegador real con JavaScript** | descarga `error.txt` con `Access denied` |

El tercer caso es concluyente: si un navegador normal tampoco obtiene datos, no
es un defecto del cliente ni un bloqueo por rango de IP, sino **política del
servidor de Stooq** — posiblemente exigir cuenta registrada.

**Consecuencias sobre el diseño:**

1. Se descartó rodear el bloqueo. Es una decisión de acceso del proveedor y se
   respeta; además, cualquier evasión sería frágil.
2. Se incorporaron tres proveedores alternativos. **La cadena de degradación
   nació de este hallazgo**, y es hoy la propiedad arquitectónica más valiosa
   del sistema.
3. Stooq pasó al final de la cadena. Medido: tenerlo primero costaba **1,23 s
   por símbolo** para un fallo garantizado (~19 s en una cartera de 15).
4. Se conserva el cliente completo y probado. Si Stooq relaja la política,
   vuelve a funcionar sin cambiar una línea.

**Lección de diseño:** la fuente que parecía más cómoda (sin clave, sin cuota)
resultó ser la menos fiable. La cadena de proveedores no era sobreingeniería.

### 7.2 Contaminación del caché por las pruebas

Durante la revisión se detectó que el caché real del usuario contenía datos
falsos: barras de prueba (`close: 1.5`, fechadas en 2024) escritas por pruebas
anteriores al aislamiento. Peor: **se servían** ante una consulta sin rango de
fechas, que es exactamente el ejemplo de uso como librería.

Correcciones:

1. **Versionado de entradas** — las entradas sin versión válida se descartan,
   lo que invalidó automáticamente las contaminadas.
2. **Aislamiento efectivo en pruebas** — el primer intento (un
   `tests/__init__.py`) *no funcionaba*: `unittest discover -s tests` importa
   los módulos como top-level y nunca ejecutaba ese fichero. La prueba escrita
   para verificar el aislamiento fue la que lo delató. El redirect vive ahora
   en cada módulo que toca el caché, verificado bajo cuatro formas de invocar
   las pruebas.

**Lección de diseño:** una salvaguarda no verificada no es una salvaguarda. La
prueba que comprueba el mecanismo de seguridad es tan necesaria como el
mecanismo.

---

## 8. Limitaciones conocidas

| Limitación | Impacto | Comentario |
|---|---|---|
| **Moneda única** | Alto para carteras internacionales | No hay conversión FX. Mezclar divisas produce totales sin sentido. |
| **Sin precios ajustados por defecto** | Medio en ventanas largas | Solo Tiingo los expone (`adjusted=True`); no está integrado en la cadena. |
| **Sin control de tasa** | Medio | Ante un caché frío y una cartera grande, se puede superar el límite por minuto. El caché lo mitiga, no lo elimina. |
| **Sin reintentos** | Bajo | Un fallo de red transitorio salta al siguiente proveedor en vez de reintentar. |
| **Solo datos de fin de día** | Por diseño | No hay precios intradía ni en tiempo real. |
| **Sin historial de operaciones** | Medio | Una posición es cantidad + precio medio. No hay compras sucesivas, ventas parciales ni dividendos. |
| **Tiingo sin verificar en vivo** | Bajo, y resoluble en 1 min | No tiene clave `demo`. Con `TIINGO_API_KEY` definida, `TiingoLiveTest` verifica el servicio real —incluidos los precios ajustados— y `python -m portfolio_radar doctor` lo comprueba de un vistazo. Sin clave, esas pruebas se saltan limpiamente. |

---

## 9. Calidad y verificación

### 9.1 Estrategia de pruebas

| Fichero | Pruebas | Cobertura |
|---|---|---|
| `test_cache_unit.py` | 34 | TTL, cobertura de rango, versionado, corrupción, concurrencia, aislamiento |
| `test_portfolio_unit.py` | 24 | Carga CSV/JSON, aritmética de valoración, fallos parciales |
| `test_tiingo_unit.py` | 14 | Formato, precios ajustados, clasificación de errores |
| `test_providers_unit.py` | 13 | Alpha Vantage, cadena de degradación, traducción de símbolos |
| `test_twelvedata_unit.py` | 10 | Formato, orden, divisas sin volumen |
| `test_stooq_unit.py` | 6 | Proof-of-work, parseo CSV |
| `test_real_data.py` | 6 | **Contra servicios reales** |
| **Total** | **107** | |

**101 pruebas no tocan la red** — verificado ejecutándolas con todos los sockets
salientes bloqueados. Corren en 25 ms.

**6 pruebas usan datos reales**, deliberadamente. Se ejecutan con el caché
desactivado para que nunca las satisfaga un resultado previo en disco. Validan
frescura, coherencia OHLC, orden y unicidad de fechas, respeto del rango y
plausibilidad de los movimientos.

Esta prueba con datos reales ya detectó un error de suposición: se asumía que
ninguna barra podía tener fecha futura, y `EUR/USD` devolvió una fechada al día
siguiente — porque el forex opera 24 h y se fecha en el huso de la sesión. Dato
correcto, aserción equivocada. Una prueba con datos simulados nunca lo habría
encontrado.

### 9.2 Verificación de integridad

Comprobado sobre un clon limpio:

- Instalación desde cero en entorno virtual nuevo
- 107 pruebas en verde bajo cuatro formas de invocación (`discover -s tests`,
  `discover -s tests -t .`, módulo individual, ejecución directa)
- 101 pruebas unitarias con la red bloqueada
- Los nueve comandos y fragmentos documentados en el README
- El caché del usuario queda intacto tras la suite
- Sin artefactos compilados versionados
- Compatibilidad de sintaxis con Python 3.9

---

## 10. Decisiones de diseño

| # | Decisión | Alternativa descartada | Razón |
|---|---|---|---|
| 1 | Cadena de proveedores con degradación | Un solo proveedor | Nació del hallazgo de Stooq (§7.1). Es hoy la propiedad más valiosa del sistema. |
| 2 | No rodear el bloqueo de Stooq | Proxies residenciales, rotación de IP | Es una decisión de acceso del proveedor. Además, frágil: se rompe al primer ajuste del filtro. |
| 3 | Caché en disco activado por defecto | Sin caché, o en memoria | El límite por minuto lo convierte en requisito funcional, no en optimización. |
| 4 | Los fallos se recogen, no se lanzan | Excepción al primer fallo | Un informe parcial con las fallas señaladas supera a una excepción sin información. |
| 5 | `ProviderUnavailable` separado de `MarketDataError` | Un solo tipo de error | Es la distinción que hace posible la degradación automática. |
| 6 | Solo `requests` como dependencia | `pandas`, `pydantic` | ~50 MB y una instalación frágil a cambio de comodidad que no se necesitaba. |
| 7 | CSV como formato de cartera | Base de datos, YAML, TOML | Editable a mano y en hoja de cálculo, sin herramientas. `tomllib` además no existe antes de 3.11. |
| 8 | Entradas de caché versionadas | Sin versión | Descartó entradas corruptas reales y protege ante cambios de formato. |
| 9 | Stooq al final, no eliminado | Borrar el código | No cuesta nada mantenerlo y revive solo si cambia la política. |

---

## 11. Evolución sugerida

Por orden de valor sobre el estado actual:

1. **Radar de alertas** — señales sobre las posiciones: caídas desde máximos,
   cruces de umbral, movimientos inusuales. Es lo que completaría el nombre del
   proyecto. Ahora tiene sentido porque ya existen posiciones sobre las que
   avisar.
2. **Historial de operaciones** — compras sucesivas, ventas parciales y
   dividendos. Convierte "precio medio" en coste base real y habilita
   rentabilidad temporal.
3. **Control de tasa** — un limitador por proveedor eliminaría el riesgo
   residual de superar el límite por minuto con caché frío.
4. **Soporte multi-moneda** — conversión FX vía Frankfurter (verificado
   accesible y sin clave). Es la limitación con mayor impacto.
5. **Panel visual** — salida HTML con gráficos. Requiere las capas anteriores
   para tener algo que mostrar.

---

## 12. Referencia rápida

```bash
# Instalación
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Uso
python -m portfolio_radar portfolio holdings.csv
python -m portfolio_radar portfolio holdings.csv --movers 3 --show-provider
python -m portfolio_radar quote AAPL BTC/USD --days 30 --verbose
python -m portfolio_radar cache --clear

# Claves (opcionales, amplían la cobertura de símbolos)
export TWELVEDATA_API_KEY=...    # recomendada: mayor cuota y cobertura
export TIINGO_API_KEY=...        # habilita precios ajustados
export ALPHAVANTAGE_API_KEY=...

# Pruebas
python -m unittest discover -s tests            # 107, incluye red
python -m tests.test_real_data                  # datos reales, con resumen
```

---

*Documento generado a partir del estado del repositorio en `a4ec455`. Todas las
métricas de rendimiento y los hallazgos sobre proveedores proceden de
mediciones reales, no de estimaciones.*
