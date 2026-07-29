"""Persistencia: cuentas de usuario e historial de análisis (SQLite, stdlib).

Diseño para el producto de pago:
- `usuarios`: email + hash de clave (nunca en claro) + plan (gratis / pago).
- `analisis`: por usuario, un resumen COMPACTO de cada corrida (las 7 bandas +
  el titular de la narrativa + la moneda base). No guardamos la cartera del
  usuario ni sus montos —solo el diagnóstico resumido— para minimizar el dato
  sensible que se retiene.

SQLite y una conexión por operación: seguro entre hilos (gunicorn usa hilos) y
suficiente para el tráfico de un MVP retail. La ruta del archivo viene de la env
`RADAR_DB` (o se pasa explícita, p. ej. en los tests).
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

PLANES = ("gratis", "pago")


class ErrorAlmacen(Exception):
    """Problema de persistencia (email duplicado, plan inválido, etc.)."""


@dataclass(frozen=True)
class Usuario:
    id: int
    email: str
    plan: str

    @property
    def es_pago(self) -> bool:
        return self.plan == "pago"


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Almacen:
    """Fachada de persistencia. Abre una conexión por método (thread-safe)."""

    def __init__(self, ruta: str | None = None) -> None:
        self.ruta = ruta or os.environ.get("RADAR_DB", "radar.db")
        self._init()

    def _con(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.ruta)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def _init(self) -> None:
        with self._con() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS usuarios (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    email      TEXT UNIQUE NOT NULL,
                    clave_hash TEXT NOT NULL,
                    plan       TEXT NOT NULL DEFAULT 'gratis',
                    creado     TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS analisis (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario_id  INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                    creado      TEXT NOT NULL,
                    moneda_base TEXT NOT NULL,
                    titular     TEXT NOT NULL,
                    resumen     TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_analisis_usuario ON analisis(usuario_id, creado);
                """
            )

    # ------------------------------- usuarios -------------------------------

    def crear_usuario(self, email: str, clave: str, plan: str = "gratis") -> Usuario:
        email = (email or "").strip().lower()
        if "@" not in email or len(email) < 5:
            raise ErrorAlmacen("Email inválido.")
        if len(clave or "") < 8:
            raise ErrorAlmacen("La clave debe tener al menos 8 caracteres.")
        if plan not in PLANES:
            raise ErrorAlmacen(f"Plan inválido: {plan}.")
        try:
            with self._con() as con:
                cur = con.execute(
                    "INSERT INTO usuarios (email, clave_hash, plan, creado) VALUES (?,?,?,?)",
                    (email, generate_password_hash(clave), plan, _ahora()),
                )
                return Usuario(id=int(cur.lastrowid), email=email, plan=plan)
        except sqlite3.IntegrityError as e:
            raise ErrorAlmacen("Ese email ya está registrado.") from e

    def verificar_credenciales(self, email: str, clave: str) -> Usuario | None:
        email = (email or "").strip().lower()
        with self._con() as con:
            fila = con.execute(
                "SELECT id, email, clave_hash, plan FROM usuarios WHERE email = ?", (email,)
            ).fetchone()
        if fila is None or not check_password_hash(fila["clave_hash"], clave or ""):
            return None
        return Usuario(id=fila["id"], email=fila["email"], plan=fila["plan"])

    def obtener_usuario(self, usuario_id: int) -> Usuario | None:
        with self._con() as con:
            fila = con.execute(
                "SELECT id, email, plan FROM usuarios WHERE id = ?", (usuario_id,)
            ).fetchone()
        return Usuario(id=fila["id"], email=fila["email"], plan=fila["plan"]) if fila else None

    def actualizar_plan(self, usuario_id: int, plan: str) -> None:
        if plan not in PLANES:
            raise ErrorAlmacen(f"Plan inválido: {plan}.")
        with self._con() as con:
            con.execute("UPDATE usuarios SET plan = ? WHERE id = ?", (plan, usuario_id))

    # ------------------------------- análisis -------------------------------

    def guardar_analisis(self, usuario_id: int, moneda_base: str, titular: str,
                         resumen: list[dict]) -> int:
        with self._con() as con:
            cur = con.execute(
                "INSERT INTO analisis (usuario_id, creado, moneda_base, titular, resumen) "
                "VALUES (?,?,?,?,?)",
                (usuario_id, _ahora(), moneda_base, titular, json.dumps(resumen, ensure_ascii=False)),
            )
            return int(cur.lastrowid)

    def listar_analisis(self, usuario_id: int, limite: int = 50) -> list[dict]:
        with self._con() as con:
            filas = con.execute(
                "SELECT id, creado, moneda_base, titular FROM analisis "
                "WHERE usuario_id = ? ORDER BY creado DESC, id DESC LIMIT ?",
                (usuario_id, limite),
            ).fetchall()
        return [dict(f) for f in filas]

    def obtener_analisis(self, analisis_id: int, usuario_id: int) -> dict | None:
        with self._con() as con:
            fila = con.execute(
                "SELECT id, creado, moneda_base, titular, resumen FROM analisis "
                "WHERE id = ? AND usuario_id = ?",
                (analisis_id, usuario_id),
            ).fetchone()
        if fila is None:
            return None
        d = dict(fila)
        d["resumen"] = json.loads(d["resumen"])
        return d
