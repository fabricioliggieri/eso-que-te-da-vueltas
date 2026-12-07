"""Firma de los avisos de Resend (Svix) · v0.1 · 7/12/2026.

Pedido del Proyecto Beta (7/12): «Mails · recibidos» tiene que comprobar que el aviso viene de Resend.
Resend firma cada aviso con Svix (https://docs.svix.com/receiving/verifying-payloads/how-manual):
  contenido firmado = "<svix-id>.<svix-timestamp>.<cuerpo crudo>"
  clave             = base64 de lo que sigue a "whsec_" en el secreto del webhook
  firma             = base64(HMAC-SHA256(clave, contenido)), en la cabecera svix-signature como "v1,<firma>"
                      (puede traer varias separadas por espacio).

El secreto NO vive en el servicio: lo manda n8n en cada pedido desde su credencial (cabecera
X-Resend-Secreto). Acá no se guarda ni se escribe en ningún registro.
"""
import base64
import binascii
import hashlib
import hmac
import time

TOLERANCIA_S = 300  # 5 minutos, como Svix


def verificar(secreto: str, msg_id: str, timestamp: str, firma: str, cuerpo: bytes,
              ahora: float | None = None) -> tuple[bool, str]:
    """Devuelve (válida, motivo). El motivo nunca incluye el secreto ni la firma."""
    if not secreto or not msg_id or not timestamp or not firma:
        return False, "faltan datos"
    s = secreto.strip()
    if s.startswith("whsec_"):
        s = s[len("whsec_"):]
    try:
        clave = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError):
        return False, "secreto mal cargado"
    try:
        ts = int(timestamp)
    except ValueError:
        return False, "fecha rota"
    ahora = time.time() if ahora is None else ahora
    if abs(ahora - ts) > TOLERANCIA_S:
        return False, "fuera de hora"
    contenido = f"{msg_id}.{timestamp}.".encode() + cuerpo
    esperada = base64.b64encode(hmac.new(clave, contenido, hashlib.sha256).digest()).decode()
    for parte in firma.split():
        version, _, valor = parte.partition(",")
        if version == "v1" and valor and hmac.compare_digest(valor, esperada):
            return True, "ok"
    return False, "firma no coincide"
