import json
import os
from pathlib import Path

from src.db import BD
from src.main import main

RAIZ = Path(__file__).resolve().parents[1]


def preparar(tmp_path, monkeypatch):
    monkeypatch.delenv("ALERTAS_BASE_URL", raising=False)
    config = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    config["db"] = str(tmp_path / "precios.db")
    config["historial"] = str(RAIZ / "fixtures" / "historial.csv")
    config["notificar"]["archivo"] = str(tmp_path / "datos")
    for producto in config["productos"]:
        producto["url"] = str(RAIZ / producto["url"])
    ruta = tmp_path / "config.json"
    ruta.write_text(json.dumps(config), encoding="utf-8")
    return ruta, config


def test_dry_run_no_escribe_en_la_base(tmp_path, monkeypatch, capsys):
    ruta, config = preparar(tmp_path, monkeypatch)
    codigo = main(["--una-vez", "--seed", "--dry-run", "--config", str(ruta)])
    assert codigo == 0
    assert not os.path.exists(config["db"])
    assert "alertas nuevas" in capsys.readouterr().out


def test_corrida_completa_dispara_alertas(tmp_path, monkeypatch):
    ruta, config = preparar(tmp_path, monkeypatch)
    codigo = main(["--una-vez", "--seed", "--config", str(ruta), "--sin-notificar"])
    assert codigo == 0

    bd = BD(config["db"])
    alertas = bd.contar("alertas")
    precios = bd.contar("precios")
    bd.cerrar()

    assert alertas >= 3
    assert precios == 120 + 4  # 30 días x 4 productos + la medición de hoy
    assert os.path.exists(Path(config["notificar"]["archivo"]) / "alerts.csv")
