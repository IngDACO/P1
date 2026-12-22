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
"""
import ast
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

ESQUEMA = "1"             # subirlo = olvidar todo (un cambio del arnés que cambie lo que sale rojo)
BASE_DATOS = r"C:\CopeX\tandas\memoria_roturas.db"
TOPE_SALIDA = 6000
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


def recordable(codigo, salida, error=""):
    """¿Es un rojo del CÓDIGO? Con su FALLO impreso, o muerto por una excepción; y sin señas de la red o de Windows."""
    if codigo in (0, 2, None):              # 2 = SIN DATOS
        return False
    ls = (salida or "").splitlines()
    # las señas, en el FALLO y su detalle: un guardián del 429 lo nombra también en sus líneas buenas
    malas = [x for i, l in enumerate(ls) if "FALLO" in l for x in ls[i:i + 2]]
    return not _AJENO.search("\n".join(malas) + "\n" + (error or "")) and bool(malas or "Traceback" in (error or ""))


def recordar(ruta, k, codigo, salida, error, bateria, guardian, corte):
    if not recordable(codigo, salida, error):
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
    """La batería salió entera en verde con todo lo que la rodea como está: mientras su firma sea esa, no hace falta."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    c = _con(ruta)
    try:
        with c:
            c.execute("create table if not exists pasadas (bateria text primary key, firma text, segundos real,"
                      " corridas integer, recordadas integer, fecha text)")
            c.execute("insert or replace into pasadas values (?,?,?,?,?,?)",
                      (bateria, firma, segundos, corridas, recordadas, time.strftime("%Y-%m-%d %H:%M:%S")))
    finally:
        c.close()


def pasadas(ruta):
    """{batería: (firma, segundos)}"""
    return {b: (f, s) for b, f, s in _filas(ruta, "select bateria, firma, segundos from pasadas")}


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


# ── La firma de una batería: de qué depende entera ──────────────────────────────────────────────────────────

def firma(ind, copia, bateria, texto, guardianes_h, sitios):
    """`sitios` = [(fichero, ancla)] de `anclas_lectura`, leídos en `copia`. Cambia si cambia la batería, uno de los
    guardianes que nombra, o el contexto de una de sus anclas (el fichero entero, si no se sabe situar)."""
    copia = Path(copia)
    partes, textos = set(), {}
    for rel, ancla in sitios:
        p = next((c for c in (Path(rel), copia / "survey_app" / rel, copia / "survey_app" / "core" / rel,
                              copia / "guardianes" / rel) if c.is_absolute() and c.is_file()), None)
        if p is None:
            partes.add(h("sin fichero", str(rel), ancla))
            continue
        p = p.resolve()
        try:
            r = p.relative_to(copia.resolve()).as_posix()
        except ValueError:
            r = str(p)
        t = textos.setdefault(r, leer(p))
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
        v = self.tanda / "verdes.json"
        self.verdes = set(json.loads(v.read_text(encoding="utf-8"))) if v.is_file() else set()

    def apunta(self, *que):
        if self.usos:
            with open(self.usos, "a", encoding="utf-8") as f:
                f.write("\t".join(str(x) for x in que) + "\n")

    def cambios(self):
        """{rel: (antes, después)} de los .py de la app que la rotura cambió; None si tocó algo más."""
        out = {}
        for rel, que in self.copias.tocados(self.patron, self.copia, self.lista).items():
            if que == "fecha":              # la batería la reescribió igual: con su fecha, su .pyc vuelve a valer
                os.utime(self.copia / rel, ns=(self.lista[rel][1], self.lista[rel][1]))
                continue
            if self.copias.solo_saltos(self.patron, self.copia, rel):
                continue
            if que != "cambiado" or not (rel.startswith("survey_app/") and rel.endswith(".py")):
                return None
            out[rel] = (leer(self.patron / rel), leer(self.copia / rel))
        return out

    def clave(self, cam, guardian, extra, corte):
        if self.indice is None:
            self.indice = cargar_indice(self.tanda / "indice.json")
        cs = [contexto(self.indice, rel, tramos(a, b)) for rel, (a, b) in cam.items()]
        if None in cs:
            return None
        if guardian not in self.guardianes:
            self.guardianes[guardian] = huella_guardian(self.patron / "guardianes", guardian)
        g = self.guardianes[guardian]
        return clave(h(g, *extra), cs, corte) if g else None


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
            return _resultado(cmd, r[0], r[1], r[2], k)
    r = real(*a, **k)
    if cl:
        if r.returncode == 0:
            olvidar(e.memoria, cl)          # se cazó antes y ahora no: que nadie la dé por buena
        else:
            recordar(e.memoria, cl, r.returncode, _texto(r.stdout), _texto(r.stderr),
                     os.path.basename(__import__("sys").argv[0]), g, corte)
    e.apunta("corre", g, r.returncode, cl or ("sin sitio" if cam or cam is None else ""))
    return r
