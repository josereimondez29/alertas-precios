"""Adaptador de páginas HTML con los selectores propios de src.selectores."""
from ..comun import a_bool, a_precio, descargar
from ..modelos import Oferta
from ..selectores import extraer, parsear


class AdaptadorHTML:
    def __init__(self, selectores=None, **ignorado):
        self.selectores = selectores or {}

    def _campo(self, documento, clave, defecto=None):
        selector = self.selectores.get(clave)
        if not selector:
            return defecto
        valores = extraer(documento, selector)
        return valores[0] if valores else defecto

    def obtener(self, url):
        documento = parsear(descargar(url))
        nombre = self._campo(documento, "nombre") or url
        return [Oferta(
            nombre=nombre,
            precio=a_precio(self._campo(documento, "precio")),
            moneda=self._campo(documento, "moneda", "USD"),
            disponible=a_bool(self._campo(documento, "disponible")),
            url=url,
            id=self._campo(documento, "id", "") or "",
        )]
