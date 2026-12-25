# -*- coding: utf-8 -*-
"""
casas.py · «Eso que te da vueltas» · v0.1 (25/12/2026)

«¿En qué casa me cae la luna llena del 23?»: el dato sale del motor, ya resuelto, y el modelo solo lo cuenta.
- buscar(): si la pregunta nombra una luna nueva o llena, un grado o una casa de la carta, devuelve el bloque
  «casas» con UNA cosa calculada (la que se preguntó). Si no, None: la pregunta sigue exactamente como antes.
- controlar(): por código, la casa y el grado del texto tienen que ser los del bloque.

Casa al borde: si con 15 minutos más o menos de hora de nacimiento cambia, van las dos posibles.
Sin hora no hay casas (R8): va el signo, el grado y, si lo hay, el planeta natal que toca.
Horas y fechas de las lunas, en hora argentina. Casas del motor (Topocéntrico; Whole Sign en latitudes altas).
"""
from __future__ import annotations
import re
from datetime import date, datetime, timedelta

import calculo_pregunta as cp
from filtros import _plano

M = cp.m
MINUTOS_BORDE = 15
DIAS_RECIENTE = 5      # sin fecha ni «próxima»: la luna que pasó hace hasta 5 días; si no, la que viene
SIGNOS = {_plano(s): s for s in M.SIGNOS}
MESES = {n: i + 1 for i, n in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                         "septiembre", "octubre", "noviembre", "diciembre"])}
MESES["setiembre"] = 9
PLANETAS = {_plano(p): p for p in cp.CIELO}
DE_QUE_HABLA = {
    1: "vos: tu cuerpo, tu manera de arrancar y de mostrarte", 2: "lo tuyo: tu dinero, tus cosas y lo que valorás",
    3: "lo de todos los días cerca tuyo: hablar, aprender, hermanos y vecinos",
    4: "tu hogar: tu familia, tu origen y lo íntimo", 5: "lo que disfrutás: crear, jugar, el romance y los hijos",
    6: "tu rutina: el trabajo diario, los hábitos y el cuidado de tu cuerpo",
    7: "el otro: la pareja, los socios y los acuerdos",
    8: "lo compartido: lo que se pone en común, la confianza profunda y lo que se transforma",
    9: "lo que agranda tu mundo: viajes, estudios y creencias",
    10: "tu lugar afuera: el trabajo a la vista de todos y tu rumbo",
    11: "tu gente: amistades, grupos y proyectos a futuro", 12: "lo de adentro: el descanso, el silencio y lo que no se ve",
}
_S = "|".join(SIGNOS)
_P = "|".join(PLANETAS)
_MES = "|".join(MESES)
LUNACION = re.compile(r"\b(luna (nueva|llena)|superluna|lunacion(es)?)\b")
GRADO = re.compile(rf"\b(\d{{1,2}})\s*(?:(?:°|o\b|grados?\b)\s*(?:\d{{1,2}}\s*['′’]?\s*)?(?:de\s+|en\s+)?|de\s+)({_S})\b")
ASTRO = re.compile(rf"\b({_P}|{_S}|cartas?|natal(es)?|astral(es)?|transitos?|planetas?|ascendente|eclipse|grados?)\b")
CASA_ASTRO = re.compile(r"\b(que|cual|cuales) (es la |son las )?casas?\b|\bcasas? (\d{1,2}|[ivx]+|astral(es)?|astrologicas?|natal(es)?)\b|"
                        r"\bcasas? de (mi|la) carta\b|\bdonde (me )?(cae|toca|pega)\b|\b(cae|toca|pega) en mi carta\b")
VIVIENDA = re.compile(r"\b(compr|alquil|vend|mud|hipotec|constru)\w*")
# Salud, embarazo y duelo: ahí no va ninguna luna ni casa (R2). Sin bloque, la pregunta sigue el camino de siempre.
# Es la primera red; la segunda es la clasificación con Haiku de pregunta.py, que no depende de esta lista.
DELICADO = re.compile(
    r"(?<!casa )\b(tengo|tiene|tienen|tuve|tuvo|con|un|el) cancer\b(?!\s+(en (mi|la|su|que) (carta|casa)|en casa|ascendente))|"
    r"cancer (terminal|de (mama|pulmon|colon|piel|prostata|utero|ovario|tiroides|higado|estomago|pancreas|garganta|mi mama|mi papa))|"
    r"diagnostic|quimio|radioterap|tumor|metastasis|biopsia|leucemia|infarto|\bacv\b|\bvih\b|diabet|panico|de salud|enferm|"
    r"me oper|se opera|lo operan|la operan|operaci|operar|cirug|tratamiento|sintoma|internad|internar|hospital|depresion|"
    r"\bdolor\b|curar|embaraz|abort|\bparto\b|un bebe|perdi (el|mi|un) bebe|in vitro|atraso|cesarea|perdi a|ya no esta\b|partio mi|"
    r"murio|murieron|muert[eo]|\bmorir|fallec|duelo|viud")
FECHA = re.compile(rf"\b(\d{{1,2}})(?:[/.-](\d{{1,2}})(?:[/.-](\d{{4}}|\d{{2}}))?|\s+de\s+({_MES})(?:\s+(?:de|del)\s+(\d{{4}}))?)\b")
DIA = re.compile(r"\b(?:el|del|dia)\s+(\d{1,2})\b(?!\s*(?:de|°|o\b|grados?|[/.-]\d))")


def _cerca(cands: list[date], hoy: date) -> date | None:
    return min(cands, key=lambda d: abs((d - hoy).days), default=None)


def _fecha(y: int, mes: int, dia: int) -> date | None:
    try:
        return date(y, mes, dia)
    except ValueError:
        return None


def _fecha_nombrada(p: str, hoy: date) -> date | None:
    """La fecha del cielo que nombra la pregunta. Una de otra época («nací el 3/5/1980») no cuenta."""
    for m in FECHA.finditer(p):
        dia, mes = int(m[1]), int(m[2]) if m[2] else MESES[m[4]]
        anio = m[3] or m[5]
        if anio:
            anio = int(anio) + (2000 if len(anio) == 2 else 0)
            if abs(anio - hoy.year) > 1:
                continue
        elif re.search(r"\b(naci|nacimiento|cumplo|cumpleanos)\b[^,.;?]{0,15}$", p[:m.start()]):
            continue
        d = _cerca([x for y in ([anio] if anio else range(hoy.year - 1, hoy.year + 2)) if (x := _fecha(y, mes, dia))], hoy)
        if d:
            return d
    if m := DIA.search(p):
        meses = [(hoy.year + (hoy.month - 1 + k) // 12, (hoy.month - 1 + k) % 12 + 1) for k in (-1, 0, 1)]
        return _cerca([x for y, mes in meses if (x := _fecha(y, mes, int(m[1])))], hoy)
    if re.search(r"\b(ayer|anoche)\b", p):
        return hoy - timedelta(days=1)
    if re.search(r"\bmanana\b", p):
        return hoy + timedelta(days=1)
    return hoy if re.search(r"\b(hoy|esta noche|ahora)\b", p) else None


def _elegir_luna(p: str, ahora: datetime, fecha: date | None) -> tuple[float, str, str] | None:
    """(instante, «nueva»|«llena», aclaración) de la luna que se preguntó."""
    jd = M.jd_desde_local(ahora, cp.TZ_AR)
    centro = M.jd_desde_local(datetime(fecha.year, fecha.month, fecha.day, 12), cp.TZ_AR) if fecha else jd
    lunas = M.lunaciones_jd(centro - 200, centro + 200)
    tipos = set(re.findall(r"\bluna (nueva|llena)\b", p)) or ({"llena"} if "superluna" in p else set())
    if tipos:
        lunas = [x for x in lunas if x[1] in tipos]
    dia = lambda x: M.hora_minuto(x[0], cp.TZ_AR).date()
    if fecha:
        x = min(lunas, key=lambda x: abs((dia(x) - fecha).days))
        lejos = abs((dia(x) - fecha).days)
        if lejos > 1 and not tipos and not LUNACION.search(p):
            return None                        # «la luna del 28»: es la Luna de ese día, no una lunación
        return x + (f"el {fecha.day}/{fecha.month} no hubo ni hay luna {x[1]}: esta es la más cercana" if lejos > 1 else "",)
    # El mes y el signo cuentan solo pegados a la luna: «soy Libra» o «nací en marzo» hablan de la persona.
    if m := re.search(rf"\b(?:luna(?: nueva| llena)?|superluna|lunacion) (?:de|en) ({_MES})\b", p):
        lunas = [x for x in lunas if dia(x).month == MESES[m[1]]] or lunas
    if m := re.search(rf"\b(?:luna (?:nueva|llena)|superluna|lunacion) (?:de|en) ({_S})\b", p):
        lunas = [x for x in lunas if _plano(M.signo_de(M.cielo_pos(x[0], "Luna")[0])) == m[1]] or lunas
    antes, despues = [x for x in lunas if x[0] <= jd], [x for x in lunas if x[0] > jd]
    if re.search(r"\b(proxima|siguiente|viene|vendra)\b", p) and despues:
        return despues[0] + ("",)
    if re.search(r"\b(pasada|ultima|anterior|paso|cayo)\b", p) and antes:
        return antes[-1] + ("",)
    if antes and (not despues or jd - antes[-1][0] <= DIAS_RECIENTE):
        return antes[-1] + ("",)
    return despues[0] + ("",)


class _Carta:
    def __init__(self, d: dict):
        self.sin_hora = not d.get("hora")
        self.natal = M.astro(d["fecha"], d.get("hora"), d["lat"], d["lon"], d["tz"])
        self.cusp = []
        if not self.sin_hora:
            paso = MINUTOS_BORDE / 1440
            self.cusp = [self.natal["cusp_deg"]] + [M.astro_jd(self.natal["jd"] + s, d["lat"], d["lon"])["cusp_deg"]
                                                    for s in (-paso, paso)]

    def punto(self, lon: float) -> dict:
        r = {"posicion": M.fmt_de(lon), "en_corto": f"{int(lon % 30)}° de {M.signo_de(lon)}"}
        if self.sin_hora:
            nat = [k for k in cp.NATALES if k != "Luna"]
            toca = [c for c in M._contactos_punto(lon, self.natal) if c["natal"] in nat]
            if toca:
                k = toca[0]["natal"]
                r["toca"] = {"natal": k, "posicion": self.natal["pos"][k]["fmt"], "significa": cp.GLOSARIO[k],
                             "como": cp.ASPECTO_LLANO.get(toca[0]["aspecto"].lower(), toca[0]["aspecto"].lower())}
            return r
        casas = list(dict.fromkeys(M.casa_de(lon, c) for c in self.cusp))   # la primera, la de la hora que dio
        r["casa"] = casas[0]
        r["de_que_habla_la_casa"] = DE_QUE_HABLA[casas[0]]
        if len(casas) > 1:
            r["al_borde_con"] = [{"casa": c, "de_que_habla": DE_QUE_HABLA[c]} for c in casas[1:]]
        return r


def buscar(datos: dict, ahora: datetime) -> dict | None:
    """El bloque «casas» de los hechos, o None si la pregunta no va por ahí."""
    p = _plano(datos["pregunta"])
    grado, luna = GRADO.search(p), LUNACION.search(p)
    if grado and int(grado[1]) > 29:
        grado = None
    if DELICADO.search(p):
        return None
    pide = bool(CASA_ASTRO.search(p) and (luna or ASTRO.search(p)))
    if pide and VIVIENDA.search(p) and not re.search(r"\b(cae|carta|casa \d)", p):
        pide = False                           # «¿qué casa me compro?» es una vivienda
    if not (pide or luna):
        return None
    cp._efemerides_en_este_hilo()
    carta, hoy = _Carta(datos), ahora.date()
    fecha = _fecha_nombrada(p, hoy)
    r = {"pregunta_por_la_casa": pide, "sin_hora": carta.sin_hora}
    planeta = re.search(rf"\b({_P})\b", p)
    es_natal = re.search(r"\b(tengo|natal|naci|mi (" + _P + r"))\b", p) and not fecha

    if grado and not luna:
        lon = M.SIGNOS.index(SIGNOS[grado[2]]) * 30 + int(grado[1])
        return {**r, "que": f"el grado {grado[1]} de {SIGNOS[grado[2]]}", **carta.punto(lon), "puerta": "Lectura natal"}
    if luna or (planeta and planeta[1] == "luna" and not es_natal):
        x = _elegir_luna(p, ahora, fecha)
        if x:
            jd, tipo, aclaracion = x
            t = M.hora_minuto(jd, cp.TZ_AR)
            r.update(que=f"la luna {tipo} del {t.day}/{t.month}", fecha=t.date().isoformat(),
                     hora_argentina=t.strftime("%H:%M"), cuando="ya pasó" if t <= ahora else "todavía no llegó",
                     **carta.punto(M.cielo_pos(jd, "Luna")[0]))
            if aclaracion:
                r["aclaracion"] = aclaracion
            if pide:
                r["puerta"] = "Lunaciones"
            return r
    if planeta:
        k = PLANETAS[planeta[1]]
        if es_natal:
            if k == "Luna" and carta.sin_hora:
                return {**r, "que": "la Luna natal", "puerta": "Lectura natal"}
            return {**r, "que": f"{k} natal", **carta.punto(carta.natal["pos"][k]["grados"]), "puerta": "Lectura natal"}
        cuando = datetime(fecha.year, fecha.month, fecha.day, 12) if fecha and fecha != hoy else ahora
        lon = M.cielo_pos(M.jd_desde_local(cuando, cp.TZ_AR), k)[0]
        return {**r, "que": f"{k} en el cielo del {cuando.day}/{cuando.month}", **carta.punto(lon), "puerta": "Lectura del mes"}
    r["que"], r["puerta"] = "las casas de su carta", "Lectura natal"
    if not carta.sin_hora:
        r["planetas_natales"] = {k: carta.punto(carta.natal["pos"][k]["grados"]) for k in cp.NATALES}
    return r


# ---------------------------------------------------------------- control por código
_NUM = {n: i + 1 for i, n in enumerate(["uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
                                       "once", "doce"])}
_ORD = {n: i + 1 for i, n in enumerate(["primera", "segunda", "tercera", "cuarta", "quinta", "sexta", "septima", "octava",
                                       "novena", "decima", "undecima", "duodecima"])}
_ROM = {n: i + 1 for i, n in enumerate("I II III IV V VI VII VIII IX X XI XII".split())}
_UNIDAD = r"(?!\s+(?:minutos?|horas?|dias?|noches?|semanas?|veces|vez|cosas?|objetos?|personas?)\b)"
_NO_CASA = (r"(?!\s+(?!(?:los|las|es|tus|sus|mas|nos|tenes|estas|ves|sos|vos|ademas|mientras|despues|entonces|quizas)\b)"
            r"\w+s\b)")   # «en tu casa diez minutos», «tres respiraciones»: es la de vivir
_CASA_CIFRA = re.compile(rf"\bcasas?\s+\d{{1,2}}\b{_UNIDAD}")
_CASA_ROM = re.compile(r"\b[Cc]asas?\s+([IVX]+)\b")
_N = rf"(\d{{1,2}}\b{_UNIDAD}|(?:{'|'.join([*_NUM, *_ORD])})\b{_NO_CASA})"
_CASA_N = re.compile(rf"\bcasas?\s+{_N}(?:\s*,?\s*(?:y|o|u)\s+(?:(?:en|a|de)\s+)?(?:la\s+)?{_N})?")
_ORD_CASA = re.compile(r"\b(" + "|".join(_ORD) + r")\s+casa\b")
_LA_N = re.compile(r"\b(?:la|tu)\s+(\d{1,2})\b(?!\s*(?:°|/|:|de\b))")
_GRADO_TXT = re.compile(rf"\b(\d{{1,2}})\s*°\s*(?:(\d{{1,2}})\s*['′’´]\s*)?(?:de\s+)?({_S})\b")


def casas_nombradas(texto: str) -> set[int]:
    p, out = _plano(texto), set()
    crudos = [g for m in _CASA_N.finditer(p) for g in m.groups() if g] + _ORD_CASA.findall(p)
    if crudos:
        crudos += _LA_N.findall(p)             # «tu casa 4, al borde de la 5»
    for g in crudos:
        out.add(int(g) if g.isdigit() else _NUM.get(g) or _ORD[g])
    return out | {_ROM[g] for g in _CASA_ROM.findall(texto) if g in _ROM}


def _esperadas(b: dict) -> set[int]:
    puntos = [b, *b.get("planetas_natales", {}).values()]
    return {x["casa"] for x in puntos if "casa" in x} | {y["casa"] for x in puntos for y in x.get("al_borde_con", [])}


def controlar(salida: dict, hechos: dict, con_puerta: bool) -> list[str]:
    """La casa y el grado del texto, contra lo que calculó el motor."""
    b, txt, fallas = hechos.get("casas"), salida.get("respuesta") or "", []
    if not b:   # pregunta común: solo «casa 7» en cifras, que sin bloque es inventada, y la puerta que no le toca
        if _CASA_CIFRA.search(_plano(txt)):
            fallas.append("CASA:nombra una casa que no está calculada")
        if salida.get("puerta") == "Lunaciones":
            fallas.append("R18:Lunaciones no es para esta pregunta")
        return fallas
    dichas = casas_nombradas(txt)
    if b["sin_hora"] and dichas:
        fallas.append("CASA:nombra una casa que no está calculada")
    esperadas = _esperadas(b)
    tabla = "planetas_natales" in b
    if esperadas and dichas - esperadas and not tabla:
        fallas.append(f"CASA:dice {sorted(dichas)} y el motor dio {sorted(esperadas)}")
    for frase in re.split(r"(?<=[.!?;])\s", txt) if tabla else []:   # tabla: un planeta y una casa en la misma frase
        cuales = {PLANETAS[x] for x in re.findall(rf"\b({_P})\b", _plano(frase))}
        if len(cuales) == 1 and not re.search(r"\bno\b", _plano(frase)):
            k = cuales.pop()
            if k in b["planetas_natales"] and casas_nombradas(frase) - _esperadas(b["planetas_natales"][k]):
                fallas.append(f"CASA:{k} no está en la casa que dice")
    if b["pregunta_por_la_casa"] and con_puerta:
        if esperadas and not tabla:
            if b["casa"] not in casas_nombradas(re.split(r"(?<=[.!?])\s", txt.strip(), maxsplit=1)[0]):
                fallas.append(f"CASA:la primera frase tiene que decir «casa {b['casa']}»")
            if esperadas - dichas:
                fallas.append(f"CASA:está al borde, tiene que nombrar las casas {sorted(esperadas)}")
        if salida.get("puerta") != b["puerta"]:
            fallas.append(f"R18:la lectura para esto es {b['puerta']}")
    en_hechos = _plano(str({k: v for k, v in hechos.items() if k != "cruces_de_hoy"}) + str(hechos.get("cruces_de_hoy", "")))
    validos = {(int(g), s) for g, _, s in _GRADO_TXT.findall(en_hechos)}
    exactos = {(int(g), int(mi), s) for g, mi, s in _GRADO_TXT.findall(en_hechos) if mi}
    for g, mi, s in _GRADO_TXT.findall(_plano(txt)):
        if (int(g), s) not in validos or (mi and (int(g), int(mi), s) not in exactos):
            fallas.append(f"DATO:{g}° de {SIGNOS[s]} no está en los hechos")
    return fallas
