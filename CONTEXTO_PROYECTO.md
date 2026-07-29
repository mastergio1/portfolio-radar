# Radar de Cartera — Documento de Contexto del Proyecto

> **Diagnóstico cuantitativo de riesgo de carteras para el inversionista retail chileno.**
> Documento técnico-ejecutivo. Última actualización: 2026-07-29.
> Rama de desarrollo: `claude/nuevo-proyecto-opiniones-kouw7n`.

> ⚠️ **DIAGNÓSTICO EDUCATIVO. NO ES CONSEJO DE INVERSIÓN.** El producto describe y educa
> sobre el perfil de riesgo de una cartera; no recomienda comprar, vender ni mantener
> instrumentos. En Chile, recomendar inversión de forma habitual exige registro en la CMF
> (Ley 21.314 / Ley Fintec). El diseño se mantiene deliberadamente del lado del diagnóstico.

---

## Índice

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [El problema y la propuesta de valor](#2-el-problema-y-la-propuesta-de-valor)
3. [Principios de diseño innegociables](#3-principios-de-diseño-innegociables)
4. [Casos de uso](#4-casos-de-uso)
5. [Arquitectura del sistema](#5-arquitectura-del-sistema)
6. [El motor: los 7 ejes de riesgo](#6-el-motor-los-7-ejes-de-riesgo)
7. [Las capas en detalle](#7-las-capas-en-detalle)
8. [Flujo de datos de punta a punta](#8-flujo-de-datos-de-punta-a-punta)
9. [Packs de mercado y Fase 0](#9-packs-de-mercado-y-fase-0)
10. [Modelo de negocio y monetización](#10-modelo-de-negocio-y-monetización)
11. [Infraestructura y despliegue](#11-infraestructura-y-despliegue)
12. [Seguridad, privacidad y cumplimiento](#12-seguridad-privacidad-y-cumplimiento)
13. [Calidad y pruebas](#13-calidad-y-pruebas)
14. [Estado actual y hoja de ruta](#14-estado-actual-y-hoja-de-ruta)
15. [Estructura del repositorio](#15-estructura-del-repositorio)
16. [Glosario](#16-glosario)

---

## 1. Resumen ejecutivo

**Radar de Cartera** es una herramienta web que toma la cartera de un inversionista minorista
(lista de instrumentos y montos) y produce, en segundos, un **diagnóstico visual de riesgo en
7 dimensiones**, explicado en lenguaje llano y con un aviso honesto de qué tan confiable es
cada número.

| Dimensión | Estado |
|---|---|
| **Motor cuantitativo** (7 ejes, cálculo determinista) | ✅ Completo y probado |
| **Interfaz de línea de comandos (CLI)** | ✅ Completa |
| **Aplicación web** (subir cartera → informe visual) | ✅ Completa (drag-and-drop, spinner, descarga) |
| **Cuentas de usuario e historial** | ✅ Completo (SQLite) |
| **Gate de suscripción** (base de monetización) | ✅ Completo (cobro real pendiente) |
| **Despliegue** (Docker + gunicorn) | ✅ Empaquetado |
| **Grafo de conocimiento del código** (graphify) | ✅ Generado |

- **~4.300 líneas** de Python en **24 módulos**.
- **98 pruebas automáticas**, todas en verde.
- Dependencias del núcleo: solo `numpy`, `pandas`, `scipy`. La web (`flask`) y el LLM
  (`anthropic`) son **opcionales**.

**Pendiente para comercializar:** (1) prueba con datos de mercado reales —requiere abrir la
política de red del entorno— y (2) integración de cobro real (Webpay/Stripe).

---

## 2. El problema y la propuesta de valor

### El problema
El inversionista retail chileno **no sabe qué tan riesgosa es su cartera**. Las herramientas
profesionales de riesgo (mesas quant, Bloomberg, asesores CMF) son caras, opacas o inaccesibles.
El retail queda con dos malas opciones: intuición, o productos que dan "consejos" dudosos y de
dudosa legalidad.

### La propuesta
Un **"analista cuantitativo de bolsillo"**: aplica técnicas de una mesa quant real
(HHI, PCA, VaR, CVaR, CAPM, Monte Carlo, Ledoit-Wolf) pero sobre carteras pequeñas y
traducidas a lenguaje cotidiano. **Diagnostica y educa; no recomienda.**

### Diferenciadores
- **Honestidad estadística**: cuando faltan datos, el sistema dice "sin dato" en vez de inventar.
- **Riesgo cambiario como 7.º eje**: para el chileno, el dólar suele ser un factor de riesgo
  dominante que los radares de 6 ejes ignoran.
- **Estética quant que engancha** (Monte Carlo, heatmaps, radar) sin funcionalidad "advice-y".
- **Cumplimiento por diseño**: la frontera legal está codificada, no es una nota al pie.

---

## 3. Principios de diseño innegociables

Estos cuatro principios gobiernan cada decisión técnica del proyecto:

1. **No es consejo de inversión.** El sistema describe riesgo; nunca recomienda una acción.
   El aviso legal aparece en toda salida.
2. **El número lo calcula el núcleo determinista, nunca un LLM.** `numpy`/`pandas`/`scipy`
   producen todas las cifras. El LLM (opcional) solo **traduce** a lenguaje llano, con
   guardarraíles que impiden inventar cifras o dar consejo.
3. **Honestidad sobre la incertidumbre.** Cada métrica devuelve una **bandera de confianza**
   (`Confianza`): `confianza normal` / `baja confianza` / `sin dato`, con su motivo. La
   fragilidad la calcula el código, no el lenguaje.
4. **Agnóstico de geografía; lo local va en "packs".** El núcleo matemático es universal;
   la fuente de datos, los factores locales y la nota regulatoria van en **packs enchufables**.

> Estos principios no son documentación: están **codificados**. `Confianza` es el nodo más
> conectado del grafo de código (columna vertebral de fragilidad); la Fase 0 es un *gate*
> bloqueante en código, no una recomendación.

---

## 4. Casos de uso

### 4.1 Por perfil de usuario

| Perfil | Necesidad | Cómo lo resuelve |
|---|---|---|
| **Inversionista retail** | "¿Qué tan riesgosa es mi cartera?" | Sube su CSV, ve el radar de 7 ejes en el navegador, descarga el informe. |
| **Inversionista recurrente** | Seguir la evolución de su riesgo | Crea cuenta → cada análisis queda en su **historial**. |
| **Educador / creador de contenido** | Enseñar conceptos de riesgo | Contrasta una cartera concentrada vs. diversificada; el radar lo hace visible. |
| **Operador del negocio** | Monetizar el servicio | Gate de suscripción sobre packs con datos comerciales. |
| **Desarrollador / integrador** | Automatizar diagnósticos | Usa el **CLI** o importa `engine.analizar()` directamente. |

### 4.2 Flujos concretos

**UC-1 — Diagnóstico anónimo (web).**
Usuario entra a la web → arrastra `cartera.csv` → (opcional) sube precios o elige un pack →
"Analizar" → obtiene el informe visual completo → descarga el HTML. No se guarda nada.

**UC-2 — Diagnóstico con cuenta e historial.**
Usuario se registra → corre varios análisis → entra a "Historial" → revisa el resumen de
cada diagnóstico (7 bandas + titular) sin volver a subir la cartera.

**UC-3 — Diagnóstico por línea de comandos.**
```bash
python -m radar_cartera.cli --cartera cartera.csv --moneda-base CLP \
  --precios precios.csv --fx USD=950 --html informe.html
```

**UC-4 — Datos reales de mercado (prototipo).**
```bash
python -m radar_cartera.cli --cartera cartera_stooq.csv --pack stooq --desde 2023-01-01
```
Descarga precios reales de Stooq (uso personal/prototipo; el gate bloquea uso comercial).

**UC-5 — Laboratorio educativo (Zona B).**
El usuario marca "Laboratorio" y ve optimización de cartera (frontera eficiente, GMV,
máx-Sharpe, risk parity) **etiquetada como educativa, no como consejo**, con métrica de
fragilidad y métodos peligrosos deliberadamente excluidos (Kelly, ML).

---

## 5. Arquitectura del sistema

### 5.1 Vista de capas

```mermaid
flowchart TB
    subgraph Frontera["Fronteras de entrada"]
        CLI["CLI (cli.py)"]
        WEB["Web app (webapp.py, Flask)"]
    end
    subgraph Motor["Motor compartido"]
        ENG["engine.analizar()<br/>ParametrosAnalisis → ResultadoAnalisis"]
    end
    subgraph Nucleo["Núcleo cuantitativo (determinista)"]
        C1["concentration"]; C2["diversification"]; C3["tail_risk"]
        C4["shock_resistance"]; C5["sequence_risk"]; C6["factor_exposure"]
        C7["currency_risk"]; FR["fragility (Confianza)"]; PR["projections (Monte Carlo)"]
    end
    subgraph Datos["Datos y packs"]
        DATA["data.py (carga, FX)"]; DS["datasources (Stooq/BCCh)"]; PK["packs.py (Fase 0)"]
    end
    subgraph Salida["Presentación y narrativa"]
        NAR["narrative.py (LLM/plantilla)"]; RH["report_html + charts (SVG)"]; RP["report.py (texto)"]
        LAB["laboratory.py (Zona B)"]
    end
    subgraph Persistencia["Persistencia"]
        ST["storage.py (SQLite: usuarios, historial)"]
    end

    CLI --> ENG
    WEB --> ENG
    WEB --> ST
    ENG --> Nucleo
    ENG --> DATA
    ENG --> NAR
    ENG --> LAB
    DATA --> DS
    ENG --> PK
    ENG --> Salida
```

### 5.2 Principio arquitectónico clave: **un solo motor**

El CLI y la web **no duplican matemática**. Ambos construyen un `ParametrosAnalisis` y llaman
a `engine.analizar()`, que devuelve un `ResultadoAnalisis`. Esto garantiza que un diagnóstico
sea idéntico sin importar el canal, y que cualquier corrección viva en un solo lugar.

> En el grafo de conocimiento del código, `analizar()` es el **nodo de mayor centralidad**
> (el puente entre orquestación, núcleo, datos, laboratorio y ejes de riesgo) — evidencia
> topológica de que la refactorización quedó bien hecha.

---

## 6. El motor: los 7 ejes de riesgo

Cada eje responde una pregunta en lenguaje humano y devuelve una banda (bajo/medio/alto),
un score 0-100 y una bandera de `Confianza`.

| # | Eje | Pregunta | Técnicas | Datos mínimos |
|---|---|---|---|---|
| 1 | **Concentración** | ¿Depende de una sola apuesta? | HHI, nº efectivo de posiciones, mayor peso | Solo pesos |
| 2 | **Diversificación real** | ¿Los activos son de verdad independientes? | Matriz de correlación, PCA, ratio de diversificación | Precios |
| 3 | **Riesgo de cola** | ¿Qué tan mal puede ir? | Volatilidad, VaR (histórico/paramétrico/Monte Carlo), CVaR, EWMA | Precios |
| 4 | **Resistencia a shocks** | ¿Cómo aguanta una crisis? | Peores ventanas, escenarios vía beta, crisis 2008/2020/2019-CL | Precios (+factores) |
| 5 | **Riesgo de secuencia** | ¿El camino arruina aunque el final sea bueno? | Máx. drawdown, tiempo bajo el agua, sequence-of-returns | Precios (+flujos) |
| 6 | **Exposición a factores** | ¿A qué se le apuesta en realidad? | CAPM (beta/alpha/R²), atribución de riesgo, tracking error | Precios (+factores) |
| 7 | **Riesgo cambiario** | ¿Cuánto de mi riesgo es el dólar? | Exposición por moneda + descomposición de varianza FX | Pesos+moneda (+series FX) |

**Detalles de diseño notables:**
- **Monte Carlo centrado en 0% de retorno**: el abanico muestra *dispersión de riesgo*, no una
  predicción de rentabilidad. El mensaje es el ancho, no el centro.
- **Crisis solo si la historia las cubre**: si los datos no alcanzan a 2008/2020, el eje dice
  "sin dato" en vez de extrapolar.
- **El 7.º eje** convierte la exposición en dólares en la parte del retorno atribuible al tipo
  de cambio; con series FX (p. ej. el Dólar Observado del BCCh) descompone cuánta varianza viene
  del dólar.

---

## 7. Las capas en detalle

### 7.1 Núcleo cuantitativo (`radar_cartera/core/`)
Nueve módulos deterministas, uno por eje más `fragility` (la clase `Confianza`) y `projections`
(Monte Carlo). Cada `calcular()` devuelve un dataclass inmutable con banda, score, frase y
`Confianza`. Sin efectos secundarios, sin red, sin LLM.

### 7.2 Motor (`engine.py`)
`analizar(ParametrosAnalisis) -> ResultadoAnalisis`. Orquesta la carga de datos, corre los 7
ejes, arma las series para los gráficos, invoca la narrativa y (opcional) el laboratorio.
Recolecta avisos no fatales en una lista (no imprime). Levanta errores tipados en la frontera:
`ErrorParametros` (→ CLI 2 / HTTP 400) y `Fase0NoSuperada` (→ CLI 3 / HTTP 403).

### 7.3 Datos (`data.py`, `datasources.py`)
- `data.py`: carga de cartera y precios (CSV o buffer), conversión FX a moneda base, cálculo de
  retornos, exposición por moneda, componente FX de la cartera.
- `datasources.py`: lectores de fuentes reales con *fetcher inyectable* (testeable offline):
  Stooq (CSV público) y BCCh (API BDE, Dólar Observado).

### 7.4 Narrativa (`narrative.py`)
Traduce los números del núcleo a lenguaje llano: un titular, un resumen y un "agente escéptico"
que lista dónde el análisis es frágil. Dos backends: plantillas deterministas (por defecto) o
LLM `claude-opus` (opcional). **Guardarraíles**: `contiene_consejo()` y `numeros_no_permitidos()`
verifican que la narrativa no dé consejo ni invente cifras fuera de las del núcleo.

### 7.5 Laboratorio — Zona B (`laboratory.py`)
Optimización **educativa**: covarianza Ledoit-Wolf (shrinkage), mínima varianza (GMV),
máx-Sharpe, risk parity, frontera eficiente, retornos implícitos Black-Litterman. Cada óptimo
lleva una **métrica de fragilidad** (sensibilidad a los supuestos) y hay métodos deliberadamente
**excluidos** (Kelly, redes neuronales) por peligrosos para retail. Lleva aviso permanente.

### 7.6 Presentación (`report.py`, `report_html.py`, `charts.py`)
- `charts.py`: gráficos SVG puros (sin librerías de red): abanico Monte Carlo, histograma con
  VaR/CVaR, heatmap de correlación, curva de patrimonio, drawdown, frontera eficiente.
- `report_html.py`: informe visual autocontenido (tema oscuro), radar SVG de 7 ejes, tarjetas,
  paneles de gráficos y detalle. Botón de descarga opcional (solo web).
- `report.py`: informe en texto para el CLI.

### 7.7 Web (`webapp.py`, Flask)
Capa fina sobre `engine.analizar()`. Formulario de subida con drag-and-drop, spinner, packs,
opciones avanzadas. Rutas de cuenta (registro/login/logout/historial/upgrade), endpoint
`/salud` para health checks. Fase 0 y gate de suscripción aplicados del lado del servidor.

### 7.8 Persistencia (`storage.py`, SQLite)
Cuentas (email + **hash** de clave con `werkzeug.security`, nunca en claro) e historial de
análisis (resumen compacto: 7 bandas + titular + moneda base). **No** se guarda la cartera ni
los montos del usuario. Conexión por operación (thread-safe para gunicorn).

---

## 8. Flujo de datos de punta a punta

```mermaid
sequenceDiagram
    participant U as Usuario
    participant W as Web (Flask)
    participant G as Gates (Fase 0 + suscripción)
    participant E as engine.analizar()
    participant N as Núcleo (7 ejes)
    participant R as report_html + charts
    participant S as storage (SQLite)

    U->>W: Sube cartera.csv (+ opciones/pack)
    W->>G: ¿Pack con licencia? ¿Usuario habilitado?
    G-->>W: OK (o 403 Fase 0 / 402 plan)
    W->>E: ParametrosAnalisis
    E->>N: calcular() los 7 ejes (determinista)
    N-->>E: dims + Confianza por eje
    E-->>W: ResultadoAnalisis (dims, series, narrativa)
    W->>R: informe_html(...)
    R-->>W: HTML autocontenido (radar SVG + gráficos)
    W-->>U: Informe visual + botón descargar
    opt Usuario con sesión
        W->>S: guardar_analisis(resumen)
    end
```

---

## 9. Packs de mercado y Fase 0

Un **pack** encapsula lo local de un mercado: fuente de datos, su **licencia**, la moneda base y
la nota regulatoria. La **Fase 0** es un *gate bloqueante* codificado: una fuente real sin
licencia verificada, o un uso comercial no concedido, **detiene el análisis** (CLI exit 3 /
HTTP 403) y lo reporta.

| Pack | Fuente | Uso personal | Uso comercial | Estado |
|---|---|---|---|---|
| `sintetico` | Datos generados (semilla fija) | ✅ | ✅ | Activo (no son datos reales) |
| `stooq` | Stooq.com (CSV público) | ✅ | ❌ (no concedido) | Activo (prototipo) |
| `bcch-fx` | Banco Central de Chile (Dólar Observado) | 🔎 | 🔎 | Fase 0 pendiente (requiere credenciales) |

> **Tres candados independientes** protegen el sistema, y el grafo de código detectó que son
> "la misma idea en tres capas": **Fase 0** (¿el dato tiene licencia?), **gate legal** (¿se puede
> exponer la Zona B?) y **gate de suscripción** (¿este usuario está habilitado?).

---

## 10. Modelo de negocio y monetización

**Premisa:** es un producto que el retail paga; el costo del feed de datos comercial se traslada
a la suscripción.

**Ruta de monetización:**
1. **Prototipo** con `stooq` (no comercial) → validar el motor con datos reales.
2. **Comercialización** → licenciar una fuente comercial (Tiingo, EODHD, Bolsa de Santiago) y
   declararla como pack con `uso_comercial=True`; el `bcch-fx` cubre el FX/macro oficial.
3. **Suscripción** → los packs premium (`requiere_plan="pago"`) se habilitan solo para usuarios
   con plan de pago; los packs de prototipo quedan en el plan gratis.

**Estado del cobro:** la mecánica de plan (gratis/pago) y el gate (HTTP 402) están **completos**.
La ruta `/upgrade` activa el plan en **modo demo, sin cobro real**. Falta enchufar la pasarela
(Webpay/Stripe) — es el siguiente hito comercial.

---

## 11. Infraestructura y despliegue

### 11.1 Dependencias
| Componente | Paquetes | Obligatorio |
|---|---|---|
| Núcleo | `numpy`, `pandas`, `scipy` | Sí |
| Web | `flask`, `gunicorn` | Solo para la web |
| Narrativa LLM | `anthropic` | Opcional (si no, usa plantillas) |
| Persistencia | `sqlite3` + `werkzeug` (vienen con Python/Flask) | Con la web |

### 11.2 Opciones de despliegue
```bash
# A — Docker Compose (un comando)
docker compose up --build            # → http://localhost:8000

# B — Docker a mano
docker build -t radar-cartera . && docker run -p 8000:8000 radar-cartera

# C — PaaS (Heroku/Railway/Render): usa el Procfile

# D — Sin contenedor
pip install -r requirements-web.txt
gunicorn --bind 0.0.0.0:8000 "radar_cartera.webapp:crear_app()"
```

### 11.3 Configuración por variables de entorno
| Variable | Uso |
|---|---|
| `PORT` | Puerto de escucha |
| `WEB_WORKERS` / `WEB_THREADS` / `WEB_TIMEOUT` | Ajuste de gunicorn |
| `RADAR_SECRET` | Firma de sesión (**obligatoria en producción**) |
| `RADAR_DB` | Ruta del SQLite (montar volumen para persistir) |
| `BCCH_USER` / `BCCH_PASS` | Credenciales del BCCh (tras superar Fase 0) |

### 11.4 Características de la imagen
- Base `python:3.12-slim`; corre como **usuario sin privilegios** (uid 10001).
- **Health check** contra `/salud`; volumen `/data` para que el historial sobreviva reinicios.
- Tope de subida de 8 MB; caché de capas para builds rápidos.

### 11.5 Nota de entorno (prueba con datos reales)
En sandboxes de desarrollo el egreso a sitios financieros está denegado por política de red. El
*parsing* de Stooq/BCCh está cubierto por pruebas offline con fixtures; la descarga en vivo se
valida en un entorno con acceso a `stooq.com` y `si3.bcentral.cl` (política de red "Custom").

---

## 12. Seguridad, privacidad y cumplimiento

- **Cumplimiento regulatorio por diseño**: el sistema no da consejo; el aviso legal (CMF /
  Ley 21.314) va en toda salida; la Zona B tiene gate legal.
- **Fase 0 bloqueante**: no se usa una fuente de datos sin licencia verificada.
- **Claves hasheadas**: nunca se guardan en claro (`werkzeug.security`).
- **Dato mínimo retenido**: se guarda el diagnóstico resumido, no la cartera ni los montos.
- **Sesiones firmadas** (`RADAR_SECRET`); tope de subida; sin secretos en el repo.
- **Contenedor sin privilegios**; credenciales del BCCh por variables de entorno, no en código.

---

## 13. Calidad y pruebas

- **98 pruebas automáticas**, todas en verde (`pytest`).
- Cobertura por fase/módulo:
  - Fases 1-6 del motor (concentración, cola, secuencia, shocks, factores, cambiario, laboratorio).
  - `test_datasources` (fetchers inyectados, parsing offline de Stooq/BCCh).
  - `test_packs` (gate de Fase 0 en todas sus ramas).
  - `test_engine` (parametría, avisos, sin-dato, propagación de Fase 0).
  - `test_webapp` (form, análisis, Fase 0 403, cuentas, historial, gate premium 402, upgrade).
  - `test_storage` (usuarios, credenciales, aislamiento entre usuarios, plan).
- Verificación determinista "a ojo" con datos sintéticos de semilla fija.
- **Grafo de conocimiento** (graphify): 539 nodos, 1193 aristas, 18 comunidades — mapa navegable
  del código para auditoría y onboarding.

---

## 14. Estado actual y hoja de ruta

### ✅ Completado
Motor de 7 ejes · CLI · motor compartido · web con UX pulida · cuentas + historial · gate de
suscripción · despliegue Docker/gunicorn · fuentes de datos reales (parsing) · grafo de código.

### ⏳ Pendiente (para comercializar)
| Hito | Descripción | Bloqueante |
|---|---|---|
| **Prueba con datos reales** | Correr `stooq`/`bcch-fx` en vivo | Requiere abrir la política de red del entorno |
| **Cobro real** | Integrar Webpay/Stripe en `/upgrade` | Decisión de negocio + credenciales de pasarela |

### 🔭 Siguientes candidatos
- Página de bienvenida / precios (landing).
- Activar `bcch-fx` (registro BCCh + confirmar términos → `verificada=True`).
- Migrar a una fuente de datos con licencia comercial.
- Exportar informe a PDF; comparación de carteras; alertas por cambios de riesgo.

---

## 15. Estructura del repositorio

```
portfolio-radar/
├── radar_cartera/
│   ├── core/                 # Núcleo determinista (9 módulos, 1 por eje + fragility + projections)
│   ├── engine.py             # Motor compartido: analizar()
│   ├── cli.py                # Interfaz de línea de comandos
│   ├── webapp.py             # Aplicación web (Flask)
│   ├── storage.py            # Persistencia (SQLite: cuentas, historial)
│   ├── data.py               # Carga de datos, FX, retornos
│   ├── datasources.py        # Fuentes reales (Stooq, BCCh) con fetcher inyectable
│   ├── packs.py              # Packs de mercado + Fase 0 (gate bloqueante)
│   ├── narrative.py          # Capa narrativa (plantilla / LLM) con guardarraíles
│   ├── laboratory.py         # Zona B: optimización educativa
│   ├── charts.py             # Gráficos SVG (sin librerías de red)
│   ├── report_html.py        # Informe visual autocontenido
│   ├── report.py             # Informe en texto (CLI)
│   └── disclaimer.py         # Aviso legal
├── tests/                    # 98 pruebas (test_fase1..6, datasources, packs, engine, webapp, storage)
├── examples/                 # Datos sintéticos de ejemplo + generador
├── docs/img/                 # Capturas del producto
├── graphify-out/             # Grafo de conocimiento del código (HTML, JSON, reporte)
├── Dockerfile                # Imagen de producción
├── docker-compose.yml        # Levantado local en un comando
├── Procfile                  # Despliegue en PaaS
├── requirements.txt          # Deps del núcleo
├── requirements-web.txt      # Deps de la web (flask + gunicorn)
├── README.md                 # Documentación de uso
├── PACKS.md                  # Detalle de packs y Fase 0
├── CONTEXTO.md               # Contexto histórico (fases 1-6)
└── CONTEXTO_PROYECTO.md      # Este documento
```

---

## 16. Glosario

| Término | Significado |
|---|---|
| **HHI** | Índice Herfindahl-Hirschman; mide concentración. |
| **PCA** | Análisis de componentes principales; mide diversificación real. |
| **VaR** | Value at Risk; pérdida máxima esperada a un nivel de confianza. |
| **CVaR** | Conditional VaR (Expected Shortfall); pérdida media más allá del VaR. |
| **EWMA** | Volatilidad con ponderación exponencial (da más peso a lo reciente). |
| **CAPM** | Modelo que estima beta/alpha frente al mercado. |
| **Drawdown** | Caída desde un máximo previo. |
| **Sequence-of-returns risk** | Riesgo de que el *orden* de los retornos arruine una cartera con retiros. |
| **Ledoit-Wolf** | Estimador de covarianza con "shrinkage" (más estable). |
| **GMV** | Global Minimum Variance; cartera de mínima varianza. |
| **Risk parity** | Cartera que reparte el riesgo por igual entre activos. |
| **Confianza** | Bandera de fragilidad que acompaña cada métrica (normal / baja / sin dato). |
| **Fase 0** | Gate bloqueante de licencia de datos (regla del spec, codificada). |
| **Pack** | Módulo enchufable con fuente de datos + nota regulatoria de un mercado. |
| **Zona B** | El Laboratorio: optimización educativa, separada del diagnóstico. |
| **Dólar Observado** | Tipo de cambio USD/CLP oficial del Banco Central de Chile. |

---

*Documento generado como parte del desarrollo de Radar de Cartera. Para uso de la herramienta,
ver `README.md`; para detalle de packs, `PACKS.md`.*
