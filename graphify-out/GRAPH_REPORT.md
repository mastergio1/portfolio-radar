# Graph Report - .  (2026-07-28)

## Corpus Check
- 35 files · ~63,573 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 297 nodes · 726 edges · 12 communities (11 shown, 1 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 8 edges (avg confidence: 0.5)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Nucleo: dimensiones y resultados
- CLI y carga de datos
- El Laboratorio (Zona B)
- Riesgo de secuencia
- Narrativa y guardarrailes
- Graficos SVG
- Proyecciones Monte Carlo
- Resistencia a shocks y tests
- Diversificacion y tests Fase 1
- Informe HTML
- Generador de datos
- Hook de sesion

## God Nodes (most connected - your core abstractions)
1. `Confianza` - 32 edges
2. `main()` - 26 edges
3. `calcular()` - 20 edges
4. `evaluar_por_observaciones()` - 17 edges
5. `laboratorio()` - 16 edges
6. `calcular()` - 14 edges
7. `Cartera` - 14 edges
8. `covarianza_ledoit_wolf()` - 14 edges
9. `calcular()` - 13 edges
10. `informe()` - 13 edges

## Surprising Connections (you probably didn't know these)
- `test_observaciones_intermedias_marca_baja_confianza()` --calls--> `evaluar_por_observaciones()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/fragility.py
- `test_concentracion_equiponderada_es_baja()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/concentration.py
- `test_concentracion_extrema_una_sola_apuesta()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/concentration.py
- `_dims_basicos()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase5.py → radar_cartera/core/concentration.py
- `test_descomposicion_fx_cuando_hay_series()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase3.py → radar_cartera/core/currency_risk.py

## Import Cycles
- None detected.

## Communities (12 total, 1 thin omitted)

### Community 0 - "Nucleo: dimensiones y resultados"
Cohesion: 0.08
Nodes (41): Dimension 1 — Concentracion. Pregunta: cuanto depende de una sola apuesta.  Tecn, ResultadoConcentracion, _banda(), calcular(), Series, Dimension 7 — Riesgo cambiario (nueva en v2). Pregunta: cuanto de mi riesgo es e, exposicion: participacion por moneda (suma 1), en moneda base.     componente_fx, ResultadoRiesgoCambiario (+33 more)

### Community 1 - "CLI y carga de datos"
Cohesion: 0.10
Nodes (34): Index, main(), _parse_fx(), Interfaz de linea de comandos — Fases 1-3.  Uso:   python -m radar_cartera.cli -, _sin_dato(), cargar_cartera(), cargar_factores(), cargar_retornos_desde_precios() (+26 more)

### Community 2 - "El Laboratorio (Zona B)"
Cohesion: 0.12
Nodes (37): covarianza_ledoit_wolf(), fragilidad_optimo(), frontera_eficiente(), laboratorio(), maxima_sharpe(), _metricas(), minima_varianza(), DataFrame (+29 more)

### Community 3 - "Riesgo de secuencia"
Cohesion: 0.11
Nodes (33): _banda(), calcular(), _drawdown(), ndarray, Series, Dimension 5 — Riesgo de secuencia. Pregunta: el camino arruina aunque el final s, Devuelve (max_drawdown positivo, duracion maxima bajo el agua, drawdown actual)., Reordena la MISMA muestra de retornos muchas veces, aplicando el retiro cada (+25 more)

### Community 4 - "Narrativa y guardarrailes"
Cohesion: 0.13
Nodes (25): ResultadoDiversificacion, construir_briefing(), contiene_consejo(), _esceptico_desde_briefing(), generar_narrativa(), narrar_llm(), narrar_plantilla(), Narrativa (+17 more)

### Community 5 - "Graficos SVG"
Cohesion: 0.27
Nodes (21): _c(), _color_corr(), _corto(), curva_patrimonio(), fan_montecarlo(), frontera_eficiente(), heatmap_correlacion(), histograma_retornos() (+13 more)

### Community 6 - "Proyecciones Monte Carlo"
Cohesion: 0.15
Nodes (17): _banda(), calcular(), Series, Calcula la concentracion a partir de los pesos (deben sumar ~1)., montecarlo_trayectorias(), ndarray, Monte Carlo de trayectorias (tecnica de la dimension 5 del spec).  Simula rangos, ResultadoProyeccion (+9 more)

### Community 7 - "Resistencia a shocks y tests"
Cohesion: 0.18
Nodes (18): _banda(), calcular(), _peor_ventana(), ndarray, Series, Peor retorno acumulado en cualquier ventana movil de 'ventana' dias (perdida pos, Series, Pruebas de la Fase 3: shocks (dim 4), factores (dim 6) y riesgo cambiario (dim 7 (+10 more)

### Community 8 - "Diversificacion y tests Fase 1"
Cohesion: 0.23
Nodes (14): _banda(), calcular(), DataFrame, Calcula la diversificacion real a partir de los retornos en moneda base., DataFrame, Pruebas de la Fase 1: entrada, concentracion, diversificacion y honestidad de da, _retornos_correlacionados(), _retornos_independientes() (+6 more)

### Community 9 - "Informe HTML"
Cohesion: 0.30
Nodes (14): _barra(), _c(), _color(), _ejes(), _grafico_card(), informe_html(), _mini_barras(), _panel_detalle() (+6 more)

### Community 10 - "Generador de datos"
Cohesion: 0.42
Nodes (9): caso_concentrado(), caso_diversificado(), _guardar_factores(), main(), _precios_desde_retornos(), DataFrame, ndarray, Genera datos de ejemplo DETERMINISTAS para verificar la Fase 1 a ojo.  Son serie (+1 more)

## Knowledge Gaps
- **1 isolated node(s):** `session-start.sh script`
  These have ≤1 connection - possible missing edges or undocumented components.
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `main()` connect `CLI y carga de datos` to `Nucleo: dimensiones y resultados`, `El Laboratorio (Zona B)`, `Riesgo de secuencia`, `Narrativa y guardarrailes`, `Proyecciones Monte Carlo`, `Resistencia a shocks y tests`, `Diversificacion y tests Fase 1`, `Informe HTML`?**
  _High betweenness centrality (0.165) - this node is a cross-community bridge._
- **Why does `laboratorio()` connect `El Laboratorio (Zona B)` to `CLI y carga de datos`?**
  _High betweenness centrality (0.113) - this node is a cross-community bridge._
- **Why does `Confianza` connect `Nucleo: dimensiones y resultados` to `CLI y carga de datos`, `Riesgo de secuencia`, `Narrativa y guardarrailes`, `Proyecciones Monte Carlo`, `Diversificacion y tests Fase 1`?**
  _High betweenness centrality (0.092) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `Confianza` (e.g. with `ResultadoConcentracion` and `ResultadoRiesgoCambiario`) actually correct?**
  _`Confianza` has 8 INFERRED edges - model-reasoned connections that need verification._
- **What connects `session-start.sh script` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Nucleo: dimensiones y resultados` be split into smaller, more focused modules?**
  _Cohesion score 0.0784313725490196 - nodes in this community are weakly interconnected._
- **Should `CLI y carga de datos` be split into smaller, more focused modules?**
  _Cohesion score 0.09871794871794871 - nodes in this community are weakly interconnected._