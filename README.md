# Radar de Cartera

> **DIAGNÓSTICO EDUCATIVO. NO ES CONSEJO DE INVERSIÓN.**
> No recomienda comprar, vender ni mantener ningún instrumento. Describe el perfil
> de riesgo de una cartera con fines educativos. Las decisiones de inversión son
> responsabilidad exclusiva de cada persona, idealmente con un asesor registrado
> ante la CMF. El desempeño pasado no predice el futuro.
> *(En Chile, recomendar inversión en instrumentos financieros de forma habitual
> exige registro en la CMF — Ley 21.314 / Ley Fintec.)*

Un "analista cuantitativo de bolsillo": analiza una cartera con técnicas de una
mesa quant, pero para carteras pequeñas y en lenguaje llano. **Diagnostica riesgo
y educa; no recomienda comprar ni vender.**

## Estado: Fases 1-3 (radar de 7 ejes completo) + informe visual HTML

Implementadas las siete dimensiones del radar:

1. **Concentración** — ¿cuánto depende de una sola apuesta? (HHI, número efectivo
   de posiciones, mayor peso). Solo necesita los pesos.
2. **Diversificación real** — ¿los activos son de verdad independientes? (matriz de
   correlación, PCA, ratio de diversificación). Necesita series de retornos.
3. **Riesgo de cola** — ¿qué tan mal puede ir? (volatilidad anualizada, VaR por tres
   métodos —histórico, paramétrico, Monte Carlo—, CVaR/Expected Shortfall, EWMA).
4. **Resistencia a shocks** — ¿cómo aguanta una crisis? (peores ventanas históricas,
   escenarios de shock de mercado vía beta, crisis nombradas 2008/2020/2019-CL). Una
   crisis solo se evalúa si la historia cubre esas fechas; si no, se declara "sin dato".
5. **Riesgo de secuencia** — ¿el camino arruina aunque el final sea bueno? (máx.
   drawdown, duración bajo el agua, y sequence-of-returns risk **solo si hay
   flujos**). Sin un retiro/aporte declarado, el orden no cambia el final y la
   dimensión se reduce a max drawdown, y se dice.
6. **Exposición a factores** — ¿a qué se le apuesta en realidad? (CAPM beta/alpha/R²,
   atribución de riesgo por contribución de componentes, tracking error).
7. **Riesgo cambiario** — ¿cuánto de mi riesgo es el dólar? (exposición por moneda y,
   con series FX, cuánto de la varianza viene del tipo de cambio). *Nuevo en la v2:
   para el usuario chileno el dólar suele ser un factor de riesgo dominante.*

### Informe visual (HTML) — Fase 4

Con `--html salida.html` se genera un panel autocontenido (tema oscuro, sin librerías
de red) con:

- **Radar de 7 ejes** en SVG y una tarjeta por dimensión.
- **Monte Carlo · trayectorias a ~1 año**: abanico de dispersión por bootstrap,
  **centrado en 0% de rentabilidad** para mostrar solo el riesgo del camino (no una
  predicción de retorno) — el mensaje es el ancho, no el centro.
- **Distribución de retornos** con VaR/CVaR marcados y una normal de referencia
  (para ver las colas gruesas de un vistazo).
- **Matriz de correlación** (heatmap), **curva de patrimonio** y **drawdown bajo el agua**.

**Adopta la estética de un panel quant moderno pero no su funcionalidad advice-y:**
no hay optimizador, ni "portafolio óptimo", ni botón de rebalanceo, ni modelos de ML,
ni datos en vivo — eso contradiría los principios innegociables (diagnostica, no
recomienda). Todos los gráficos son deterministas y llevan el aviso legal.

Principios que ya viven en el código:

- **Cálculo determinista** (numpy/pandas/scipy). Ningún número lo produce un LLM.
- **La fragilidad la calcula el núcleo**, no el lenguaje: cada métrica devuelve una
  bandera de confianza (`confianza normal` / `baja confianza` / `sin dato`) con su
  motivo. Cuando faltan datos, se dice; no se inventa.
- **Moneda base explícita**: los montos y precios en otra moneda se convierten a la
  base; la moneda no es un supuesto oculto.
- **Aviso legal en toda salida**.

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

```bash
# Radar completo (7 ejes) + informe visual HTML
python -m radar_cartera.cli \
  --cartera examples/cartera_diversificada.csv \
  --moneda-base CLP \
  --precios examples/precios_diversificada.csv \
  --factores examples/factores_diversificada.csv \
  --fx USD=950 \
  --confianza 0.99 \
  --retiro-mensual 300000 \
  --html informe.html

# Sin --precios: la concentración y el riesgo cambiario (exposición) se calculan
# igual; las dimensiones 2, 3, 4, 5 y 6 se declaran "sin dato" en vez de inventar.
```

### Web app (opcional)

El mismo motor detrás de una interfaz web: el retail sube su cartera y ve el radar
en el navegador. El CLI y la web comparten `engine.analizar()`, así que **la
matemática se calcula en un solo lugar** (nada se duplica ni se recalcula distinto).

```bash
pip install flask
python -m radar_cartera.webapp        # http://127.0.0.1:8000  (PORT para cambiarlo)
```

- Formulario de subida: cartera (obligatoria) + precios/factores/series FX
  opcionales, pack de mercado, moneda base, tipos de cambio, confianza y retiro.
- **La Fase 0 es bloqueante también en la web**: un pack real sin licencia
  verificada, o uso comercial sobre una fuente que no lo concede, responde **HTTP
  403** con el motivo — no se corre el análisis.
- **Arrastrar y soltar** los CSV, spinner mientras analiza y botón **⬇ Descargar
  informe** (baja el HTML autocontenido para guardarlo o compartirlo).
- El resultado es el mismo informe visual autocontenido (radar SVG, Monte Carlo,
  colas, correlación, drawdown) con el aviso legal y la nota del pack.
- Flask es **dependencia opcional** (como `anthropic`): el núcleo no la necesita.

### Cuentas e historial (persistencia)

La web guarda un **historial** por usuario: quien crea una cuenta y corre un
análisis con la sesión iniciada, ve después el resumen de cada diagnóstico (las 7
bandas + el titular), sin volver a subir la cartera.

- **Almacenamiento**: SQLite (stdlib), archivo en `RADAR_DB` (por defecto `radar.db`).
- **Claves**: se guardan *hasheadas* (`werkzeug.security`), nunca en claro. Firma de
  sesión con `RADAR_SECRET` (ponla en producción).
- **Dato mínimo**: se guarda solo el **diagnóstico resumido**, no la cartera ni los
  montos del usuario.
- **Gate de suscripción**: un `Pack` puede declarar `requiere_plan="pago"`; la web
  bloquea esos packs (HTTP 402) para usuarios sin plan de pago. Es **distinto de la
  Fase 0**: Fase 0 = ¿el dato tiene licencia?; suscripción = ¿este usuario está
  habilitado? El plan se activa en `/upgrade` (demo sin cobro; la integración de pago
  —Stripe/Webpay— es el siguiente paso). Los packs de prototipo (sintético, Stooq)
  quedan en el plan gratis.

Rutas: `/registro`, `/login`, `/logout`, `/historial`, `/historial/<id>`, `/upgrade`.

### Despliegue (Docker / gunicorn)

Para servir la web en un servidor, la imagen usa **gunicorn** (WSGI de producción)
sobre el mismo motor. El endpoint `/salud` responde para los health checks.

```bash
# Opción A — Docker Compose (un comando):
docker compose up --build            # -> http://localhost:8000

# Opción B — Docker a mano:
docker build -t radar-cartera .
docker run -p 8000:8000 radar-cartera

# Opción C — PaaS (Heroku/Railway/Render): usa el Procfile incluido.
# Opción D — sin contenedor:
pip install -r requirements-web.txt
gunicorn --bind 0.0.0.0:8000 "radar_cartera.webapp:crear_app()"
```

Variables de entorno: `PORT` (puerto), `WEB_WORKERS`/`WEB_THREADS`/`WEB_TIMEOUT`
(ajuste de gunicorn), `RADAR_SECRET` (firma de sesión — **obligatoria en producción**),
`RADAR_DB` (ruta del SQLite; monta un volumen para que persista entre reinicios) y,
para activar el pack oficial de FX tras superar la Fase 0, `BCCH_USER` / `BCCH_PASS`.
La imagen corre como usuario sin privilegios y limita la subida a 8 MB.

Datos por dimensión: `--precios` habilita 2/3/4/5/6; `--factores` añade beta/alpha/R²
(dim 6) y los escenarios de mercado (dim 4); `--retiro-mensual` activa el
sequence-of-returns risk (dim 5); `--fx` convierte montos a moneda base para la
exposición cambiaria (dim 7).

### Formato de entrada

- **Cartera** (CSV): columnas `instrumento`, `monto` y, opcional, `moneda`
  (si falta, se asume la moneda base).
- **Precios** (CSV): primera columna `fecha`, luego una columna por instrumento.
  Solo se usan las fechas comunes a todos los instrumentos; nada se interpola.

## Ejemplos y verificación a ojo

Los datos de ejemplo son **sintéticos y deterministas** (semilla fija), solo para
prueba offline. La fuente de precios real, con licencia verificada, es tarea de la
Fase 0. Para regenerarlos:

```bash
python examples/generar_datos.py
```

Contraste esperado (con `--fx USD=950`):

| Cartera | Concentr. | Diversif. | Cola | Shocks | Secuencia | Factores | Cambiario |
|---|---|---|---|---|---|---|---|
| `concentrada` | alto (73) | alto (95) | medio | medio | medio | alto (β≈1.2) | bajo (0%) |
| `diversificada` | bajo (13) | bajo (22) | bajo | bajo | bajo | bajo (β≈0.2) | **alto (46% USD)** |

Dos lecturas que el radar de 7 ejes deja a la vista:
- La diversificación real reduce el riesgo a nivel de portafolio (menor cola, menor
  drawdown, menor exposición sistémica), no solo la concentración.
- La cartera "bien diversificada" esconde una **apuesta al dólar del 46%** — un riesgo
  que un radar de 6 ejes no habría mostrado. Ése es el motivo del 7.º eje.

## Pruebas

```bash
python -m pytest tests/ -q
```

## Hoja de ruta (resumen)

- **Fase 1:** entrada + Concentración + Diversificación real. ✅
- **Fase 2:** riesgo de cola y de secuencia (VaR/CVaR, Monte Carlo, drawdowns). ✅
- **Fase 3 (esta):** shocks, factores y **riesgo cambiario** (7.º eje). ✅
- **Fase 4:** informe visual HTML — radar de 7 ejes + Monte Carlo, distribución
  con VaR/CVaR, heatmap de correlación, curva de patrimonio y drawdown. ✅
- **Fase 5:** capa de redacción / narrativa. ✅ Traduce a lenguaje llano los números y
  banderas que ya calculó el núcleo (el LLM **no** calcula nada), con un "agente
  escéptico". Guardarraíles: rechaza lenguaje de consejo y cifras fuera del briefing.
  Con `--llm` la redacta Claude (`claude-opus-5`); sin credenciales, plantillas.
- **Packs de mercado + Fase 0:** el núcleo es universal; lo local (fuente de datos,
  factores, nota regulatoria) va en packs enchufables. La **Fase 0 (licencia de datos)**
  está encodada como gate bloqueante: un pack real sin licencia verificada no se puede
  usar (`--pack`, ver `PACKS.md`). ✅ El pack sintético de prueba está incluido.
- **Fase 6:** El Laboratorio (Zona B), optimización **educativa**. ✅ Frontera
  eficiente (Markowitz), mínima varianza, máx-Sharpe y risk parity, con **Ledoit-Wolf
  obligatorio** (sin shrinkage no se optimiza). Cada resultado muestra su **fragilidad**
  (cuánto se reordena la "cartera óptima" ante pequeños cambios en los datos). Kelly y
  ML quedan **excluidos y documentados**. Es **opt-in** (`--laboratorio`), lleva la
  etiqueta *"Simulación educativa. No es una recomendación de inversión"* en toda salida
  y está **detrás de un gate legal** (revisión antes de producción).
- Fase 6 (v2): "El Laboratorio" (optimización educativa), tras revisión legal.

Las dimensiones que necesitan historia de precios pueden quedar como *baja
confianza* o *sin dato* y se dice por qué. Ninguna métrica se calcula sobre datos
que no dan.
