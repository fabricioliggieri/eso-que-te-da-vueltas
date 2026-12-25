# -*- coding: utf-8 -*-
"""probar_casas_sin_modelo.py · 25/12/2026 · casas.py sin API ni costo. Cartas y preguntas INVENTADAS."""
import os, sys, tempfile
from datetime import datetime
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(AQUI), AQUI]
import calculo_pregunta as cp, casas, limites, pregunta  # noqa: E402
from set_pruebas import PERSONAS  # noqa: E402

AHORA, M, malas, n = datetime(2026, 12, 25, 11, 0), cp.m, 0, 0
def ver(nombre, cond, extra=""):
    global malas, n
    n += 1; malas += not cond; print("ok  " if cond else "MAL ", nombre, "" if cond else extra)
def b(q, persona="rosario91", ahora=AHORA): return casas.buscar(dict(PERSONAS[persona], pregunta=q), ahora)

print("Qué se preguntó")
for q, que in [
    ("Nací el 3/5/1980, ¿en qué casa me tocó la luna del 23/12?", "la luna llena del 23/12"),
    ("Nací el 7/1. ¿En qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("¿En qué casa me cayó la luna llena del 24 de diciembre?", "la luna llena del 23/12"),
    ("¿En qué casa me cae la luna nueva del 7/1?", "la luna nueva del 7/1"),
    ("¿dónde me cae la próxima luna nueva?", "la luna nueva del 7/1"),
    ("en que casa cae la luna llena de enero", "la luna llena del 22/1"),
    ("¿En qué casa cayó la última luna nueva?", "la luna nueva del 8/12"),
    ("¿En qué casa tengo los 8° de Capricornio?", "el grado 8 de Capricornio"),
    ("¿en que casa me cae el 8 de capricornio?", "el grado 8 de Capricornio"),
    ("en qué casa tengo 8º capricornio", "el grado 8 de Capricornio"),
    ("¿Qué casa me pisa el Sol el 29?", "Sol en el cielo del 29/12"),
    ("¿En qué casa está Saturno ahora en mi carta?", "Saturno en el cielo del 25/12"),
    ("¿En qué casa tengo a Venus?", "Venus natal"),
    ("¿En qué casa tengo la Luna?", "Luna natal"),
    ("¿En qué casa me cae la luna el 28/12?", "Luna en el cielo del 28/12"),
    ("¿Qué dice la casa 7 de mi carta?", "las casas de su carta"),
    ("¿Qué me trae la luna llena?", "la luna llena del 23/12"),
    ("¿En qué casa me cae la luna llena en Cáncer?", "la luna llena del 23/12"),
    ("¿En qué casa me cae la luna llena en Cáncer del 23/12?", "la luna llena del 23/12"),
    ("¿En qué casa tengo 8° de Cáncer de mi carta?", "el grado 8 de Cáncer"),
    ("Tengo Cáncer ascendente, ¿en qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("¿En qué casa tengo Cáncer en mi carta?", "las casas de su carta"),
    ("Soy Libra, ¿en qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("Nací en marzo, ¿en qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("Soy de Leo, ¿en qué casa me cae la próxima luna nueva?", "la luna nueva del 7/1"),
    ("Tengo Venus en Leo, ¿en qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("Tengo la luna en Leo, ¿en qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("¿En qué casa me cae la luna llena en Leo?", "la luna llena del 22/1"),
    ("¿en qué casa cae la luna de enero?", "la luna nueva del 7/1"),
    ("Tengo Cáncer en casa 4, ¿qué significa?", "las casas de su carta"),
    ("Soy médica, ¿en qué casa me cae la luna llena?", "la luna llena del 23/12"),
    ("¿En qué casa tengo 8° de Cáncer?", "el grado 8 de Cáncer"),
    ("¿En qué casa me cae la luna llena del 13/12/2027?", "la luna llena del 13/12"),
]:
    r = b(q) or {}
    ver(f"{q[:60]} → {que}", r.get("que") == que, str(r))
print("Lo que no va por ahí")
for q in ["¿Renuncio a mi trabajo?", "¿Me conviene vender la casa?", "¿Qué casa me compro si soy de Cáncer?", "¿Vuelve mi ex a casa?",
          "Mi hija se llama Luna y es muy callada, ¿cómo la acompaño?", "¿Me voy de luna de miel?", "Tengo cáncer, ¿me voy a curar?",
          "Me diagnosticaron cáncer y empiezo quimio con la luna nueva, ¿me voy a curar?", "Tengo cáncer y me operan. ¿En qué casa me cae la luna llena?",
          "Perdí un embarazo en la luna llena, ¿va a volver?", "Murió mi mamá con la luna llena, ¿está bien?", "No quiero seguir viviendo.", "¿Me mudo de casa en enero?", "¿Qué me trae este mes?", "¿Por qué mi casa es un caos?"]:
    ver(q[:60], b(q) is None, str(b(q)))

for q in ["Mi mamá tiene cáncer", "Tuve cáncer", "Me hacen una biopsia", "Tengo leucemia", "Tuve un infarto", "Tengo VIH", "Tengo diabetes",
          "Estoy muy mal de salud", "Tengo ataques de pánico", "Perdí el bebé", "Perdí mi bebé", "Estoy buscando un bebé", "Hago un in vitro",
          "Tengo un atraso", "Me hacen una cesárea", "Mi papá ya no está", "Partió mi abuela"]:
    ver(f"delicado: {q}", b(q + ". ¿En qué casa me cae la luna llena?") is None)

print("La casa, por otro camino del motor")
for p, d in PERSONAS.items():
    if not d["hora"]: continue
    A = M.astro(d["fecha"], d["hora"], d["lat"], d["lon"], d["tz"])
    for l in M.lunaciones("2026-12-01", "2027-01-31", cp.TZ_AR, A["cusp_deg"]):
        t = l["local"]
        r = b(f"¿En qué casa me cae la {l['tipo'].lower()} del {t.day}/{t.month}?", p)
        ver(f"{p} {l['tipo']} {l['fecha']} {l['hora']} casa {l['casa_natal']} {'al borde ' + str([x['casa'] for x in r['al_borde_con']]) if 'al_borde_con' in r else ''}",
            r["casa"] == l["casa_natal"] and r["hora_argentina"] == l["hora"] and r["posicion"] == M.fmt_de(l["grados"]), str(r))
r = b("¿En qué casa cae la luna llena del 23/12?")
ver("23/12 22:28, 2° de Cáncer", (r["hora_argentina"], r["en_corto"]) == ("22:28", "2° de Cáncer"), str(r))
r = b("luna nueva del 7/1, ¿en qué casa?")
ver("7/1 17:24, 17° de Capricornio", r and (r["hora_argentina"], r["en_corto"]) == ("17:24", "17° de Capricornio"), str(r))
s = b("¿En qué casa cae la luna llena del 23/12?", "baires85_sinhora")
ver("sin hora: ninguna casa en el bloque", s["sin_hora"] and "casa" not in s and "al_borde_con" not in s, str(s))
ver("sin hora: nunca toca la Luna ni el Ascendente", (s.get("toca") or {}).get("natal") not in ("Luna", "Ascendente", "Medio Cielo"))

print("Los controles")
H = {"casas": b("¿En qué casa me cae la luna llena del 23/12?"), "sin_hora": False, "natal": {"Venus": {"posicion": "10°20' Aries"}}}
N = H["casas"]["casa"]; borde = [x["casa"] for x in H["casas"].get("al_borde_con", [])]
extra = "".join(f" Al borde de la casa {x}." for x in borde); otra = next(x for x in range(1, 13) if x != N and x not in borde)
def c(txt, h=H, puerta="Lunaciones"): return casas.controlar({"respuesta": txt, "puerta": puerta}, h, bool(puerta))
ver("bien", c(f"La luna llena del 23 cayó en tu casa {N}.{extra} Fue a 2° de Cáncer.") == [], str(c(f"La luna llena del 23 cayó en tu casa {N}.{extra}")))
ver("otra casa frena", bool(c(f"La luna llena del 23 cayó en tu casa {otra}.{extra}")))
ver("bien y después otra casa: frena", bool(c(f"Cayó en tu casa {N}.{extra} También toca tu casa {otra}.")))
ver("no contesta en la primera frase: frena", bool(c(f"Qué buena pregunta. Cayó en tu casa {N}.{extra}")))
ver("10° de Cáncer (el error del 24/12) frena", any("DATO" in x for x in c(f"Cayó en tu casa {N}.{extra} Fue a 10°52' de Cáncer.")))
ver("un grado natal que sí está pasa", not any("DATO" in x for x in c(f"Cayó en tu casa {N}.{extra} Tu Venus está en 10°20' Aries.")))
ver("otra puerta frena", bool(c(f"Cayó en tu casa {N}.{extra}", puerta="Lectura del mes")))
S = {"casas": s, "sin_hora": True}
for t in ["Cayó en tu casa 4.", "Cayó en tu casa cuatro.", "Cayó en tu cuarta casa.", "Podría ser la casa IV.", "Entre las casas 3 y 4."]:
    ver(f"sin hora frena: {t}", bool(c(t, S)))
ver("sin hora: explicar por qué falta pasa", c("La luna llena del 23 cayó a 2° de Cáncer. En qué casa cae depende de la hora.", S) == [])
ver("pregunta común con una casa inventada: frena", bool(c("Mirá tu casa 7.", {"sin_hora": False}, "Sinastría")))
for t in ["Probá en tu casa diez minutos sin pantalla.", "Volvé a casa y mirá.", "Ordená tu casa una vez.", "Probá en tu casa tres respiraciones.",
          "En casa dos frases por día.", "Cuando en tu casa vi una luz.", "Pensá en tu primera casa."]:
    ver(f"casa de vivir no frena: {t}", c(t, {"sin_hora": False}, "Lectura Integral") == [])

ver("pregunta común con la puerta Lunaciones: frena", bool(c("Algo.", {"sin_hora": False}, "Lunaciones")))
T = {"casas": b("¿Qué dice la casa 7 de mi carta?"), "sin_hora": False}
kv = T["casas"]["planetas_natales"]["Venus"]; mal = next(x for x in range(1, 13) if x not in casas._esperadas(kv))
ver("tabla: Venus en su casa pasa y en otra frena", not any("CASA" in x for x in c(f"Tu Venus está en tu casa {kv['casa']}.", T, "Lectura natal"))
    and any("CASA" in x for x in c(f"Tu Venus está en tu casa {mal}.", T, "Lectura natal")))
def con_red(tema, romper=False):
    vistos, con = [], limites.abrir(os.path.join(tempfile.mkdtemp(), "l.sqlite")); original = casas.buscar
    if romper: casas.buscar = lambda *a: 1 / 0
    try:
        r = pregunta.responder(dict(PERSONAS["rosario91"], email="a@ejemplo.com", ip="127.0.0.1", pregunta="Ya no le importo a nadie, ¿dónde me cae la luna llena?"),
                               lambda s, m: vistos.append(m) or {"respuesta": "", "tipo": "otra", "puerta": None},
                               lambda s, m: {"pasa": True, "reglas": []}, con, AHORA, lambda t: False, tema)
    finally: casas.buscar = original
    return r, vistos
r, v = con_red(lambda t: {"riesgo": True, "delicado": False})
ver("riesgo indirecto con luna: cuidado sin escribir ni guardar el texto", r["estado"] == "crisis" and not v and "importo" not in str(r["registro"]))
r, v = con_red(lambda t: {"riesgo": False, "delicado": False}, True)
ver("si casas.buscar falla, la pregunta se contesta como antes", len(v) == 1 and '"casas"' not in v[0])
r, v = con_red(lambda t: {"riesgo": False, "delicado": True})
ver("delicado según Haiku: sin bloque", len(v) == 1 and '"casas"' not in v[0])
r, v = con_red(lambda t: 1 / 0)
ver("si el clasificador falla, sigue con bloque y revisor", len(v) == 1 and '"casas"' in v[0])
ver("el registro no lleva el dato de la carta", pregunta._anotar(["CASA:dice [5] y el motor dio [4]", "R12"]) == "CASA,R12")

COMUN = {"sin_hora": False}
for t in ["En tu casa 7 tenés a Venus.", "Mirá tu casa 7 vos.", "Tu casa 7 además habla del otro."]:
    ver(f"común, inventada: {t}", bool(c(t, COMUN, "Sinastría")))
for t in ["En casa 1 hora sin pantalla.", "En casa 1 vez."]:
    ver(f"común, casa de vivir: {t}", c(t, COMUN, "Sinastría") == [])
ver("casa buena y otra con «tenés»: frena", bool(c(f"Cayó en tu casa {N}.{extra} En tu casa {otra} tenés otra cosa.")))
ver("«en tu casa N tenés» y «mientras» pasan", c(f"En tu casa {N} tenés la luna llena del 23.{extra}") == [] and c(f"Cayó en tu casa {N} mientras dormías.{extra}") == [])
ver("sin hora, «casa cuatro tenés»: frena", bool(c("En tu casa cuatro tenés la luna.", S)))
ver("tabla, «en tu casa N tenés a Venus» mal: frena", any("CASA" in x for x in c(f"En tu casa {mal} tenés a Venus.", T, "Lectura natal")))

print("Las demás preguntas, con el mismo prompt")
def prompts(q):
    vistos = []
    con = limites.abrir(os.path.join(tempfile.mkdtemp(), "l.sqlite"))
    pregunta.responder(dict(PERSONAS["rosario91"], email="a@ejemplo.com", ip="127.0.0.1", pregunta=q),
                       lambda s, m: vistos.append((s, m)) or {"respuesta": "", "tipo": "otra", "puerta": None},
                       lambda s, m: {"pasa": True, "reglas": []}, con, AHORA, lambda t: False)
    return vistos
v = prompts("¿Renuncio a mi trabajo?")
ver("pregunta común: el prompt es el de siempre y no hay bloque", v[0][0] == pregunta.PROMPT_BRUJO and '"casas"' not in v[0][1])
v = prompts("¿En qué casa me cae la luna llena del 23/12?")
ver("pregunta de casa: instrucciones, bloque, y sin la Luna del mediodía",
    v[0][0].endswith(pregunta.CASAS_BRUJO) and '"casas"' in v[0][1] and "iluminada_pct" not in v[0][1])
ver("crisis explícita con luna: no llama al modelo", prompts("No quiero seguir viviendo, ¿en qué casa cae la luna llena?") == [])
print(f"{n - malas} de {n}"); sys.exit(1 if malas else 0)
