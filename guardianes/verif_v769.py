# -*- coding: utf-8 -*-
"""v769 · 1ª de la auditoría del 22/12/2026: el libro de cada empresa y «no se pudo leer» no es «no hay».

ACC-01  dos empresas en el MISMO proceso, cada una con su libro: el manejador de una hoja se guardaba sin el libro en la
        clave y el primero que la abría la fijaba para todos. Aquí, con las funciones de verdad sobre dos libros falsos:
        leer, guardar y fichar caen cada uno en el suyo. Y una red AST: ninguna función cacheada resuelve el libro dentro.
ACC-02  «Groups» sin leer → se usa lo último leído bien o se LANZA; nunca el libro maestro.
DAT-03  un fallo de lectura LANZA (`LecturaFallida`), no se guarda 120 s como «vacío», y no se insiste en cada hoja. Red
        AST: de toda función cacheada, los `except` por los que pasa una lectura dejan pasar `LecturaFallida`.
DAT-05  tras un 5xx solo se repite lo que se puede repetir (leer, y escribir valores en su sitio); un alta o un borrado, no.
DAT-08  el cliente de Google lleva un tiempo límite.
GAS-03 HOR-04 HOR-09 INI-07 WHA-01 IAS-14 IAS-15: quien decidía con un falso vacío (nómina doble, el tablero borrado, la
        salida bloqueada, «All clear», los chats de WhatsApp vueltos a su semilla, los manuales y la memoria del asistente).
ACC-04 ACC-05 PRB-01: el propietario, en el libro de la empresa de la obra que elige. ACC-09: no se borra de Drive con la
        lista de obras sin leer. Y la app ENTERA, con todas las lecturas caídas, para los tres roles: ni una traza.

Sin red ni escrituras reales: libros en memoria, puestos en `timeclock._abrir` (el único sitio donde la app abre uno).
"""
import ast
import json
import os
import re
import sqlite3
import sys
import tempfile
import types
from datetime import date, timedelta

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS, N_OK = [], [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read()


import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from core import (alerts, auth, ausencias, chat_memoria, chat_ui, claims, clock, fallos, hojas, invoices, jobs,     # noqa: E402
                  manuals, necesita_ui, operaciones_ui, payroll, prestart, projects, roster, tenant, timeclock,
                  toolruns, whatsapp)

# ═══════════════════════════ El mundo: un maestro y dos empresas, en memoria ═══════════════════════════
_A1 = re.compile(r"^([A-Z]+)(\d+)")


def _col(letras):
    n = 0
    for ch in letras:
        n = n * 26 + ord(ch) - 64
    return n


class Caida(Exception):
    """Lo que lanza una lectura con Google caído (la app solo mira que sea una excepción)."""


class Hoja:
    def __init__(self, libro, title, cab, filas=()):
        self.spreadsheet, self.title, self.cab = libro, title, list(cab)
        self.filas = [[str(x) for x in f] for f in filas]
        self.id = 1

    @property
    def col_count(self):
        return 200

    def _todo(self):
        MUNDO.lecturas += 1
        if MUNDO.caido or self.title in MUNDO.sueltas_caidas:
            raise Caida("APIError: [429] Quota exceeded (simulado)")
        return [list(self.cab)] + [list(f) for f in self.filas]

    def get_all_values(self, *a, **k):
        return self._todo()

    def get_all_records(self, *a, **k):
        v = self._todo()
        return [{c: (f[i] if i < len(f) else "") for i, c in enumerate(v[0])} for f in v[1:]]

    def row_values(self, n, *a, **k):
        v = self._todo()
        return v[n - 1] if 0 < n <= len(v) else []

    def col_values(self, c, *a, **k):
        return [f[c - 1] if len(f) >= c else "" for f in self._todo()]

    def _pon(self, a1, valores):
        m = _A1.match(str(a1).split("!")[-1].replace("$", ""))
        c0, r0 = _col(m.group(1)), int(m.group(2))
        for i, fila in enumerate(valores):
            for j, v in enumerate(fila):
                self.celda(r0 + i, c0 + j, v)

    def celda(self, r, c, v):
        dest = self.cab if r == 1 else None
        if dest is None:
            while len(self.filas) < r - 1:
                self.filas.append([""] * len(self.cab))
            dest = self.filas[r - 2]
        while len(dest) < c:
            dest.append("")
        dest[c - 1] = str(v)

    def _apunta(self, que):
        MUNDO.escrito.append((self.spreadsheet.id, self.title, que))

    def update_cell(self, r, c, v, *a, **k):
        self.celda(r, c, v)
        self._apunta("cell")

    def batch_update(self, datos, *a, **k):
        for d in datos:
            self._pon(d["range"], d["values"])
        self._apunta("batch")

    def update(self, *a, **k):
        self._pon(k.get("range_name") or next(x for x in a if isinstance(x, str)),
                  k.get("values") or next(x for x in a if isinstance(x, list)))
        self._apunta("update")

    def append_row(self, f, *a, **k):
        if not self.cab:                       # la primera fila de una pestaña recién creada es su cabecera
            self.cab = [str(x) for x in f]
            return
        self.filas.append([str(x) for x in f])
        self._apunta("append")

    def append_rows(self, fs, *a, **k):
        for f in fs:
            self.filas.append([str(x) for x in f])
        self._apunta("append")

    def delete_rows(self, i, j=None, *a, **k):
        del self.filas[i - 2:(j or i) - 1]
        self._apunta("delete")

    def dicts(self):
        return [dict(zip(self.cab, f + [""] * (len(self.cab) - len(f)))) for f in self.filas]


class Libro:
    def __init__(self, id_):
        self.id, self.title, self.h = id_, id_, {}

    def pon(self, titulo, cab, *dicts):
        self.h[titulo] = Hoja(self, titulo, cab, [[str(d.get(c, "")) for c in cab] for d in dicts])
        return self.h[titulo]

    @property
    def sheet1(self):
        return self.h["Sheet1"]

    def worksheets(self, *a, **k):
        MUNDO.lecturas += 1
        if MUNDO.caido:
            raise Caida("APIError: [429] (simulado)")
        return list(self.h.values())

    def add_worksheet(self, title, rows=0, cols=0):
        MUNDO.creadas.append((self.id, title))
        return self.pon(title, [])

    def values_batch_get(self, rangos, *a, **k):
        MUNDO.lecturas += 1
        if MUNDO.caido or (MUNDO.lote_caido and not all(str(r).endswith("!1:1") for r in rangos)):
            raise Caida("APIError: [503] (simulado)")
        out = []
        for r in rangos:
            tit, _, a1 = str(r).partition("!")
            h = self.h[tit.strip("'")]
            v = [list(h.cab)] + [list(f) for f in h.filas]
            out.append({"range": "'%s'!A1:ZZ9" % h.title, "values": v[:1] if a1 == "1:1" else v})
        return {"valueRanges": out}


class Mundo:
    def __init__(self):
        self.libros = {}
        self.sano()
        self.lecturas, self.escrito, self.creadas = 0, [], []

    def sano(self):
        self.caido, self.lote_caido, self.sueltas_caidas = False, False, set()


MUNDO = Mundo()
MAESTRO, LA, LB = "MAESTRO", "LIBRO-A", "LIBRO-B"
_REAL = {"_abrir": timeclock._abrir, "_maestro": timeclock._sheet_maestro, "_secrets": timeclock._secrets_present}
HOY = date.today()
LUN = HOY - timedelta(days=HOY.weekday())
CAB_CHATS = whatsapp.HEADERS_CHATS


def limpia_caches():
    st.cache_data.clear()
    for f in (timeclock._cached_ws, timeclock._libro, timeclock._hoja_del_libro):
        f.clear()
    hojas._FALLO_LOTE.clear()
    hojas._FALLO_SUELTA.clear()
    auth._GRUPOS_BUENOS.clear()
    hojas._refrescado.clear()


def monta():
    """Tres libros con lo justo. La obra PRJ-0001 existe en los DOS (el ID es único por libro)."""
    MUNDO.libros = {k: Libro(k) for k in (MAESTRO, LA, LB)}
    MUNDO.sano()
    MUNDO.escrito, MUNDO.creadas, MUNDO.lecturas = [], [], 0
    m = MUNDO.libros[MAESTRO]
    m.pon("Sheet1", timeclock.HEADERS)
    m.pon("Groups", auth.GROUPS_HEADERS, {"Group": "empA", "Active": "SI", "SheetID": LA},
          {"Group": "empB", "Active": "SI", "SheetID": LB})
    m.pon("Login", auth.LOGIN_HEADERS, *[
        {"User": u, "Role": r, "Name": n, "Active": "SI", "Group": g, "Email": u + "@prueba.com", "HourlyRate": "50"}
        for u, r, n, g in (("ofia", "administrator", "Ofi A", "empA"), ("ana", "field", "Ana", "empA"),
                           ("bob", "field", "Bob", "empA"), ("ofib", "administrator", "Ofi B", "empB"),
                           ("dueno", "owner", "Dueño", ""))])
    m.pon("Projects", projects.PROJECTS_HEADERS)
    m.pon("Manuals", manuals._HEADERS)
    for lib, g, nom in ((LA, "empA", "Torre de A"), (LB, "empB", "Hospital de B")):
        b = MUNDO.libros[lib]
        b.pon("Sheet1", timeclock.HEADERS)
        b.pon("Projects", projects.PROJECTS_HEADERS, {"ID": "PRJ-0001", "Group": g, "Name": nom, "Status": "In progress",
                                                      "Location": "calle de " + g, "FieldAssigned": "ana"})
        b.pon("Alerts", alerts.ALERTS_HEADERS)
        b.pon("Roster", roster.ROSTER_HEADERS)
        b.pon("Payroll", payroll.NOMINAS_HEADERS)
        b.pon("Absences", ausencias.HEADERS)
        b.pon("PreStarts", prestart.HEADERS)
        b.pon("ToolRuns", toolruns.HEADERS)
        b.pon("WhatsAppChats", CAB_CHATS)
        b.pon("WhatsAppPeople", whatsapp.HEADERS_PERSONAS)
        b.pon("WhatsAppAgent", whatsapp.HEADERS_AJUSTES)
        b.pon("ChatMemory", chat_memoria.HEADERS)
    timeclock._abrir = lambda sid: MUNDO.libros[str(sid)]
    timeclock._sheet_maestro = lambda: MAESTRO
    timeclock._secrets_present = lambda: True
    limpia_caches()
    return MUNDO.libros


def soy(usuario, rol, grupo):
    st.session_state["auth"] = {"usuario": usuario, "rol": rol, "grupo": grupo, "nombre": usuario, "token": "t"}
    st.session_state["_tenant_grupo_activo"] = ""


def lanza(fn, *a, **k):
    try:
        fn(*a, **k)
        return ""
    except fallos.LecturaFallida:
        return "LecturaFallida"
    except Exception as e:
        return type(e).__name__


# ═══════════════════════════ ACC-01 · dos empresas en el mismo proceso ═══════════════════════════
print("\n== ACC-01 · cada empresa, en su libro ==")
L = monta()
soy("ofia", "administrator", "empA")
_wa = timeclock.get_sheet("Projects", tuple(projects.PROJECTS_HEADERS))
_fa = timeclock._get_worksheet()[0]
soy("ofib", "administrator", "empB")
_wb = timeclock.get_sheet("Projects", tuple(projects.PROJECTS_HEADERS))
_fb = timeclock._get_worksheet()[0]
chk("la primera empresa que abre «Projects» recibe la de su libro", _wa.spreadsheet.id == LA, _wa.spreadsheet.id)
chk("la SEGUNDA, en el mismo proceso, la del SUYO", _wb.spreadsheet.id == LB, _wb.spreadsheet.id)
chk("y el fichaje (Sheet1), igual", (_fa.spreadsheet.id, _fb.spreadsheet.id) == (LA, LB),
    (_fa.spreadsheet.id, _fb.spreadsheet.id))
_ok = projects.update_project("PRJ-0001", {"Location": "cambiada por B"})
chk("B cambia SU PRJ-0001", _ok[0] and L[LB].h["Projects"].dicts()[0]["Location"] == "cambiada por B", _ok)
chk("…y la PRJ-0001 de A sigue como estaba", L[LA].h["Projects"].dicts()[0]["Location"] == "calle de empA",
    L[LA].h["Projects"].dicts()[0]["Location"])
_ci = timeclock.clock_in("Bea", "Hospital de B", "", "empB", "proyecto", "bea", "PRJ-0001")
chk("un fichaje de B entra en el libro de B y no en el de A", _ci[0] and len(L[LB].h["Sheet1"].filas) == 1
    and not L[LA].h["Sheet1"].filas and not L[MAESTRO].h["Sheet1"].filas, _ci)
_n = MUNDO.lecturas
timeclock.get_sheet("Projects", tuple(projects.PROJECTS_HEADERS))
chk("el manejador se sigue guardando (0 lecturas la segunda vez)", MUNDO.lecturas == _n, MUNDO.lecturas - _n)


def _cacheada(f):
    return any("cache_data" in ast.unparse(d) or "cache_resource" in ast.unparse(d) for d in f.decorator_list)


_RESUELVEN = {"sheet_id_para", "libro_de", "_libro_de", "grupo_activo", "grupo_sesion", "session_state"}


def resuelve_dentro(src):
    """Funciones cacheadas que averiguan el libro (o la empresa) POR DENTRO: su clave no distingue empresas."""
    out = []
    for f in ast.walk(ast.parse(src)):
        if isinstance(f, ast.FunctionDef) and _cacheada(f):
            for x in ast.walk(f):
                n = x.attr if isinstance(x, ast.Attribute) else x.id if isinstance(x, ast.Name) else ""
                if n in _RESUELVEN:
                    out.append(f.name + ":" + n)
                    break
    return out


_mal = []
for _p in sorted(os.listdir(os.path.join(RAIZ, "core"))):
    if _p.endswith(".py"):
        _mal += [_p + ":" + x for x in resuelve_dentro(fuente("core/" + _p))]
chk("red AST: ninguna función cacheada resuelve el libro por dentro", not _mal, _mal)
_mala = "import streamlit as st\n@st.cache_resource\ndef get_sheet(title):\n    return abrir(sheet_id_para(title))\n"
chk("…y la red ve una mala", resuelve_dentro(_mala) == ["get_sheet:sheet_id_para"], resuelve_dentro(_mala))
chk("ningún módulo tiene ya su propia copia de cómo saber el libro (con su «except → \"\"»)",
    not [p for p in os.listdir(os.path.join(RAIZ, "core")) if p.endswith(".py") and p != "timeclock.py"
         and "return timeclock.sheet_id_para(_hoja)" in fuente("core/" + p)])

# ═══════════════════════════ ACC-02 · «Groups» sin leer ═══════════════════════════
print("\n== ACC-02 · sin poder leer «Groups» ==")
L = monta()
soy("ofia", "administrator", "empA")
MUNDO.caido = True
chk("recién arrancado: LANZA, no el maestro", lanza(timeclock.sheet_id_para, "Projects") == "LecturaFallida",
    lanza(timeclock.sheet_id_para, "Projects"))
_r = projects.update_project("PRJ-0001", {"Location": "x"})
chk("…y guardar contesta que no, sin tocar NINGÚN libro", not _r[0] and not MUNDO.escrito, (_r, MUNDO.escrito))
MUNDO.sano()
limpia_caches()
chk("leído bien una vez, su libro", timeclock.sheet_id_para("Projects") == LA)
auth._group_records.clear()
hojas._lote.clear()
MUNDO.caido = True
chk("si DESPUÉS «Groups» no se puede leer, vale lo último leído bien", timeclock.sheet_id_para("Projects") == LA,
    lanza(timeclock.sheet_id_para, "Projects"))
chk("…y su hora local también", auth.group_timezone("empA") == "", auth.group_timezone("empA"))
MUNDO.sano()
limpia_caches()
auth._group_records()
auth._invalidate_groups()                    # lo que hace enlazar una empresa con OTRO libro
hojas._lote.clear()
MUNDO.caido = True
chk("tras cambiar el libro de una empresa, lo «último leído» deja de valer (escribiría en el viejo)",
    lanza(timeclock.sheet_id_para, "Projects") == "LecturaFallida", lanza(timeclock.sheet_id_para, "Projects"))
MUNDO.sano()

# ═══════════════════════════ DAT-03 · un fallo de lectura no es «vacío» ═══════════════════════════
print("\n== DAT-03 · un fallo de lectura no se guarda como vacío ==")
L = monta()
soy("ofia", "administrator", "empA")
chk("con todo bien, se lee", len(projects.list_projects(grupo="empA")) == 1)
hojas.invalidar("Projects")
projects._records_cached.clear()
MUNDO.lote_caido, MUNDO.sueltas_caidas = True, {"Projects"}
chk("lote y hoja suelta caídos: LANZA", lanza(projects.list_projects, grupo="empA") == "LecturaFallida",
    lanza(projects.list_projects, grupo="empA"))
MUNDO.sano()
hojas._FALLO_LOTE.clear()
hojas._FALLO_SUELTA.clear()
chk("…y en cuanto Google contesta, la obra está (el fallo no se guardó)", len(projects.list_projects(grupo="empA")) == 1)
# solo el lote: la hoja se lee suelta, también la que va SIN cabeceras
L[LA].pon("Absences", ausencias.HEADERS, {"ID": "AUS-0001", "Group": "empA", "User": "ana", "Type": "vacaciones",
                                          "Status": ausencias.APROBADA, "From": LUN.isoformat(), "To": LUN.isoformat()})
limpia_caches()
MUNDO.lote_caido = True
chk("solo cae el LOTE: una hoja sin cabeceras (Absences) se lee por su cuenta, no sale vacía",
    len(hojas.registros("Absences") or []) == 1, hojas.registros("Absences"))
chk("una que no existe sigue siendo «no hay» (None), sin crearla", hojas.registros("Claims") is None and not MUNDO.creadas,
    MUNDO.creadas)
limpia_caches()
hojas.registros("Projects", tuple(projects.PROJECTS_HEADERS))
MUNDO.sueltas_caidas = {"Projects", "Alerts", "Roster", "Payroll"}
_n = MUNDO.lecturas
_x = [lanza(hojas.registros, h, ("ID",)) for h in ("Projects", "Alerts", "Roster", "Payroll", "Payroll")]
chk("con Google caído no se insiste en cada hoja (una pantalla pide 20: serían 40 s parada)",
    _x == ["LecturaFallida"] * 5 and MUNDO.lecturas - _n == 1, (_x, MUNDO.lecturas - _n))
MUNDO.sano()
hojas.invalidar("Projects")
chk("…y quien invalida (acaba de escribir) sí vuelve a leer", len(hojas.registros("Projects", ("ID",))) == 1)
# crear una pestaña sin haber podido mirar
limpia_caches()
soy("ofia", "administrator", "empA")
auth._group_records()
timeclock._libro(LA)
_real_ws = Libro.worksheets
_k = [0]


def _segunda_cae(self, *a, **k):
    _k[0] += 1
    raise Caida("APIError: [503] (simulado)")


Libro.worksheets = _segunda_cae
_t = lanza(timeclock.get_sheet, "NuevaHoja", ("ID",))
Libro.worksheets = _real_ws
chk("sin poder volver a mirar el índice NO se crea una pestaña", _k[0] == 1 and _t == "Caida" and not MUNDO.creadas,
    (_k, _t, MUNDO.creadas))

# ── La red: de lo cacheado, ningún `except` se traga una lectura ──
print("\n== DAT-03 · la red de los `except` que se tragan una lectura ==")


def grafo(mods):
    """(funciones, llamadas) de los módulos `{nombre: ast}` (por nombre dentro del módulo o por el alias del import)."""
    fn, alias = {}, {}
    for m, a in mods.items():
        for x in ast.walk(a):
            if isinstance(x, ast.FunctionDef):
                fn.setdefault((m, x.name), x)
        d = {}
        for x in ast.walk(a):
            if isinstance(x, ast.ImportFrom) and (x.module or "").startswith("core"):
                for n in x.names:
                    d[n.asname or n.name] = (n.name, None) if x.module == "core" else (x.module.split(".")[1], n.name)
        alias[m] = d

    def de(m, nodo):
        out = set()
        for c in ast.walk(nodo):
            if isinstance(c, ast.Call):
                f = c.func
                if isinstance(f, ast.Name):
                    if (m, f.id) in fn:
                        out.add((m, f.id))
                    elif alias[m].get(f.id, ("", None))[1]:
                        out.add(alias[m][f.id])
                elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                        and alias[m].get(f.value.id, ("", 1))[1] is None:
                    out.add((alias[m][f.value.id][0], f.attr))
        return out
    return fn, de


_BASE = {("hojas", "registros"), ("timeclock", "libro_de"), ("timeclock", "sheet_id_para"), ("auth", "_group_records"),
         ("auth", "libro_del_grupo")}


def lectoras(fn, de):
    ll = {k: de(k[0], v) for k, v in fn.items()}
    lee, sigue = set(_BASE), True
    while sigue:
        sigue = False
        for k, v in ll.items():
            if k not in lee and v & lee:
                lee.add(k)
                sigue = True
    return ll, lee


def tragan(fn, de, lee, k):
    """Los try de `k` cuyo cuerpo LEE y cuyo `except` amplio no relanza ni deja pasar antes `LecturaFallida`."""
    out = []
    for x in ast.walk(fn[k]):
        if not isinstance(x, ast.Try):
            continue
        pasa = any("LecturaFallida" in ast.unparse(h.type or ast.Constant("")) and
                   any(isinstance(y, ast.Raise) for y in ast.walk(h)) for h in x.handlers)
        amplio = [h for h in x.handlers if (ast.unparse(h.type) if h.type else "*") in ("Exception", "*", "BaseException")
                  and not any(isinstance(y, ast.Raise) for y in ast.walk(h))]
        q = set()
        for b in x.body:
            q |= de(k[0], b) & lee
        if amplio and q and not pasa:
            out.append(x.lineno)
    return out


# Con su razón: no pueden convertir un fallo en «vacío».
_EXENTAS = {
    ("hojas", "_lote"): "es el envoltorio que apunta el fallo y manda a leer la hoja suelta",
    ("hojas", "_existentes"): "solo la usa `_aparecio`: con el conjunto vacío contesta «no apareció»",
    ("timeclock", "titulo_real"): "devuelve el nombre NUEVO; quien lo usa lee el índice justo después, y ese lanza",
    ("timeclock", "libro_de"): "deja pasar LecturaFallida; lo otro es un entorno sin secrets",
    ("timeclock", "elapsed_seconds"): "el cronómetro: sin hora local, 0",
    ("manuals", "_construir"): "devuelve también `completo=False`, y a medias no se guarda (IAS-14)",
    ("manuals", "_drive_chunks"): "ídem",
    ("manuals", "storage_available"): "¿está configurado?",
}
_mods = {p[:-3]: ast.parse(fuente("core/" + p)) for p in sorted(os.listdir(os.path.join(RAIZ, "core"))) if p.endswith(".py")}
_fn, _de = grafo(_mods)
_ll, _lee = lectoras(_fn, _de)
_cach = [k for k, f in _fn.items() if _cacheada(f)]
_vistas, _malas = set(), {}
for _c in _cach:
    _pila, _v = [_c], set()
    while _pila:
        _z = _pila.pop()
        if _z in _v or _z not in _fn:
            continue
        _v.add(_z)
        _pila += [w for w in _ll[_z] if w in _lee]
    for _z in _v:
        _vistas.add(_z)
        if _z not in _EXENTAS:
            for _l in tragan(_fn, _de, _lee, _z):
                _malas[".".join(_z) + f":{_l}"] = ".".join(_c)
chk("se miran bastantes (≥ 45 cacheadas que leen, ≥ 100 funciones)", sum(k in _lee for k in _cach) >= 45 and len(_vistas) >= 100,
    (sum(k in _lee for k in _cach), len(_vistas)))
chk("ninguna función cacheada (ni lo que llama) se traga una lectura fallida: se guardaría 120 s", not _malas, _malas)
_f2, _d2 = grafo({"hojas": ast.parse("def registros(): pass"),
                  "x": ast.parse("from core import hojas\n@st.cache_data\ndef f():\n    try:\n        return hojas.registros()\n"
                                 "    except Exception:\n        return []\n")})
_l2 = lectoras(_f2, _d2)[1]
chk("…y la red ve una mala", tragan(_f2, _d2, _l2, ("x", "f")) == [4], tragan(_f2, _d2, _l2, ("x", "f")))
# Las que DECIDEN algo (dinero, borrar, archivar) aunque no estén en una caché
_DECIDEN = {"ausencias": "periodo_saldo horas_pagadas_dia choques sustitutos", "payroll": "horas_sin_pagar _pct_lote generar",
            "clientes": "abierto cliente_de_factura", "claims": "retencion_pct contrato calcular",
            "expenses": "desglose_cotizado costo_trabajos project_cost group_expenses delete",
            "finance": "precio_por_oficios project_revenue pnl",
            "invoices": "dinero_por_proyecto es_cotizada pendiente_por_proyecto", "jobs": "sembrar",
            "orders": "valor_recibido gasto_de_la_orden",
            "projects": "projections_by_group datos_asociados nombre_de_respaldo project_schedule",
            "quotes": "comparacion", "timeclock": "mapa_nombres open_sessions open_now group_hours _ids_internos",
            "alerts": "_alarmas_visibles", "invoice_pdf": "generate_invoice_pdf", "quote_pdf": "generate_quote_pdf",
            "claim_pdf": "generate_claim_pdf", "payslip_pdf": "fondo_super generate_payslip_pdf",
            "handover_pack": "_empresa _meter_obra", "contable": "_etiquetas _padres_trabajo", "xero": "estado",
            "whatsapp": "_registros estado", "auth": "fecha_ingreso"}
_mal = [f"{m}.{f}:{l}" for m, fs in _DECIDEN.items() for f in fs.split() for l in tragan(_fn, _de, _lee, (m, f))]
chk("las que deciden con lo leído (dinero, borrar, archivar, un PDF con la identidad fiscal), tampoco", not _mal, _mal)

# ── Lo contrario: una lectura que solo ADORNA lo ya guardado no puede decir que falló ──
print("\n== Tras guardar, un fallo de lectura no dice «no se guardó» ==")
L = monta()
soy("ana", "field", "empA")
L[LA].pon("Activities", projects.ACTIVITIES_HEADERS, {"ProjectID": "PRJ-0001", "Order": "1", "Name": "Rails", "DurationDays": "2",
                                                       "Weight": "10", "Progress": "50"})
L[LA].h["Projects"].filas[0][L[LA].h["Projects"].cab.index("Progress")] = "50"
limpia_caches()
projects.get_project("PRJ-0001")
_lu0 = auth.list_users


def _login_sin_leer(*a, **k):
    raise fallos.LecturaFallida("sin leer")


auth.list_users = _login_sin_leer
_r = alerts.report_problem("PRJ-0001", "empA", "hueco sin protección", "ana", "Torre de A")
auth.list_users = _lu0
chk("una alarma del campo queda guardada y se dice que sí, aunque no se sepa a quién avisar", _r[0] and
    len(L[LA].h["Alerts"].filas) == 1, _r)
_gu0 = auth.get_user
auth.get_user = _login_sin_leer
from core import notify                                                       # noqa: E402
_r = notify.notify_user("ana", "x", ["y"])
auth.get_user = _gu0
chk("avisar sin poder leer la cuenta: «no se avisó», no una excepción", _r == {"email": False, "telegram": False}, _r)
_la0 = projects.list_activities
projects.list_activities = _login_sin_leer
_r = projects.add_activity("PRJ-0001", "Doors", 1, 10)
projects.list_activities = _la0
_pr = L[LA].h["Projects"].dicts()[0]
chk("añadir una actividad: queda, se dice que sí, y el avance de la obra NO pasa a 0 %", _r[0] and
    len(L[LA].h["Activities"].filas) == 2 and _pr["Progress"] == "50", (_r, _pr["Progress"]))

# ═══════════════════════════ DAT-05 y DAT-08 · la red ═══════════════════════════
print("\n== DAT-05/08 · repetir una petición y el tiempo límite ==")
from gspread.exceptions import APIError                                       # noqa: E402
from gspread.http_client import HTTPClient                                    # noqa: E402


def _api_error(cod):
    e = APIError.__new__(APIError)
    Exception.__init__(e, "simulado %s" % cod)
    e.code, e.response = cod, types.SimpleNamespace(status_code=cod)
    return e


def intentos(metodo, url, cod):
    n = [0]

    def falla(self, *a, **k):
        n[0] += 1
        raise _api_error(cod)
    r0, d0 = HTTPClient.request, timeclock._dormir
    HTTPClient.request, timeclock._dormir = falla, lambda s: None
    try:
        timeclock._http_client_cls().request(object.__new__(timeclock._http_client_cls()), metodo, url)
    except APIError:
        pass
    finally:
        HTTPClient.request, timeclock._dormir = r0, d0
    return n[0]


_U = "https://sheets.googleapis.com/v4/spreadsheets/ID"
chk("un 503 al AÑADIR una fila no se repite (la duplicaba)", intentos("post", _U + "/values/X!A1:append", 503) == 1,
    intentos("post", _U + "/values/X!A1:append", 503))
chk("un 503 al BORRAR filas no se repite (borraba la siguiente)", intentos("post", _U + ":batchUpdate", 502) == 1)
chk("leer sí se repite", intentos("get", _U + "/values:batchGet", 503) == 3)
chk("y escribir unos valores en su sitio también", intentos("post", _U + "/values:batchUpdate", 503) == 3
    and intentos("put", _U + "/values/A1", 500) == 3)
chk("un 429 no llegó a ejecutarse: se repite siempre", intentos("post", _U + "/values/X!A1:append", 429) == 3)
_puesto = []
_g0 = sys.modules["gspread"].authorize
import gspread as _gs                                                         # noqa: E402
from google.oauth2 import service_account as _sa                              # noqa: E402
_c0 = _sa.Credentials.from_service_account_info
_s0 = timeclock.st
try:
    _gs.authorize = lambda *a, **k: types.SimpleNamespace(
        http_client=types.SimpleNamespace(set_timeout=_puesto.append), open_by_key=lambda k: "LIBRO")
    _sa.Credentials.from_service_account_info = staticmethod(lambda *a, **k: None)
    timeclock.st = types.SimpleNamespace(secrets={"gcp_service_account": {}, "TIMECLOCK_SHEET_ID": "x"})
    _real_abrir = getattr(_REAL["_abrir"], "__wrapped__", _REAL["_abrir"])
    _ab = _real_abrir("X")
except Exception as e:
    _ab = repr(e)
finally:
    _gs.authorize, _sa.Credentials.from_service_account_info, timeclock.st = _g0, _c0, _s0
chk("al abrir un libro se pone el tiempo límite (conectar, leer)", _ab == "LIBRO" and _puesto == [timeclock.TIEMPO_HTTP]
    and all(0 < x <= 120 for x in timeclock.TIEMPO_HTTP), (_ab, _puesto))

# ═══════════════════════════ GAS-03 · la nómina dos veces ═══════════════════════════
print("\n== GAS-03 · «Generate» sin poder leer lo ya emitido ==")
L = monta()
soy("ofia", "administrator", "empA")
_ult = LUN - timedelta(days=7)
for _i in range(5):
    _d = _ult + timedelta(days=_i)
    for _u in ("ana", "bob"):
        L[LA].h["Sheet1"].filas.append([{"Name": _u.title(), "Project": "Torre de A", "Clock In": f"{_d} 07:00:00",
                                         "Clock Out": f"{_d} 15:00:00", "Hours": "8", "Status": "CERRADO", "Group": "empA",
                                         "Type": "general", "User": _u, "ProjectID": "PRJ-0001"}.get(c, "")
                                        for c in timeclock.HEADERS])
limpia_caches()
_g1 = payroll.generar("empA", _ult, _ult + timedelta(days=6))
chk("la primera vez crea las dos colillas", _g1.get("creadas") == 2 and len(L[LA].h["Payroll"].filas) == 2, _g1)
hojas.invalidar("Payroll")
_lote0 = L[LA].h["Payroll"]._todo
_veces = [0]


def _una_mala():
    """La lectura de lo ya emitido falla UNA vez y la siguiente (la del ID) pasa: un límite por minuto que se libera."""
    _veces[0] += 1
    if _veces[0] == 1:
        raise Caida("APIError: [429] (simulado)")
    return Hoja._todo(L[LA].h["Payroll"])


timeclock.horas_por_usuario_rango("empA", _ult, _ult + timedelta(days=6), solo_cerradas=True)
L[LA].h["Payroll"]._todo = _una_mala
MUNDO.lote_caido = True
_g2 = payroll.generar("empA", _ult, _ult + timedelta(days=6))
chk("la segunda, con esa lectura fallida, NO genera nada y lo dice", "error" in _g2 and len(L[LA].h["Payroll"].filas) == 2,
    (_g2, len(L[LA].h["Payroll"].filas), _veces))
del L[LA].h["Payroll"]._todo
MUNDO.sano()
limpia_caches()
timeclock.horas_por_usuario_rango("empA", _ult, _ult + timedelta(days=6), solo_cerradas=True)
payroll.list_nominas("empA")
_aus0 = ausencias.horas_pagadas_dia               # v774 · la que usa la nómina (`payroll.calculo`)


def _aus_sin_leer(*a, **k):
    raise fallos.LecturaFallida("sin leer")


ausencias.horas_pagadas_dia = _aus_sin_leer
_g3 = payroll.generar("empA", _ult - timedelta(days=7), _ult - timedelta(days=1))
ausencias.horas_pagadas_dia = _aus0
chk("sin poder leer las AUSENCIAS tampoco (quien está de vacaciones saldría sin pagar)", "error" in _g3, _g3)

# ── Las otras tres con la misma raíz: el parte de horas, el paquete de entrega y el resumen del día ──
print("\n== HOR-03/GAS-04, PRB-12, IAS-05 · un documento a medias no sale como entero ==")
from core import contable, handover_pack, resumen_dia                         # noqa: E402
L[LA].pon("Absences", ausencias.HEADERS, {"ID": "AUS-0001", "Group": "empA", "User": "ana", "Type": "vacaciones",
                                          "Status": ausencias.APROBADA, "From": _ult.isoformat(), "To": _ult.isoformat(), "Days": "1"})
limpia_caches()
_p1 = contable.partes("empA", _ult, _ult + timedelta(days=6))
ausencias._invalidate()
MUNDO.lote_caido, MUNDO.sueltas_caidas = True, {"Absences"}
_p2 = contable.partes("empA", _ult, _ult + timedelta(days=6))
chk("el parte de horas sin poder leer las ausencias sale INCOMPLETO (no se baja ni va a Xero)",
    not _p1.get("incompleto") and _p2.get("incompleto"), (_p1.get("incompleto"), _p2.get("incompleto")))
MUNDO.sano()
L[LA].pon("Documents", projects.DOCUMENTS_HEADERS, {"ProjectID": "PRJ-0001", "Name": "cert.pdf", "Type": "certificado", "DriveID": "d9"})
limpia_caches()
_z = lanza(handover_pack.paquete_obra, "PRJ-0001", "empA", None, "", lambda d: b"x")
chk("el paquete de entrega, con todo leído, se prepara", _z == "", _z)
# ⚠️ Cada fuente, con todo lo DEMÁS ya leído: al no poder leer Documents se quedaba 5 s sin insistir y la prueba de PreStarts
# saltaba por Documents, que el paquete lee aparte; quitar la guarda de `_sin_dato` pasaba en verde (romper_v769, 23/12).
for _h, _inv in (("Documents", projects._records_cached), ("PreStarts", prestart._records_cached)):
    limpia_caches()
    handover_pack.paquete_obra("PRJ-0001", "empA", None, "", lambda d: b"x")
    _inv.clear()
    hojas._lote.clear()
    MUNDO.lote_caido, MUNDO.sueltas_caidas = True, {_h}
    _z = lanza(handover_pack.paquete_obra, "PRJ-0001", "empA", None, "", lambda d: b"x")
    chk(f"…y sin poder leer {_h} NO sale (diría «Not uploaded yet» a un constructor)", _z == "LecturaFallida", _z)
    MUNDO.sano()
limpia_caches()
_ll = []
_an0 = resumen_dia.anthropic
resumen_dia.anthropic = types.SimpleNamespace(Anthropic=lambda **k: _ll.append(1) or (_ for _ in ()).throw(RuntimeError("no")))
MUNDO.caido = True
auth._GRUPOS_BUENOS[:] = [{"Group": "empA", "SheetID": LA}]
_r = resumen_dia.generar("empA", "ofia", "en", api_key="x")
MUNDO.sano()
limpia_caches()
_r2 = resumen_dia.generar("empA", "ofia", "en", api_key="x")
resumen_dia.anthropic = _an0
chk("el resumen del día no se escribe (ni se paga) con las hojas sin leer; leyéndolas, sí se pide", _r[0] is None and
    "could not be read" in _r[1] and len(_ll) == 1 and _r2 == (None, "api"), (_r, _r2, _ll))

# ── DAT-08 · Drive, fuera del cerrojo ──
from core import credentials, expenses                                        # noqa: E402
_dd0 = drive_store_borra = None
from core import drive_store as _DS                                           # noqa: E402
_dd0 = _DS.delete
_vio = []


def _borra(did):
    """Durante el borrado en Drive, ¿puede OTRO hilo escribir en esa hoja?"""
    import threading
    _h = L[LA].h[_quien[0]]
    ok = []
    hojas_s = hojas.CERROJO_S
    hojas.CERROJO_S = 0.3

    def _otro():
        try:
            with hojas.cerrojo(_h):
                ok.append(True)
        except Exception as e:
            ok.append(repr(e))
    t_ = threading.Thread(target=_otro)
    t_.start()
    t_.join(5)
    hojas.CERROJO_S = hojas_s
    _vio.append((_quien[0], ok, len(_h.filas)))


_DS.delete = _borra
L[LA].pon("Expenses", expenses.HEADERS, {"ID": "G-0001", "ProjectID": "PRJ-0001", "Group": "empA", "Amount": "5", "DriveID": "d1"})
L[LA].pon("Credentials", credentials.HEADERS, {"ID": "CR-0001", "User": "ana", "Group": "empA", "DriveID": "d2"})
limpia_caches()
_quien = ["Expenses"]
_e1 = expenses.delete("G-0001")
_quien = ["Credentials"]
_e2 = credentials.delete("CR-0001")
_DS.delete = _dd0
chk("un recibo y una credencial: primero la fila, y el archivo de Drive FUERA del cerrojo de la hoja",
    _e1[0] and _e2[0] and _vio == [("Expenses", [True], 0), ("Credentials", [True], 0)], (_e1, _e2, _vio))

# ═══════════════════════════ HOR-04 · el tablero de una persona ═══════════════════════════
print("\n== HOR-04 · aprobar una ausencia no borra el resto de la semana ==")
L = monta()
soy("ofia", "administrator", "empA")
_SEM = {d: {"items": [{"a": "PRJ-0001", "i": "", "f": ""}], "nota": ""} for d in ("lun", "mar", "mie", "jue", "vie")}


def _tablero():
    L[LA].h["Roster"].filas = [["ROS-0001", "empA", LUN.isoformat(), "ana", json.dumps(_SEM)]]


def _dias():
    return json.loads(L[LA].h["Roster"].filas[0][4])


_tablero()
_get0 = roster.get_semana
roster.get_semana = lambda *a, **k: {}                     # la caché, vacía o vieja
_mie = LUN + timedelta(days=2)
_aus = {"ID": "AUS-0001", "User": "ana", "Group": "empA", "Type": "vacaciones", "From": _mie.isoformat(), "To": _mie.isoformat()}
_r = ausencias.aplicar_al_roster(_aus)
chk("aprobar el miércoles: los otros cuatro días siguen", _r == (True, 1) and sorted(_dias()) == ["jue", "lun", "mar", "mie", "vie"]
    and "PRJ-0001" in json.dumps(_dias()["lun"]) and "PRJ-0001" not in json.dumps(_dias()["mie"]), (_r, _dias()))
_r = ausencias.aplicar_al_roster(_aus, quitar=True)
chk("cancelarla quita solo su día", _r == (True, 1) and sorted(_dias()) == ["jue", "lun", "mar", "vie"], (_r, _dias()))
_tablero()
from core import roster_ui                                                    # noqa: E402
roster_ui._asignar_dias("empA", LUN, "ana", {}, ["sab"], "PRJ-0002", "", "")      # v781 · la de un solo día, sin uso, fuera
chk("asignar el sábado con la caché vacía no borra la semana", len(_dias()) == 6, _dias())
roster_ui._asignar_dias("empA", LUN, "ana", {}, ["lun"], "PRJ-0002", "", "")
chk("…ni para varios días, y se SUMA a lo del lunes", len(_dias()) == 6 and len(_dias()["lun"]["items"]) == 2, _dias())
roster_ui._guardar_celda("empA", LUN, "ana", {}, ["mar"], [], "")
chk("vaciar el martes vacía solo el martes", sorted(_dias()) == ["jue", "lun", "mie", "sab", "vie"], sorted(_dias()))
roster.get_semana = _get0
_tablero()
hojas.invalidar("Roster")
roster._invalidate()
_prox = LUN + timedelta(days=14)
L[LA].h["Roster"].filas = [["ROS-0002", "empA", _prox.isoformat(), "ana", json.dumps(_SEM)]]
roster._invalidate()
_plan = roster.cambiar_dias("empA", "ana", _prox, _prox, pid="PRJ-0001")          # la caché queda leída
L[LA].h["Roster"].filas[0][4] = json.dumps({**_SEM, "sab": _SEM["lun"]})           # otra persona añade el sábado
_r = roster.cambiar_dias("empA", "ana", _prox, _prox, pid="PRJ-0001", aplicar=True)
chk("mover un día desde el asistente no pisa lo que otra persona acaba de añadir", _plan[0] and _r[0]
    and sorted(_dias()) == ["jue", "mar", "mie", "sab", "vie"], (_r, sorted(_dias())))
MUNDO.caido = True
roster._invalidate()
timeclock._libro.clear()
timeclock._hoja_del_libro.clear()
chk("sin poder leer el tablero, «no tiene obras esos días» no se dice", lanza(ausencias.choques, "empA", "ana", _mie, _mie)
    == "LecturaFallida", lanza(ausencias.choques, "empA", "ana", _mie, _mie))
MUNDO.sano()

# ═══════════════════════════ HOR-09 · la salida ═══════════════════════════
print("\n== HOR-09 · sin poder leer los Pre-Start, se puede salir ==")
L = monta()
soy("ana", "field", "empA")
chk("con la hoja leída y vacía, la charla se pide", [x["estado"] for x in timeclock.requisitos_salida("PRJ-0001", "empA", "Ana", "ana")]
    == ["do"], timeclock.requisitos_salida("PRJ-0001", "empA", "Ana", "ana"))
prestart._invalidate()
projects.get_project("PRJ-0001")
MUNDO.lote_caido, MUNDO.sueltas_caidas = True, {"PreStarts"}
chk("sin poder leerla, no bloquea (la decisión de v717)",
    timeclock.requisitos_salida("PRJ-0001", "empA", "Ana", "ana") == [],
    timeclock.requisitos_salida("PRJ-0001", "empA", "Ana", "ana"))
MUNDO.sano()
chk("y `PreStarts` va en el lote (0 llamadas más, como decían sus comentarios)", "PreStarts" in hojas.HOJAS_LECTURA)

# ═══════════════════════════ INI-07 · «All clear» ═══════════════════════════
print("\n== INI-07 · el Home no afirma lo que no miró ==")
L = monta()
soy("ofia", "administrator", "empA")
_it, _limpio, _sv = operaciones_ui.revisar("empA", [], {})
chk("con todo leído y nada pendiente: todo en «All clear» y nada sin mirar", not _it and len(_limpio) == 8 and not _sv,
    (_it, _limpio, _sv))
limpia_caches()
MUNDO.caido = True
_it, _limpio, _sv = operaciones_ui.revisar("empA", [], None)
chk("con todo caído: NADA en «All clear» y las ocho, sin mirar", not _it and not _limpio and len(_sv) == 8, (_limpio, _sv))
chk("`necesita` sigue dando sus dos", len(operaciones_ui.necesita("empA", [], {})) == 2)
MUNDO.sano()
limpia_caches()
_HOME = '''
import streamlit as st
from core import necesita_ui, operaciones_ui
operaciones_ui.revisar = lambda *a: ([], %s, %s)
operaciones_ui._css = lambda *a: None
necesita_ui.render("empA", [], None)
'''
_rev0 = operaciones_ui.revisar


def _textos(at):
    return " ".join(str(x.value) for x in list(at.success) + list(at.caption) + list(at.markdown) + list(at.warning))


_at = AppTest.from_string(_HOME % (["x"], []), default_timeout=120).run()
operaciones_ui.revisar = _rev0
chk("sin nada pendiente y todo mirado, lo dice", not _at.exception and "Nothing needs you right now" in _textos(_at), _textos(_at)[-300:])
_at = AppTest.from_string(_HOME % (["absences"], ["credentials"]), default_timeout=120).run()
operaciones_ui.revisar = _rev0
_tx = _textos(_at)
chk("con algo sin mirar NO dice «Nothing needs you» y nombra lo que falta", not _at.exception and "Nothing needs you" not in _tx
    and "Could not check: credentials" in _tx and "All clear" in _tx, _tx[-400:])
from core import home_ui                                                      # noqa: E402
_BELL = '''
import streamlit as st
from core import fallos, home_ui
def _items(g):
    if %r == "malo":
        fallos.anotar("Payroll")
    return []
_i0 = home_ui._alertas_items
home_ui._alertas_items = _items
h = st.container()
home_ui._campana("empA")
home_ui.aviso_sin_leer(h)
home_ui._alertas_items = _i0
'''
_at = AppTest.from_string(_BELL % "bueno", default_timeout=120).run()
chk("la campana sin alertas: «No alerts for now», y ningún aviso arriba", "No alerts for now" in _textos(_at)
    and not _at.warning, _textos(_at))
_at = AppTest.from_string(_BELL % "malo", default_timeout=120).run()
chk("si algo no se pudo leer, la campana no dice «No alerts» y la página lo dice arriba, con la hoja",
    "No alerts" not in _textos(_at) and any("Payroll" in str(w.value) for w in _at.warning), _textos(_at))
_APP = fuente("app.py")
chk("la shell: se empieza de cero en cada pasada y el aviso se pinta al final, en su hueco de arriba",
    _APP.index("_fallos.empezar_pasada()") < _APP.index("render_login():")
    and _APP.index("render_topbar(_GRUPO)") < _APP.index("_hueco_sin_leer = st.container()")
    < _APP.index("render_admin_content(st.session") < _APP.index("aviso_sin_leer(_hueco_sin_leer)"))

# ═══════════════════════════ WHA-01 · WhatsApp ═══════════════════════════
print("\n== WHA-01 · lo que la oficina decidió de cada chat ==")
L = monta()
_ch = lambda n, k, p, a, u: {"Chat": n, "Kind": k, "ProjectID": p, "Person": "", "Active": a, "UpdatedBy": u, "Updated": "1"}   # noqa: E731
L[LA].pon("WhatsAppChats", CAB_CHATS, _ch("Obra norte", "group", "PRJ-0040", "YES", "ofia"), _ch("Privado", "ignore", "", "NO", "ofia"),
          _ch("Obra norte", "group", "PRJ-0001", "YES", "bridge"), _ch("Privado", "person", "", "YES", "bridge"))
limpia_caches()
soy("ofia", "administrator", "empA")
whatsapp.guardar_chats("empA", [_ch("Obra norte", "group", "PRJ-0040", "YES", ""), _ch("Privado", "ignore", "", "NO", "")], "ofia")
limpia_caches()
_c = {c["Chat"]: (c["Kind"], c["ProjectID"], c["Active"]) for c in whatsapp.chats("empA")}
chk("la oficina guarda y lo guardado MANDA (las filas que sobran debajo se vacían)",
    _c == {"Obra norte": ("group", "PRJ-0040", "YES"), "Privado": ("ignore", "", "NO")}, _c)
MUNDO.caido = True
limpia_caches()
auth._GRUPOS_BUENOS[:] = [{"Group": "empA", "SheetID": LA}]
chk("sin poder leerlas: LANZA, no «no hay chats» ni un asistente encendido por defecto",
    (lanza(whatsapp.chats, "empA"), lanza(whatsapp.ajustes, "empA")) == ("LecturaFallida", "LecturaFallida"),
    (lanza(whatsapp.chats, "empA"), lanza(whatsapp.ajustes, "empA")))
MUNDO.sano()
limpia_caches()
import importlib.util                                                         # noqa: E402
_spec = importlib.util.spec_from_file_location("whatsapp_puente_v769", os.path.join(RAIZ, "whatsapp_puente.py"))
WP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WP)
_dir = tempfile.mkdtemp(prefix="v769_")
os.makedirs(os.path.join(_dir, "local"))
with open(os.path.join(_dir, "chats.json"), "w", encoding="utf-8") as _f:
    json.dump([{"name": "Obra norte", "type": "work_group", "grupo": "empA", "project": "PRJ-0001"}], _f)
_db = sqlite3.connect(os.path.join(_dir, "local", "live.sqlite"))
_db.executescript("""CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT, chat TEXT, id TEXT, target TEXT,
  time INTEGER, sender TEXT, sender_id TEXT, phone TEXT, kind TEXT, text TEXT, reply_to TEXT, extra TEXT,
  media_path TEXT, recorded INTEGER);
CREATE TABLE messages (chat TEXT, id TEXT, time INTEGER, sender TEXT, text TEXT, kind TEXT, sender_id TEXT, phone TEXT,
  reply_to TEXT, extra TEXT, media_path TEXT, edited_time INTEGER, deleted_time INTEGER, secret TEXT, PRIMARY KEY(chat, id));
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);""")
_cols = [r[1] for r in _db.execute("PRAGMA table_info(events)")]
_ev = {"seq": 1, "event": "message", "chat": "Obra norte", "id": "m1", "time": 1766000000000, "sender": "Mick", "phone": "61400000000",
       "kind": "text", "text": "hola"}
_db.execute("INSERT INTO events (%s) VALUES (%s)" % (",".join(k for k in _ev if k in _cols), ",".join("?" for k in _ev if k in _cols)),
            [v for k, v in _ev.items() if k in _cols])
os.makedirs(os.path.join(_dir, "media"))
with open(os.path.join(_dir, "media", "f.jpg"), "wb") as _f:
    _f.write(b"x")
_db.execute("INSERT INTO events (seq, event, chat, id, time, sender, phone, kind, text, media_path) VALUES (2, 'media', 'Obra norte', "
            "'m2', 1766000001000, 'Mick', '61400000000', 'image', '', 'media/f.jpg')")
_db.commit()
_db.close()


class Ofi:
    def __init__(self, mala, obra="PRJ-0040"):
        self.mala, self.obra, self.anotado = mala, obra, []

    def chats(self, g):
        if self.mala:
            raise fallos.LecturaFallida("sin leer")
        return {"Obra norte": _ch("Obra norte", "group", self.obra, "YES", "ofia")}

    def personas(self, g):
        return {}

    def ajustes(self, g):
        return dict(whatsapp.AJUSTES_POR_DEFECTO, enabled="NO")

    def propuestas(self, g):
        return []

    def anotar(self, g, filas, hoja, cab):
        self.anotado.append((hoja, filas))

    def obras_de(self, *a):
        return []

    def nombre_obra(self, pid, g):
        return pid

    def hoy(self, g):
        return HOY


_sub, _marc, _arch = [], [], []


def _pasada(of):
    return WP.correr(_dir, subir=lambda g, f: _sub.append(f), marcar=lambda g, v: _marc.append(v),
                     archivo=lambda g, pid, ruta, ev: (_arch.append(pid), "DRIVE")[1], oficina=of, leer=lambda *a, **k: None)


_of = Ofi(True)
_r1 = _pasada(_of)
chk("una pasada sin poder leer COPEX no da de alta nada, no sube nada y lo dice en la señal",
    not _of.anotado and not _sub and _r1["fallos"] == 1 and "could not be read" in str(_marc[-1]), (_of.anotado, _sub, _r1, _marc))
_r2 = _pasada(Ofi(False, obra=""))                       # la oficina aún no ha dicho la obra: la foto se queda esperando
chk("…y la siguiente, ya leyendo, sube lo que esperaba (la foto, sin obra todavía, espera)", len(_sub) == 1 and len(_sub[0]) == 2
    and not _arch and _r2["archivos_pendientes"] == 1, (_sub, _arch, _r2))
_pasada(Ofi(True))
chk("⚠️ con la foto esperando y COPEX sin leer, no se sube a la obra vieja de `chats.json`", not _arch, _arch)
_pasada(Ofi(False))
chk("…y cuando la oficina la dice, va a ESA", _arch == ["PRJ-0040"], _arch)

# ═══════════════════════════ IAS-14 e IAS-15 · el asistente ═══════════════════════════
print("\n== IAS-14/15 · los manuales y la memoria del asistente ==")
import gzip                                                                   # noqa: E402
from core import drive_store                                                  # noqa: E402
L = monta()
L[MAESTRO].pon("Manuals", manuals._HEADERS, {"ID": "MAN-1", "Name": "Propio", "DriveID": "d1", "NumFrags": "1"})
_dw0, _cf0 = drive_store.download, drive_store.is_configured
drive_store.is_configured = lambda: True
_man = {"mal": True}


def _baja(did):
    if _man["mal"]:
        raise OSError("Drive caído")
    return gzip.compress(json.dumps({"chunks": [{"manual": "Propio", "seccion": "S", "page": 1, "text": "tornillo zeta"}]}).encode())


drive_store.download = _baja
manuals._refresh()
_n1 = manuals._index()["n"]
_man["mal"] = False
_n2 = manuals._index()["n"]
manuals._A_MEDIAS["hasta"] = 0
_n3 = manuals._index()["n"]
chk("con Drive caído el índice queda a medias, vale un rato y luego se REHACE con los manuales del propietario",
    _n1 == _n2 and _n3 == _n1 + 1, (_n1, _n2, _n3))
chk("…y completo sí se guarda", manuals._A_MEDIAS["idx"] is None and manuals._index()["n"] == _n3)
drive_store.download, drive_store.is_configured = _dw0, _cf0
manuals._refresh()

_M = lambda r, c: {"role": r, "content": c, "at": HOY.isoformat()}             # noqa: E731
_viejos = [_M("user", "lo de ayer"), _M("assistant", "ok")]
L[LA].pon("ChatMemory", chat_memoria.HEADERS, {"User": "ana", "Group": "empA", "Messages": json.dumps(_viejos)})
soy("ana", "field", "empA")
limpia_caches()
timeclock.get_sheet("ChatMemory", tuple(chat_memoria.HEADERS))
MUNDO.lote_caido, MUNDO.sueltas_caidas = True, {"ChatMemory"}
st.session_state.pop("_chat_recordada", None)
st.session_state["chat_history"] = []
chat_ui.recordar()
chk("si la conversación no se puede leer, no se da por cargada", not st.session_state.get("_chat_recordada"))
MUNDO.sano()
st.session_state["chat_history"] = [_M("user", "nueva"), _M("assistant", "respuesta")]
chat_ui.memorizar()
_guard = [m["content"] for m in json.loads(L[LA].h["ChatMemory"].dicts()[0]["Messages"])]
chk("…y la pregunta siguiente se SUMA a lo guardado, no lo sustituye", _guard == ["lo de ayer", "ok", "nueva", "respuesta"], _guard)
limpia_caches()
chat_ui.recordar()
chk("al poder leerla, la conversación vuelve entera y sin repetir",
    [m["content"] for m in st.session_state["chat_history"]] == ["lo de ayer", "ok", "nueva", "respuesta"]
    and st.session_state.get("_chat_recordada"), [m["content"] for m in st.session_state["chat_history"]])
st.session_state["chat_history"] = []
chat_ui.memorizar()
chk("cargada, guardar sigue SUSTITUYENDO (vaciar la conversación la vacía)",
    json.loads(L[LA].h["ChatMemory"].dicts()[0]["Messages"]) == [], L[LA].h["ChatMemory"].dicts())

# ═══════════════════════════ El propietario ═══════════════════════════
print("\n== ACC-04/05 y PRB-01 · el propietario, en el libro de la empresa ==")
L = monta()
soy("dueno", "owner", "")
L[LA].pon("Alerts", alerts.ALERTS_HEADERS, *[{"ID": f"ALM-{i}", "ProjectID": "PRJ-0001", "Group": "empA", "Type": "problema", "Status": "abierta",
                                      "Origin": "field"} for i in range(3)])
limpia_caches()
with tenant.como_grupo("empB"):
    _p = projects.get_project("PRJ-0001")
    _al = alerts.open_counts_all()
chk("dentro de la empresa B, PRJ-0001 es la de B", _p.get("Name") == "Hospital de B", _p.get("Name"))
chk("…y las 3 alarmas de A no salen en B", _al == {}, _al)
chk("fuera de un ámbito sigue viendo las de todas", len(projects.list_projects()) == 2 and alerts.open_counts_all() != {})
tenant.quedarse_en("empB")
_r = toolruns.registrar("PRJ-0001", "empB", "rail_cut", "resumen", {}, "dueno")
chk("lo que guarda en Tools para B cae en el libro de B", _r["ok"] and len(L[LB].h["ToolRuns"].filas) == 1
    and "ToolRuns" not in L[MAESTRO].h and not L[LA].h["ToolRuns"].filas, _r)
tenant.empezar_pasada()
chk("el ámbito no pasa a la pasada siguiente", tenant.grupo_activo() == "", tenant.grupo_activo())
soy("ofia", "administrator", "empA")
tenant.quedarse_en("empB")
chk("⚠️ y a quien tiene empresa no se le puede cambiar de libro", timeclock.sheet_id_para("Projects") == LA,
    timeclock.sheet_id_para("Projects"))
_SIT = {"plan_ui.py": ('tenant.quedarse_en(prj.get("Group"))', "datos = plan_data.del_proyecto(str(prj.get(\"ID\", \"\")))\n    _cabecera(prj, datos, fichado=False, usa=usa)\n    return prj, datos\n\n\ndef es_de"),
        "tool_save_ui.py": ('tenant.quedarse_en(prj.get("Group"))', "res = toolruns.registrar("),
        "prestart_ui.py": ("tenant.quedarse_en(pgrupo)", "if FC.tiene(prj):"),
        "survey_ui.py": ('tenant.quedarse_en(_prj.get("Group"))', "projects_data.attach_survey(")}
chk("las cuatro pantallas del propietario entran en el libro de la obra ANTES de leer y guardar",
    all(a in fuente("core/" + f) and fuente("core/" + f).index(a) < fuente("core/" + f).index(b) for f, (a, b) in _SIT.items()),
    [f for f, (a, b) in _SIT.items() if a not in fuente("core/" + f) or b not in fuente("core/" + f)])
_OWN = '''
import streamlit as st
from core import projects_ui as PU
st.session_state["auth"] = {"usuario": "dueno", "rol": "owner", "grupo": "", "nombre": "D", "token": "t"}
from core import timeclock, tenant
def _form(g, key=""):
    st.caption("FORM " + timeclock.sheet_id_para("Projects"))
def _det(pid, grupo=None):
    from core import projects as P
    st.caption("DETALLE " + str((P.get_project(pid) or {}).get("Name")))
_a, _b, _c = PU._nuevo_proyecto_form, PU._detalle_proyecto, PU._delays
PU._nuevo_proyecto_form, PU._detalle_proyecto = _form, _det
PU._delays = lambda ps: {str(p["ID"]): 12.0 for p in ps} if timeclock.sheet_id_para("Projects") == %r else {}
try:
    PU.render_owner_projects()
finally:
    PU._nuevo_proyecto_form, PU._detalle_proyecto, PU._delays = _a, _b, _c
'''
_at = AppTest.from_string(_OWN % LB, default_timeout=120)
_at.session_state["own_np_grupo"] = "empB"
_at.session_state["ownerproj_sel"] = "empB · PRJ-0001 · Hospital de B"
_at.run()
_tx = _textos(_at)
chk("crear una obra para B abre el formulario en el libro de B", not _at.exception and "FORM " + LB in _tx, (_at.exception, _tx[-300:]))
chk("elegir «empB · PRJ-0001» abre la de B, no la de A", "DETALLE Hospital de B" in _tx, _tx[-300:])
chk("⚠️ PRB-10 · los retrasos se calculan en el libro de CADA empresa (al propietario ninguna obra le salía con retraso)", "1 behind schedule" in _tx, _tx[:400])
_html = " ".join(str(m.value) for m in _at.markdown)
_tA, _tB = _html.find("Torre de A"), _html.find("Hospital de B")
_corte = _html[min(_tA, _tB):max(_tA, _tB)] if min(_tA, _tB) >= 0 else ""
chk("en la cartera, las 3 alarmas están en la obra de A y no en la de B", _tA >= 0 and _tB >= 0 and _html.count("Torre de A") >= 1
    and re.search(r"\b3\b", (_html[_tA:_tB] if _tA < _tB else _html[_tA:])) is not None
    and re.search(r"\b3\b", re.sub(r"<[^>]*>", " ", _html[_tB:_tA] if _tB < _tA else _html[_tB:])) is None, _corte[:500])

print("\n== ACC-09 · Drive maintenance ==")
soy("dueno", "owner", "")
limpia_caches()
chk("las obras vivas de TODOS los libros, leídas ahora", projects.ids_vivos_frescos() == {"PRJ-0001"}, lanza(projects.ids_vivos_frescos))
MUNDO.sueltas_caidas = {"Projects"}
chk("si un solo libro no se puede leer, LANZA", lanza(projects.ids_vivos_frescos) == "SinIDs", lanza(projects.ids_vivos_frescos))
MUNDO.sano()
_MANT = '''
import streamlit as st
from core import auth_ui, drive_store as DS, projects as P
st.session_state["auth"] = {"usuario": "dueno", "rol": "owner", "grupo": "", "nombre": "D", "token": "t"}
_g = (DS.is_available, DS.borrar, P.list_projects, P.ids_vivos_frescos)
DS.is_available = lambda: True
DS.borrar = lambda ids: (st.session_state.__setitem__("_borrados", list(ids)) or (len(ids), []))
P.list_projects = lambda **k: [{"ID": x} for x in %r]
def _vivos():
    v = %r
    if v is None:
        raise RuntimeError("429")
    return set(v)
P.ids_vivos_frescos = _vivos
if "_dl_inv" not in st.session_state and "_borrados" not in st.session_state:
    st.session_state["_dl_inv"] = {"total": 2, "carpetas": [
        {"nombre": "PRJ-0001", "id": "c1", "archivos": [{"id": "a1"}], "subcarpetas": []},
        {"nombre": "PRJ-0009", "id": "c9", "archivos": [{"id": "a9"}], "subcarpetas": []}]}
try:
    auth_ui.%s()
finally:
    DS.is_available, DS.borrar, P.list_projects, P.ids_vivos_frescos = _g
'''
_AU = _mods["auth_ui"]
_nom_mant = next(f.name for f in ast.walk(_AU) if isinstance(f, ast.FunctionDef) and "dl_scan" in ast.unparse(f))


def _mant(en_pantalla, ahora):
    at = AppTest.from_string(_MANT % (en_pantalla, ahora, _nom_mant), default_timeout=120).run()
    at.text_input(key="dl_conf").set_value("DELETE").run()
    at.button(key="dl_go").click().run()
    return at, (at.session_state["_borrados"] if "_borrados" in at.session_state else None)


_at, _b = _mant(["PRJ-0001"], ["PRJ-0001"])
chk("con la lista bien leída borra solo la carpeta de la obra que no existe", _b == ["a9", "c9"], (_b, [e.value for e in _at.error]))
_at, _b = _mant([], None)
chk("sin poder leer las obras vivas NO se borra nada, y lo dice", _b is None and any("Nothing was deleted" in e.value for e in _at.error),
    (_b, [e.value for e in _at.error]))
_at, _b = _mant([], [])
chk("sin NINGUNA obra viva, tampoco", _b is None and any("no live project" in e.value for e in _at.error), (_b, [e.value for e in _at.error]))
_at, _b = _mant([], ["PRJ-0001"])
chk("si la lista de la pantalla estaba mal (PRJ-0001 sí existe), no se borra y se pide escanear otra vez",
    _b is None and any("PRJ-0001" in e.value for e in _at.error), (_b, [e.value for e in _at.error]))

# ═══════════════════════════ La app entera, con Google caído ═══════════════════════════
print("\n== La app entera con todas las lecturas caídas ==")
import core as _core                                                          # noqa: E402
# ⚠️ sin esto, app.py cree que hay un despliegue nuevo, reimporta los módulos y se pierden los libros falsos (v536)
_core._VERSION_CARGADA = open(os.path.join(RAIZ, "VERSION"), encoding="utf-8-sig").read().strip()
_hb = (auth.heartbeat_en_fondo, auth.heartbeat_resultado)
auth.heartbeat_en_fondo = lambda *a, **k: None
auth.heartbeat_resultado = lambda *a, **k: None
for _u, _r, _g, _secs in (("ofia", "administrator", "empA", ("home", "fichaje", "planificacion", "proyectos", "finanzas", "inventario",
                                                           "herramientas", "contactos")),
                          ("ana", "field", "empA", ("misproyectos", "fichaje", "prestart", "herramientas", "autogestion")),
                          ("dueno", "owner", "", ("administracion", "prestart", "herramientas"))):
    monta()
    MUNDO.caido = True
    _tb = []
    _avisa = 0
    for _s in _secs:
        limpia_caches()
        _at = AppTest.from_file(os.path.join(RAIZ, "app.py"), default_timeout=180)
        _at.session_state["auth"] = {"usuario": _u, "rol": _r, "grupo": _g, "nombre": _u, "token": "t"}
        _at.session_state["_hb_last"] = 9e12
        _at.session_state["_admin_nav_pending"] = (_s, None)
        _at.run()
        _tb += [f"{_s}: {e.message[:160]}" for e in _at.exception]
        _avisa += any("could not be read" in str(w.value) for w in _at.warning)
    chk(f"{_r}: ni una traza en {len(_secs)} secciones", not _tb, _tb[:4])
    chk(f"{_r}: y en todas se dice que no se pudo leer", _avisa == len(_secs), (_avisa, len(_secs)))
    MUNDO.sano()
auth.heartbeat_en_fondo, auth.heartbeat_resultado = _hb

timeclock._abrir, timeclock._sheet_maestro, timeclock._secrets_present = _REAL["_abrir"], _REAL["_maestro"], _REAL["_secrets"]
limpia_caches()
print("\n" + ("TODO OK" if not FALLOS else "FALLOS: " + "; ".join(FALLOS)) + f"  ({N_OK[0]} comprobaciones)")
sys.exit(1 if FALLOS else 0)
