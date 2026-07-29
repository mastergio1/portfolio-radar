"""Web app (capa fina sobre `engine.analizar`). El retail sube su cartera y ve el radar.

Principios que se respetan en la frontera web (identicos al CLI):
  - El numero lo calcula el motor determinista (`engine.analizar`), nunca la web.
  - Fase 0 es BLOQUEANTE: un pack real sin licencia verificada -> HTTP 403, no analisis.
  - El disclaimer (no es consejo de inversion) va visible en el formulario y en el informe.

Flask es una dependencia OPCIONAL (como anthropic): el nucleo (numpy/pandas/scipy) no la
necesita. Para levantar la web:  pip install flask  &&  python -m radar_cartera.webapp
"""

from __future__ import annotations

import io
import os

from flask import Flask, Response, redirect, request, session, url_for

from radar_cartera.engine import ErrorParametros, ParametrosAnalisis, analizar, parse_fx
from radar_cartera.packs import Fase0NoSuperada, encabezado_pack, obtener_pack, packs_disponibles
from radar_cartera.report_html import _ejes
from radar_cartera.report_html import informe_html
from radar_cartera.storage import Almacen, ErrorAlmacen

MAX_MB = 8   # tope de subida por peticion (seguridad; una cartera CSV es diminuta)


def _resumen_ejes(res) -> list[dict]:
    """Resumen compacto de las 7 dimensiones para guardar en el historial."""
    return [
        {"num": e["num"], "nombre": e["nombre"], "banda": e["banda"], "score": e["score"]}
        for e in _ejes(res.dims)
    ]


def _buffer(archivo) -> io.BytesIO | None:
    """FileStorage -> buffer en memoria (o None si no se subio nada). read_csv lo acepta."""
    if archivo is None or not archivo.filename:
        return None
    datos = archivo.read()
    if not datos:
        return None
    return io.BytesIO(datos)


# --------------------------------- plantillas ---------------------------------

_ESTILO = """
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0b0f17; color: #e5e9f0; line-height: 1.5; margin: 0; padding: 24px; }
  .wrap { max-width: 780px; margin: 0 auto; }
  h1 { font-size: 26px; margin: 4px 0 2px; letter-spacing: -.3px; }
  h1 span { color: #2dd4bf; }
  .sub { color: #8b97a8; font-size: 13.5px; margin-bottom: 18px; }
  .aviso { background: #1a1207; border: 1px solid #7c5e10; border-radius: 12px;
    padding: 14px 16px; font-size: 12.5px; color: #f4d58d; margin-bottom: 22px; }
  .aviso b { color: #fbbf24; }
  form { background: #131926; border: 1px solid #1f2937; border-radius: 16px; padding: 22px; }
  fieldset { border: 1px solid #1f2937; border-radius: 12px; padding: 14px 16px; margin: 0 0 16px; }
  legend { font-size: 11px; color: #8b97a8; text-transform: uppercase; letter-spacing: .6px;
    font-weight: 600; padding: 0 6px; }
  label { display: block; font-size: 12.5px; color: #cbd5e1; margin: 12px 0 5px; }
  label .hint { color: #6b7688; font-weight: 400; }
  input[type=text], input[type=number], select, input[type=file] {
    width: 100%; background: #0e1420; border: 1px solid #26324a; border-radius: 8px;
    color: #e5e9f0; padding: 9px 10px; font-size: 13px; font-family: inherit; }
  input[type=file] { padding: 7px 8px; color: #9fb0c3; }
  .row { display: flex; gap: 14px; flex-wrap: wrap; }
  .row > div { flex: 1; min-width: 150px; }
  .check { display: flex; align-items: center; gap: 8px; margin: 10px 0 0; }
  .check input { width: auto; }
  .check label { margin: 0; }
  .btn { width: 100%; margin-top: 6px; background: #2dd4bf; color: #06231f; border: none;
    border-radius: 10px; padding: 13px; font-size: 14.5px; font-weight: 700; cursor: pointer; }
  .btn:hover { background: #34e0cb; }
  .err { background: #2a1214; border: 1px solid #7c2230; border-radius: 12px; padding: 14px 16px;
    color: #fca5a5; font-size: 13px; margin-bottom: 18px; }
  .err b { color: #fecaca; }
  a { color: #2dd4bf; }
  code { background: #0e1420; border: 1px solid #26324a; border-radius: 5px; padding: 1px 5px;
    font-size: 12px; color: #9fd8ce; }
  .dz { position: relative; border: 1.5px dashed #2c3b57; border-radius: 10px; background: #0e1420;
    padding: 16px 14px; text-align: center; cursor: pointer; transition: border-color .15s, background .15s; }
  .dz.over { border-color: #2dd4bf; background: #0f1a1c; }
  .dz.filled { border-style: solid; border-color: #2dd4bf66; background: #0f1a1c; }
  .dz input[type=file] { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0;
    padding: 0; margin: 0; border: 0; cursor: pointer; }
  .dz-txt { font-size: 12.5px; color: #8b97a8; pointer-events: none; }
  .dz-txt b { color: #cbd5e1; }
  .dz-ico { display: block; font-size: 18px; color: #2dd4bf; margin-bottom: 2px; }
  .dz-file { margin-top: 6px; font-size: 12px; color: #2dd4bf; font-weight: 600; word-break: break-all; }
  .overlay { position: fixed; inset: 0; background: rgba(11,15,23,.9); z-index: 50;
    display: none; align-items: center; justify-content: center; flex-direction: column; gap: 16px; }
  .overlay.on { display: flex; }
  .spinner { width: 46px; height: 46px; border: 4px solid #1f2937; border-top-color: #2dd4bf;
    border-radius: 50%; animation: spin .8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .overlay-txt { color: #9fb0c3; font-size: 13.5px; }
  nav { display: flex; align-items: center; justify-content: space-between; gap: 12px;
    margin-bottom: 16px; font-size: 13px; flex-wrap: wrap; }
  nav .brand { font-weight: 700; font-size: 15px; }
  nav .brand span { color: #2dd4bf; }
  nav .links { display: flex; align-items: center; gap: 14px; }
  nav .who { color: #8b97a8; }
  nav .plan { font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: .4px;
    padding: 2px 8px; border-radius: 999px; border: 1px solid; }
  nav .plan.gratis { color: #8b97a8; border-color: #2c3b57; }
  nav .plan.pago { color: #2dd4bf; border-color: #2dd4bf66; background: #12332e; }
  .card-form { background: #131926; border: 1px solid #1f2937; border-radius: 16px;
    padding: 22px; max-width: 420px; margin: 0 auto; }
  .card-form h2 { font-size: 18px; margin-bottom: 4px; }
  .card-form p.mut { color: #8b97a8; font-size: 12.5px; margin-bottom: 16px; }
  .ok { background: #0f2a1c; border: 1px solid #1f7c4a; border-radius: 12px; padding: 12px 16px;
    color: #86efac; font-size: 13px; margin-bottom: 16px; }
  table.hist { width: 100%; border-collapse: collapse; font-size: 13px; }
  table.hist th { text-align: left; color: #8b97a8; font-weight: 600; padding: 8px 6px;
    border-bottom: 1px solid #22304a; font-size: 11.5px; text-transform: uppercase; letter-spacing: .5px; }
  table.hist td { padding: 9px 6px; border-bottom: 1px solid #161f2e; color: #cbd5e1; vertical-align: top; }
  .pill { font-size: 10px; font-weight: 700; padding: 1px 7px; border-radius: 999px; border: 1px solid;
    text-transform: uppercase; letter-spacing: .3px; }
  .pill.alto { color: #f87171; border-color: #7c2230; background: #2a1214; }
  .pill.medio { color: #fbbf24; border-color: #7c5e10; background: #1a1207; }
  .pill.bajo { color: #34d399; border-color: #1f7c4a; background: #0f2a1c; }
  .pill.sin { color: #8b97a8; border-color: #2c3b57; }
  .vacio { color: #8b97a8; font-size: 13px; text-align: center; padding: 30px; }
"""


def _plan_badge(usuario) -> str:
    cls = "pago" if usuario.es_pago else "gratis"
    return f'<span class="plan {cls}">{usuario.plan}</span>'


def _nav(usuario) -> str:
    """Barra superior con el estado de sesión."""
    marca = '<a href="/" class="brand">Radar de <span>Cartera</span></a>'
    if usuario is None:
        derecha = ('<div class="links"><a href="/login">Entrar</a>'
                   '<a href="/registro">Crear cuenta</a></div>')
    else:
        derecha = (f'<div class="links"><span class="who">{_e(usuario.email)}</span>'
                   f'{_plan_badge(usuario)}<a href="/historial">Historial</a>'
                   f'<a href="/logout">Salir</a></div>')
    return f"<nav>{marca}{derecha}</nav>"


def _e(t: str) -> str:
    """Escape mínimo para texto que va al HTML."""
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _banda_cls(banda: str) -> str:
    b = (banda or "").lower()
    return b if b in ("alto", "medio", "bajo") else "sin"


def _dropzone(name: str, texto: str, requerido: bool = False) -> str:
    """Zona de arrastrar-y-soltar alrededor de un <input type=file> (JS la anima)."""
    req = " required" if requerido else ""
    return (f'<div class="dz" data-dz>'
            f'<input type="file" name="{name}" accept=".csv"{req}>'
            f'<div class="dz-txt"><span class="dz-ico">⬆</span>{texto} '
            f'o <b>haz clic</b><div class="dz-file"></div></div></div>')


_SCRIPT = """
<script>
(function(){
  document.querySelectorAll('[data-dz]').forEach(function(dz){
    var inp = dz.querySelector('input[type=file]');
    var out = dz.querySelector('.dz-file');
    function show(){
      if (inp.files && inp.files.length){ dz.classList.add('filled'); out.textContent = '✓ ' + inp.files[0].name; }
      else { dz.classList.remove('filled'); out.textContent = ''; }
    }
    inp.addEventListener('change', show);
    ['dragenter','dragover'].forEach(function(ev){
      dz.addEventListener(ev, function(e){ e.preventDefault(); dz.classList.add('over'); }); });
    ['dragleave','drop'].forEach(function(ev){
      dz.addEventListener(ev, function(e){ e.preventDefault(); dz.classList.remove('over'); }); });
    dz.addEventListener('drop', function(e){
      if (e.dataTransfer.files.length){ inp.files = e.dataTransfer.files; show(); } });
  });
  var form = document.querySelector('form'), ov = document.getElementById('ov');
  if (form && ov){ form.addEventListener('submit', function(){ ov.classList.add('on'); }); }
})();
</script>"""

_DISCLAIMER = (
    '<div class="aviso"><b>AVISO — LÉASE PRIMERO.</b> Radar de Cartera es una herramienta de '
    '<b>diagnóstico y educación</b> financiera. <b>NO es consejo de inversión</b>: no recomienda '
    'comprar, vender ni mantener ningún instrumento. Describe el perfil de riesgo de la cartera '
    'que tú ingresas y explica qué tan frágil es cada número. Las decisiones son tuyas.</div>'
)


def _opciones_pack(sel: str | None) -> str:
    out = []
    for pid in packs_disponibles():
        pack = obtener_pack(pid)
        etq = f"{pid} — {pack.nombre}"
        s = " selected" if pid == sel else ""
        out.append(f'<option value="{pid}"{s}>{etq}</option>')
    return "\n".join(out)


def _pagina_form(error: str = "", valores: dict | None = None, usuario=None) -> str:
    v = valores or {}
    err = f'<div class="err"><b>No se pudo analizar:</b> {error}</div>' if error else ""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Radar de Cartera</title><style>{_ESTILO}</style></head><body><div class="wrap">
{_nav(usuario)}
<h1>Radar de <span>Cartera</span></h1>
<div class="sub">Diagnóstico cuantitativo de riesgo en 7 ejes. Sube tu cartera y mira el radar.</div>
{_DISCLAIMER}
{err}
<form method="post" action="/analizar" enctype="multipart/form-data">
  <fieldset>
    <legend>Tu cartera (obligatorio)</legend>
    <label>Archivo CSV de posiciones <span class="hint">— columnas: <code>instrumento, monto[, moneda]</code></span></label>
    {_dropzone("cartera", "Arrastra tu CSV aquí", requerido=True)}
    <div class="row">
      <div>
        <label>Moneda base <span class="hint">(o la del pack)</span></label>
        <input type="text" name="moneda_base" placeholder="CLP" value="{v.get('moneda_base','')}">
      </div>
      <div>
        <label>Tipos de cambio spot <span class="hint">a la base</span></label>
        <input type="text" name="fx" placeholder="USD=950,EUR=1050" value="{v.get('fx','')}">
      </div>
    </div>
  </fieldset>

  <fieldset>
    <legend>Fuente de precios</legend>
    <label>Pack de mercado <span class="hint">— fuente + nota regulatoria + Fase 0</span></label>
    <select name="pack">{_opciones_pack(v.get('pack'))}</select>
    <label>…o sube precios propios (CSV) <span class="hint">— fecha + una columna por instrumento</span></label>
    {_dropzone("precios", "Arrastra el CSV de precios")}
    <div class="row">
      <div><label>Desde <span class="hint">(packs en línea)</span></label>
        <input type="text" name="desde" placeholder="2023-01-01" value="{v.get('desde','')}"></div>
      <div><label>Hasta</label>
        <input type="text" name="hasta" placeholder="2024-12-31" value="{v.get('hasta','')}"></div>
    </div>
    <div class="check"><input type="checkbox" id="comercial" name="comercial" {v.get('comercial','')}>
      <label for="comercial">Uso comercial <span class="hint">(la Fase 0 exigirá licencia comercial)</span></label></div>
  </fieldset>

  <fieldset>
    <legend>Extras (opcional)</legend>
    <label>Factores (CSV) <span class="hint">— para beta / R² de mercado</span></label>
    {_dropzone("factores", "Arrastra el CSV de factores")}
    <label>Series FX (CSV) <span class="hint">— descompone la varianza del 7.º eje</span></label>
    {_dropzone("fx_series", "Arrastra el CSV de series FX")}
    <div class="row">
      <div><label>Confianza VaR/CVaR</label>
        <input type="number" name="confianza" step="0.01" min="0.51" max="0.99" value="{v.get('confianza','0.95')}"></div>
      <div><label>Retiro mensual <span class="hint">(riesgo de secuencia)</span></label>
        <input type="number" name="retiro_mensual" step="1000" min="0" value="{v.get('retiro_mensual','0')}"></div>
    </div>
    <div class="check"><input type="checkbox" id="lab" name="laboratorio" {v.get('laboratorio','')}>
      <label for="lab">Laboratorio (Zona B) <span class="hint">— optimización educativa, no es consejo</span></label></div>
  </fieldset>

  <button class="btn" type="submit">Analizar mi cartera →</button>
</form>
</div>
<div class="overlay" id="ov"><div class="spinner"></div>
  <div class="overlay-txt">Analizando tu cartera…</div></div>
{_SCRIPT}
</body></html>"""


def _pagina_error(titulo: str, mensaje: str, codigo: int, usuario=None) -> Response:
    html = _envoltura(titulo, f'<div class="err"><b>{_e(titulo)}.</b> {_e(mensaje)}</div>'
                              '<p><a href="/">← Volver al formulario</a></p>', usuario)
    return Response(html, status=codigo, mimetype="text/html")


def _envoltura(titulo: str, cuerpo: str, usuario=None) -> str:
    """Documento HTML común (nav + estilo) para las páginas de cuenta."""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{_e(titulo)}</title>
<style>{_ESTILO}</style></head><body><div class="wrap">
{_nav(usuario)}
{cuerpo}
</div></body></html>"""


def _pagina_auth(modo: str, error: str = "", ok: str = "", email: str = "") -> str:
    """modo = 'login' o 'registro'."""
    es_login = modo == "login"
    titulo = "Entrar" if es_login else "Crear cuenta"
    accion = "/login" if es_login else "/registro"
    alt = ('¿No tienes cuenta? <a href="/registro">Crear una</a>' if es_login
           else '¿Ya tienes cuenta? <a href="/login">Entrar</a>')
    err = f'<div class="err">{_e(error)}</div>' if error else ""
    okm = f'<div class="ok">{_e(ok)}</div>' if ok else ""
    sub = ("Guarda tu historial de análisis." if es_login
           else "Con una cuenta guardas el historial de tus diagnósticos.")
    cuerpo = f"""<div class="card-form">
  <h2>{titulo}</h2><p class="mut">{sub}</p>
  {err}{okm}
  <form method="post" action="{accion}">
    <label>Email</label>
    <input type="email" name="email" required value="{_e(email)}" placeholder="tu@correo.cl">
    <label>Clave <span class="hint">(mínimo 8 caracteres)</span></label>
    <input type="password" name="clave" required minlength="8" placeholder="••••••••">
    <button class="btn" type="submit" style="margin-top:14px">{titulo} →</button>
  </form>
  <p class="mut" style="margin-top:14px;text-align:center">{alt}</p>
</div>"""
    return _envoltura(titulo, cuerpo, usuario=None)


def _pagina_historial(usuario, items: list[dict]) -> str:
    if items:
        filas = []
        for it in items:
            fecha = _e(it["creado"].replace("T", " ").replace("+00:00", " UTC"))
            filas.append(
                f'<tr><td>{fecha}</td><td>{_e(it["moneda_base"])}</td>'
                f'<td>{_e(it["titular"])}</td>'
                f'<td><a href="/historial/{it["id"]}">ver →</a></td></tr>')
        cuerpo_tabla = (
            '<table class="hist"><thead><tr><th>Fecha (UTC)</th><th>Base</th>'
            '<th>Diagnóstico</th><th></th></tr></thead><tbody>'
            + "".join(filas) + "</tbody></table>")
    else:
        cuerpo_tabla = ('<div class="vacio">Aún no tienes análisis guardados. '
                        '<a href="/">Analiza tu primera cartera →</a></div>')
    cuerpo = f"<h1>Tu historial</h1><div class='sub'>Los diagnósticos que corriste con la sesión iniciada.</div>{cuerpo_tabla}"
    return _envoltura("Historial", cuerpo, usuario)


def _pagina_analisis(usuario, item: dict) -> str:
    filas = []
    for e in item["resumen"]:
        score = "" if e["score"] is None else f"{e['score']:.0f}/100"
        filas.append(
            f'<tr><td>{e["num"]}. {_e(e["nombre"])}</td>'
            f'<td><span class="pill {_banda_cls(e["banda"])}">{_e(e["banda"])}</span></td>'
            f'<td>{score}</td></tr>')
    ejes = "".join(filas)
    fecha = _e(item["creado"].replace("T", " ").replace("+00:00", " UTC"))
    cuerpo = f"""<h1>Diagnóstico guardado</h1>
<div class="sub">{fecha} · moneda base {_e(item['moneda_base'])}</div>
<div class="pack" style="margin-bottom:14px">{_e(item['titular'])}</div>
<table class="hist"><thead><tr><th>Eje</th><th>Banda</th><th>Score</th></tr></thead>
<tbody>{ejes}</tbody></table>
<p class="mut" style="margin-top:16px"><a href="/historial">← Volver al historial</a></p>"""
    return _envoltura("Diagnóstico guardado", cuerpo, usuario)


def _pagina_upgrade(usuario, ok: str = "") -> str:
    okm = f'<div class="ok">{_e(ok)}</div>' if ok else ""
    if usuario.es_pago:
        cuerpo = (f"<h1>Tu plan</h1>{okm}<div class='card-form'>"
                  "<h2>Plan de pago activo ✓</h2>"
                  "<p class='mut'>Tienes acceso a los packs con datos comerciales cuando se activen.</p>"
                  "<p class='mut'><a href='/'>← Volver</a></p></div>")
    else:
        cuerpo = (f"<h1>Plan de pago</h1>{okm}<div class='card-form'>"
                  "<h2>Sube a plan de pago</h2>"
                  "<p class='mut'>El plan de pago da acceso a los packs con <b>datos de mercado "
                  "comerciales</b> (feed con licencia), cuando se activen. El costo del feed se "
                  "traslada a la suscripción. Los packs de prototipo (sintético, Stooq) siguen "
                  "disponibles en el plan gratis.</p>"
                  "<form method='post' action='/upgrade'>"
                  "<button class='btn' type='submit'>Activar plan de pago (demo)</button></form>"
                  "<p class='mut' style='margin-top:12px'>Demo: activa el plan sin cobro real. La "
                  "integración de pago (Stripe/Webpay) es el siguiente paso.</p>"
                  "<p class='mut'><a href='/'>← Volver</a></p></div>")
    return _envoltura("Plan", cuerpo, usuario)


# ----------------------------------- app -----------------------------------

def crear_app(almacen: Almacen | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
    app.secret_key = os.environ.get("RADAR_SECRET", "dev-inseguro-cambia-RADAR_SECRET")
    app.config["ALMACEN"] = almacen if almacen is not None else Almacen()

    def _db() -> Almacen:
        return app.config["ALMACEN"]

    def _usuario():
        uid = session.get("uid")
        return _db().obtener_usuario(uid) if uid else None

    @app.get("/")
    def inicio() -> str:
        return _pagina_form(usuario=_usuario())

    @app.get("/salud")
    def salud():
        # Endpoint liviano para health checks del orquestador (Docker/K8s/PaaS).
        return {"estado": "ok", "packs": packs_disponibles()}

    # ------------------------------- cuentas -------------------------------

    @app.route("/registro", methods=["GET", "POST"])
    def registro():
        if request.method == "GET":
            return _pagina_auth("registro")
        email = request.form.get("email", "")
        clave = request.form.get("clave", "")
        try:
            usuario = _db().crear_usuario(email, clave)
        except ErrorAlmacen as e:
            return Response(_pagina_auth("registro", error=str(e), email=email),
                            status=400, mimetype="text/html")
        session["uid"] = usuario.id
        return redirect(url_for("inicio"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return _pagina_auth("login")
        email = request.form.get("email", "")
        clave = request.form.get("clave", "")
        usuario = _db().verificar_credenciales(email, clave)
        if usuario is None:
            return Response(_pagina_auth("login", error="Email o clave incorrectos.", email=email),
                            status=401, mimetype="text/html")
        session["uid"] = usuario.id
        return redirect(url_for("inicio"))

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        session.pop("uid", None)
        return redirect(url_for("inicio"))

    @app.get("/historial")
    def historial():
        usuario = _usuario()
        if usuario is None:
            return redirect(url_for("login"))
        return _pagina_historial(usuario, _db().listar_analisis(usuario.id))

    @app.get("/historial/<int:aid>")
    def historial_item(aid: int):
        usuario = _usuario()
        if usuario is None:
            return redirect(url_for("login"))
        item = _db().obtener_analisis(aid, usuario.id)
        if item is None:
            return _pagina_error("No encontrado", "Ese análisis no existe o no es tuyo.", 404, usuario)
        return _pagina_analisis(usuario, item)

    @app.route("/upgrade", methods=["GET", "POST"])
    def upgrade():
        usuario = _usuario()
        if usuario is None:
            return redirect(url_for("login"))
        if request.method == "POST":
            _db().actualizar_plan(usuario.id, "pago")   # DEMO: sin cobro real
            usuario = _db().obtener_usuario(usuario.id)
            return _pagina_upgrade(usuario, ok="Plan de pago activado (demo).")
        return _pagina_upgrade(usuario)

    # ------------------------------- análisis -------------------------------

    @app.post("/analizar")
    def procesar():
        f = request.form
        usuario = _usuario()
        pack_id = (f.get("pack") or "").strip() or None

        # Gate de suscripción (distinto de Fase 0): packs premium exigen plan de pago.
        if pack_id:
            try:
                pack = obtener_pack(pack_id)
            except KeyError:
                pack = None
            if pack is not None and pack.requiere_plan == "pago" and not (usuario and usuario.es_pago):
                return _pagina_error(
                    "Plan de pago requerido",
                    f"El pack '{pack_id}' usa datos comerciales y requiere plan de pago. "
                    "Actívalo en /upgrade.", 402, usuario)

        params = ParametrosAnalisis(
            cartera=_buffer(request.files.get("cartera")),
            moneda_base=(f.get("moneda_base") or "").strip() or None,
            pack_id=pack_id,
            desde=(f.get("desde") or "").strip() or None,
            hasta=(f.get("hasta") or "").strip() or None,
            comercial=bool(f.get("comercial")),
            precios=_buffer(request.files.get("precios")),
            factores=_buffer(request.files.get("factores")),
            fx_series=_buffer(request.files.get("fx_series")),
            confianza=_a_float(f.get("confianza"), 0.95),
            retiro_mensual=_a_float(f.get("retiro_mensual"), 0.0),
            laboratorio=bool(f.get("laboratorio")),
            usar_llm=False,   # la web no expone el LLM por defecto
        )
        try:
            params.fx = parse_fx(f.get("fx"))
            if params.cartera is None:
                raise ErrorParametros("Falta el archivo de cartera (CSV con instrumento y monto).")
            res = analizar(params)
        except Fase0NoSuperada as e:
            return _pagina_error("Fase 0 no superada (bloqueante)", str(e), 403, usuario)
        except ErrorParametros as e:
            return _pagina_error("Datos inválidos", str(e), 400, usuario)

        # Si hay sesión, guarda un resumen compacto del diagnóstico en el historial.
        if usuario is not None:
            try:
                _db().guardar_analisis(usuario.id, res.moneda_base,
                                       res.narrativa.titular, _resumen_ejes(res))
            except Exception:  # el historial es secundario: nunca rompe el análisis
                pass

        encabezado = None
        if res.pack is not None:
            encabezado = encabezado_pack(res.pack).replace("\n", "<br>")
        html = informe_html(
            res.moneda_base, series=res.series, narrativa=res.narrativa,
            laboratorio=res.laboratorio, encabezado_pack=encabezado, avisos=res.avisos,
            boton_descarga=True, **res.dims,
        )
        return Response(html, mimetype="text/html")

    return app


def _a_float(texto, defecto: float) -> float:
    try:
        return float(texto)
    except (TypeError, ValueError):
        return defecto


def main() -> None:
    import os
    puerto = int(os.environ.get("PORT", "8000"))
    crear_app().run(host="127.0.0.1", port=puerto, debug=False)


if __name__ == "__main__":
    main()
