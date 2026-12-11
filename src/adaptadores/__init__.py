"""Registro de adaptadores: todos exponen obtener(url) -> list[Oferta]."""
from .csv import AdaptadorCSV
from .html import AdaptadorHTML
from .json_api import AdaptadorJSON

ADAPTADORES = {"html": AdaptadorHTML, "json_api": AdaptadorJSON, "csv": AdaptadorCSV}


def crear(fuente, selectores=None):
    try:
        clase = ADAPTADORES[fuente]
    except KeyError:
        raise ValueError(f"fuente desconocida: {fuente!r}") from None
    return clase(selectores)
