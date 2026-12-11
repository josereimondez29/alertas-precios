"""Adaptador de hojas CSV: una fila por oferta."""
import csv
import io

from ..comun import a_bool, a_precio, descargar
from ..modelos import Oferta

CAMPOS = ("id", "nombre", "precio", "moneda", "disponible", "url")


class AdaptadorCSV:
    def __init__(self, selectores=None, **ignorado):
        self.selectores = selectores or {}

    def obtener(self, url):
        mapa = {campo: self.selectores.get(campo, campo) for campo in CAMPOS}
        ofertas = []
        for fila in csv.DictReader(io.StringIO(descargar(url))):
            ofertas.append(Oferta(
                nombre=(fila.get(mapa["nombre"]) or "").strip(),
                precio=a_precio(fila.get(mapa["precio"])),
                moneda=(fila.get(mapa["moneda"]) or "USD").strip(),
                disponible=a_bool(fila.get(mapa["disponible"])),
                url=(fila.get(mapa["url"]) or url).strip(),
                id=(fila.get(mapa["id"]) or "").strip(),
            ))
        return ofertas
