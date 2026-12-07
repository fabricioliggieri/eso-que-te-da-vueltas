"""Prueba sin red de firma_resend (7/12/2026). Uso: python pruebas/probar_firma_resend.py"""
import base64, hashlib, hmac, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import firma_resend as fr

clave = os.urandom(24)
secreto = "whsec_" + base64.b64encode(clave).decode()
cuerpo = b'{"type":"email.received","data":{"email_id":"abc"}}'
ts = "1765100000"
def firmar(c, k=clave, i="msg_1", t=ts):
    return "v1," + base64.b64encode(hmac.new(k, f"{i}.{t}.".encode() + c, hashlib.sha256).digest()).decode()
casos = [
    ("válida", fr.verificar(secreto, "msg_1", ts, firmar(cuerpo), cuerpo, ahora=int(ts) + 10), True),
    ("varias firmas", fr.verificar(secreto, "msg_1", ts, "v1,AAAA " + firmar(cuerpo), cuerpo, ahora=int(ts)), True),
    ("cuerpo cambiado", fr.verificar(secreto, "msg_1", ts, firmar(cuerpo), cuerpo + b" ", ahora=int(ts)), False),
    ("otra clave", fr.verificar(secreto, "msg_1", ts, firmar(cuerpo, k=os.urandom(24)), cuerpo, ahora=int(ts)), False),
    ("otro id", fr.verificar(secreto, "msg_2", ts, firmar(cuerpo), cuerpo, ahora=int(ts)), False),
    ("vieja", fr.verificar(secreto, "msg_1", ts, firmar(cuerpo), cuerpo, ahora=int(ts) + 301), False),
    ("del futuro", fr.verificar(secreto, "msg_1", ts, firmar(cuerpo), cuerpo, ahora=int(ts) - 301), False),
    ("sin secreto", fr.verificar("", "msg_1", ts, firmar(cuerpo), cuerpo, ahora=int(ts)), False),
    ("secreto roto", fr.verificar("whsec_%%%", "msg_1", ts, firmar(cuerpo), cuerpo, ahora=int(ts)), False),
    ("v2 ignorada", fr.verificar(secreto, "msg_1", ts, firmar(cuerpo).replace("v1,", "v2,"), cuerpo, ahora=int(ts)), False),
    ("fecha rota", fr.verificar(secreto, "msg_1", "x", firmar(cuerpo), cuerpo, ahora=int(ts)), False),
]
mal = [n for n, (ok, motivo), esperado in casos if ok != esperado or secreto in motivo]
for n, (ok, motivo), esperado in casos:
    print(("bien " if ok == esperado else "MAL  ") + n + ": " + motivo)
print(f"{len(casos) - len(mal)} de {len(casos)}")
sys.exit(1 if mal else 0)
