# Radar de Cartera — Contexto del proyecto

> **DIAGNÓSTICO EDUCATIVO. NO ES CONSEJO DE INVERSIÓN.**
> La herramienta describe el perfil de riesgo de una cartera con fines educativos.
> No recomienda comprar, vender ni mantener. Las decisiones de inversión son
> responsabilidad de cada persona, idealmente con un asesor registrado ante la CMF.
> *(En Chile, recomendar inversión en instrumentos financieros de forma habitual
> exige registro en la CMF — Ley 21.314 / Ley Fintec.)*

Este documento resume **en qué estado está el proyecto**, **qué se construyó** y **por
qué cada decisión**, con su base estadística, metodológica o regulatoria. Al final hay
**imágenes** de cómo se ve.

---

## 1. Qué es

Un "analista cuantitativo de bolsillo": analiza una cartera con las mismas técnicas que
una mesa quant (VaR, Monte Carlo, PCA, factores…) pero para carteras pequeñas y en
lenguaje llano. La salida es un **radar de 7 ejes** que muestra el perfil de riesgo de
un vistazo, más un informe visual y una narrativa.

**Diagnostica riesgo y educa. No prescribe.**

---

## 2. Estado actual (resumen)

| Fase | Contenido | Estado |
|---|---|---|
| 0 | Licencia de datos (bloqueante) | Pendiente para datos reales; los ejemplos son sintéticos |
| 1 | Entrada + Concentración + Diversificación real | ✅ |
| 2 | Riesgo de cola + Riesgo de secuencia | ✅ |
| 3 | Resistencia a shocks + Factores + **Riesgo cambiario (7.º eje)** | ✅ |
| 4 | Informe visual (radar + Monte Carlo + gráficos) | ✅ |
| 5 | Capa de redacción con LLM (narrativa, agente escéptico) | Siguiente |
| 6 | El Laboratorio (optimización educativa, Zona B) | Tras revisión legal |

- **Radar de 7 ejes completo y funcional.**
- **35 pruebas automáticas en verde.**
- Todo el cálculo es **determinista** (numpy / pandas / scipy). **Ningún número lo
  produce un LLM.**
- Aviso legal en **toda** salida (consola y HTML).

---

## 3. Principios innegociables (y su base)

Estos principios mandan sobre cualquier decisión técnica.

1. **No es consejo de inversión.** *Base regulatoria:* en Chile, asesorar inversión de
   forma habitual exige registro CMF (Ley 21.314 / Ley Fintec). La herramienta se queda
   del lado del diagnóstico y lo refuerza técnicamente (aviso en cada salida, sin
   botones de acción).
2. **Cálculo determinista, no LLM.** *Base:* un modelo de lenguaje al que se le pide
   "calcula el CVaR" devuelve un número *plausible pero inventado*. Un VaR o una
   covarianza son operaciones numéricas reproducibles; deben computarse con librerías
   numéricas. El LLM solo traduce a palabras.
3. **Honestidad sobre la incertidumbre.** *Base:* cada métrica declara cuántos datos
   necesita; los números frágiles se marcan como frágiles y los que no dan, se declaran
   "sin dato". Nunca se presenta una cifra endeble con cara de certeza.
4. **Agnóstico de geografía.** El núcleo (la matemática de riesgo) es universal; lo
   local va en "packs" enchufables (fuentes, factores, nota regulatoria).

---

## 4. Decisiones de diseño y por qué (con bases)

Estas son las decisiones que definen el proyecto respecto de la idea original. Cada una
va justificada.

### 4.1 La fragilidad la calcula el núcleo, no el LLM
El "agente escéptico" no *decide* qué es frágil: recibe banderas ya calculadas y solo
las redacta. *Base:* evaluar si un número es frágil es una decisión cuantitativa
(¿cuántas observaciones? ¿el intervalo de confianza por bootstrap es ancho? ¿los tres
métodos de VaR divergen?). Delegar ese juicio al LLM reintroduciría por la puerta de
atrás justo el problema que el principio 2 cierra por delante. Umbrales usados: < 60
observaciones → "sin dato"; 60–252 → "baja confianza"; divergencia entre los 3 VaR o IC
bootstrap ancho → "baja confianza".

### 4.2 Capa de "redacción", no un "enjambre de agentes"
Traducir números a frases y armar el informe no necesita un enjambre. *Base:* un
enjambre multiplica costo, latencia y superficie de alucinación sin beneficio
demostrado en v1. En Fase 1-4 la redacción es 100% por plantillas deterministas; la
pasada por LLM (opcional, para pulir lenguaje) se reserva para la Fase 5 y **no
calcula nada**.

### 4.3 Séptimo eje: Riesgo cambiario (moneda base explícita)
El radar original tenía 6 ejes; se añadió un 7.º. *Base:* para un inversor chileno, una
cartera con fuerte peso en activos en USD tiene un riesgo dólar que puede **dominar todo
lo demás**. Un radar de 6 ejes lo ocultaría. La moneda base es una decisión explícita
del usuario, no un supuesto oculto: los montos y precios en otra moneda se convierten a
la base antes de calcular, y el efecto del tipo de cambio se mide y se muestra.
*(Ver la demostración en la sección 7: la cartera "bien diversificada" esconde 46% de
exposición al dólar.)*

### 4.4 Contrato de datos explícito
Frecuencia, ventana mínima, manejo de huecos y calendarios distintos, moneda base.
*Base:* cinco de las siete dimensiones dependen de series de retornos; sin un contrato
claro los resultados no son reproducibles. Al mezclar mercados (p. ej. Chile + EE.UU.)
se usan solo las fechas comunes y **nada se interpola en silencio**.

### 4.5 Stress con "activo más joven que la crisis" → "sin dato"
Una crisis nombrada (2008, 2020, 2019-CL) solo se evalúa si la historia disponible
cubre esas fechas. *Base:* aplicar el shock de 2008 a un ETF lanzado en 2021 produce un
número falso con cara de sólido. Si el instrumento no existía en esa fecha, se declara
"sin dato"; no se extrapola.

### 4.6 Bandas cualitativas + número secundario
Cada eje muestra una banda (bajo/medio/alto) y, secundario, un valor 0-100. *Base:* un
score redondo transmite una precisión que estas métricas no tienen. La banda comunica
mejor la incertidumbre que el principio 3 exige, sin esconder el número.

### 4.7 Riesgo de secuencia condicionado a flujos
El sequence-of-returns risk solo se mide si hay aportes/retiros declarados. *Base:*
sobre una cartera estática **sin flujos**, el orden de los retornos no cambia el
resultado final (colapsa a max drawdown). Con un retiro periódico, en cambio, el orden
sí importa: el núcleo lo demuestra reordenando la misma historia miles de veces y
mostrando la dispersión del capital final y la probabilidad de ruina.

### 4.8 Monte Carlo centrado en 0% de rentabilidad
El abanico de trayectorias se centra en 0% (se le quita la deriva histórica) para
mostrar **solo el riesgo de dispersión**. *Base:* estimar la *rentabilidad esperada* con
~1 año de datos es estadísticamente inservible (el error estándar de la media es
enorme). Proyectar esa deriva hacia adelante presentaría un número frágil como si fuera
un pronóstico → eso *sí* violaría el principio 3. Centrar en 0% aísla lo que la
dimensión 5 mide de verdad: cuánto puede zarandear el camino. *(Es honestidad
estadística, no timidez regulatoria: se puede añadir una segunda curva "con deriva
histórica", marcada como baja confianza y con disclaimer, si se quiere la foto completa
sin recortar el análisis.)*

### 4.9 Estética de panel quant, sin funcionalidad "advice-y"
El informe adopta el look de un tablero cuantitativo moderno (tema oscuro, radar,
Monte Carlo, heatmaps). *Base:* estamos en la era visual y el público retail se engancha
con los gráficos. Pero se dejan **fuera a propósito** el optimizador, el "portafolio
óptimo", el botón de rebalanceo, los modelos de ML/LSTM y los datos en vivo: contradirían
los principios (recomendarían acción, o viven en la "zona quant scam" que el proyecto
excluye). La optimización educativa es la Zona B (Fase 6) y va tras un gate legal.

---

## 5. Arquitectura

```
Entrada (cartera CSV: instrumento, monto, moneda + MONEDA BASE)
        │
        ▼
┌─────────────────────────────────────────┐
│  NÚCLEO CUANTITATIVO (código, determinista)│  ← calcula TODO, incl. la FRAGILIDAD
│  numpy / pandas / scipy                   │
└─────────────────────────────────────────┘
        │  (números + banderas de confianza)
        ▼
┌─────────────────────────────────────────┐
│  CAPA DE REDACCIÓN                        │  ← NO calcula. Traduce a frases y dibuja.
│  plantillas (Fase 1-4) + LLM opcional (F5)│
└─────────────────────────────────────────┘
        │
        ▼
   Informe de texto + Informe visual HTML (radar + gráficos)

Transversal: PACKS DE MERCADO (datos + factores locales + FX + nota regulatoria)
```

### Estructura del código

```
radar_cartera/
├── disclaimer.py        Aviso legal centralizado (en toda salida)
├── data.py              Carga de cartera/precios/factores, moneda base, conversión FX
├── core/                NÚCLEO (nada usa un LLM)
│   ├── fragility.py         Banderas de confianza (las calcula el núcleo)
│   ├── concentration.py     Dim 1
│   ├── diversification.py   Dim 2
│   ├── tail_risk.py         Dim 3
│   ├── shock_resistance.py  Dim 4
│   ├── sequence_risk.py     Dim 5
│   ├── factor_exposure.py   Dim 6
│   ├── currency_risk.py     Dim 7
│   └── projections.py       Monte Carlo de trayectorias
├── charts.py            Gráficos en SVG (fan MC, histograma, heatmap, patrimonio, drawdown)
├── report.py            Informe de texto
├── report_html.py       Informe visual HTML
└── cli.py               Interfaz de línea de comandos
examples/  2 carteras + generador de datos deterministas
tests/     35 pruebas
```

---

## 6. Las 7 dimensiones del radar

| # | Dimensión | Pregunta | Técnicas | Datos mínimos |
|---|-----------|----------|----------|---------------|
| 1 | Concentración | ¿Cuánto depende de una sola apuesta? | HHI, nº efectivo de posiciones, mayor peso | Solo los pesos |
| 2 | Diversificación real | ¿Los activos son de verdad independientes? | Correlación, PCA, ratio de diversificación | Retornos |
| 3 | Riesgo de cola | ¿Qué tan mal puede ir? | Vol. anual, VaR (histórico + paramétrico + Monte Carlo), CVaR, EWMA | Retornos |
| 4 | Resistencia a shocks | ¿Cómo aguanta una crisis? | Peores ventanas, escenarios de mercado (beta), crisis 2008/2020/2019-CL | Retornos (+ factores) |
| 5 | Riesgo de secuencia | ¿El camino arruina aunque el final sea bueno? | Máx. drawdown, duración, sequence-of-returns (si hay flujos), Monte Carlo | Retornos (+ flujos) |
| 6 | Exposición a factores | ¿A qué se le apuesta en realidad? | CAPM (beta/alpha/R²), atribución de riesgo, tracking error | Retornos (+ factores) |
| 7 | Riesgo cambiario | ¿Cuánto de mi riesgo es el dólar? | Exposición por moneda; con series FX, varianza atribuible al tipo de cambio | Pesos + moneda (+ FX) |

Cada dimensión produce: una **banda** (bajo/medio/alto), un **valor 0-100**, una **frase**
en lenguaje llano y una **bandera de confianza** (`confianza normal` / `baja confianza` /
`sin dato`) calculada por el núcleo.

---

## 7. Cómo se ve

### 7.1 Radar de 7 ejes + tarjetas por dimensión

Cartera **bien diversificada** — puntúa bajo en casi todo, salvo el 7.º eje:

![Radar de la cartera diversificada](docs/img/radar_diversificada.png)

Cartera **concentrada** (85% en una posición) — el mismo motor, otra cartera, otro radar:

![Radar de la cartera concentrada](docs/img/radar_concentrada.png)

> **El motor es dinámico, no decoración.** El radar, los números y todos los gráficos se
> recalculan desde la cartera que entras. Contraste de las dos carteras de ejemplo:
>
> | Cartera | Concentr. | Diversif. | Cola | Shocks | Secuencia | Factores | Cambiario |
> |---|---|---|---|---|---|---|---|
> | Concentrada | alto (73) | alto (95) | medio | medio | medio | alto (β≈1.2) | bajo (0%) |
> | Diversificada | bajo (13) | bajo (22) | bajo | bajo | bajo | bajo (β≈0.2) | **alto (46% USD)** |
>
> La cartera "bien diversificada" esconde una **apuesta al dólar del 46%** — el riesgo
> que un radar de 6 ejes no habría mostrado. Ese es el motivo del 7.º eje.

### 7.2 Análisis visual (gráficos quant)

![Gráficos: Monte Carlo, distribución, correlación, patrimonio, drawdown](docs/img/graficos.png)

- **Monte Carlo · trayectorias a ~1 año:** abanico de dispersión por bootstrap de la
  historia de *tu* cartera, centrado en 0% de rentabilidad (muestra el riesgo del camino,
  no un pronóstico). El ancho del abanico cambia con la cartera: la concentrada se abre
  ~68 puntos, la diversificada ~24.
- **Distribución de retornos** con VaR y CVaR marcados y una normal de referencia (para
  ver colas gruesas de un vistazo).
- **Matriz de correlación** (heatmap), **curva de patrimonio** y **drawdown bajo el agua**.

### 7.3 Informe completo

![Informe completo](docs/img/informe_completo.png)

---

## 8. Verificación (que no miente)

- **35 pruebas automáticas** cubren el comportamiento y, sobre todo, la honestidad de
  datos: que **no se inventan números cuando faltan datos** (se declara "sin dato"), que
  el VaR paramétrico coincide con su fórmula, que la beta CAPM recupera la beta real, que
  las crisis fuera de rango salen "sin dato", que el Monte Carlo es determinista y
  centrado, etc.
- **Verificación a ojo** con dos carteras de ejemplo (una concentrada, una diversificada)
  de comportamiento opuesto y esperado.
- Los datos de ejemplo son **sintéticos y deterministas** (semilla fija), solo para
  prueba offline. La fuente de precios real, con licencia verificada, es tarea de la
  Fase 0.

---

## 9. Qué NO hace (y por qué)

Adopta la estética de un tablero quant, pero deja fuera a propósito:

- **Optimizador / "portafolio óptimo" / botón de rebalanceo** → recomendarían acción
  (cruzarían la línea regulatoria). La optimización educativa es la Zona B (Fase 6), con
  etiqueta permanente "simulación educativa" y gate legal previo.
- **Modelos de ML / LSTM** → sobreajustan en carteras chicas; es la zona del "quant scam".
  Excluidos explícitamente.
- **Datos en vivo / conexión de cuentas** → fuera de v1.
- **Kelly Criterion** → agresivo, revienta cuentas retail mal aplicado. Documentado como
  excluido.

---

## 10. Próximos pasos

- **Fase 5 — Redacción con LLM:** traducir los números a un párrafo en lenguaje llano y
  activar el "agente escéptico" (que ya tiene material: las banderas de fragilidad las
  calcula el núcleo; el LLM solo las redacta). Sin calcular nada.
- **Interactividad:** panel donde el usuario ajuste horizonte y aporte/retiro y todo se
  recalcule en vivo; opción de mostrar la segunda curva del Monte Carlo "con deriva
  histórica" (con disclaimer y baja confianza).
- **Fase 6 — El Laboratorio (Zona B):** frontera eficiente, Risk Parity, etc., con
  shrinkage de Ledoit-Wolf obligatorio, medición de fragilidad y revisión legal previa.

---

*Diagnóstico educativo. No es consejo de inversión. Cálculos deterministas
(numpy/pandas/scipy). Los datos de ejemplo son sintéticos.*
