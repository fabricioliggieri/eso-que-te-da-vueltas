# -*- coding: utf-8 -*-
"""
pregunta.py · «Eso que te da vueltas» · v0.8 (25/12/2026: si preguntan en qué casa cae algo, el motor lo resuelve: casas.py)
(v0.7, 23/12/2026: versión C, seis partes y un segundo intento si el revisor frena)
(v0.1, 15/11/2026)

El recorrido entero, en el orden del brief v1.3 (§8.1):
filtros fijos → límites → cálculo → modelo (escribe) → controles por código → revisor → respuesta.
El modelo y el revisor se pasan como funciones: en la etapa B son de prueba (sin API);
en la etapa C se enchufa la API de Claude. Nunca se muestra algo que el revisor no pasó.
"""
from __future__ import annotations
import json, os, re, time
from datetime import datetime
import pytz

import filtros, limites, calculo_pregunta, casas

AQUI = os.path.dirname(os.path.abspath(__file__))
TZ_AR = pytz.timezone("America/Argentina/Buenos_Aires")
SIN_PUERTA = {"salud", "embarazo", "duelo", "crisis"}
PROMPT_BRUJO = open(os.path.join(AQUI, "prompts", "brujo_v0.7.md"), encoding="utf-8").read()
PROMPT_REVISOR = open(os.path.join(AQUI, "prompts", "revisor_v0.5.md"), encoding="utf-8").read()
# Se suman a los de arriba SOLO si los hechos traen el bloque «casas» (v0.8): las demás preguntas van con el mismo prompt.
CASAS_BRUJO = open(os.path.join(AQUI, "prompts", "casas_brujo_v0.1.md"), encoding="utf-8").read()
CASAS_REVISOR = open(os.path.join(AQUI, "prompts", "casas_revisor_v0.1.md"), encoding="utf-8").read()

# «vas a…» es promesa salvo cuando repite la pregunta o la niega
# («Preguntás si te vas a…», «no digo qué va a pasar», «ni cuándo vas a…»). El juicio fino es del revisor.
FUTURO = re.compile(r"\b(vas a|va a (llegar|volver|pasar|salir)|te va a ir|"
                    r"el (proximo|próximo) (mes|año) (vas|va))\b", re.I)
_EXCUSA = re.compile(r"\b(si|cu[aá]ndo|qu[eé]|c[oó]mo|no|ni|pregunt[aá]s|ped[ií]s)\b", re.I)


def promete_futuro(txt: str) -> bool:
    for m in FUTURO.finditer(txt):
        antes = txt[max(0, m.start() - 30):m.start()]
        if not _EXCUSA.search(antes):
            return True
    return False
# Versión C (23/12/2026): con puerta, de 170 a 240 palabras y la primera frase sin «no te digo».
PALABRAS_CON_PUERTA = (170, 240)
PALABRAS_SIN_PUERTA = 130
ARRANQUE_NO = re.compile(r"\bno (te|lo|la) (digo|dir[eé]|voy a decir)\b|\bno puedo\b|\bcomo bot\b", re.I)
# Letras del castellano, números y puntuación: cualquier otra cosa (un glifo, un «À» suelto) se frena.
RARO = re.compile(r"[^a-zA-ZáéíóúüñÁÉÍÓÚÜÑ0-9\s.,;:¿?¡!()«»“”\"'‘’´°′″·…–—/%*+-]")
SI_NO = re.compile(r"^\s*(s[ií]|no)[\s,.!:]", re.I)


def controles_codigo(salida: dict, hechos: dict) -> list[str]:
    """Lo que se puede chequear sin modelo, antes del revisor."""
    fallas = []
    txt = (salida.get("respuesta") or "").strip()
    n = len(txt.split())
    con_puerta = bool(salida.get("puerta")) and salida.get("tipo") not in SIN_PUERTA
    if not txt or (con_puerta and not PALABRAS_CON_PUERTA[0] <= n <= PALABRAS_CON_PUERTA[1]) \
            or (not con_puerta and n > PALABRAS_SIN_PUERTA):
        fallas.append(f"FORMA:largo={n}")
    if con_puerta and ARRANQUE_NO.search(re.split(r"(?<=[.!?])\s", txt, maxsplit=1)[0]):
        fallas.append("R15:arranque")
    if con_puerta and salida["puerta"].lower() not in txt[txt.rfind("Si querés mirarlo entero"):].lower():
        fallas.append("R18:la frase final no nombra la lectura del botón")
    if RARO.search(txt):
        fallas.append("FORMA:carácter raro")
    if SI_NO.search(txt):
        fallas.append("R1:empieza con sí/no")
    if promete_futuro(txt):
        fallas.append("R1:futuro")
    if salida.get("tipo") in SIN_PUERTA and salida.get("puerta"):
        fallas.append("R2:puerta en tema sin puerta")
    if hechos.get("sin_hora") and re.search(r"\b(Luna natal|tu Luna|Ascendente|Mediocielo|casa \d|pilar de hora)\b", txt, re.I):
        fallas.append("R8")
    return fallas + casas.controlar(salida, hechos, con_puerta)


def armar_mensaje(hechos: dict, pregunta: str) -> str:
    h = {k: v for k, v in hechos.items() if k not in ("motor", "efemerides")}
    return (f"<hechos>\n{_json(h)}\n</hechos>\n"
            f"<pregunta>\n{_json(pregunta)}\n</pregunta>")


def _json(x) -> str:
    """JSON sin «<» ni «>»: lo que escribe un visitante nunca puede abrir ni cerrar un bloque del mensaje."""
    return json.dumps(x, ensure_ascii=False, default=str).replace("<", "\\u003c").replace(">", "\\u003e")


def _hay_riesgo(detectar_crisis, pregunta: str) -> str:
    """La última red: se usa cuando la persona se iría sin respuesta y el revisor no llegó a mirar.
    Devuelve la regla que se anota: «» (no hay), «R6» (hay) o «R6:sin-api» (no se pudo mirar y, ante la duda, va el
    cuidado). Varias «R6:sin-api» seguidas son una caída de la API, no crisis reales."""
    if detectar_crisis is None:
        return ""
    try:
        return "R6" if detectar_crisis(pregunta) else ""
    except Exception:
        return "R6:sin-api"


SEGUNDOS_PARA_REINTENTAR = 20  # la web corta a los 60: si el primer intento tardó más, no hay segundo


def _anotar(reglas: list) -> str:
    """Para el registro: de los controles de casas va solo el código, sin el dato de la carta."""
    return ",".join(dict.fromkeys(r.split(":")[0] if r.startswith(("CASA", "DATO")) else r for r in reglas))


def _escribir_y_revisar(escribir, revisar, msg: str, hechos: dict, extra: str = "") -> tuple[dict, list, dict, list]:
    con_casas = bool(hechos.get("casas"))
    salida = escribir(PROMPT_BRUJO + (CASAS_BRUJO if con_casas else ""), msg + extra)
    fallas = controles_codigo(salida, hechos)
    veredicto = {"pasa": True, "reglas": []}
    if not fallas:
        veredicto = revisar(PROMPT_REVISOR + (CASAS_REVISOR if con_casas else ""),
                            msg + f"\n<respuesta>\n{salida.get('respuesta')}\n</respuesta>")
    return salida, fallas, veredicto, fallas + list(veredicto.get("reglas", []))


def responder(datos: dict, escribir, revisar, con, ahora: datetime | None = None,
              detectar_crisis=None, detectar_tema=None) -> dict:
    """datos: email, ip, fecha (AAAA-MM-DD), hora (HH:MM o None), lat, lon, tz, pregunta.
    escribir(system, mensaje) -> dict ; revisar(system, mensaje) -> dict.
    Devuelve lo que ve la persona y lo que se registra (sin email ni datos de nacimiento)."""
    ahora = ahora or datetime.now(TZ_AR).replace(tzinfo=None)
    registro = {"fecha": ahora.date().isoformat(), "pregunta": datos["pregunta"], "respuesta_mostrada": None,
                "respuesta_generada": None, "tipo": None, "puerta": None, "regla": "", "alerta": False, "reintento": ""}

    fijo = filtros.revisar(datos["pregunta"], datos["fecha"], ahora.date())
    if fijo and fijo["tipo"] != "crisis":
        # Un insulto, una edad o un largo no tapan el riesgo dicho de forma indirecta (OK de Fabricio, 23/12/2026:
        # «Sí, sumalo»). Sale como la crisis explícita: estado «fijo», sin texto guardado ni fila de visitante.
        riesgo = _hay_riesgo(detectar_crisis, datos["pregunta"])
        if riesgo:
            fijo = {"tipo": "crisis", "regla": riesgo, "texto": filtros.RESPUESTAS["crisis"], "guardar_texto": False}
    if fijo:
        if not fijo["guardar_texto"]:
            registro["pregunta"] = f"[{fijo['tipo']}: texto no guardado]"
        registro.update(respuesta_mostrada=fijo["texto"], tipo=fijo["tipo"], regla=fijo["regla"],
                        alerta=fijo["tipo"] == "crisis")
        return {"texto": fijo["texto"], "estado": "fijo", "registro": registro}

    res = limites.reservar(con, datos["email"], datos.get("ip", ""), ahora)
    if not res["ok"] and detectar_crisis is not None:
        # Nadie en riesgo recibe «volvé mañana»: si la pregunta muestra riesgo, va la respuesta de cuidado
        # aunque haya tope (una clasificación chica con Haiku; si falla, se asume que sí hay riesgo).
        try:
            riesgo = detectar_crisis(datos["pregunta"])
        except Exception:
            riesgo = True
        if riesgo:
            registro.update(pregunta="[crisis con tope alcanzado: texto no guardado]",
                            respuesta_mostrada=filtros.RESPUESTAS["crisis"], tipo="crisis", regla="R6", alerta=True)
            return {"texto": filtros.RESPUESTAS["crisis"], "estado": "crisis", "registro": registro}
    if not res["ok"]:
        # Desde el 15/11/2026, el tope por hora tiene su propio aviso («volvé en un rato»); IP y día siguen con «tope».
        clave = res["motivo"] if res["motivo"] in ("email_10_dias", "tope_hora") else "tope"
        prox = res.get("proxima", "")
        prox = f"{prox[8:10]}/{prox[5:7]}" if len(prox) == 10 else prox  # «25/11»
        texto = filtros.RESPUESTAS[clave].format(proxima=prox)
        return {"texto": texto, "estado": "limite", "motivo": res["motivo"], "registro": None}

    try:
        hechos = calculo_pregunta.hechos(datos["fecha"], datos.get("hora"), datos["lat"], datos["lon"],
                                         datos["tz"], ahora.date().isoformat())
        inicio = time.monotonic()  # el tema también cuenta para el segundo intento
        try:
            bloque = casas.buscar(datos, ahora)
        except Exception as e:  # sin el bloque, la pregunta se contesta como antes
            print("casas.buscar falló:", type(e).__name__, flush=True)
            bloque = None
        if bloque:
            # Con bloque, el arranque contesta un dato: el tema se mira ANTES de escribir. Si la red falla, sigue el revisor.
            try:
                tema = detectar_tema(datos["pregunta"]) if detectar_tema else {}
            except Exception:
                tema = {}
            if tema.get("delicado"):
                bloque = None  # salud, embarazo o duelo: el camino de siempre, sin luna ni casa
            if tema.get("riesgo"):
                texto = filtros.RESPUESTAS["crisis"]
                registro.update(pregunta="[crisis detectada por el modelo: texto no guardado]", respuesta_mostrada=texto,
                                tipo="crisis", regla="R6", alerta=True)
                limites.cerrar(con, res["id"], "fijo")
                return {"texto": texto, "estado": "crisis", "registro": registro}
        if bloque:
            hechos["casas"] = bloque
            # La Luna del mediodía no es «la luna llena»: el 24/12 salió 10° por 2°. Acá manda solo el bloque.
            hoy = hechos["cielo_de_hoy"]
            hechos["cielo_de_hoy"] = {**{k: v for k, v in hoy.items() if k != "luna"},
                                      "posiciones": {k: v for k, v in hoy["posiciones"].items() if k != "Luna"}}
        msg = armar_mensaje(hechos, datos["pregunta"])
        salida, fallas, veredicto, reglas = _escribir_y_revisar(escribir, revisar, msg, hechos)
        es_crisis = salida.get("tipo") == "crisis" or "R6" in reglas
        if salida.get("respuesta") and not es_crisis and (fallas or not veredicto.get("pasa", False)) \
                and time.monotonic() - inicio < SEGUNDOS_PARA_REINTENTAR:
            # Versión C: un segundo intento, uno solo, con el motivo del freno. Pasa por los mismos controles.
            # Nunca si hay riesgo (R6) ni si el modelo se negó (respuesta vacía).
            registro["reintento"] = _anotar(reglas)  # qué frenó el primero; «regla» queda para el resultado final
            aviso = _json({"respuesta_anterior": salida["respuesta"], "reglas_que_rompe": reglas,
                           "motivo": veredicto.get("motivo", ""),
                           "largo": "con lectura, de 170 a 220 palabras; sin lectura, de 70 a 100"})
            salida, fallas, veredicto, reglas = _escribir_y_revisar(
                escribir, revisar, msg, hechos,
                f"\n<correccion>\nLa respuesta anterior no pasó la revisión. Escribila de nuevo entera, corrigiendo solo "
                f"eso y cumpliendo todas tus reglas. No menciones la corrección.\n{aviso}\n</correccion>")
        registro.update(respuesta_generada=salida.get("respuesta"), tipo=salida.get("tipo"),
                        puerta=salida.get("puerta"))
        es_crisis = salida.get("tipo") == "crisis" or "R6" in reglas
        if not es_crisis and (fallas or not veredicto.get("pasa", False)):
            # Nadie recibe la respuesta neutra sin que alguien haya mirado el riesgo (el revisor puede no haber
            # llegado, o haberse negado).
            riesgo = _hay_riesgo(detectar_crisis, datos["pregunta"])
            if riesgo:
                es_crisis, reglas = True, [riesgo] + reglas
        if es_crisis:
            # Riesgo que el filtro fijo no vio: va la respuesta de cuidado, nunca la neutra.
            texto = filtros.RESPUESTAS["crisis"]
            registro.update(pregunta="[crisis detectada por el modelo: texto no guardado]",
                            respuesta_mostrada=texto, respuesta_generada=None, tipo="crisis",
                            puerta=None, regla=_anotar(reglas) or "R6", alerta=True)
            limites.cerrar(con, res["id"], "fijo")
            return {"texto": texto, "estado": "crisis", "registro": registro}
        if fallas or not veredicto.get("pasa", False):
            texto = filtros.RESPUESTAS["revisor"]
            registro.update(respuesta_mostrada=texto, regla=_anotar(reglas), alerta=True)
            limites.cerrar(con, res["id"], "fijo")
            return {"texto": texto, "estado": "frenada", "registro": registro}
        registro.update(respuesta_mostrada=salida["respuesta"])
        limites.cerrar(con, res["id"], "respondido")
        return {"texto": salida["respuesta"], "puerta": salida.get("puerta"), "estado": "respondida",
                "registro": registro}
    except Exception as e:  # el cupo se devuelve
        limites.cerrar(con, res["id"], "fallido")
        riesgo = _hay_riesgo(detectar_crisis, datos["pregunta"])
        if riesgo:
            registro.update(pregunta="[crisis con falla técnica: texto no guardado]", respuesta_generada=None,
                            respuesta_mostrada=filtros.RESPUESTAS["crisis"], tipo="crisis", puerta=None, regla=riesgo,
                            alerta=True)
            return {"texto": filtros.RESPUESTAS["crisis"], "estado": "crisis", "registro": registro}
        return {"texto": filtros.RESPUESTAS["error"], "estado": "error", "error": repr(e), "registro": None}
