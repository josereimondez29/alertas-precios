import csv

from src import notificar
from src.reglas import Alerta


def alerta(regla="caida_fuerte", precio=70.0):
    return Alerta("p1", "Cafetera, con coma", regla, "alta",
                  "cae 30.0% (100.00 -> 70.00)", precio, "2026-12-11T12:00:00+00:00")


def test_archivo_escribe_csv_valido(tmp_path):
    canal = notificar.Archivo(str(tmp_path))
    canal.enviar([alerta()])
    canal.enviar([alerta("objetivo", 69.0)])

    with open(tmp_path / "alerts.csv", newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    assert len(filas) == 2
    assert filas[0]["producto"] == "Cafetera, con coma"
    assert filas[1]["regla"] == "objetivo"
    assert (tmp_path / "alerts.log").read_text(encoding="utf-8").count("\n") == 2


def test_telegram_sin_configuracion_avisa_una_vez(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    notificar._avisados.clear()

    canales = notificar.construir({"telegram": True}, str(tmp_path))
    notificar.construir({"telegram": True}, str(tmp_path))

    assert [canal.nombre for canal in canales] == ["archivo"]
    salida = capsys.readouterr().out
    assert salida.count("telegram omitido") == 1
