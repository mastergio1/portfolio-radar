# Graph Report - .  (2026-07-29)

## Corpus Check
- 50 files · ~81,352 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 539 nodes · 1193 edges · 18 communities (16 shown, 2 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 52 edges (avg confidence: 0.67)
- Token cost: 111,718 input · 0 output

## Community Hubs (Navigation)
- Orquestacion: CLI, engine y packs
- Nucleo cuantitativo + Confianza
- Carga de datos y cartera
- Documentacion y principios de diseno
- Informe visual (charts SVG + HTML)
- Laboratorio (Zona B): optimizacion
- Riesgo de cola y secuencia (VaR/drawdown)
- Persistencia (SQLite: cuentas e historial)
- Fuentes de datos reales (Stooq/BCCh)
- Riesgo cambiario y shocks (FX)
- Modelo de 7 ejes (visual + conceptos)
- Pruebas de la web (auth, gate, rutas)
- Capa narrativa (sin consejo)
- Generacion de datos de ejemplo
- Disclaimer / aviso legal
- Screenshots del Laboratorio
- Hook SessionStart (graphify)
- Concepto raiz del proyecto

## God Nodes (most connected - your core abstractions)
1. `analizar()` - 37 edges
2. `Confianza` - 36 edges
3. `calcular()` - 20 edges
4. `ParametrosAnalisis` - 20 edges
5. `evaluar_por_observaciones()` - 17 edges
6. `Almacen` - 17 edges
7. `DatosInsuficientes` - 16 edges
8. `ErrorParametros` - 16 edges
9. `laboratorio()` - 16 edges
10. `informe_html()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `Gate legal (revision antes de exponer Zona B)` --semantically_similar_to--> `Fase 0 (licencia de datos, gate bloqueante)`  [INFERRED] [semantically similar]
  CONTEXTO.md → PACKS.md
- `test_observaciones_intermedias_marca_baja_confianza()` --calls--> `evaluar_por_observaciones()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/fragility.py
- `test_concentracion_equiponderada_es_baja()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/concentration.py
- `test_concentracion_extrema_una_sola_apuesta()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase1.py → radar_cartera/core/concentration.py
- `test_atribucion_de_riesgo_suma_uno()` --calls--> `calcular()`  [EXTRACTED]
  tests/test_fase3.py → radar_cartera/core/factor_exposure.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Radar de 7 ejes (las siete dimensiones de riesgo)** — contexto_concentracion, contexto_diversificacion_real, contexto_riesgo_de_cola, contexto_resistencia_a_shocks, contexto_riesgo_de_secuencia, contexto_exposicion_a_factores, contexto_riesgo_cambiario [EXTRACTED 1.00]
- **Gates por capas (licencia, legal, suscripcion)** — packs_fase0, contexto_gate_legal, readme_gate_suscripcion [INFERRED 0.75]
- **Seven Axis Risk Diagnostic** — concept_axis_concentracion, concept_axis_diversificacion_real, concept_axis_riesgo_cola, concept_axis_resistencia_shocks, concept_axis_riesgo_secuencia, concept_axis_exposicion_factores, concept_axis_riesgo_cambiario [EXTRACTED 1.00]
- **Visual Analysis Dashboard Charts** — docs_img_graficos_monte_carlo_fan, docs_img_graficos_daily_returns_distribution, docs_img_graficos_correlation_matrix, docs_img_graficos_equity_curve, docs_img_graficos_drawdown_underwater [EXTRACTED 1.00]
- **Educational Optimization Lab Workflow** — docs_img_laboratorio_efficient_frontier, docs_img_laboratorio_simulated_portfolios, docs_img_laboratorio_ledoit_wolf_shrinkage, docs_img_laboratorio_fragility_metric [INFERRED 0.85]

## Communities (18 total, 2 thin omitted)

### Community 0 - "Orquestacion: CLI, engine y packs"
Cohesion: 0.05
Nodes (73): BytesIO, Flask, main(), Interfaz de linea de comandos — Fases 1-6. Uso: python -m radar_cartera.cli…, analizar(), ErrorParametros, ParametrosAnalisis, parse_fx() (+65 more)

### Community 1 - "Nucleo cuantitativo + Confianza"
Cohesion: 0.06
Nodes (63): _banda(), calcular(), Series, Dimension 1 — Concentracion. Pregunta: cuanto depende de una sola apuesta.…, Calcula la concentracion a partir de los pesos (deben sumar ~1)., ResultadoConcentracion, Dimension 7 — Riesgo cambiario (nueva en v2). Pregunta: cuanto de mi riesgo es…, ResultadoRiesgoCambiario (+55 more)

### Community 2 - "Carga de datos y cartera"
Cohesion: 0.07
Nodes (47): Index, _banda(), calcular(), DataFrame, Calcula la diversificacion real a partir de los retornos en moneda base., cargar_cartera(), cargar_factores(), cargar_fx_series() (+39 more)

### Community 3 - "Documentacion y principios de diseno"
Cohesion: 0.07
Nodes (40): Agente esceptico (guardarrailes de narrativa), Principio: Agnostico de geografia, Principio: Calculo determinista, no LLM, Capa de redaccion (plantillas + LLM opcional), Dim 1: Concentracion (HHI, n efectivo, mayor peso), Confianza (bandera de fragilidad, god node #1), Contrato de datos (frecuencia, ventana minima, moneda base), Dim 2: Diversificacion real (correlacion, PCA, ratio) (+32 more)

### Community 4 - "Informe visual (charts SVG + HTML)"
Cohesion: 0.14
Nodes (37): _c(), _color_corr(), _corto(), curva_patrimonio(), fan_montecarlo(), frontera_eficiente(), heatmap_correlacion(), histograma_retornos() (+29 more)

### Community 5 - "Laboratorio (Zona B): optimizacion"
Cohesion: 0.12
Nodes (37): covarianza_ledoit_wolf(), fragilidad_optimo(), frontera_eficiente(), laboratorio(), maxima_sharpe(), _metricas(), minima_varianza(), DataFrame (+29 more)

### Community 6 - "Riesgo de cola y secuencia (VaR/drawdown)"
Cohesion: 0.11
Nodes (31): _banda(), calcular(), _drawdown(), ndarray, Series, Devuelve (max_drawdown positivo, duracion maxima bajo el agua, drawdown actual)., Reordena la MISMA muestra de retornos muchas veces, aplicando el retiro cada…, _simular_secuencia_con_flujos() (+23 more)

### Community 7 - "Persistencia (SQLite: cuentas e historial)"
Cohesion: 0.11
Nodes (12): Connection, _ahora(), Almacen, ErrorAlmacen, Exception, Persistencia: cuentas de usuario e historial de análisis (SQLite, stdlib).…, Problema de persistencia (email duplicado, plan inválido, etc.)., Fachada de persistencia. Abre una conexión por método (thread-safe). (+4 more)

### Community 8 - "Fuentes de datos reales (Stooq/BCCh)"
Cohesion: 0.11
Nodes (26): bcch_serie(), _cargar_url(), ErrorFuente, parse_bcch_json(), parse_stooq_csv(), DataFrame, Exception, Series (+18 more)

### Community 9 - "Riesgo cambiario y shocks (FX)"
Cohesion: 0.13
Nodes (26): _banda(), calcular(), Series, exposicion: participacion por moneda (suma 1), en moneda base. componente_fx /…, _banda(), calcular(), _peor_ventana(), ndarray (+18 more)

### Community 10 - "Modelo de 7 ejes (visual + conceptos)"
Cohesion: 0.10
Nodes (26): Concentracion Risk Axis, Diversificacion Real Risk Axis, Exposicion a Factores Axis, Resistencia a Shocks Axis, Riesgo Cambiario (Currency Risk) Axis, Riesgo de Cola (Tail Risk) Axis, Riesgo de Secuencia (Sequence Risk) Axis, Seven Axis Risk Diagnostic Model (+18 more)

### Community 11 - "Pruebas de la web (auth, gate, rutas)"
Cohesion: 0.16
Nodes (16): app(), cliente(), fixture, Pruebas de la web app (Flask). Se saltan si flask no esta instalado (dep…, _registrar(), _subir(), test_analisis_anonimo_no_se_guarda(), test_analisis_con_precios_propios_renderiza_radar() (+8 more)

### Community 12 - "Capa narrativa (sin consejo)"
Cohesion: 0.15
Nodes (17): construir_briefing(), contiene_consejo(), _esceptico_desde_briefing(), narrar_llm(), narrar_plantilla(), Narrativa, numeros_no_permitidos(), numeros_permitidos() (+9 more)

### Community 13 - "Generacion de datos de ejemplo"
Cohesion: 0.42
Nodes (9): caso_concentrado(), caso_diversificado(), _guardar_factores(), main(), _precios_desde_retornos(), DataFrame, ndarray, Genera datos de ejemplo DETERMINISTAS para verificar la Fase 1 a ojo. Son… (+1 more)

### Community 14 - "Disclaimer / aviso legal"
Cohesion: 0.33
Nodes (5): banner(), _envolver(), Avisos legales. Principio innegociable 1: no es consejo de inversion. El aviso…, Devuelve el aviso largo enmarcado, para encabezar una salida de consola., Radar de Cartera — analista cuantitativo de bolsillo. HERRAMIENTA DE…

### Community 15 - "Screenshots del Laboratorio"
Cohesion: 0.47
Nodes (6): Markowitz Efficient Frontier, Deliberately Excluded Methods (Kelly, ML/Neural Nets), Portfolio Fragility Metric, Ledoit-Wolf Covariance Shrinkage, El Laboratorio - Optimization Lab Screenshot, Simulated Portfolios Table (GMV, Max Sharpe, Risk Parity)

## Knowledge Gaps
- **19 isolated node(s):** `session-start.sh script`, `NotaRegulatoria`, `Radar de Cartera (analista cuantitativo de bolsillo)`, `Contrato de datos (frecuencia, ventana minima, moneda base)`, `Covarianza Ledoit-Wolf (shrinkage obligatorio)` (+14 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `analizar()` connect `Orquestacion: CLI, engine y packs` to `Nucleo cuantitativo + Confianza`, `Carga de datos y cartera`, `Laboratorio (Zona B): optimizacion`, `Riesgo de cola y secuencia (VaR/drawdown)`, `Riesgo cambiario y shocks (FX)`?**
  _High betweenness centrality (0.153) - this node is a cross-community bridge._
- **Why does `laboratorio()` connect `Laboratorio (Zona B): optimizacion` to `Orquestacion: CLI, engine y packs`, `Nucleo cuantitativo + Confianza`?**
  _High betweenness centrality (0.054) - this node is a cross-community bridge._
- **Why does `Confianza` connect `Nucleo cuantitativo + Confianza` to `Orquestacion: CLI, engine y packs`, `Riesgo cambiario y shocks (FX)`, `Carga de datos y cartera`, `Riesgo de cola y secuencia (VaR/drawdown)`?**
  _High betweenness centrality (0.054) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `Confianza` (e.g. with `ResultadoConcentracion` and `ResultadoRiesgoCambiario`) actually correct?**
  _`Confianza` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Are the 6 inferred relationships involving `ParametrosAnalisis` (e.g. with `Confianza` and `DatosInsuficientes`) actually correct?**
  _`ParametrosAnalisis` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `session-start.sh script`, `NotaRegulatoria`, `Radar de Cartera (analista cuantitativo de bolsillo)` to the rest of the system?**
  _19 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Orquestacion: CLI, engine y packs` be split into smaller, more focused modules?**
  _Cohesion score 0.05339506172839506 - nodes in this community are weakly interconnected._