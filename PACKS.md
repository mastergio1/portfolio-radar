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

## Uso

```bash
# Con el pack sintético (toma la moneda base y la nota regulatoria del pack)
python -m radar_cartera.cli --cartera examples/cartera_concentrada.csv \
  --pack sintetico --precios examples/precios_concentrada.csv

# Un pack real sin licencia verificada se detiene (Fase 0):
python -m radar_cartera.cli --cartera ... --pack cl-bolsa --precios ...
#   FASE 0 (BLOQUEANTE): Pack 'cl-bolsa': licencia de datos SIN VERIFICAR. ...
#   exit code 3
```
