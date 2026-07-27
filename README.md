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

## Estado: Fases 1-2

Implementadas cuatro dimensiones del radar:

1. **Concentración** — ¿cuánto depende de una sola apuesta? (HHI, número efectivo
   de posiciones, mayor peso). Solo necesita los pesos.
2. **Diversificación real** — ¿los activos son de verdad independientes? (matriz de
   correlación, PCA, ratio de diversificación). Necesita series de retornos.
3. **Riesgo de cola** — ¿qué tan mal puede ir? (volatilidad anualizada, VaR por tres
   métodos —histórico, paramétrico, Monte Carlo—, CVaR/Expected Shortfall, EWMA).
   Necesita el retorno de la cartera.
5. **Riesgo de secuencia** — ¿el camino arruina aunque el final sea bueno? (máx.
   drawdown, duración bajo el agua, y sequence-of-returns risk **solo si hay
   flujos**). Sin un retiro/aporte declarado, el orden de los retornos no cambia el
   final y la dimensión se reduce a max drawdown, y se dice.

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
# Cuatro dimensiones (con precios)
python -m radar_cartera.cli \
  --cartera examples/cartera_concentrada.csv \
  --moneda-base CLP \
  --precios examples/precios_concentrada.csv

# Cartera con monedas mezcladas: se declara el tipo de cambio spot a la base.
# --confianza fija el nivel del VaR/CVaR; --retiro-mensual activa el
# sequence-of-returns risk (en moneda base).
python -m radar_cartera.cli \
  --cartera examples/cartera_diversificada.csv \
  --moneda-base CLP \
  --precios examples/precios_diversificada.csv \
  --fx USD=950 \
  --confianza 0.99 \
  --retiro-mensual 300000

# Sin --precios: la concentración se calcula igual; las dimensiones 2, 3 y 5 se
# declaran "sin dato" en vez de inventar un número.
```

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

Contraste esperado:

| Cartera | Concentración | Diversificación real | Riesgo de cola | Riesgo de secuencia |
|---|---|---|---|---|
| `cartera_concentrada` (85% en una posición, activos correlacionados) | **alto** (~73) | **alto** (~95) | **medio** (vol ~21%) | **medio** (max dd ~21%) |
| `cartera_diversificada` (8 posiciones parejas, poco correlacionadas) | **bajo** (~13) | **bajo** (~22) | **bajo** (vol ~7%) | **bajo** (max dd ~9%) |

La diversificación real reduce el riesgo a nivel de portafolio: la cartera repartida
tiene menor cola y menor drawdown, no solo menor concentración.

## Pruebas

```bash
python -m pytest tests/ -q
```

## Hoja de ruta (resumen)

- **Fase 1:** entrada + Concentración + Diversificación real. ✅
- **Fase 2 (esta):** riesgo de cola y de secuencia (VaR/CVaR, Monte Carlo, drawdowns). ✅
- Fase 3: shocks, factores y **riesgo cambiario** (7.º eje).
- Fase 4: informe (radar de 7 ejes + narrativa).
- Fase 5 (v2): capa de redacción con LLM (sin cálculo).
- Fase 6 (v2): "El Laboratorio" (optimización educativa), tras revisión legal.

Las dimensiones que necesitan historia de precios pueden quedar como *baja
confianza* o *sin dato* y se dice por qué. Ninguna métrica se calcula sobre datos
que no dan.
