from src.reglas import Registro, evaluar

AHORA = "2026-12-11T12:00:00+00:00"


def disparar(tipo, actual, previo=None, minimo=None, **extra):
    regla = {"nombre": tipo, "tipo": tipo, "severidad": "alta"}
    regla.update(extra)
    return evaluar([regla], "p1", "Producto", Registro(*actual),
                   Registro(*previo) if previo else None, minimo, AHORA)


def test_caida_pct_dispara_por_encima_del_umbral():
    alertas = disparar("caida_pct", (79.0, True), (100.0, True), umbral=20)
    assert len(alertas) == 1
    assert alertas[0].mensaje.startswith("cae 21.0%")


def test_caida_pct_justo_en_el_umbral_no_dispara():
    assert disparar("caida_pct", (80.0, True), (100.0, True), umbral=20) == []


def test_subida_pct_umbral_exacto_no_dispara():
    assert disparar("subida_pct", (110.0, True), (100.0, True), umbral=10) == []
    assert len(disparar("subida_pct", (110.01, True), (100.0, True), umbral=10)) == 1


def test_objetivo_incluye_el_valor():
    assert len(disparar("objetivo", (95.0, True), valor=95)) == 1
    assert disparar("objetivo", (95.01, True), valor=95) == []


def test_vuelta_stock_solo_de_agotado_a_disponible():
    assert len(disparar("vuelta_stock", (10.0, True), (10.0, False))) == 1
    assert disparar("vuelta_stock", (10.0, True), (10.0, True)) == []
    assert disparar("vuelta_stock", (10.0, True), None) == []


def test_minimo_historico_estricto():
    assert len(disparar("minimo_historico", (49.99, True), (54.0, True), minimo=50.0)) == 1
    assert disparar("minimo_historico", (50.0, True), (54.0, True), minimo=50.0) == []


def test_regla_filtrada_por_producto():
    regla = {"nombre": "x", "tipo": "objetivo", "valor": 100, "producto": "otro"}
    assert evaluar([regla], "p1", "Producto", Registro(10.0, True), None, None, AHORA) == []
