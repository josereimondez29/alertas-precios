"""Selectores CSS mínimos sobre html.parser: tag, #id, .clase, [attr=valor],
descendencia por espacios y el pseudo-selector @json para JSON embebido.

shortcut: sin combinadores >, +, ~ ni comas, y sin valores con espacios;
suficiente para fichas y listados simples. Si un sitio los exige, se amplía.
"""
import json
import re
from html.parser import HTMLParser

_VACIAS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "source", "track", "wbr",
}
_TOKEN = re.compile(r"([.#])([\w-]+)|\[([\w-]+)(?:=([^\]]*))?\]")
_ETIQUETA = re.compile(r"^[\w-]*")
_RUTA = re.compile(r"([^.\[\]]+)|\[(\d+)\]")


class Nodo:
    __slots__ = ("tag", "attrs", "hijos", "padre", "partes")

    def __init__(self, tag, attrs=None, padre=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.hijos = []
        self.padre = padre
        self.partes = []

    def texto(self):
        return "".join(self.partes) + "".join(h.texto() for h in self.hijos)


class _Constructor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = Nodo("#documento")
        self.actual = self.raiz

    def handle_starttag(self, tag, attrs):
        nodo = Nodo(tag, attrs, self.actual)
        self.actual.hijos.append(nodo)
        if tag not in _VACIAS:
            self.actual = nodo

    def handle_startendtag(self, tag, attrs):
        self.actual.hijos.append(Nodo(tag, attrs, self.actual))

    def handle_endtag(self, tag):
        nodo = self.actual
        while nodo is not self.raiz and nodo.tag != tag:
            nodo = nodo.padre
        if nodo is not self.raiz:
            self.actual = nodo.padre

    def handle_data(self, data):
        self.actual.partes.append(data)


def parsear(html):
    constructor = _Constructor()
    constructor.feed(html)
    constructor.close()
    return constructor.raiz


def descendientes(nodo):
    for hijo in nodo.hijos:
        yield hijo
        yield from descendientes(hijo)


def _compuesto(texto):
    etiqueta = _ETIQUETA.match(texto).group(0).lower()
    ident, clases, atributos = "", set(), []
    for tipo, nombre, attr, valor in _TOKEN.findall(texto[len(etiqueta):]):
        if tipo == "#":
            ident = nombre
        elif tipo == ".":
            clases.add(nombre)
        else:
            atributos.append((attr, valor or None))
    return etiqueta, ident, clases, atributos


def _coincide(nodo, compuesto):
    etiqueta, ident, clases, atributos = compuesto
    if etiqueta and nodo.tag != etiqueta:
        return False
    if ident and nodo.attrs.get("id") != ident:
        return False
    if clases and not clases <= set(nodo.attrs.get("class", "").split()):
        return False
    for clave, valor in atributos:
        if valor is None:
            if clave not in nodo.attrs:
                return False
        elif nodo.attrs.get(clave) != valor:
            return False
    return True


def buscar(raiz, selector):
    """Nodos que casan con 'a b c' (descendencia), en orden de documento."""
    partes = [_compuesto(p) for p in selector.split()]
    if not partes:
        return []

    def recorrer(nodo, nivel):
        for hijo in descendientes(nodo):
            if _coincide(hijo, partes[nivel]):
                if nivel == len(partes) - 1:
                    yield hijo
                else:
                    yield from recorrer(hijo, nivel + 1)

    return list(recorrer(raiz, 0))


def ruta_json(datos, ruta):
    """'productos[0].precio' -> valor; admite índices y claves anidadas."""
    actual = datos
    for clave, indice in _RUTA.findall(ruta):
        actual = actual[int(indice)] if indice else actual[clave]
    return actual


def extraer(raiz, selector):
    """Texto de los nodos que casan, o el valor JSON de '<selector>@json <ruta>'."""
    if "@json" not in selector:
        return [re.sub(r"\s+", " ", nodo.texto()).strip() for nodo in buscar(raiz, selector)]
    base, _, ruta = selector.partition("@json")
    nodos = buscar(raiz, base.strip()) if base.strip() else [raiz]
    if not nodos:
        return []
    datos = json.loads(nodos[0].texto())
    ruta = ruta.strip()
    return [ruta_json(datos, ruta)] if ruta else [datos]
