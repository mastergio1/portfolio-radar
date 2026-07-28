# Radar de Cartera — Contexto completo del proyecto

> **DIAGNÓSTICO EDUCATIVO. NO ES CONSEJO DE INVERSIÓN.**
> La herramienta describe el perfil de riesgo de una cartera con fines educativos.
> No recomienda comprar, vender ni mantener. Las decisiones de inversión son
> responsabilidad de cada persona, idealmente con un asesor registrado ante la CMF.
> *(En Chile, recomendar inversión en instrumentos financieros de forma habitual
> exige registro en la CMF — Ley 21.314 / Ley Fintec.)*

Este documento es la **fuente única de contexto**: qué es, el porqué de cada decisión,
el cómo de cada fase, y **todos los cambios** hechos hasta hoy. Nada queda fuera.

---

## 0. Resumen ejecutivo (estado actual)

Un "analista cuantitativo de bolsillo": analiza una cartera con técnicas de una mesa
quant (VaR, Monte Carlo, PCA, factores, optimización) pero para carteras pequeñas y en
lenguaje llano. La salida es un **radar de 7 ejes** + informe visual + narrativa.

| Fase | Contenido | Estado |
|---|---|---|
| 0 | Licencia de datos (bloqueante) | Pendiente para datos reales; ejemplos sintéticos |
| 1 | Entrada + Concentración + Diversificación real | ✅ |
| 2 | Riesgo de cola + Riesgo de secuencia | ✅ |
| 3 | Resistencia a shocks + Factores + **Riesgo cambiario (7.º eje)** | ✅ |
| 4 | Informe visual (radar + Monte Carlo + gráficos) | ✅ |
| 5 | Narrativa con LLM + agente escéptico | ✅ |
| 6 | El Laboratorio (optimización educativa, Zona B) | ✅ (opt-in, tras gate legal) |

- **Radar de 7 ejes completo y funcional.** Fases 1-6 implementadas.
- **51 pruebas automáticas en verde.**
- Todo el cálculo es **determinista** (numpy/pandas/scipy). **Ningún número lo produce
  un LLM.**
- **Aviso legal en toda salida** (consola y HTML).
- **graphify** integrado: grafo de conocimiento del codebase (297 nodos), con el
  SessionStart hook que lo instala en cada sesión web.

---

## 1. Qué es y para quién

**Qué:** una herramienta que toma una cartera (instrumentos + montos) y devuelve un
diagnóstico de riesgo en 7 dimensiones, con números reales, marcas de fragilidad,
gráficos y una explicación en lenguaje simple.

**Para quién:** inversores retail sin formación cuantitativa. Por eso: lenguaje llano,
bandas cualitativas antes que decimales, y honestidad brutal sobre lo que no se sabe.

**Qué NO es:** no es un robo-advisor, no recomienda, no optimiza tu cartera "para que
ganes". Diagnostica y educa. La única zona de optimización (El Laboratorio) es
explícitamente educativa, opt-in y está detrás de un gate legal.

---

## 2. Principios innegociables (mandan sobre todo)

Estos principios ganan sobre cualquier decisión técnica. Si algo los contradice, se
detiene y se reporta.

1. **No es consejo de inversión.** *Base regulatoria:* en Chile asesorar inversión de
   forma habitual exige registro CMF (Ley 21.314 / Ley Fintec). La herramienta se queda
   del lado del diagnóstico y lo refuerza **técnicamente** (aviso en cada salida, sin
   botones de acción, sin "portafolio óptimo" como instrucción).
2. **Cálculo determinista, no LLM.** *Base:* un LLM al que se le pide "calcula el CVaR"
   devuelve un número *plausible pero inventado*. VaR, covarianza, Monte Carlo son
   operaciones numéricas reproducibles → librerías numéricas. El LLM solo traduce.
3. **Honestidad sobre la incertidumbre.** Cada métrica declara cuántos datos necesita;
   los frágiles se marcan como frágiles y los que no dan se declaran "sin dato". Nunca
   una cifra endeble con cara de certeza.
4. **Agnóstico de geografía.** El núcleo (matemática de riesgo) es universal; lo local
   va en "packs" (fuentes, factores, nota regulatoria).

---

## 3. Todos los cambios y su porqué (v1 → v2, con base)

Estas son las decisiones que definen el proyecto respecto de la idea original. Cada una
va justificada; todas están implementadas en el código.

### 3.1 La fragilidad la calcula el núcleo, no el LLM *(cambio A)*
El "agente escéptico" no *decide* qué es frágil: recibe banderas ya calculadas y solo
las redacta. *Base:* evaluar si un número es frágil es cuantitativo (¿cuántas
observaciones? ¿el IC por bootstrap es ancho? ¿los tres VaR divergen?). Delegar ese
juicio al LLM reintroduce por la puerta de atrás justo el problema que el principio 2
cierra por delante. Umbrales: <60 obs → "sin dato"; 60–252 → "baja confianza";
divergencia entre los 3 VaR o IC bootstrap ancho → "baja confianza".
*(El grafo confirma esto: `Confianza` es el god node #1 — sección 10.)*

### 3.2 Capa de "redacción", no un "enjambre de agentes" *(cambio B)*
Traducir números a frases no necesita un enjambre. *Base:* un enjambre multiplica costo,
latencia y superficie de alucinación sin beneficio demostrado. La redacción es por
plantillas deterministas; la pasada por LLM (opcional) **no calcula nada**.

### 3.3 Séptimo eje: Riesgo cambiario *(cambio C)*
El radar original tenía 6 ejes; se añadió un 7.º. *Base:* para un inversor chileno, una
cartera con fuerte peso en USD tiene un riesgo dólar que puede **dominar todo lo demás**.
Un radar de 6 ejes lo ocultaría. La moneda base es decisión explícita del usuario, no un
supuesto oculto. *(Demostración: la cartera "bien diversificada" esconde 46% en USD.)*

### 3.4 Contrato de datos explícito *(cambio D)*
Frecuencia, ventana mínima, huecos, calendarios distintos, moneda base. *Base:* cinco de
las siete dimensiones dependen de retornos; sin contrato no son reproducibles. Al mezclar
mercados se usan solo fechas comunes y **nada se interpola en silencio**.

### 3.5 Stress con "activo más joven que la crisis" → "sin dato" *(cambio E)*
Una crisis nombrada (2008, 2020, 2019-CL) solo se evalúa si la historia cubre esas
fechas. *Base:* aplicar 2008 a un ETF de 2021 produce un número falso con cara de sólido.
Si el instrumento no existía, se declara "sin dato"; no se extrapola.

### 3.6 Bandas cualitativas + número secundario *(cambio F)*
Cada eje muestra banda (bajo/medio/alto) y, secundario, un valor 0-100. *Base:* un score
redondo transmite una precisión que estas métricas no tienen.

### 3.7 Riesgo de secuencia condicionado a flujos *(cambio G)*
El sequence-of-returns risk solo se mide si hay aportes/retiros declarados. *Base:* sobre
una cartera estática **sin flujos**, el orden de los retornos no cambia el resultado final
(colapsa a max drawdown). Con retiro periódico sí importa: el núcleo lo demuestra
reordenando la misma historia miles de veces.

### 3.8 Monte Carlo centrado en 0% de rentabilidad *(cambio H)*
El abanico de trayectorias se centra en 0% (se le quita la deriva histórica). *Base:*
estimar la *rentabilidad esperada* con ~1 año de datos es estadísticamente inservible (el
error estándar de la media es enorme). Proyectar esa deriva presentaría un número frágil
como pronóstico → violaría el principio 3. Centrar en 0% aísla el **riesgo de dispersión**,
que es lo que la dimensión 5 mide. *(Es honestidad estadística, no timidez regulatoria: se
puede añadir una segunda curva "con deriva histórica" con disclaimer y baja confianza.)*

### 3.9 Estética de panel quant, sin funcionalidad "advice-y" *(cambio I)*
El informe adopta el look de un tablero cuantitativo (tema oscuro, radar, Monte Carlo,
heatmaps). *Base:* el público retail se engancha con los gráficos. Pero se dejan **fuera a
propósito** el optimizador de producción, el "portafolio óptimo" como instrucción, el
botón de rebalanceo, los modelos LSTM/ML y los datos en vivo: contradirían los principios.
La optimización educativa vive en la Zona B (Fase 6) con guardarraíles y gate legal.

### 3.10 El Laboratorio detrás de un gate legal *(cambio J, v2)*
La Zona B es opt-in (`--laboratorio`) y NO forma parte del diagnóstico por defecto. *Base:*
mostrar una cartera "óptima", aunque sea educativa, es el punto más sensible de la línea
diagnóstico/consejo. Antes de exponerla en producción se estresa con un abogado. Es un
gate, no un trámite.

---

## 4. Arquitectura

```
Entrada (cartera CSV: instrumento, monto, moneda + MONEDA BASE)
        │
        ▼
┌─────────────────────────────────────────────┐
│  NÚCLEO CUANTITATIVO (código, determinista)   │  ← calcula TODO, incl. la FRAGILIDAD
│  numpy / pandas / scipy                       │
└─────────────────────────────────────────────┘
        │  (números + banderas de confianza)
        ▼
┌─────────────────────────────────────────────┐
│  CAPA DE REDACCIÓN                            │  ← NO calcula. Traduce y dibuja.
│  plantillas (defecto) + LLM opcional (Fase 5) │
└─────────────────────────────────────────────┘
        │
        ▼
   Informe de texto + Informe visual HTML (radar + gráficos + narrativa)
        │
        ▼   (opt-in, tras gate legal)
   EL LABORATORIO (Zona B): optimización educativa

Transversal: PACKS DE MERCADO (datos + factores locales + FX + nota regulatoria)
```

**Regla de oro:** el núcleo produce números y banderas; la capa de redacción (plantillas
o LLM) solo los traduce y dibuja. El LLM nunca calcula.

---

## 5. Estructura completa de archivos

```
radar_cartera/
├── __init__.py            Paquete + reexport del aviso legal
├── disclaimer.py          Aviso legal centralizado (banner, corto/largo)
├── data.py                Carga cartera/precios/factores, moneda base, conversión FX,
│                          retorno de la cartera, exposición por moneda
├── core/                  NÚCLEO — nada usa un LLM
│   ├── __init__.py
│   ├── fragility.py           Confianza (bandera), evaluar_por_observaciones, combinar
│   ├── concentration.py       Dim 1: HHI, nº efectivo, mayor peso
│   ├── diversification.py     Dim 2: correlación, PCA (PC1), ratio de diversificación
│   ├── tail_risk.py           Dim 3: vol, VaR (3 métodos), CVaR, EWMA
│   ├── shock_resistance.py    Dim 4: peores ventanas, escenarios, crisis nombradas
│   ├── sequence_risk.py       Dim 5: max drawdown, duración, sequence-of-returns
│   ├── factor_exposure.py     Dim 6: CAPM, atribución de riesgo, tracking error
│   ├── currency_risk.py       Dim 7: exposición por moneda, varianza FX
│   └── projections.py         Monte Carlo de trayectorias (centrado en 0%)
├── charts.py              Gráficos SVG (fan MC, histograma, heatmap, patrimonio,
│                          drawdown, frontera eficiente)
├── narrative.py           Fase 5: briefing + narrador (plantillas/LLM) + guardarraíles
├── laboratory.py          Fase 6: Ledoit-Wolf, optimizadores, fragilidad, exclusiones
├── report.py              Informe de texto (radar + narrativa + laboratorio)
├── report_html.py         Informe visual HTML (radar + gráficos + narrativa + lab)
└── cli.py                 Interfaz de línea de comandos (todos los flags)

examples/                  2 carteras + generador de datos deterministas + factores
tests/                     51 pruebas (test_fase1..6)
docs/img/                  Capturas del informe
graphify-out/              Grafo de conocimiento del codebase (graph.json, HTML, reporte)
.claude/                   SessionStart hook (instala deps + graphify en sesiones web)
CONTEXTO.md · README.md    Documentación
```

---

## 6. Las 7 dimensiones del radar (detalle)

Cada dimensión produce: una **banda** (bajo/medio/alto), un **valor 0-100**, una **frase**
en lenguaje llano y una **bandera de confianza** (`confianza normal` / `baja confianza` /
`sin dato`) calculada por el núcleo.

| # | Dimensión | Pregunta | Técnicas | Datos mínimos |
|---|-----------|----------|----------|---------------|
| 1 | Concentración | ¿Cuánto depende de una sola apuesta? | HHI, nº efectivo de posiciones, mayor peso | Solo los pesos |
| 2 | Diversificación real | ¿Los activos son de verdad independientes? | Correlación, PCA, ratio de diversificación | Retornos |
| 3 | Riesgo de cola | ¿Qué tan mal puede ir? | Vol. anual, VaR (histórico + paramétrico + Monte Carlo), CVaR, EWMA | Retornos |
| 4 | Resistencia a shocks | ¿Cómo aguanta una crisis? | Peores ventanas, escenarios de mercado (beta), crisis 2008/2020/2019-CL | Retornos (+ factores) |
| 5 | Riesgo de secuencia | ¿El camino arruina aunque el final sea bueno? | Máx. drawdown, duración, sequence-of-returns (si hay flujos), Monte Carlo | Retornos (+ flujos) |
| 6 | Exposición a factores | ¿A qué se le apuesta en realidad? | CAPM (beta/alpha/R²), atribución de riesgo, tracking error | Retornos (+ factores) |
| 7 | Riesgo cambiario | ¿Cuánto de mi riesgo es el dólar? | Exposición por moneda; con series FX, varianza atribuible al tipo de cambio | Pesos + moneda (+ FX) |

**Honestidad de datos:** la dimensión 1 y la exposición del eje 7 solo necesitan pesos
(siempre disponibles). Las demás necesitan historia de precios; si falta, se declaran
"sin dato". Con historia corta se marcan "baja confianza" y se dice por qué.

---

## 7. Fase por fase — el todo, el cómo y el porqué

### Fase 0 — Licencia de datos (BLOQUEANTE, pendiente para datos reales)
Verificar los términos de la fuente de precios **antes** de escribir el motor. Si no
permite uso comercial, se detiene todo. Los datos de ejemplo son **sintéticos y
deterministas** (semilla fija), solo para prueba offline.

### Fase 1 — Entrada + Concentración + Diversificación real ✅
- **Cómo:** lector de CSV con moneda base explícita y conversión FX de montos.
  Concentración = HHI, nº efectivo (1/HHI), mayor peso. Diversificación = correlación,
  PCA (fracción de varianza del 1er componente), ratio de diversificación, nº de apuestas
  independientes (entropía de autovalores).
- **Por qué así:** concentración solo necesita pesos → siempre calculable. Diversificación
  usa PC1 como "cuánto manda un solo factor" — captura diversificación *aparente* (mucha
  correlación disfrazada de muchos activos).
- **Verificación:** cartera concentrada (85% en una) → alto/alto; diversificada (8 parejas)
  → bajo/bajo.

### Fase 2 — Riesgo de cola + Riesgo de secuencia ✅
- **Cola:** volatilidad anualizada + EWMA (RiskMetrics λ=0.94), **VaR por tres métodos**
  (histórico = cuantil empírico; paramétrico = gaussiano; Monte Carlo = Student-t ajustada
  por curtosis, capta colas gordas), CVaR/Expected Shortfall. **Fragilidad del núcleo:**
  marca baja confianza si los tres VaR divergen o si el IC bootstrap del VaR es ancho.
- **Secuencia:** máx. drawdown, duración bajo el agua, y **sequence-of-returns risk solo con
  flujos** (cambio G). Con `--retiro-mensual`, reordena la historia miles de veces y muestra
  dispersión del capital final + probabilidad de ruina.
- **Por qué:** tres lentes de VaR porque cada una miente distinto; su divergencia *es* la
  señal de fragilidad. El sequence risk sin flujos no existe → se dice.

### Fase 3 — Shocks + Factores + Riesgo cambiario (7.º eje) ✅
- **Shocks:** peores ventanas históricas (1/5/21 días), escenarios de shock de mercado vía
  beta, y crisis nombradas que solo se evalúan si la historia cubre las fechas (cambio E).
- **Factores:** CAPM (beta/alpha/R²), **atribución de riesgo por contribución de
  componentes** (siempre disponible con precios, aun sin factores), tracking error.
- **Cambiario (nuevo en v2):** exposición por moneda (siempre) + descomposición de varianza
  FX (con series FX).
- **Verificación a ojo:** beta 1.17 recupera las betas reales; crisis 2008/2020/2019 salen
  "sin dato" (historia 2023-24); la diversificada esconde **46% USD**.

### Fase 4 — Informe visual HTML ✅
Panel autocontenido (tema oscuro, sin librerías de red) con:
- **Radar de 7 ejes** en SVG + tarjeta por dimensión.
- **Monte Carlo · trayectorias a ~1 año**: abanico de dispersión por bootstrap, **centrado
  en 0% de rentabilidad** (cambio H) — muestra el riesgo del camino, no un pronóstico.
- **Distribución de retornos** con VaR/CVaR marcados y normal de referencia.
- **Matriz de correlación** (heatmap), **curva de patrimonio** y **drawdown bajo el agua**.

### Fase 5 — Narrativa con LLM + agente escéptico ✅
- **Cómo:** `construir_briefing` empaqueta los números y banderas ya calculados (nunca los
  datos crudos). El narrador traduce a un titular + resumen + lista escéptica. Por defecto
  es **determinista por plantillas**; con `--llm` lo redacta Claude (`claude-opus-5`).
- **Guardarraíles (probados):** `contiene_consejo` rechaza lenguaje de recomendación
  (`deberías vender`, `te recomiendo`…); `numeros_no_permitidos` rechaza cifras que no estén
  en el briefing. Ante cualquier fallo del LLM (sin credenciales, sin red, guardarrail) →
  **fallback a plantillas**. El aviso legal va siempre.
- **Por qué:** el LLM no calcula ni decide fragilidad; solo redacta lo que el núcleo ya
  produjo. El escéptico es obligatorio y se construye desde las banderas de fragilidad.

### Fase 6 — El Laboratorio (Zona B), optimización educativa ✅
- **Ledoit-Wolf obligatorio** (implementado a mano, correlación constante 2004): sin
  shrinkage estable **no se optimiza** (`SinShrinkage`). *Base:* la covarianza muestral es
  inestable y produce "óptimos" absurdos.
- **Optimizadores:** frontera eficiente (Markowitz), mínima varianza (GMV), máxima Sharpe
  (tangente), risk parity / risk budgeting (scipy.optimize, long-only, suma 1),
  Black-Litterman (retornos de equilibrio por optimización inversa).
- **Fragilidad de cada "óptimo":** bootstrap de la historia → turnover medio. Una solución
  que se reordena mucho se marca **"poco fiable"**. *(El caso clásico: máx-Sharpe concentra
  100% en un activo y es ~50% inestable — el optimizador maximiza el error.)*
- **Excluidos y documentados:** Kelly Criterion (revienta cuentas retail) y ML/redes
  (sobreajustan; "quant scam").
- **Guardarraíles:** etiqueta *"Simulación educativa. No es una recomendación"* en toda
  salida, marco de "¿qué pasaría si?", **gate legal** explícito, y es **opt-in**
  (`--laboratorio`, requiere `--precios`).

---

## 8. La narrativa (Fase 5) en detalle

El flujo: núcleo → `briefing` (JSON con números + banderas por eje) → narrador → informe.

- El **briefing** es la única "verdad" que ve el LLM. No ve precios ni series.
- El **narrador por plantillas** (defecto y fallback) arma: titular (apunta al eje de mayor
  riesgo), resumen (banda + métrica clave por eje) y escéptico (todas las banderas de
  fragilidad + "el pasado no predice el futuro" + "mira la banda, no el decimal").
- El **narrador LLM** (`--llm`, `claude-opus-5`) recibe el briefing y devuelve JSON
  estructurado; se validan **consejo** y **cifras** antes de aceptarlo.

---

## 9. El Laboratorio (Fase 6) en detalle

- `covarianza_ledoit_wolf(retornos) -> (cov, δ)`: shrinkage hacia correlación constante; δ
  es la intensidad en [0,1]. Levanta `SinShrinkage` si N<2 o hay muy pocas observaciones.
- `minima_varianza`, `maxima_sharpe`, `risk_budgeting`, `frontera_eficiente`,
  `retornos_implicitos_bl`.
- `fragilidad_optimo`: reconstruye la solución sobre remuestreos → turnover medio y rango
  máximo por peso.
- `laboratorio(...)`: orquesta todo con Ledoit-Wolf obligatorio; cada resultado lleva la
  etiqueta educativa y su fragilidad.

---

## 10. La fragilidad como columna vertebral (`Confianza`)

El grafo de graphify lo confirma estructuralmente: **`Confianza` (en `core/fragility.py`)
es el god node #1**, con 32 conexiones **todas entrantes**. Las 7 dimensiones la importan y
cada `calcular()` la construye; el informe, la narrativa y los tests la leen. Es el **valor
de primera clase** que encarna el principio "diagnostica, no miente": cada medición nace con
su bandera de fragilidad adherida, y todo lo demás (incluido el LLM) solo la lee. Tocarla
propagaría el cambio a 11 archivos — ése es su radio de impacto, y por eso la decisión
(cambio A) era la correcta.

Otros god nodes: `main()`, `calcular()` (los computadores de cada dimensión),
`evaluar_por_observaciones()` (quien decide la bandera), `laboratorio()` y
`covarianza_ledoit_wolf()` (Fase 6), `Cartera`, `informe()`.

---

## 11. Cómo se ve

### Informe completo (con narrativa)
![Informe completo](docs/img/informe_completo.png)

### En lenguaje simple + agente escéptico (Fase 5)
![Narrativa](docs/img/narrativa.png)

### Análisis visual (Monte Carlo, distribución, correlación, patrimonio, drawdown)
![Gráficos](docs/img/graficos.png)

### El Laboratorio — Zona B (Fase 6), opt-in
![Laboratorio](docs/img/laboratorio.png)

### Radar — el motor es dinámico, no decoración
Cartera **bien diversificada** (bajo en 6 ejes, **alto en el 7.º: 46% USD**):

![Radar diversificada](docs/img/radar_diversificada.png)

Cartera **concentrada** (mismo motor, otra cartera → alto en concentración, diversificación
y factores):

![Radar concentrada](docs/img/radar_concentrada.png)

> **Contraste de las dos carteras de ejemplo:**
>
> | Cartera | Concentr. | Diversif. | Cola | Shocks | Secuencia | Factores | Cambiario |
> |---|---|---|---|---|---|---|---|
> | Concentrada | alto (73) | alto (95) | medio | medio | medio | alto (β≈1.2) | bajo (0%) |
> | Diversificada | bajo (13) | bajo (22) | bajo | bajo | bajo | bajo (β≈0.2) | **alto (46% USD)** |
>
> La cartera "bien diversificada" esconde una **apuesta al dólar del 46%** — el riesgo que
> un radar de 6 ejes no habría mostrado. Ese es el motivo del 7.º eje.

---

## 12. Contrato de datos (spec 4bis)

- **Frecuencia:** retornos diarios de cierre ajustado.
- **Moneda base:** declarada por el usuario; los montos y precios en otra moneda se
  convierten a la base antes de calcular. La moneda no es un supuesto oculto.
- **Ventana mínima:** ≥252 obs para métricas de cola/factores; 60–252 → baja confianza;
  <60 → "sin dato".
- **Huecos y calendarios:** al mezclar mercados se usan solo fechas comunes; **nada se
  interpola en silencio**.
- **Fragilidad (la calcula el núcleo):** cada métrica devuelve `(valor, frágil, motivo)`.

---

## 13. Verificación

- **51 pruebas automáticas** cubren el comportamiento y, sobre todo, la honestidad: que
  **no se inventan números cuando faltan datos**, que el VaR paramétrico coincide con su
  fórmula, que la beta CAPM recupera la beta real, que las crisis fuera de rango salen "sin
  dato", que el Monte Carlo es determinista y centrado, que la narrativa nunca da consejo,
  que Ledoit-Wolf es obligatorio (sin él no se optimiza), que GMV tiene menos varianza que
  el equiponderado, etc.
- **Verificación a ojo** con dos carteras de ejemplo de comportamiento opuesto y esperado.

Correr las pruebas:
```bash
python -m pytest tests/ -q
```

---

## 14. graphify — grafo de conocimiento del codebase

**Qué es:** un skill para asistentes de código (Claude Code, etc.) que convierte el repo en
un grafo consultable mediante parsing AST local (sin API key). Instalado con
`pip install graphifyy && graphify install`.

**Integrado en el proyecto:**
- El **SessionStart hook** (`.claude/hooks/session-start.sh`) instala deps + graphify en
  cada sesión web (idempotente, no rompe la sesión si falla).
- El grafo versionado (`graphify-out/graph.json`, `graph.html`, `GRAPH_REPORT.md`): **297
  nodos, 726 aristas, 12 comunidades** — incluye comunidades propias "El Laboratorio (Zona
  B)" y "Narrativa y guardarraíles".
- Uso: `/graphify .` reconstruye; `/graphify query "..."` responde sin reconstruir.

**Hallazgo clave:** `Confianza` es el god node #1 (sección 10) — el grafo confirma
estructuralmente la columna vertebral del diseño.

---

## 15. SessionStart hook (Claude Code en la web)

`.claude/hooks/session-start.sh` + `.claude/settings.json`:
- Instala numpy/pandas/scipy/pytest (y anthropic opcional para la narrativa LLM).
- Fija `PYTHONPATH=.` para importar el paquete sin instalarlo.
- Instala el skill graphify.
- Idempotente, no interactivo, solo en entorno remoto. Corre síncrono (garantiza deps antes
  de arrancar la sesión). Una vez fusionado a la rama por defecto, todas las sesiones web lo
  usan.

---

## 16. Qué NO hace (y por qué)

Adopta la estética de un tablero quant, pero deja fuera a propósito:

- **Optimizador de producción / "portafolio óptimo" como instrucción / botón de rebalanceo**
  → recomendarían acción (cruzarían la línea regulatoria). La optimización educativa es la
  Zona B, opt-in, con etiqueta permanente y gate legal.
- **Modelos de ML / LSTM** → sobreajustan en carteras chicas; "quant scam". Excluidos.
- **Datos en vivo / conexión de cuentas** → fuera de v1.
- **Kelly Criterion** → agresivo, revienta cuentas retail. Documentado como excluido.

---

## 17. Dependencias

- **Base:** `numpy`, `pandas`, `scipy`.
- **Opcional (Fase 5, narrativa LLM):** `anthropic` (`claude-opus-5`). Sin él, plantillas.
- **Opcional (graphify):** `graphifyy`.
- **Datos de prototipo:** fuente pública de series con licencia verificada (Fase 0).

---

## 18. Cómo se usa (CLI completo)

```bash
# Radar completo (7 ejes) + informe visual + narrativa
python -m radar_cartera.cli \
  --cartera examples/cartera_diversificada.csv \
  --moneda-base CLP \
  --precios examples/precios_diversificada.csv \
  --factores examples/factores_diversificada.csv \
  --fx USD=950 \
  --confianza 0.95 \
  --retiro-mensual 300000 \
  --html informe.html

# Añadir narrativa por Claude (si hay credenciales; si no, plantillas)
  ... --llm

# Añadir El Laboratorio (Zona B, educativo, opt-in; requiere --precios)
  ... --laboratorio
```

Datos por flag: `--precios` habilita dims 2/3/4/5/6; `--factores` añade beta/alpha/R² y
escenarios de mercado; `--retiro-mensual` activa el sequence-of-returns risk; `--fx`
convierte montos a moneda base (exposición cambiaria); `--llm` narrativa por LLM;
`--laboratorio` optimización educativa.

---

## 19. Próximos pasos / pendientes honestos

1. **Fase 0 real:** verificar licencia de una fuente de precios antes de datos reales.
2. **Gate legal de la Zona B:** antes de exponer El Laboratorio a usuarios, estresar con un
   abogado la línea diagnóstico/consejo. El código está listo y detrás del flag; el gate es
   de negocio, no de código.
3. **Segunda curva del Monte Carlo** "con deriva histórica" (con disclaimer + baja
   confianza), si se quiere la foto completa sin recortar el análisis.
4. **Docs/imágenes al grafo:** el grafo actual es solo del código; `/graphify . --update`
   añadiría README/CONTEXTO.
5. **Interactividad:** panel donde el usuario ajuste horizonte y aporte/retiro y todo se
   recalcule en vivo.

---

*Diagnóstico educativo. No es consejo de inversión. Cálculos deterministas
(numpy/pandas/scipy). Los datos de ejemplo son sintéticos. El desempeño pasado no predice el
futuro.*
