# -*- coding: utf-8 -*-
"""
app.py · «Eso que te da vueltas» · servicio HTTP · v0.5 (26/11/2026: suma /mensaje, borradores para los mensajes directos de Instagram)
(v0.4, 26/11/2026: suma /comentario, borradores para los comentarios de Instagram)
(v0.3, 19/11/2026: suma /cielo y /tips-semana para «Web · al día»)

Lo llama SOLO n8n, por la red interna de Docker (no tiene puerto afuera ni dirección en Traefik).
- GET  /salud     → {ok, motor, efemerides}
- POST /pregunta  → lo que ve la persona + lo que se registra (sin email ni datos de nacimiento)
- POST /lunas     → alta a «Las lunas de tu mes»: valida email y Turnstile, devuelve huella y token de baja

Variables de entorno (las secretas las escribe Fabricio en el Entorno del proyecto en Hostinger):
  ANTHROPIC_API_KEY      clave de la API (secreta)
  PREGUNTA_TOKEN         token compartido con n8n (secreto): va en la cabecera X-Pregunta-Token
  TURNSTILE_SECRET       clave secreta de Cloudflare Turnstile (secreta); sin ella no se valida
  PREGUNTA_SAL           sal de las huellas de email e IP (secreta)
  PREGUNTA_TOPE_DIA      10 en producción oculta, 40 al abrir · PREGUNTA_TOPE_HORA 15
  PREGUNTA_ABIERTA       «si» o «no»: el interruptor del servicio
  PREGUNTA_DATOS         carpeta de las bases SQLite (volumen)
"""
from __future__ import annotations
import hmac, json, os, re, urllib.parse, urllib.request
from datetime import datetime, date

import pytz
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

import calculo_pregunta, filtros, limites, lugares, lunas, modelo, pregunta

DATOS = os.environ.get("PREGUNTA_DATOS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos"))
os.makedirs(DATOS, exist_ok=True)
TOKEN = os.environ.get("PREGUNTA_TOKEN", "")
TURNSTILE_SECRET = os.environ.get("TURNSTILE_SECRET", "")
TZ_AR = pytz.timezone("America/Argentina/Buenos_Aires")

app = FastAPI(title="El Brujo · Eso que te da vueltas", docs_url=None, redoc_url=None, openapi_url=None)
CON_LIM = limites.abrir(os.path.join(DATOS, "limites.sqlite"))
CON_LUG = lugares.abrir(os.path.join(DATOS, "lugares.sqlite"))
ESCRIBIR = modelo.escritor(modelo.MODELO_SONNET, rapido=True)
REVISAR = modelo.revisor(rapido=True)
DETECTAR_CRISIS = modelo.detector_crisis(rapido=True)
DETECTAR_TEMA = modelo.detector_tema(rapido=True)


class Pedido(BaseModel):
    email: str = Field(max_length=200)
    fecha: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    hora: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    lugar: str = Field(max_length=200)
    pregunta: str = Field(max_length=1000)
    ip: str = Field(default="", max_length=64)
    turnstile: str = Field(default="", max_length=2048)


def _turnstile_ok(token: str, ip: str) -> bool:
    if not TURNSTILE_SECRET:  # sin clave configurada (pruebas en la PC) no se valida
        return True
    datos = urllib.parse.urlencode({"secret": TURNSTILE_SECRET, "response": token, "remoteip": ip}).encode()
    req = urllib.request.Request("https://challenges.cloudflare.com/turnstile/v0/siteverify", data=datos)
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return bool(json.loads(r.read().decode()).get("success"))
    except Exception:
        return False


def _autorizado(token: str | None) -> None:
    """Sin PREGUNTA_TOKEN configurado, el servicio confía en la red interna (sin puertos afuera: solo
    n8n llega). Con token configurado, n8n tiene que mandarlo en X-Pregunta-Token."""
    if not TOKEN:
        return
    if not token or not hmac.compare_digest(token, TOKEN):
        raise HTTPException(status_code=401)


@app.get("/salud")
def salud():
    c = calculo_pregunta.cielo_del_dia(datetime.now(TZ_AR).date().isoformat())
    return {"ok": True, "motor": calculo_pregunta.m.VERSION, "efemerides": c["efemerides"],
            "abierta": os.environ.get("PREGUNTA_ABIERTA", "no") == "si"}


@app.post("/pregunta")
def preguntar(p: Pedido, x_pregunta_token: str | None = Header(default=None)):
    _autorizado(x_pregunta_token)
    modelo.empezar_plazo()
    if os.environ.get("PREGUNTA_ABIERTA", "no") != "si":
        return {"texto": filtros.RESPUESTAS["cerrada"], "estado": "cerrada", "registro": None}
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", p.email.strip()):
        return {"texto": "Revisá el mail: así no me llega.", "estado": "dato", "registro": None}
    try:
        date.fromisoformat(p.fecha)
    except ValueError:
        return {"texto": "Revisá la fecha de nacimiento.", "estado": "dato", "registro": None}
    if not _turnstile_ok(p.turnstile, p.ip):
        return {"texto": "No pude comprobar que seas una persona. Recargá la página y probá de nuevo.",
                "estado": "turnstile", "registro": None}
    lug = lugares.resolver(CON_LUG, p.lugar)
    if not lug:
        return {"texto": "No encuentro ese lugar. Escribilo como «Ciudad, Provincia, País».",
                "estado": "dato", "registro": None}
    datos = {"email": p.email, "ip": p.ip, "fecha": p.fecha, "hora": p.hora, "pregunta": p.pregunta,
             "lat": lug["lat"], "lon": lug["lon"], "tz": lug["tz"]}
    r = pregunta.responder(datos, ESCRIBIR, REVISAR, CON_LIM, detectar_crisis=DETECTAR_CRISIS,
                           detectar_tema=DETECTAR_TEMA)
    r.pop("error", None)  # el detalle técnico no sale del servicio
    if r.get("registro"):
        r["registro"]["estado"] = r["estado"]
    if r["estado"] in ("respondida", "frenada", "crisis"):
        # Para la pestaña Visitantes. n8n suma el email en claro solo si la persona marcó las lunas.
        r["visitante"] = {"huella": limites.huella(limites.normalizar_email(p.email)),
                          "fecha": p.fecha, "hora": p.hora or "", "lugar": p.lugar.strip(),
                          "ultima": datetime.now(TZ_AR).date().isoformat(),
                          "cantidad": limites.contar(CON_LIM, p.email),
                          # Para la pestaña Lunas (v0.2): n8n lo usa solo si la persona marcó las lunas
                          # y su fila es nueva. La huella de Lunas es la misma que la de Visitantes.
                          "token_lunas": lunas.token_baja()}
    return r


@app.get("/cielo")
def cielo(fecha: str | None = None, x_pregunta_token: str | None = Header(default=None)):
    """«Web · al día» (v0.3, 19/11/2026): el cielo de un día, solo datos calculados (sin modelo)."""
    _autorizado(x_pregunta_token)
    import cielo_hoy
    fecha = fecha or datetime.now(TZ_AR).date().isoformat()
    try:
        date.fromisoformat(fecha)
    except ValueError:
        raise HTTPException(status_code=400)
    return cielo_hoy.cielo_hoy(fecha)


@app.post("/tips-semana")
def tips_de_la_semana(fecha: str | None = None, x_pregunta_token: str | None = Header(default=None)):
    """«Web · al día» (v0.3, 19/11/2026): el tips de la semana (lunes a domingo). Lo llama n8n los lunes.
    Sale solo si pasa la revisión (decisión de Fabricio, 19/11/2026); si no, «publicar» es False."""
    _autorizado(x_pregunta_token)
    import tips
    fecha = fecha or datetime.now(TZ_AR).date().isoformat()
    try:
        date.fromisoformat(fecha)
    except ValueError:
        raise HTTPException(status_code=400)
    r = tips.tips_semana(fecha)
    tips.guardar(r)
    return r


@app.get("/tips-semana")
def tips_guardado(x_pregunta_token: str | None = Header(default=None)):
    """El último tips de la semana guardado (lo lee la web por n8n). Sin modelo, sin costo."""
    _autorizado(x_pregunta_token)
    import tips
    r = tips.guardado()
    if r is None:
        raise HTTPException(status_code=404)
    publico = {k: r[k] for k in ("semana", "publicar", "tips", "tecnica", "motor", "efemerides") if k in r}
    return publico


class Comentario(BaseModel):
    comentario: str = Field(max_length=2200)
    pieza: str = Field(default="", max_length=2200)


@app.post("/comentario")
def comentario(c: Comentario, x_pregunta_token: str | None = Header(default=None)):
    """Comentarios de Instagram (v0.4, 26/11/2026): un BORRADOR de respuesta. No publica nada: n8n lo deja
    para el OK de Fabricio. No depende de PREGUNTA_ABIERTA ni de los topes de la pregunta gratis.
    No recibe el usuario que comenta: el modelo no lo necesita."""
    _autorizado(x_pregunta_token)
    import comentarios
    return comentarios.borrador(c.comentario, c.pieza)


class LineaMensaje(BaseModel):
    de: str = Field(pattern=r"^(persona|brujo)$")
    texto: str = Field(max_length=2000)


class Conversacion(BaseModel):
    conversacion: list[LineaMensaje] = Field(max_length=20)


@app.post("/mensaje")
def mensaje(c: Conversacion, x_pregunta_token: str | None = Header(default=None)):
    """Mensajes directos de Instagram (v0.5, 26/11/2026): un BORRADOR de respuesta al último mensaje de la persona.
    No manda nada: n8n lo deja para el OK de Fabricio. No recibe el usuario ni datos de la cuenta de la persona."""
    _autorizado(x_pregunta_token)
    import mensajes
    return mensajes.borrador([m.model_dump() for m in c.conversacion])


class FirmaResend(BaseModel):
    id: str = Field(max_length=200)
    timestamp: str = Field(max_length=20)
    firma: str = Field(max_length=2000)
    cuerpo_b64: str = Field(max_length=2_000_000)


@app.post("/firma-resend")
def firma_resend(f: FirmaResend, x_pregunta_token: str | None = Header(default=None),
                 x_resend_secreto: str | None = Header(default=None)):
    """Comprueba la firma Svix de un aviso de Resend (v0.1, 7/12/2026, pedido Beta). El secreto llega de la
    credencial de n8n en X-Resend-Secreto y no se guarda. Responde {"ok": bool, "motivo": str}."""
    _autorizado(x_pregunta_token)
    import base64, binascii
    import firma_resend as fr
    try:
        cuerpo = base64.b64decode(f.cuerpo_b64, validate=True)
    except (binascii.Error, ValueError):
        return {"ok": False, "motivo": "cuerpo roto"}
    ok, motivo = fr.verificar(x_resend_secreto or "", f.id, f.timestamp, f.firma, cuerpo)
    return {"ok": ok, "motivo": motivo}


class AltaLunas(BaseModel):
    email: str = Field(max_length=200)
    ip: str = Field(default="", max_length=64)
    turnstile: str = Field(default="", max_length=2048)


@app.post("/lunas")
def alta_lunas(p: AltaLunas, x_pregunta_token: str | None = Header(default=None)):
    """Alta a «Las lunas de tu mes» desde la placa VI de la web (flujo «Lunas · alta»).
    Valida el email y Turnstile; devuelve la huella y un token de baja. No guarda nada.
    No depende de PREGUNTA_ABIERTA: las lunas siguen aunque la pregunta esté cerrada."""
    _autorizado(x_pregunta_token)
    if not lunas.email_valido(p.email):
        return {"estado": "dato", "texto": lunas.TEXTOS["dato"]}
    if not _turnstile_ok(p.turnstile, p.ip):
        return {"estado": "turnstile", "texto": lunas.TEXTOS["turnstile"]}
    return lunas.alta(p.email)
