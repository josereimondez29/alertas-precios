import sqlite3

from src.db import BD
from src.reglas import Alerta


def test_migracion_idempotente(tmp_path):
    ruta = tmp_path / "precios.db"
    BD(ruta).cerrar()
    bd = BD(ruta)
    bd.cerrar()
    con = sqlite3.connect(ruta)
    tablas = {fila[0] for fila in con.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    con.close()
    assert {"productos", "precios", "alertas"} <= tablas


def test_cooldown_no_repite_la_misma_alerta(tmp_path):
    bd = BD(tmp_path / "precios.db")
    bd.upsert_producto("p1", "Producto")
    bd.registrar_alerta(Alerta("p1", "Producto", "caida_fuerte", "alta",
                               "cae 30%", 70.0, "2026-12-11T10:00:00+00:00"))
    assert bd.en_cooldown("p1", "caida_fuerte", 12, "2026-12-11T12:00:00+00:00") is True
    assert bd.en_cooldown("p1", "caida_fuerte", 1, "2026-12-11T12:00:00+00:00") is False
    assert bd.en_cooldown("p1", "otra_regla", 12, "2026-12-11T12:00:00+00:00") is False
    bd.cerrar()
