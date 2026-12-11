"""Reglas de alerta: se declaran en config.json y se evalúan contra el histórico."""
from collections import namedtuple
from dataclasses import dataclass

Registro = namedtuple("Registro", "precio disponible")


@dataclass
class Alerta:
    producto_id: str
    producto: str
    regla: str
    severidad: str
    mensaje: str
    precio: float
    ts: str


def _caida_pct(regla, pid, nombre, actual, previo, minimo, ahora):
    if not previo or previo.precio <= 0:
        return None
    pct = (previo.precio - actual.precio) / previo.precio * 100
    if pct <= regla["umbral"]:
        return None
    return _alerta(regla, pid, nombre, actual, ahora,
                   f"cae {pct:.1f}% ({previo.precio:.2f} -> {actual.precio:.2f})")


def _subida_pct(regla, pid, nombre, actual, previo, minimo, ahora):
    if not previo or previo.precio <= 0:
        return None
    pct = (actual.precio - previo.precio) / previo.precio * 100
    if pct <= regla["umbral"]:
        return None
    return _alerta(regla, pid, nombre, actual, ahora,
                   f"sube {pct:.1f}% ({previo.precio:.2f} -> {actual.precio:.2f})")


def _objetivo(regla, pid, nombre, actual, previo, minimo, ahora):
    if actual.precio > regla["valor"]:
        return None
    return _alerta(regla, pid, nombre, actual, ahora,
                   f"precio {actual.precio:.2f} <= objetivo {regla['valor']:.2f}")


def _vuelta_stock(regla, pid, nombre, actual, previo, minimo, ahora):
    if not previo or previo.disponible or not actual.disponible:
        return None
    return _alerta(regla, pid, nombre, actual, ahora,
                   f"vuelve a estar disponible a {actual.precio:.2f}")


def _minimo_historico(regla, pid, nombre, actual, previo, minimo, ahora):
    if minimo is None or actual.precio >= minimo:
        return None
    return _alerta(regla, pid, nombre, actual, ahora,
                   f"nuevo mínimo: {actual.precio:.2f} (antes {minimo:.2f})")


def _alerta(regla, pid, nombre, actual, ahora, mensaje):
    return Alerta(
        producto_id=pid,
        producto=nombre,
        regla=regla.get("nombre") or regla["tipo"],
        severidad=regla.get("severidad", "media"),
        mensaje=mensaje,
        precio=actual.precio,
        ts=ahora,
    )


TIPOS = {
    "caida_pct": _caida_pct,
    "subida_pct": _subida_pct,
    "objetivo": _objetivo,
    "vuelta_stock": _vuelta_stock,
    "minimo_historico": _minimo_historico,
}


def evaluar(config_reglas, producto_id, nombre, actual, previo, minimo, ahora):
    """Devuelve las alertas que disparan las reglas aplicables al producto."""
    disparadas = []
    for regla in config_reglas:
        if regla.get("producto") and regla["producto"] != producto_id:
            continue
        funcion = TIPOS.get(regla.get("tipo"))
        if not funcion:
            continue
        alerta = funcion(regla, producto_id, nombre, actual, previo, minimo, ahora)
        if alerta:
            disparadas.append(alerta)
    return disparadas
