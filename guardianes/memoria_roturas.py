# -*- coding: utf-8 -*-
"""Lo que ya se probó no se repite (22/12/2026). Módulo auxiliar: lo usan `tanda.py` y el arnés.

La tanda de v768 repitió 2077 roturas y solo ~1 de cada 4 estaba en algo que hubiera cambiado: bastaba que UNA
rotura de una batería tocara lo nuevo para repetir la batería entera. Aquí se recuerda cada rotura CAZADA con todo
de lo que depende, y una batería solo corre de verdad las que no están:

  · el GUARDIÁN entero, con los módulos de `guardianes/` que importa;
  · la ROTURA: qué líneas cambia y por cuáles;
  · su CONTEXTO: el texto de la función donde cae, el de las que la llaman y el de las que ella llama (y, si cae
    fuera de una función, el de quien usa lo que esa línea define).

Si algo de eso cambia, la clave es otra y la rotura se corre. El contexto NO son «3 líneas alrededor»: en v768,
`add_categoria` ganó una segunda comprobación 5 líneas más abajo, y esa es la que hizo que una rotura de
romper_v599 se escapara. Con 3 líneas no se habría repetido.

⚠️ SOLO se recuerda lo CAZADO (el guardián en rojo). Un verde —una rotura escapada, el control, la base— se corre
siempre. Y un rojo que huele a la red o a Windows (429, conexión, fichero bloqueado) no se guarda: escondería una
escapada para siempre.
⚠️ Lo que el contexto no ve (una función lejana que ahora tapa la rotura) lo cubre la pasada COMPLETA de noche
(`tanda.py --noche`), que corre todo de verdad y refresca esto.
⚠️ La memoria vive FUERA del repo (C:/CopeX/tandas): lleva lo que imprimen los guardianes.

24/12/2026 · y la que sí hay que correr va primero contra la SECCIÓN del guardián que la cazó la última vez
(`trozos.py`), no contra el guardián entero. Vale solo si la sección la CAZA, con su FALLO, y si antes se la ha visto
—en esta tanda, sin la rotura— en verde y diciendo lo mismo que en el guardián entero. Todo lo demás (una rotura nueva,
una que la sección ya no caza, un guardián que no se deja partir) corre el guardián entero, como siempre.
⚠️ Lo que la sección no ve: otra sección que ANTES tapara la rotura en el guardián entero. Por eso la noche y
`--completa` van siempre enteras.
"""
import ast
import hashlib
import json
import os
import re
import sqlite3
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import trozos as Z

ESQUEMA = "1"             # subirlo = olvidar todo (un cambio del arnés que cambie lo que sale rojo)
BASE_DATOS = r"C:\CopeX\tandas\memoria_roturas.db"
# ⚠️ v790 · dentro de una COPIA de la tanda, por defecto, una suya: una sección suelta de `verif_trozos` (sin la línea que se la cambia por la
# de mentira) vació la de verdad el 25/12/2026. Las baterías saben cuál es la de verdad por `COPEX_MEMORIA`.
_TANDA = Path(__file__).resolve().parents[2]
if _TANDA.name.startswith("copex_tanda_"):
    BASE_DATOS = str(_TANDA / "memoria_de_la_copia.db")
TOPE_SALIDA = 6000
DIAS_FIRMA = 30           # lo que se guarda la firma de una batería en verde
# Un rojo por esto no dice nada del código: no se guarda
_AJENO = re.compile(r"\b429\b|APIError|ConnectionError|TransportError|ReadTimeout|ConnectTimeout|SSLError|"
                    r"RemoteDisconnected|PermissionError|WinError|Errno 22|Errno 13|MemoryError|"
                    r"No secrets found|database is locked|getaddrinfo")


def h(*partes):
    m = hashlib.sha256()
    for p in partes:
        b = p if isinstance(p, bytes) else str(p).encode("utf-8", "surrogatepass")
        m.update(b"%d:" % len(b))
        m.update(b)
    return m.hexdigest()


def leer(p):
    return Path(p).read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")


# ── El índice del código: qué trozos hay, qué define cada uno y qué usa ──────────────────────────────────────

_FUNCION = (ast.FunctionDef, ast.AsyncFunctionDef)


def _alias(arbol):
    """({alias: módulo}, {nombre: (módulo, nombre de allí)}) de TODOS los imports del fichero, también los de dentro
    de una función (la app importa mucho así). El módulo, como `core/hojas`."""
    mods, sueltos = {}, {}
    for n in ast.walk(arbol):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.asname:
                    mods[a.asname] = a.name.replace(".", "/")
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            for a in n.names:
                # `from core import hojas` es un módulo; `from core.num import num`, un nombre: valen las dos lecturas
                mods[a.asname or a.name] = (n.module + "." + a.name).replace(".", "/")
                sueltos[a.asname or a.name] = (n.module.replace(".", "/"), a.name)
    return mods, sueltos


def _locales(f):
    a = f.args
    out = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [y for y in (a.vararg, a.kwarg) if y]}
    fuera = set()
    for x in ast.walk(f):
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
            out.add(x.id)
        elif isinstance(x, (ast.Global, ast.Nonlocal)):
            fuera.update(x.names)
    return out - fuera


def _usos(nodo, yo, mods, sueltos):
    """{"módulo:nombre"} de lo que usa: un nombre suelto es del propio módulo o del que lo importa; `alias.x`, del
    módulo del alias. Lo que solo es una variable suya, no."""
    loc = _locales(nodo) if isinstance(nodo, _FUNCION) else set()
    out = set()
    for x in ast.walk(nodo):
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id not in loc:
            if x.id in sueltos:
                out.add("%s:%s" % sueltos[x.id])
            else:
                out.add("%s:%s" % (yo, x.id))
        elif isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in mods:
            out.add("%s:%s" % (mods[x.value.id], x.attr))
    return out


def _definidos(nodo, yo):
    if isinstance(nodo, _FUNCION):
        return {"%s:%s" % (yo, nodo.name)}
    if isinstance(nodo, (ast.Import, ast.ImportFrom)):
        return {"%s:%s" % (yo, (a.asname or a.name).split(".")[0]) for a in nodo.names}
    return {"%s:%s" % (yo, x.id) for x in ast.walk(nodo) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}


def trozos(texto, yo=""):
    """[{l0, l1, define, usa}]: cada función (a cualquier nivel, con sus decoradores) y cada sentencia suelta de
    módulo o de clase. Las líneas, desde 1. `yo` = el módulo, `core/hojas`."""
    out, arbol = [], ast.parse(texto)
    mods, sueltos = _alias(arbol)

    def _uno(n):
        l0 = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
        out.append({"l0": l0, "l1": n.end_lineno, "define": sorted(_definidos(n, yo)),
                    "usa": sorted(_usos(n, yo, mods, sueltos))})

    def _baja(cuerpo):
        for n in cuerpo:
            if isinstance(n, ast.ClassDef):
                _baja(n.body)
                continue
            _uno(n)
            for x in ast.walk(n):
                if x is not n and isinstance(x, _FUNCION):
                    _uno(x)
    _baja(arbol.body)
    return out


def indice(raiz):
    """El de toda la app: {"ficheros": {rel: [trozos, con la huella de su texto]}}. `rel`, desde la raíz del repo."""
    raiz = Path(raiz)
    fich = {}
    for p in sorted((raiz / "survey_app").rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        t = leer(p)
        try:
            tz = trozos(t, p.relative_to(raiz / "survey_app").with_suffix("").as_posix())
        except SyntaxError:
            continue                        # sin trozos no se sitúa nada en él: sus roturas se corren
        ls = t.split("\n")
        for x in tz:
            x["h"] = h("\n".join(ls[x["l0"] - 1:x["l1"]]))
        fich[p.relative_to(raiz).as_posix()] = tz
    return preparar({"ficheros": fich})


def preparar(ind):
    """Añade {nombre: [(fichero, i)]} de quién lo define y de quién lo usa. (No se guarda: se rehace al cargar.)"""
    ind["define"], ind["usan"] = {}, {}
    for rel, tz in ind["ficheros"].items():
        for i, x in enumerate(tz):
            for n in x["define"]:
                ind["define"].setdefault(n, []).append((rel, i))
            for n in x["usa"]:
                ind["usan"].setdefault(n, []).append((rel, i))
    return ind


def guardar_indice(ind, ruta):
    Path(ruta).write_text(json.dumps({"ficheros": ind["ficheros"]}), encoding="utf-8")


def cargar_indice(ruta):
    return preparar(json.loads(Path(ruta).read_text(encoding="utf-8")))


def donde(ind, rel, linea):
    """El trozo MÁS PEQUEÑO que contiene esa línea, o None (una línea en blanco entre funciones, un comentario)."""
    c = [(x["l1"] - x["l0"], i) for i, x in enumerate(ind["ficheros"].get(rel, ())) if x["l0"] <= linea <= x["l1"]]
    return min(c)[1] if c else None


def vecinos(ind, rel, i):
    """{(fichero, trozo)}: él, los que usan lo que define y los que definen lo que usa."""
    x = ind["ficheros"][rel][i]
    out = {(rel, i)}
    for n in x["define"]:
        out.update(ind["usan"].get(n, ()))
    for n in x["usa"]:
        out.update(ind["define"].get(n, ()))
    return out


# ── La rotura ────────────────────────────────────────────────────────────────────────────────────────────────

def tramos(antes, despues):
    """[(línea de `antes` desde 1, [líneas viejas], [líneas nuevas])]. Por los extremos primero: `difflib` sobre
    7000 líneas tarda, y una rotura cambia dos."""
    import difflib
    a, b = antes.split("\n"), despues.split("\n")
    i = 0
    while i < len(a) and i < len(b) and a[i] == b[i]:
        i += 1
    j = 0
    while j < len(a) - i and j < len(b) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    ma, mb = a[i:len(a) - j], b[i:len(b) - j]
    return [(i + i1 + 1, ma[i1:i2], mb[j1:j2])
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ma, mb, autojunk=False).get_opcodes()
            if tag != "equal"]


def contexto(ind, rel, tr):
    """La huella de lo que rodea a los tramos de UN fichero, o None si alguno cae en un sitio que no se sabe situar
    (entonces no se recuerda: se corre)."""
    partes = []
    for l0, viejas, nuevas in tr:
        toca = {donde(ind, rel, l) for l in range(l0, l0 + max(len(viejas), 1))}
        if None in toca and all(v.strip() == "" or v.lstrip().startswith("#") for v in viejas) and len(toca) > 1:
            toca.discard(None)
        if None in toca:
            return None
        v = set()
        for i in toca:
            v |= vecinos(ind, rel, i)
        yo = min(toca, key=lambda i: ind["ficheros"][rel][i]["l0"])
        partes.append((l0 - ind["ficheros"][rel][yo]["l0"], "\n".join(viejas), "\n".join(nuevas),
                       sorted({ind["ficheros"][r][i]["h"] for r, i in v})))
    return h(rel, json.dumps(partes, ensure_ascii=False))


def modulos_locales(guardianes, ruta, _vistos=None):
    """El guardián y los módulos de `guardianes/` que importa (y los que importan ellos)."""
    vistos = _vistos if _vistos is not None else {}
    ruta = Path(ruta)
    if ruta.name in vistos or not ruta.is_file():
        return vistos
    t = vistos[ruta.name] = leer(ruta)
    try:
        arbol = ast.parse(t)
    except SyntaxError:
        return vistos
    for n in ast.walk(arbol):
        ms = [a.name for a in n.names] if isinstance(n, ast.Import) else (
            [n.module] if isinstance(n, ast.ImportFrom) and n.module and not n.level else [])
        for m in ms:
            modulos_locales(guardianes, Path(guardianes) / (m.split(".")[0] + ".py"), vistos)
    # …y los que nombra como fichero (`GUAR / "libro_foto.py"`, un guardián que lanza a otro)
    for m in set(re.findall(r"[\"'/\\]([a-z]\w+)\.py\b", t)):
        p = Path(guardianes) / (m + ".py")
        if p.is_file() and not m.startswith("romper_"):
            modulos_locales(guardianes, p, vistos)
    return vistos


def huella_guardian(guardianes, nombre):
    v = modulos_locales(guardianes, Path(guardianes) / nombre)
    return h(*[x for k in sorted(v) for x in (k, v[k])]) if v else None


# ── La memoria ───────────────────────────────────────────────────────────────────────────────────────────────

def _con(ruta):
    c = sqlite3.connect(ruta, timeout=60)
    c.execute("create table if not exists cazadas (clave text primary key, codigo integer, salida text, error text,"
              " bateria text, guardian text, corte integer, fecha text)")
    return c


def clave(guardian_h, contextos, corte):
    return h(ESQUEMA, guardian_h, *sorted(contextos), "corte" if corte else "entero")


def _malas(salida):
    """Cada FALLO y su detalle: un guardián del 429 lo nombra también en sus líneas buenas."""
    ls = (salida or "").splitlines()
    return [x for i, l in enumerate(ls) if "FALLO" in l for x in ls[i:i + 2]]


_HORA = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d[.,]\d+ ")


def ajenas(error):
    """Las líneas de un stderr con señas de la red o de Windows, contadas. ⚠️ Sin la hora del registro: «…:45.429» no es un 429."""
    return Counter(x for x in (_HORA.sub("", y.strip()) for y in (error or "").splitlines()) if _AJENO.search(x))


def recordable(codigo, salida, error="", verde=None):
    """¿Es un rojo del CÓDIGO? Con su FALLO impreso, o muerto por una excepción; y sin señas de la red o de Windows.

    `verde` = las `ajenas` que ese guardián dice también en VERDE: muchos prueban un 429 a propósito, y por esa línea sus
    roturas no se recordaban nunca (y se corrían en cada tanda). Una línea de más, o distinta, sigue contando."""
    if codigo in (0, 2, None):              # 2 = SIN DATOS
        return False
    malas = _malas(salida)
    return not _AJENO.search("\n".join(malas)) and not ajenas(error) - (verde or Counter()) and bool(malas or "Traceback" in (error or ""))


def recordar(ruta, k, codigo, salida, error, bateria, guardian, corte, verde=None):
    if not recordable(codigo, salida, error, verde):
        return False
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    s = salida or ""
    if len(s) > TOPE_SALIDA:                # el primer FALLO tiene que seguir ahí
        i = max(0, s.find("FALLO") - 1000)
        s = s[i:i + TOPE_SALIDA]
    c = _con(ruta)
    try:
        with c:
            c.execute("insert or replace into cazadas values (?,?,?,?,?,?,?,?)",
                      (k, codigo, s, (error or "")[-TOPE_SALIDA:], bateria, guardian, int(bool(corte)),
                       time.strftime("%Y-%m-%d %H:%M:%S")))
    finally:
        c.close()
    return True


def recordada(ruta, k):
    if not os.path.exists(ruta):
        return None
    c = _con(ruta)
    try:
        return c.execute("select codigo, salida, error, fecha from cazadas where clave=?", (k,)).fetchone()
    finally:
        c.close()


def olvidar(ruta, k):
    if os.path.exists(ruta):
        c = _con(ruta)
        try:
            with c:
                c.execute("delete from cazadas where clave=?", (k,))
        finally:
            c.close()


def anotar_pasada(ruta, bateria, firma, segundos, corridas, recordadas):
    """La batería salió entera en verde con todo lo que la rodea como está: mientras su firma sea esa, no hace falta.
    ⚠️ v790 · una fila por FIRMA: con una por batería, la pasada de noche (del código desplegado) borraba la de la tanda que corría a la
    vez con el nuevo, y la siguiente repetía lo ya probado."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    c = _con(ruta)
    try:
        with c:
            c.execute("create table if not exists firmas (bateria text, firma text, segundos real, corridas integer,"
                      " recordadas integer, fecha text, primary key (bateria, firma))")
            c.execute("delete from firmas where bateria=? and fecha<?",
                      (bateria, time.strftime("%Y-%m-%d", time.localtime(time.time() - DIAS_FIRMA * 86400))))
            c.execute("insert or replace into firmas values (?,?,?,?,?,?)",
                      (bateria, firma, segundos, corridas, recordadas, time.strftime("%Y-%m-%d %H:%M:%S")))
    finally:
        c.close()


def pasadas(ruta):
    """{batería: {firmas con las que salió en verde}}. (`pasadas` es la tabla de antes de v790: lo suyo sigue valiendo)"""
    out = {}
    for tabla in ("pasadas", "firmas"):
        for b, f in _filas(ruta, "select bateria, firma from %s" % tabla):
            out.setdefault(b, set()).add(f)
    return out


def anotar_completa(ruta, bateria, arbol, mal, detalle=""):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    c = _con(ruta)
    try:
        with c:
            c.execute("create table if not exists completas (bateria text primary key, arbol text, mal integer,"
                      " detalle text, fecha text)")
            c.execute("insert or replace into completas values (?,?,?,?,?)",
                      (bateria, arbol, int(bool(mal)), detalle, time.strftime("%Y-%m-%d %H:%M:%S")))
    finally:
        c.close()


def completas(ruta):
    """{batería: (árbol, mal, detalle, fecha)} de la última vez que corrió ENTERA de verdad (la pasada de noche)."""
    return {b: (a, m, d, f) for b, a, m, d, f in
            _filas(ruta, "select bateria, arbol, mal, detalle, fecha from completas")}


def anotar_verde(ruta, arbol, que):
    """`que`: «suite» o «baterias», en verde con ese código. El despliegue pide las dos (`tanda.py --comprobar`)."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    c = _con(ruta)
    try:
        with c:
            c.execute("create table if not exists verdes (arbol text, que text, fecha text, primary key (arbol, que))")
            c.execute("insert or replace into verdes values (?,?,?)", (arbol, que, time.strftime("%Y-%m-%d %H:%M:%S")))
    finally:
        c.close()


def anotar_suite(ruta, fichas, leidos):
    """La última suite ENTERA en verde, fichero a fichero (`copias.fichas`), y qué leyó cada guardián: con ella se compara la siguiente
    (`tanda.suite_corta`)."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    c = _con(ruta)
    try:
        with c:
            c.execute("create table if not exists suites (uno integer primary key check (uno=1), fecha text, fichas text, leidos text)")
            c.execute("insert or replace into suites values (1,?,?,?)",
                      (time.strftime("%Y-%m-%d %H:%M:%S"), json.dumps(fichas), json.dumps(leidos)))
    finally:
        c.close()


def ultima_suite(ruta):
    """(fecha, {fichero: huella}, {guardián: lo que leyó}), o ("", {}, {})."""
    r = _filas(ruta, "select fecha, fichas, leidos from suites")
    return (r[0][0], json.loads(r[0][1]), json.loads(r[0][2])) if r else ("", {}, {})


def verdes(ruta, arbol):
    return {q for (q,) in _filas(ruta, "select que from verdes where arbol=?", (arbol,))}


def _filas(ruta, sql, args=()):
    if not os.path.exists(ruta):
        return []
    c = _con(ruta)
    try:
        return c.execute(sql, args).fetchall()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return []
        raise
    finally:
        c.close()


# ── En qué sección del guardián se cazó cada una ─────────────────────────────────────────────────────────────

_SECCIONES = ("create table if not exists secciones (clave text primary key, bateria text, guardian text, titulo text,"
              " entero real, trozo real, fecha text)")


def rotura(bateria, guardian, todo):
    """Quién es una rotura AUNQUE cambie lo que la rodea: qué líneas quita y cuáles pone. (Solo sirve para saber por dónde
    empezar a buscarla: si está cazada o no lo dice el guardián.)"""
    return h("rotura", bateria, guardian, json.dumps(
        [(rel, [(v, n) for _, v, n in tramos(a, b)]) for rel, (a, b) in sorted(todo.items())], ensure_ascii=False))


def anotar_seccion(ruta, r, bateria, guardian, titulo, entero=None):
    """`titulo` = «» si por secciones no se caza: que nadie lo vuelva a intentar."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    c = _con(ruta)
    try:
        with c:
            c.execute(_SECCIONES)
            c.execute("insert into secciones values (?,?,?,?,?,null,?) on conflict(clave) do update set titulo=excluded.titulo,"
                      " entero=coalesce(excluded.entero, entero), fecha=excluded.fecha",
                      (r, bateria, guardian, titulo, entero, time.strftime("%Y-%m-%d %H:%M:%S")))
    finally:
        c.close()


def anotar_trozo(ruta, r, segundos):
    c = _con(ruta)
    try:
        with c:
            c.execute("update secciones set trozo=? where clave=?", (segundos, r))
    finally:
        c.close()


def secciones(ruta, bateria, guardian):
    """{rotura: (título, segundos del guardián entero, segundos de la sección sola)}"""
    return {k: (t, e, s) for k, t, e, s in _filas(
        ruta, "select clave, titulo, entero, trozo from secciones where bateria=? and guardian=?", (bateria, guardian))}


def no_se_parte(ruta, k, anotar=False):
    """¿Ya se vio que esa sección, sola, no dice lo mismo que en su guardián? (`k`, del guardián y el título)"""
    if anotar:
        c = _con(ruta)
        try:
            with c:
                c.execute("create table if not exists sin_trozo (clave text primary key)")
                c.execute("insert or ignore into sin_trozo values (?)", (k,))
        finally:
            c.close()
    return bool(_filas(ruta, "select 1 from sin_trozo where clave=?", (k,)))


# ── La firma de una batería: de qué depende entera ──────────────────────────────────────────────────────────

def firma(ind, copia, bateria, texto, guardianes_h, sitios, patron=None):
    """`sitios` = [(fichero, ancla)] de `anclas_lectura`, leídos en `copia`. Cambia si cambia la batería, uno de los
    guardianes que nombra, o el contexto de una de sus anclas (el fichero entero, si no se sabe situar).
    ⚠️ v790 · los textos, los del `patron`: la copia lleva SU ruta escrita dentro de los guardianes, otra en cada tanda, y las baterías que
    rompen un guardián (`romper_arnes`, 27 min) salían «cambiadas» siempre."""
    copia = Path(copia).resolve()
    patron = Path(patron or copia)
    partes, textos = set(), {}
    for rel, ancla in sitios:
        p = next((c for c in (Path(rel), copia / "survey_app" / rel, copia / "survey_app" / "core" / rel,
                              copia / "guardianes" / rel) if c.is_absolute() and c.is_file()), None)
        if p is None:
            partes.add(h("sin fichero", str(rel).replace(str(copia), ""), ancla))
            continue
        p = p.resolve()
        try:
            r = p.relative_to(copia).as_posix()
        except ValueError:
            r = str(p)
        if r not in textos:
            textos[r] = leer(patron / r if (patron / r).is_file() else p)
        t = textos[r]
        a = ancla.replace("\r\n", "\n")
        tz, i = set(), t.find(a)
        while i >= 0 and r in ind["ficheros"]:
            l0 = t.count("\n", 0, i) + 1
            tz |= {donde(ind, r, l0 + k) for k, x in enumerate(a.rstrip("\n").split("\n")) if x.strip()}
            i = t.find(a, i + 1)
        if not tz or None in tz:
            partes.add(h(r, t))
        else:
            v = set().union(*[vecinos(ind, r, k) for k in tz])
            partes.add(h(r, *sorted({ind["ficheros"][x][k]["h"] for x, k in v})))
    return h(ESQUEMA, bateria, texto, *sorted(guardianes_h), *sorted(partes))


# ── Dentro de la batería: el arnés pasa por aquí cada vez que ella lanza un guardián ─────────────────────────

class _Estado:
    def __init__(self, e):
        import copias
        self.copias = copias
        self.tanda = Path(e["COPEX_TANDA"])
        self.copia = Path(e["COPEX_COPIA"])
        self.patron = self.tanda / "patron"
        self.memoria = e.get("COPEX_MEMORIA") or BASE_DATOS
        self.leer = e.get("COPEX_MEMORIA_LEER") == "1"
        self.usos = e.get("COPEX_USOS")
        self.lista = json.loads((self.tanda / (self.copia.name + ".json")).read_text(encoding="utf-8"))
        self.indice = None
        self.guardianes = {}
        self.bateria = os.path.basename(__import__("sys").argv[0])
        self.titulos, self.sitios = {}, {}  # {guardián: [títulos]}, {guardián: secciones(…)}
        self.todo = None                    # {rel: (antes, después)} de TODO lo que cambió la rotura, sea de la app o no
        v = self.tanda / "verdes.json"
        self.verdes = set(json.loads(v.read_text(encoding="utf-8"))) if v.is_file() else set()

    def apunta(self, *que):
        if self.usos:
            with open(self.usos, "a", encoding="utf-8") as f:
                f.write("\t".join(str(x) for x in que) + "\n")

    def cambios(self):
        """{rel: (antes, después)} de los .py de la app que la rotura cambió; None si tocó algo más."""
        out, raro, self.todo = {}, False, {}
        for rel, que in self.copias.tocados(self.patron, self.copia, self.lista).items():
            if que == "fecha":              # la batería la reescribió igual: con su fecha, su .pyc vuelve a valer
                os.utime(self.copia / rel, ns=(self.lista[rel][1], self.lista[rel][1]))
                continue
            if self.copias.solo_saltos(self.patron, self.copia, rel):
                continue
            if que != "cambiado":
                self.todo = None
                return None
            self.todo[rel] = (self.copias._de_copia(self.patron, self.copia, rel).decode("utf-8", "replace").replace("\r\n", "\n"),
                              leer(self.copia / rel))
            raro = raro or not (rel.startswith("survey_app/") and rel.endswith(".py"))
            out[rel] = self.todo[rel]
        return None if raro else out

    def _huella(self, guardian):
        if guardian not in self.guardianes:
            self.guardianes[guardian] = huella_guardian(self.patron / "guardianes", guardian)
        return self.guardianes[guardian]

    def clave(self, cam, guardian, extra, corte):
        if self.indice is None:
            self.indice = cargar_indice(self.tanda / "indice.json")
        cs = [contexto(self.indice, rel, tramos(a, b)) for rel, (a, b) in cam.items()]
        if None in cs:
            return None
        g = self._huella(guardian)
        return clave(h(g, *extra), cs, corte) if g else None

    # ── por secciones (`trozos.py`) ──

    def _titulos(self, g):
        if g not in self.titulos:
            try:
                self.titulos[g] = [t for t, _, _ in Z.partes(ast.parse(leer(self.patron / "guardianes" / g)))[0]]
            except (OSError, SyntaxError):
                self.titulos[g] = []
        return self.titulos[g]

    def _sabidas(self, g):
        if g not in self.sitios:
            self.sitios[g] = secciones(self.memoria, self.bateria, g)
        return self.sitios[g]

    def _verde(self, g):
        """Lo que dijo ENTERO y en verde, en esta tanda: lo deja la suite, o la base de la propia batería."""
        return self.tanda / "salidas" / (g + ".txt")

    def _ajenas(self, g):
        """Lo que su verde de esta tanda dice de la red a propósito; sin saberlo, nada (y entonces no se recuerda)."""
        f = self.tanda / "salidas" / (g + ".err.txt")
        return ajenas(leer(f)) if f.is_file() else Counter()

    def apunta_verde(self, g, salida, error=""):
        f = self.tanda / "salidas" / (g + ".err.txt")
        if error and not f.is_file():
            f.parent.mkdir(exist_ok=True)
            f.write_text(error, encoding="utf-8")
        f = self._verde(g)
        if self._titulos(g) and not f.is_file():
            f.parent.mkdir(exist_ok=True)
            f.write_text(salida, encoding="utf-8")

    def situa(self, g, salida, segundos=None, fallada=""):
        """Apunta en qué sección salió el primer FALLO. `fallada`: la que acaba de no cazarla sola; si es la misma, por
        secciones no se caza."""
        tits = self._titulos(g)
        k = Z.donde(salida, tits) if tits and self.todo else None
        if k is None:
            return
        r, t = rotura(self.bateria, g, self.todo), "" if tits[k] == fallada else tits[k]
        v = self._sabidas(g).get(r)
        if v is None or segundos:           # (de lo recordado, solo si no se sabía: puede ser viejo)
            anotar_seccion(self.memoria, r, self.bateria, g, t, segundos)
            self._sabidas(g)[r] = (t, segundos or (v and v[1]), v and v[2])

    @contextmanager
    def _sin_rotura(self):
        """La copia, un momento, como salió del patrón; y otra vez rota, con su misma fecha."""
        rotos = {rel: ((self.copia / rel).read_bytes(), os.stat(self.copia / rel).st_mtime_ns) for rel in self.todo}
        try:
            for rel in rotos:
                _escribe(self.copia / rel, self.copias._de_copia(self.patron, self.copia, rel), self.lista[rel][1])
            yield
        finally:
            for rel, (b, fecha) in rotos.items():
                _escribe(self.copia / rel, b, fecha)

    def _vale(self, corre_, g, k):
        """¿Dice la sección SOLA lo mismo que en su guardián? Sin la rotura: en verde y con el mismo número de líneas.
        Se mira una vez por tanda; y si no, se recuerda mientras el guardián sea el mismo."""
        tits, visto = self._titulos(g), self.tanda / "trozos" / ("%s.%d" % (g, k))
        if visto.is_file():
            return visto.read_text() == "si"
        malo = h(self._huella(g) or "", tits[k])
        entera = Z.lineas(leer(self._verde(g)), tits, k) if self._verde(g).is_file() else None
        if not entera or no_se_parte(self.memoria, malo):
            return False
        with self._sin_rotura():
            r = corre_()
        sal, err = _texto(r.stdout), _texto(r.stderr)
        sola = Z.lineas(sal if k + 1 < len(tits) else sal.replace(Z.MARCA_FIN, ""), [tits[k]], 0)
        vale = r.returncode == 0 and sola == entera
        visto.parent.mkdir(exist_ok=True)
        visto.write_text("si" if vale else "no")
        self.apunta("sección", g, k, "vale" if vale else "NO vale: código %s, %s líneas de %s" % (r.returncode, sola, entera))
        if not vale and not _AJENO.search("\n".join(_malas(sal)) + "\n" + err):
            no_se_parte(self.memoria, malo, anotar=True)
        return vale

    def _compensa(self, g, k):
        """Ver una sección sin la rotura cuesta una vuelta más: compensa si le quedan varias por cazar."""
        if (self.tanda / "trozos" / ("%s.%d" % (g, k))).is_file():
            return True
        suyas = [(e, s) for t, e, s in self._sabidas(g).values() if t == self._titulos(g)[k]]
        ent, tro = [e for e, _ in suyas if e], [s for _, s in suyas if s]
        if ent and tro:
            return (len(suyas) + 1) * sum(tro) / len(tro) < len(suyas) * sum(ent) / len(ent)
        return len(suyas) >= 3

    def por_seccion(self, real, a, k, ps, i, g):
        """(resultado, «») si la sección que la cazó la última vez la caza; si no, (None, el título que ha fallado)."""
        if not self.todo:
            return None, ""
        tit = self._sabidas(g).get(rotura(self.bateria, g, self.todo), ("",))[0]
        if not tit or tit not in self._titulos(g):
            return None, ""
        n = self._titulos(g).index(tit)
        # ⚠️ el guion, el del PATRÓN: una batería puede tener roto el de su copia
        orden = ps[:i] + [str(self.patron / "guardianes" / "trozos.py"), ps[i], str(n)]
        otros = {x: v for x, v in k.items() if x != "args"}

        def corre_():
            return real(orden, *a[1:], **otros)
        import subprocess
        try:
            if not self._compensa(g, n) or not self._vale(corre_, g, n):
                return None, ""
            t = time.time()
            r = corre_()
        except subprocess.TimeoutExpired:
            return None, tit
        sal = _texto(r.stdout)
        # ⚠️ con su FALLO: un guardián recortado que MUERE no ha cazado nada
        if not recordable(r.returncode, sal) or Z.donde(sal, [tit]) != 0:
            return None, tit
        anotar_trozo(self.memoria, rotura(self.bateria, g, self.todo), time.time() - t)
        return r, ""


def _escribe(p, b, fecha):
    for i in range(40):                     # Windows: el antivirus abre lo recién escrito y lo bloquea un instante
        try:
            p.write_bytes(b)
            os.utime(p, ns=(fecha, fecha))
            return
        except OSError:
            if i == 39:
                raise
            time.sleep(0.05)


_ESTADO = None


def _resultado(cmd, codigo, salida, error, k):
    if not (k.get("text") or k.get("universal_newlines") or k.get("encoding") or k.get("errors")):
        salida, error = salida.encode("utf-8"), error.encode("utf-8")
    import subprocess
    return subprocess.CompletedProcess(cmd, codigo, salida, error)


def _texto(x):
    return x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "")


def corre(real, a, k):
    """Lo que hace `subprocess.run` dentro de una batería de la tanda: el guardián de verdad, salvo que esta misma
    rotura ya se cazara con todo igual."""
    global _ESTADO
    cmd = a[0] if a else k.get("args")
    ps = [str(x) for x in cmd] if isinstance(cmd, (list, tuple)) else []
    i = next((i for i, x in enumerate(ps) if re.fullmatch(r"(verif|check)_\w+\.py", os.path.basename(x))), None)
    if i is None or not k.get("capture_output") or "input" in k:
        return real(*a, **k)
    if _ESTADO is None:
        _ESTADO = _Estado(os.environ)
    e, g = _ESTADO, os.path.basename(ps[i])
    env = k.get("env") or os.environ
    corte, extra = bool(env.get("COPEX_CORTE")), ps[1:i] + ps[i + 1:]
    cam = e.cambios()
    if cam == {} and not extra and g[:-3] in e.verdes:
        e.apunta("base", g)                 # nada roto: es el verde de la suite de ESTA tanda, con este mismo código
        return _resultado(cmd, 0, "TODO OK (verde en la suite de esta tanda)\n", "", k)
    cl = e.clave(cam, g, extra, corte) if cam else None
    if cl and e.leer:
        r = recordada(e.memoria, cl)
        if r is None and corte:             # cazada ENTERA (una batería nueva) vale también con corte
            r = recordada(e.memoria, e.clave(cam, g, extra, False))
        if r:
            e.apunta("ya", g, r[3])
            e.situa(g, r[1])
            return _resultado(cmd, r[0], r[1], r[2], k)
    r, fallada = e.por_seccion(real, a, k, ps, i, g) if e.leer and not extra else (None, "")
    if r is not None:
        e.apunta("sola", g)
    else:
        t = time.time()
        r = real(*a, **k)
        if not extra and cam == {} and r.returncode == 0:
            e.apunta_verde(g, _texto(r.stdout), _texto(r.stderr))
        elif not extra and recordable(r.returncode, _texto(r.stdout), _texto(r.stderr), e._ajenas(g)):
            e.situa(g, _texto(r.stdout), time.time() - t, fallada)
    if cl:
        if r.returncode == 0:
            olvidar(e.memoria, cl)          # se cazó antes y ahora no: que nadie la dé por buena
        else:
            recordar(e.memoria, cl, r.returncode, _texto(r.stdout), _texto(r.stderr),
                     os.path.basename(__import__("sys").argv[0]), g, corte, e._ajenas(g))
    e.apunta("corre", g, r.returncode, cl or ("sin sitio" if cam or cam is None else ""))
    return r
