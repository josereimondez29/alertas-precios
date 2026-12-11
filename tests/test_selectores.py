from src.selectores import buscar, extraer, parsear, ruta_json

HTML = """
<div id="lista" class="grid">
  <article class="item destacado" data-sku="A1">
    <span class="nombre">Uno</span><span class="precio">10,50 €</span>
  </article>
  <article class="item">
    <span class="nombre">Dos</span><span class="precio">20 €</span>
  </article>
</div>
<script type="application/json" id="json-precios">
  {"ofertas": [{"precio": 12.5}, {"precio": 13}], "tienda": "demo"}
</script>
"""


def documento():
    return parsear(HTML)


def test_selector_por_id():
    nodos = buscar(documento(), "#lista")
    assert len(nodos) == 1
    assert nodos[0].attrs["class"] == "grid"


def test_selector_por_clase():
    assert len(buscar(documento(), ".item")) == 2
    assert len(buscar(documento(), ".item.destacado")) == 1


def test_selector_por_atributo():
    nodos = buscar(documento(), "article[data-sku=A1]")
    assert len(nodos) == 1
    assert "Uno" in nodos[0].texto()


def test_selector_anidado():
    valores = extraer(documento(), "#lista .item .precio")
    assert valores == ["10,50 €", "20 €"]


def test_json_embebido_con_indice():
    valor = extraer(documento(), "script#json-precios@json ofertas[1].precio")
    assert valor == [13]


def test_ruta_json_claves_e_indices():
    datos = {"a": {"b": [{"precio": 5}, {"precio": 7}]}}
    assert ruta_json(datos, "a.b[1].precio") == 7
