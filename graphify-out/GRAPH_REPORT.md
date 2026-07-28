# Graph Report - .  (2026-07-28)

## Corpus Check
- 33 files · ~61,175 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 253 nodes · 618 edges · 12 communities (11 shown, 1 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 8 edges (avg confidence: 0.5)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- CLI y carga de datos
- Riesgo de cola y secuencia
- Nucleo: concentracion/diversificacion/factores
- Narrativa y guardarrailes
- Riesgo cambiario y shocks
- Graficos SVG
- Paquete y dataclasses de resultado
- Proyecciones Monte Carlo
- Diversificacion y tests Fase 1
- Informe HTML
- Generador de datos de ejemplo
- Hook de sesion

## God Nodes (most connected - your core abstractions)
1. `Confianza` - 32 edges
2. `main()` - 24 edges
3. `calcular()` - 20 edges
4. `evaluar_por_observaciones()` - 17 edges
5. `calcular()` - 14 edges
6. `Cartera` - 14 edges
7. `calcular()` - 13 edges
8. `informe()` - 13 edges
9. `calcular()` - 12 edges
10. `informe_html()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `test_observaciones_intermedias_marca_baja_confianza()` --calls--> `evaluar_por_observaciones()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/fragility.py
- `test_concentracion_equiponderada_es_baja()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/concentration.py
- `test_concentracion_extrema_una_sola_apuesta()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/concentration.py
- `_dims_basicos()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase5.py → radar_cartera/core/concentration.py
- `test_informe_html_incluye_graficos_y_aviso()` --calls--> `ResultadoDiversificacion`  [EXTRACTED]
  tests/test_fase4.py → radar_cartera/core/diversification.py

## Import Cycles
- None detected.

## Communities (12 total, 1 thin omitted)

### Community 0 - "CLI y carga de datos"
Cohesion: 0.10
Nodes (31): Exception, Index, _parse_fx(), Interfaz de linea de comandos — Fases 1-3.  Uso:   python -m radar_cartera.cli -, _sin_dato(), cargar_cartera(), cargar_factores(), cargar_retornos_desde_precios() (+23 more)

### Community 1 - "Riesgo de cola y secuencia"
Cohesion: 0.11
Nodes (31): _banda(), calcular(), _drawdown(), ndarray, Series, Devuelve (max_drawdown positivo, duracion maxima bajo el agua, drawdown actual)., Reordena la MISMA muestra de retornos muchas veces, aplicando el retiro cada, _simular_secuencia_con_flujos() (+23 more)

### Community 2 - "Nucleo: concentracion/diversificacion/factores"
Cohesion: 0.13
Nodes (22): Dimension 1 — Concentracion. Pregunta: cuanto depende de una sola apuesta.  Tecn, Dimension 2 — Diversificacion real. Pregunta: los activos son de verdad independ, _atribucion_riesgo(), _banda(), calcular(), DataFrame, ndarray, Series (+14 more)

### Community 3 - "Narrativa y guardarrailes"
Cohesion: 0.14
Nodes (24): construir_briefing(), contiene_consejo(), _esceptico_desde_briefing(), generar_narrativa(), narrar_llm(), narrar_plantilla(), Narrativa, numeros_no_permitidos() (+16 more)

### Community 4 - "Riesgo cambiario y shocks"
Cohesion: 0.13
Nodes (24): _banda(), calcular(), Series, Dimension 7 — Riesgo cambiario (nueva en v2). Pregunta: cuanto de mi riesgo es e, exposicion: participacion por moneda (suma 1), en moneda base.     componente_fx, ResultadoRiesgoCambiario, _banda(), calcular() (+16 more)

### Community 5 - "Graficos SVG"
Cohesion: 0.29
Nodes (19): _c(), _color_corr(), _corto(), curva_patrimonio(), fan_montecarlo(), heatmap_correlacion(), histograma_retornos(), _lin() (+11 more)

### Community 6 - "Paquete y dataclasses de resultado"
Cohesion: 0.19
Nodes (17): main(), ResultadoConcentracion, ResultadoDiversificacion, ResultadoFactores, ResultadoRiesgoSecuencia, ResultadoShocks, ResultadoRiesgoCola, banner() (+9 more)

### Community 7 - "Proyecciones Monte Carlo"
Cohesion: 0.15
Nodes (17): _banda(), calcular(), Series, Calcula la concentracion a partir de los pesos (deben sumar ~1)., montecarlo_trayectorias(), ndarray, Monte Carlo de trayectorias (tecnica de la dimension 5 del spec).  Simula rangos, ResultadoProyeccion (+9 more)

### Community 8 - "Diversificacion y tests Fase 1"
Cohesion: 0.23
Nodes (14): _banda(), calcular(), DataFrame, Calcula la diversificacion real a partir de los retornos en moneda base., DataFrame, Pruebas de la Fase 1: entrada, concentracion, diversificacion y honestidad de da, _retornos_correlacionados(), _retornos_independientes() (+6 more)

### Community 9 - "Informe HTML"
Cohesion: 0.32
Nodes (13): _barra(), _c(), _color(), _ejes(), _grafico_card(), informe_html(), _mini_barras(), _panel_detalle() (+5 more)

### Community 10 - "Generador de datos de ejemplo"
Cohesion: 0.42
Nodes (9): caso_concentrado(), caso_diversificado(), _guardar_factores(), main(), _precios_desde_retornos(), DataFrame, ndarray, Genera datos de ejemplo DETERMINISTAS para verificar la Fase 1 a ojo.  Son serie (+1 more)

## Knowledge Gaps
- **1 isolated node(s):** `session-start.sh script`
  These have ≤1 connection - possible missing edges or undocumented components.
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `main()` connect `Paquete y dataclasses de resultado` to `CLI y carga de datos`, `Riesgo de cola y secuencia`, `Nucleo: concentracion/diversificacion/factores`, `Narrativa y guardarrailes`, `Riesgo cambiario y shocks`, `Proyecciones Monte Carlo`, `Diversificacion y tests Fase 1`, `Informe HTML`?**
  _High betweenness centrality (0.131) - this node is a cross-community bridge._
- **Why does `Confianza` connect `Nucleo: concentracion/diversificacion/factores` to `CLI y carga de datos`, `Riesgo de cola y secuencia`, `Narrativa y guardarrailes`, `Riesgo cambiario y shocks`, `Paquete y dataclasses de resultado`, `Proyecciones Monte Carlo`, `Diversificacion y tests Fase 1`?**
  _High betweenness centrality (0.116) - this node is a cross-community bridge._
- **Why does `calcular()` connect `Riesgo de cola y secuencia` to `Nucleo: concentracion/diversificacion/factores`, `Paquete y dataclasses de resultado`, `Proyecciones Monte Carlo`?**
  _High betweenness centrality (0.061) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `Confianza` (e.g. with `ResultadoConcentracion` and `ResultadoRiesgoCambiario`) actually correct?**
  _`Confianza` has 8 INFERRED edges - model-reasoned connections that need verification._
- **What connects `session-start.sh script` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `CLI y carga de datos` be split into smaller, more focused modules?**
  _Cohesion score 0.0990990990990991 - nodes in this community are weakly interconnected._
- **Should `Riesgo de cola y secuencia` be split into smaller, more focused modules?**
  _Cohesion score 0.11174242424242424 - nodes in this community are weakly interconnected._