# Packs de mercado + Fase 0

El núcleo cuantitativo es **universal** (la matemática de riesgo no sabe de fronteras).
Lo local va en **packs enchufables** (principio innegociable 4): fuente de datos, factores
que importan en ese mercado y su nota regulatoria.

Un pack declara:

- **Fuente de datos** y su **licencia** (con el estado de la Fase 0).
- **Moneda base** sugerida del mercado.
- **Nota regulatoria** de la jurisdicción (se imprime en cada salida).

## Fase 0 — licencia de datos (BLOQUEANTE)

Antes de usar una fuente de precios **real**, hay que verificar sus términos. La regla del
spec es: *si no permite uso comercial, se detiene todo y se reporta en la primera línea.*

Esto está **encodado en código**: `Pack.verificar_fase0()` levanta `Fase0NoSuperada` si la
licencia no está `verificada` o si `uso_comercial` no es `True`. El CLI aborta con código de
salida `3` y el mensaje en la primera línea. Los packs **sintéticos** (datos no reales)
están exentos: no son una fuente de mercado, solo prueba offline.

## Checklist para agregar un pack real

1. Identificar la fuente pública de precios (y de FX/factores si aplica).
2. **Leer y confirmar por escrito** los términos de licencia: ¿permite uso comercial?
   ¿requiere atribución? Guardar el enlace y la fecha de verificación.
3. Crear un `Pack` con `es_sintetico=False` y una `Licencia` con `verificada=True` y
   `uso_comercial` según corresponda. Si NO permite uso comercial → dejar `False`: el gate
   lo bloqueará (y así debe ser).
4. Escribir la `NotaRegulatoria` de la jurisdicción.
5. Registrarlo en `_REGISTRO` de `radar_cartera/packs.py`.
6. Implementar (si se quiere carga automática) los loaders de precios/factores/FX del pack.

Hay una **plantilla desactivada** (`cl-bolsa`) como ejemplo: queda con `verificada=False` a
propósito, porque **no afirmamos términos de licencia de terceros sin confirmarlos**. Al
superar la Fase 0 para esa fuente, se activa.

## Packs disponibles

| Pack | Fuente | Uso personal / prototipo | Uso comercial | Estado |
|---|---|---|---|---|
| `sintetico` | Datos generados (semilla fija) | ✅ (datos no reales) | ✅ | Activo |
| `stooq` | [Stooq.com](https://stooq.com) (CSV público) | ✅ | ❌ (no concedido) | **Activo** |
| `bcch-fx` | Banco Central de Chile — API BDE (Dólar Observado, tasas) | 🔎 | 🔎 | **Fase 0 pendiente** |

- **`stooq`** (prototipo): la Fase 0 se documentó de forma conservadora — Stooq permite
  descarga libre para uso personal; sus términos **no conceden uso comercial ni
  redistribución**. Por eso el gate bloquea `--comercial`. Sirve para validar el motor con
  datos reales. Los tickers van en formato Stooq (`aapl.us`, `spy.us`, `bsantander.cl`…).
- **`bcch-fx`** (oficial, pendiente): loader listo (`datasources.bcch_serie`) para el Dólar
  Observado USD/CLP y macro, pero **requiere (1) registro y credenciales del BCCh y (2)
  confirmar por escrito su cláusula de reuso**. Hasta entonces el gate lo bloquea. Para
  activarlo: leer [los términos del BCCh](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/terms_es.htm),
  poner `verificada=True` y `uso_personal`/`uso_comercial` según corresponda en `packs.py`,
  y exportar `BCCH_USER` / `BCCH_PASS`. El pack ya trae `cargar_fx` cableado al 7.º eje.

## Riesgo cambiario (7.º eje) con series FX

La dimensión 7 tiene dos niveles: **exposición por moneda** (siempre, solo con pesos) y
**descomposición de varianza FX** (cuánto de la varianza de la cartera viene del tipo de
cambio). Para el segundo nivel hace falta una **serie FX**:

```bash
# Serie FX por CSV (offline / prototipo): fecha + una columna por moneda (CLP por 1 USD)
python -m radar_cartera.cli --cartera examples/cartera_diversificada.csv \
  --moneda-base CLP --precios examples/precios_diversificada.csv \
  --fx USD=950 --fx-series examples/fx_diversificada.csv
#   Dim 7 pasa de "baja confianza" a "confianza normal" y descompone la varianza.

# En producción (tras activar bcch-fx): el Dólar Observado del BCCh alimenta el 7.º eje.
export BCCH_USER=... BCCH_PASS=...
```

El componente FX se pondera por la exposición cambiaria de la cartera (aproximación
educativa). Si la moneda se mueve independiente de los activos, se reporta ~0%; si amplifica
o amortigua la varianza, se dice con su signo.

## Uso

```bash
# Datos reales de Stooq (prototipo, no comercial). Descarga precios de los tickers.
python -m radar_cartera.cli --cartera examples/cartera_stooq.csv \
  --pack stooq --desde 2023-01-01

# Declarar uso comercial -> la Fase 0 exige licencia comercial (stooq no la tiene):
python -m radar_cartera.cli --cartera examples/cartera_stooq.csv --pack stooq --comercial
#   FASE 0 (BLOQUEANTE): Pack 'stooq': ... no permite (o no confirma) USO COMERCIAL. exit 3

# Un pack sin licencia verificada se detiene (Fase 0):
python -m radar_cartera.cli --cartera ... --pack bcch-fx
#   FASE 0 (BLOQUEANTE): Pack 'bcch-fx': licencia de datos SIN VERIFICAR. exit 3
```

> **Nota de entorno:** en el sandbox de desarrollo el egreso a sitios financieros está
> denegado por política del proxy, así que la descarga en vivo se valida en tu entorno
> (Mac/servidor). El *parsing* de Stooq y BCCh está cubierto por pruebas offline con
> fixtures (`tests/test_datasources.py`).

## Modelo de negocio (contexto)

Este será un producto que el retail paga. El costo del feed comercial de datos se traslada
al cliente. La ruta: **prototipar con `stooq` (no comercial)** → validar el producto → al
comercializar, **licenciar una fuente comercial** (Tiingo, EODHD, o la Bolsa de Santiago) y
declararla como pack con `uso_comercial=True`; el `bcch-fx` cubre el FX/macro oficial.
