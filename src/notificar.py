"""Notificadores: archivo (siempre), Telegram y correo. Sin configuración,
el canal se omite con un aviso único y el registro en archivo sigue vivo."""
import csv
import os
import smtplib
import urllib.parse
import urllib.request
from email.message import EmailMessage

_avisados = set()


def _avisar(canal, motivo):
    if canal in _avisados:
        return
    _avisados.add(canal)
    print(f"[notificar] {canal} omitido: {motivo}. Queda el registro en alerts.log/alerts.csv")


def _linea(alerta):
    return f"{alerta.ts} [{alerta.severidad}] {alerta.producto} ({alerta.producto_id}) {alerta.regla}: {alerta.mensaje}"


class Archivo:
    nombre = "archivo"

    def __init__(self, carpeta):
        self.carpeta = carpeta
        os.makedirs(carpeta, exist_ok=True)

    def enviar(self, alertas):
        if not alertas:
            return
        with open(os.path.join(self.carpeta, "alerts.log"), "a", encoding="utf-8") as log:
            for alerta in alertas:
                log.write(_linea(alerta) + "\n")
        ruta = os.path.join(self.carpeta, "alerts.csv")
        nuevo = not os.path.exists(ruta) or os.path.getsize(ruta) == 0
        with open(ruta, "a", newline="", encoding="utf-8") as archivo:
            escritor = csv.writer(archivo)
            if nuevo:
                escritor.writerow(["ts", "producto_id", "producto", "regla",
                                   "severidad", "precio", "mensaje"])
            for alerta in alertas:
                escritor.writerow([alerta.ts, alerta.producto_id, alerta.producto,
                                   alerta.regla, alerta.severidad,
                                   f"{alerta.precio:.2f}", alerta.mensaje])


class Telegram:
    nombre = "telegram"

    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = chat_id

    def enviar(self, alertas):
        if not alertas:
            return
        texto = "\n".join(f"[{a.severidad}] {a.producto}: {a.mensaje}" for a in alertas)
        datos = urllib.parse.urlencode(
            {"chat_id": self.chat_id, "text": texto[:4000]}).encode()
        peticion = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/sendMessage", data=datos)
        with urllib.request.urlopen(peticion, timeout=15) as respuesta:
            respuesta.read()


class Correo:
    nombre = "correo"

    def __init__(self, host, puerto, usuario, clave, destino, remitente):
        self.host = host
        self.puerto = puerto
        self.usuario = usuario
        self.clave = clave
        self.destino = destino
        self.remitente = remitente

    def enviar(self, alertas):
        if not alertas:
            return
        mensaje = EmailMessage()
        mensaje["Subject"] = f"{len(alertas)} alertas de precio"
        mensaje["From"] = self.remitente
        mensaje["To"] = self.destino
        mensaje.set_content("\n".join(_linea(a) for a in alertas))
        with smtplib.SMTP(self.host, self.puerto, timeout=20) as servidor:
            if os.environ.get("SMTP_TLS", "1") != "0":
                servidor.starttls()
            if self.usuario:
                servidor.login(self.usuario, self.clave)
            servidor.send_message(mensaje)


def construir(config, carpeta_por_defecto):
    """Canales activos según config.json y variables de entorno."""
    canales = [Archivo(config.get("archivo") or carpeta_por_defecto)]
    if config.get("telegram"):
        token = os.environ.get("TELEGRAM_TOKEN")
        chat = os.environ.get("TELEGRAM_CHAT_ID")
        if token and chat:
            canales.append(Telegram(token, chat))
        else:
            _avisar("telegram", "faltan TELEGRAM_TOKEN y/o TELEGRAM_CHAT_ID")
    if config.get("correo"):
        host = os.environ.get("SMTP_HOST")
        destino = os.environ.get("ALERTA_EMAIL_TO")
        if host and destino:
            canales.append(Correo(
                host,
                int(os.environ.get("SMTP_PORT", "587")),
                os.environ.get("SMTP_USER", ""),
                os.environ.get("SMTP_PASS", ""),
                destino,
                os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER") or "alertas@localhost",
            ))
        else:
            _avisar("correo", "faltan SMTP_HOST y/o ALERTA_EMAIL_TO")
    return canales
