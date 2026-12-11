from pathlib import Path

from src.adaptadores import AdaptadorCSV, AdaptadorHTML, AdaptadorJSON

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_html_fixture():
    adaptador = AdaptadorHTML({
        "nombre": "#nombre",
        "precio": "#producto .precio",
        "moneda": ".moneda",
        "disponible": ".stock",
    })
    ofertas = adaptador.obtener(str(FIXTURES / "producto.html"))
    assert len(ofertas) == 1
    oferta = ofertas[0]
    assert oferta.nombre == "Cafetera XYZ 1.5L"
    assert oferta.precio == 89.90
    assert oferta.moneda == "EUR"
    assert oferta.disponible is True


def test_json_api_fixture():
    adaptador = AdaptadorJSON({
        "base": "productos[0]",
        "id": "sku",
        "nombre": "nombre",
        "precio": "precio",
        "moneda": "moneda",
        "disponible": "disponible",
    })
    oferta = adaptador.obtener(str(FIXTURES / "api.json"))[0]
    assert oferta.id == "monitor-27"
    assert oferta.precio == 199.0
    assert oferta.disponible is True


def test_csv_fixture():
    oferta = AdaptadorCSV({}).obtener(str(FIXTURES / "ofertas.csv"))[0]
    assert oferta.nombre == "Teclado Mecánico"
    assert oferta.precio == 44.90
    assert oferta.id == "teclado-mecanico"
