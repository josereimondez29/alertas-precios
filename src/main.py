"""Ejecutor: una pasada (cron) o bucle con intervalo; seed, dry-run y notificación."""
import argparse
import json
import os
import random
import shutil
import sys
import tempfile
import time
from urllib.parse import urljoin

from .adaptadores import crear
from .comun import ahora_iso
from .db import BD, sembrar_historial
from .notificar import construir
from .reglas import Registro, evaluar


def cargar_config(ruta):
    with open(ruta, encoding="utf-8") as archivo:
        return json.load(archivo)


def resolver_url(config, url):
    base = os.environ.get("ALERTAS_BASE_URL") or config.get("base_url")
    return urljoin(base, url) if base and "://" not in url else url


def procesar(config, bd, salida=print):
    """Mide todos los productos, guarda precios y devuelve (nuevas, cooldown, errores)."""
    nuevas, en_cooldown, errores = [], 0, 0
    horas = float(config.get("cooldown_horas", 12))
    for producto in config.get("productos", []):
        try:
            adaptador = crear(producto["fuente"], producto.get("selectores"))
            ofertas = adaptador.obtener(resolver_url(config, producto["url"]))
        except Exception as error:  # una fuente caída no tumba el resto
            errores += 1
            salida(f"[error] {producto.get('id', '?')}: {error}")
            continue
        for oferta in ofertas:
            pid = oferta.id or producto["id"]
            nombre = oferta.nombre or producto.get("nombre") or pid
            bd.upsert_producto(pid, nombre, oferta.url, oferta.moneda, producto["fuente"])
            fila = bd.ultimo_precio(pid)
            previo = Registro(fila["precio"], bool(fila["disponible"])) if fila else None
            minimo = bd.minimo_precio(pid)
            actual = Registro(oferta.precio, oferta.disponible)
            ts = ahora_iso()
            disparadas = evaluar(config.get("reglas", []), pid, nombre, actual, previo, minimo, ts)

            salida(f"\n{nombre} ({pid})")
            linea = f"  precio {oferta.precio:.2f} {oferta.moneda}"
            if previo:
                linea += f", antes {previo.precio:.2f}"
            linea += ", disponible: sí" if oferta.disponible else ", disponible: no"
            salida(linea)
            for alerta in disparadas:
                if bd.en_cooldown(pid, alerta.regla, horas, ts):
                    en_cooldown += 1
                    salida(f"  cooldown {alerta.severidad} {alerta.regla}: {alerta.mensaje}")
                else:
                    nuevas.append(alerta)
                    bd.registrar_alerta(alerta)
                    salida(f"  ALERTA {alerta.severidad} {alerta.regla}: {alerta.mensaje}")
            bd.registrar_precio(pid, oferta.precio, oferta.disponible, ts)
    return nuevas, en_cooldown, errores


def sembrar(config, bd, base):
    ruta = config.get("historial", "fixtures/historial.csv")
    if not os.path.isabs(ruta):
        ruta = os.path.join(base, ruta)
    mapa = {p["nombre"]: p for p in config.get("productos", []) if p.get("nombre")}
    return sembrar_historial(bd, ruta, mapa)


def notificar(canales, alertas):
    for canal in canales:
        try:
            canal.enviar(alertas)
        except Exception as error:
            print(f"[notificar] {getattr(canal, 'nombre', canal)} falló: {error}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="alertas-precios",
        description="Vigila precios, guarda histórico en SQLite y avisa cuando una regla salta.")
    parser.add_argument("--config", default="config.json", help="ruta al config.json")
    parser.add_argument("--una-vez", action="store_true", help="una pasada y sale (ideal para cron)")
    parser.add_argument("--cada", type=int, default=0, metavar="SEGUNDOS",
                        help="repite el ciclo cada N segundos, con jitter")
    parser.add_argument("--seed", action="store_true",
                        help="carga el histórico de fixtures antes de medir")
    parser.add_argument("--dry-run", action="store_true",
                        help="mide y muestra, sin tocar la base ni los canales")
    parser.add_argument("--sin-notificar", action="store_true",
                        help="omite Telegram y correo; el archivo se escribe igual")
    args = parser.parse_args(argv)

    if args.una_vez and args.cada:
        parser.error("--una-vez y --cada son excluyentes")

    try:
        config = cargar_config(args.config)
    except (OSError, json.JSONDecodeError) as error:
        print(f"[error] no se pudo leer {args.config}: {error}")
        return 2
    config.setdefault("db", "datos/precios.db")

    temporal = None
    if args.dry_run:
        descriptor, temporal = tempfile.mkstemp(prefix="alertas-", suffix=".db")
        os.close(descriptor)
        if os.path.exists(config["db"]):
            shutil.copy(config["db"], temporal)

    bd = BD(temporal or config["db"])
    canales = []
    if not args.dry_run:
        canales = construir(config.get("notificar", {}), "datos")
        if args.sin_notificar:
            canales = [canal for canal in canales if canal.nombre == "archivo"]
    carpeta = config.get("notificar", {}).get("archivo") or "datos"

    errores = 0
    try:
        if args.seed:
            sembrados = sembrar(config, bd, os.path.dirname(os.path.abspath(args.config)))
            print(f"Sembrados {sembrados} precios históricos.")
        while True:
            nuevas, en_cooldown, errores = procesar(config, bd)
            print(f"\nResumen: {len(nuevas)} alertas nuevas, "
                  f"{en_cooldown} en cooldown, {errores} errores.")
            if nuevas:
                if args.dry_run:
                    print("(dry-run: base y archivos intactos)")
                else:
                    notificar(canales, nuevas)
                    print(f"Alertas registradas en {carpeta}/alerts.csv y {carpeta}/alerts.log.")
            if not args.cada:
                break
            pausa = max(5, int(args.cada * random.uniform(0.9, 1.1)))
            print(f"\nEsperando {pausa}s hasta la próxima pasada...")
            time.sleep(pausa)
    except KeyboardInterrupt:
        print("\nInterrumpido.")
    finally:
        bd.cerrar()
        if temporal:
            os.unlink(temporal)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
