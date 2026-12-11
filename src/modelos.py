"""Modelo de dominio compartido por adaptadores, reglas y notificadores."""
from dataclasses import dataclass


@dataclass
class Oferta:
    nombre: str
    precio: float
    moneda: str = "USD"
    disponible: bool = True
    url: str = ""
    id: str = ""
