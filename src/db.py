"""SQLite: productos, histórico de precios y alertas. Migraciones idempotentes."""
import csv
import os
import sqlite3
from datetime import datetime, timedelta, timezone

from .comun import a_bool, ahora_iso

MIGRACIONES = (
    """CREATE TABLE IF NOT EXISTS productos (
        id TEXT PRIMARY KEY,
        nombre TEXT NOT NULL,
        url TEXT,
        moneda TEXT,
        fuente TEXT,
        creado_ts TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS precios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        producto_id TEXT NOT NULL REFERENCES productos(id),
        precio REAL NOT NULL,
        disponible INTEGER NOT NULL,
        ts TEXT NOT NULL
    )""",
    """CREATE INDEX IF NOT EXISTS idx_precios_producto_ts
        ON precios(producto_id, ts)""",
    """CREATE TABLE IF NOT EXISTS alertas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        producto_id TEXT NOT NULL REFERENCES productos(id),
        regla TEXT NOT NULL,
        severidad TEXT NOT NULL,
        mensaje TEXT NOT NULL,
        precio REAL NOT NULL,
        ts TEXT NOT NULL
    )""",
    """CREATE INDEX IF NOT EXISTS idx_alertas_producto_regla_ts
        ON alertas(producto_id, regla, ts)""",
)


class BD:
    def __init__(self, ruta):
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        self.ruta = ruta
        self.con = sqlite3.connect(ruta)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self._migrar()

    def _migrar(self):
        for sentencia in MIGRACIONES:
            self.con.execute(sentencia)
        self.con.commit()

    def cerrar(self):
        self.con.close()

    def upsert_producto(self, pid, nombre, url="", moneda="USD", fuente=""):
        self.con.execute(
            """INSERT INTO productos (id, nombre, url, moneda, fuente, creado_ts)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                   nombre = excluded.nombre, url = excluded.url,
                   moneda = excluded.moneda, fuente = excluded.fuente""",
            (pid, nombre, url or "", moneda or "USD", fuente or "", ahora_iso()),
        )
        self.con.commit()

    def registrar_precio(self, producto_id, precio, disponible, ts=None):
        self.con.execute(
            "INSERT INTO precios (producto_id, precio, disponible, ts) VALUES (?, ?, ?, ?)",
            (producto_id, float(precio), int(bool(disponible)), ts or ahora_iso()),
        )
        self.con.commit()

    def ultimo_precio(self, producto_id):
        fila = self.con.execute(
            """SELECT precio, disponible, ts FROM precios
               WHERE producto_id = ? ORDER BY ts DESC, id DESC LIMIT 1""",
            (producto_id,),
        ).fetchone()
        return dict(fila) if fila else None

    def minimo_precio(self, producto_id):
        fila = self.con.execute(
            "SELECT MIN(precio) AS minimo FROM precios WHERE producto_id = ?",
            (producto_id,),
        ).fetchone()
        return fila["minimo"]

    def en_cooldown(self, producto_id, regla, horas, ahora=None):
        desde = (datetime.fromisoformat(ahora or ahora_iso())
                 - timedelta(hours=horas)).isoformat(timespec="seconds")
        fila = self.con.execute(
            """SELECT 1 FROM alertas
               WHERE producto_id = ? AND regla = ? AND ts >= ? LIMIT 1""",
            (producto_id, regla, desde),
        ).fetchone()
        return fila is not None

    def registrar_alerta(self, alerta):
        self.con.execute(
            """INSERT INTO alertas (producto_id, regla, severidad, mensaje, precio, ts)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (alerta.producto_id, alerta.regla, alerta.severidad,
             alerta.mensaje, alerta.precio, alerta.ts),
        )
        self.con.commit()

    def contar(self, tabla):
        return self.con.execute(f"SELECT COUNT(*) AS n FROM {tabla}").fetchone()["n"]


def sembrar_historial(bd, ruta_csv, productos_por_nombre):
    """Carga filas producto,precio,moneda,disponible,fecha como histórico previo."""
    sembrados = 0
    with open(ruta_csv, newline="", encoding="utf-8") as archivo:
        for fila in csv.DictReader(archivo):
            config = productos_por_nombre.get(fila["producto"])
            if not config:
                continue
            bd.upsert_producto(config["id"], config.get("nombre") or fila["producto"],
                               config.get("url", ""), config.get("moneda", "USD"),
                               config.get("fuente", ""))
            bd.registrar_precio(
                config["id"],
                float(fila["precio"]),
                a_bool(fila.get("disponible", "1")),
                ts=f"{fila['fecha']}T12:00:00+00:00",
            )
            sembrados += 1
    return sembrados
