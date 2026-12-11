"""Adaptador JSON con rutas tipo 'productos[0].precio'."""
import json

from ..comun import a_bool, a_precio, descargar
from ..modelos import Oferta
from ..selectores import ruta_json


class AdaptadorJSON:
    def __init__(self, selectores=None, **ignorado):
        self.selectores = selectores or {}

    def obtener(self, url):
        datos = json.loads(descargar(url))
        base = self.selectores.get("base")
        filas = ruta_json(datos, base) if base else [datos]
        if isinstance(filas, dict):
            filas = [filas]
        ofertas = []
        for fila in filas:
            ofertas.append(Oferta(
                nombre=str(ruta_json(fila, self.selectores["nombre"])),
                precio=a_precio(ruta_json(fila, self.selectores["precio"])),
                moneda=str(ruta_json(fila, self.selectores["moneda"]))
                if self.selectores.get("moneda") else "USD",
                disponible=a_bool(ruta_json(fila, self.selectores["disponible"]))
                if self.selectores.get("disponible") else True,
                url=str(ruta_json(fila, self.selectores["url"]))
                if self.selectores.get("url") else url,
                id=str(ruta_json(fila, self.selectores["id"]))
                if self.selectores.get("id") else "",
            ))
        return ofertas
