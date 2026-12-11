"""Utilidades compartidas: descarga, normalización de precios y booleanos."""
import re
import urllib.request
from datetime import datetime, timezone

AGENTE = "alertas-precios/1.0"


def ahora_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def descargar(url, timeout=15):
    """Devuelve el texto de una URL http(s) o de una ruta local."""
    if "://" in url:
        peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
            crudo = respuesta.read()
            codificacion = respuesta.headers.get_content_charset() or "utf-8"
    else:
        with open(url, "rb") as archivo:
            crudo = archivo.read()
        codificacion = "utf-8"
    return crudo.decode(codificacion, "replace")


def a_precio(valor):
    """'89,90 €' -> 89.9; '1.299,00' -> 1299.0; 199 -> 199.0."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor)
    if valor is None:
        raise ValueError("precio vacío")
    limpio = re.sub(r"[^\d,.\-]", "", str(valor))
    if not limpio:
        raise ValueError(f"precio no numérico: {valor!r}")
    if "," in limpio and "." in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    elif "," in limpio:
        limpio = limpio.replace(",", ".")
    return float(limpio)


def a_bool(valor, defecto=True):
    if valor is None:
        return defecto
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return valor > 0
    return str(valor).strip().lower() not in {
        "0", "no", "false", "agotado", "sin stock", "out of stock", "n/a",
    }
