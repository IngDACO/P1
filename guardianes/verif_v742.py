# -*- coding: utf-8 -*-
"""v742 · La app dice la verdad: ninguna llamada TIRA el `(False, …)` de una función de la app (A1–A6 de la
validación de Codex del 13/12, C:\\CopeX\\reportes_codex\\validacion_2026-12-13.md).

El fallo sistémico: la pantalla decía «hecho» con la escritura fallida — un archivo en Drive que no salía en Files
(OL02), una fila borrada con el archivo aún en Drive (OL04), «Sent: the office has your note» con la nota perdida
(PL12), «Category deleted» a medias (PL07), una obra o un gasto DUPLICADO al reintentar (cotizaciones, órdenes), «Changes
saved» y la cuadrilla avisada de un cambio que la hoja no tenía, el email de un usuario nuevo sin guardar…

1. LA RED (estática, trampa 8): toda llamada suelta (`ast.Expr`) a una función de la app que puede devolver
   `(False, …)` es un FALLO, resuelta por MÓDULO (`import core.x as A`, `from core import x as A`, mismo fichero).
   Validada antes con un caso conocido-malo (trampa 12). Sin exentos: los 7 que se iban a quedar (v342) también dicen
   ya la verdad. Su hueco: una llamada asignada a una variable que nadie lee — esa la ven las pruebas de abajo.
2-6. Lo que hace cada camino cuando la escritura falla (funciones de verdad con la hoja sustituida, y AppTest).
"""
import ast
import datetime
import io
import os
import sys
import tempfile
import textwrap
import types

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS, N_OK = [], 0


def chk(q, cond, det=""):
    global N_OK
    if cond:
        N_OK += 1
        print("  ok   %s" % q)
    else:
        FALLOS.append(q)
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:500]) if det != "" else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


# ══════════════════════════════════════════════════════════════════════════════
def _devuelve_false(fn):
    for r in ast.walk(fn):
        if (isinstance(r, ast.Return) and isinstance(r.value, ast.Tuple) and r.value.elts
                and isinstance(r.value.elts[0], ast.Constant) and r.value.elts[0].value is False):
            return True
    return False


def red(raiz):
    """{"modulo.funcion": ["fichero:línea", …]} de las llamadas sueltas que tiran un `(False, …)`; y las funciones
    que la red conoce."""
    mods = {}
    for d, _, fs in os.walk(raiz):
        if any(x in d for x in ("__pycache__", ".streamlit", "static", "manuals")):
            continue
        for f in fs:
            if f.endswith(".py"):
                p = os.path.join(d, f)
                rel = os.path.relpath(p, raiz)[:-3].replace(os.sep, ".")
                mods[rel] = (p, ast.parse(io.open(p, encoding="utf-8").read()))
    falsas = {m: {n.name for n in tree.body if isinstance(n, ast.FunctionDef) and _devuelve_false(n)}
              for m, (p, tree) in mods.items()}
    res = {}
    for m, (p, tree) in mods.items():
        alias = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    alias[a.asname or a.name] = a.name
            elif isinstance(n, ast.ImportFrom) and n.module:
                for a in n.names:
                    full = "%s.%s" % (n.module, a.name)
                    if full in mods:
                        alias[a.asname or a.name] = full
                    elif n.module in mods and a.name in falsas.get(n.module, ()):
                        alias[a.asname or a.name] = ("fn", n.module, a.name)
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)):
                continue
            f = n.value.func
            obj = None
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                mod = alias.get(f.value.id)
                if isinstance(mod, str) and f.attr in falsas.get(mod, ()):
                    obj = "%s.%s" % (mod, f.attr)
            elif isinstance(f, ast.Name):
                a = alias.get(f.id)
                if isinstance(a, tuple):
                    obj = "%s.%s" % (a[1], a[2])
                elif f.id in falsas[m]:
                    obj = "%s.%s" % (m, f.id)
            if obj:
                res.setdefault(obj, []).append("%s:%d" % (os.path.relpath(p, raiz), n.lineno))
    return res, falsas


sec("1. La red: ninguna llamada tira el (False, …) de una función de la app")
with tempfile.TemporaryDirectory() as _tmp:
    os.makedirs(os.path.join(_tmp, "pqt"))
    io.open(os.path.join(_tmp, "pqt", "__init__.py"), "w").write("")
    io.open(os.path.join(_tmp, "pqt", "x.py"), "w").write(textwrap.dedent('''
        def f():
            return False, "no"
        def g():
            f()
    '''))
    io.open(os.path.join(_tmp, "y.py"), "w").write(textwrap.dedent('''
        from pqt import x as A
        from pqt.x import f
        import pqt.x
        def h():
            A.f()
            f()
            ok, m = A.f()
    '''))
    _r, _ = red(_tmp)
chk("la red SABE ver el caso malo: las 3 sueltas (mismo fichero, `A.f()`, `from … import f`), no la asignada",
    sorted(_r.get("pqt.x.f", [])) == ["pqt\\x.py:5", "y.py:6", "y.py:7"], _r)

TIRADAS, FALSAS = red(RAIZ)
_conoce = {"core.projects": {"add_document", "update_project", "add_field_user", "delete_document_record"},
           "core.inventory": {"_log_mov", "update_activo"}, "core.auth": {"set_contact"},
           "core.quotes": {"_set"}, "core.orders": {"_set"}, "core.claims": {"anular", "_set"},
           "core.ausencias": {"aplicar_al_roster"}, "core.correcciones": {"registrar", "aprobar"},
           "core.jobs": {"_cambiar"}}
_falta = {m: sorted(fs - FALSAS.get(m, set())) for m, fs in _conoce.items() if fs - FALSAS.get(m, set())}
chk("la red conoce las funciones de este arreglo (no es un paso en vacío)", not _falta and sum(map(len, FALSAS.values())) > 150,
    _falta or sum(map(len, FALSAS.values())))
chk("⚠️ CERO llamadas sueltas que tiran un (False, …) en toda la app (las que destapó la validación del 13/12)",
    not TIRADAS, {k: v[:4] for k, v in TIRADAS.items()})
# v777 · el tablero da el acceso por `_dar_acceso` (un sí/no: la red de arriba solo ve los (False, …)). Tirarlo es lo mismo: en el
# tablero y sin la obra en su cuenta, sin que nadie lo diga
_ru = ast.parse(io.open(os.path.join(RAIZ, "core", "roster_ui.py"), encoding="utf-8").read())
_es = lambda x: isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "_dar_acceso"          # noqa: E731
_todas, _sueltas = [x.lineno for x in ast.walk(_ru) if _es(x)], [x.lineno for x in ast.walk(_ru) if isinstance(x, ast.Expr) and _es(x.value)]
chk("⚠️ el tablero mira si el acceso a la obra entró (ninguna llamada a `_dar_acceso` se tira)", len(_todas) >= 2 and not _sueltas, (_todas, _sueltas))

# ══════════════════════════════════════════════════════════════════════════════
import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "jefa", "nombre": "Jefa", "rol": "administrator", "grupo": "cliente1"}
from core import projects as P, drive_store as DS                 # noqa: E402

sec("2. Files: add_document no lanza; registrar_documento sí")
_P_ws, _P_inv = P._documents_ws, P._invalidate


class HojaQueCae:
    def __init__(self):
        self.filas = []

    def append_row(self, fila, **k):
        raise RuntimeError("APIError 503 de prueba")


class HojaBien(HojaQueCae):
    def append_row(self, fila, **k):
        self.filas.append(fila)


P._invalidate = lambda: None
P._documents_ws = lambda: (HojaQueCae(), None)
try:
    _r = P.add_document("PRJ-1", "a.pdf", "plano", "DRV-1", "jefa")
    chk("⚠️ con la hoja caída NO lanza: devuelve (False, …) y dice que el archivo SÍ está en Drive",
        _r[0] is False and "in Drive" in _r[1] and "503" in _r[1], _r)
except Exception as e:
    chk("⚠️ con la hoja caída NO lanza", False, repr(e))
P._documents_ws = lambda: (None, "sin hoja de prueba")
chk("sin hoja, (False, motivo)", P.add_document("PRJ-1", "a.pdf", "plano", "DRV-1")[0] is False)
_h = HojaBien()
P._documents_ws = lambda: (_h, None)
chk("con la hoja bien, (True, …) y la fila escrita", P.add_document("PRJ-1", "a.pdf", "plano", "DRV-1")[0] is True
    and _h.filas and _h.filas[0][3] == "DRV-1")
P._documents_ws = lambda: (HojaQueCae(), None)
try:
    P.registrar_documento("PRJ-1", "a.pdf", "plano", "DRV-1")
    chk("registrar_documento LANZA si la fila no queda (para el `try` del Survey y del plano)", False, "no lanzó")
except RuntimeError as e:
    chk("registrar_documento LANZA si la fila no queda (para el `try` del Survey y del plano)", "in Drive" in str(e))
P._documents_ws, P._invalidate = _P_ws, _P_inv

# ══════════════════════════════════════════════════════════════════════════════
from streamlit.testing.v1 import AppTest                          # noqa: E402

GUION_SUBIR = r'''
import streamlit as st
from core import projects_ui as PU, projects as P, drive_store as D
st.session_state.setdefault("auth", {"usuario": "jefa", "rol": "administrator", "grupo": "G"})
LOG = st.session_state.setdefault("_LOG", [])
class _Up:
    name, type = "foto obra.jpg", "image/jpeg"
    def getvalue(self): return b"JPG"
st.file_uploader = lambda *a, **k: _Up()
D.upload = lambda pid, nombre, datos, mime="": (LOG.append(("subir", nombre)) or "DRV-%d" % len(LOG))
D.delete = lambda did: (LOG.append(("borrar_drive", did)) or st.session_state.get("_DELETE_OK", True))
P.add_document = lambda pid, nombre, tipo, did, por="", *a, **k: (
    LOG.append(("fila", did)) or ((True, "ok") if st.session_state.get("_FILA_OK") else (False, "APIError 503")))
PU._subir_documento("P1", False, ["plano", "otro"], "jefa")
'''


def _b(at, key):
    return next((x for x in at.button if x.key == key), None)


def _cola(at):
    return [str(x) for x in (at.session_state["_flash_cola"] if "_flash_cola" in at.session_state else [])]


def _log(at):
    return list(at.session_state["_LOG"])


sec("3. Files → Upload: el archivo en Drive SIN su fila se reintenta, no se vuelve a subir")
at = AppTest.from_string(GUION_SUBIR, default_timeout=60)
at.run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_b(at, "upbtn_P1").click()
at.run()
chk("subió UNA vez e intentó la fila", _log(at) == [("subir", "foto obra.jpg"), ("fila", "DRV-1")], _log(at))
chk("⚠️ NO dice «Document uploaded.» (lo decía con la fila sin escribir)",
    not any("uploaded" in x for x in _cola(at)), _cola(at))
_pend = at.session_state["_updoc_sinreg_P1"] if "_updoc_sinreg_P1" in at.session_state else None
chk("⚠️ el archivo queda pendiente en la sesión, con su ID de Drive", bool(_pend) and _pend.get("fid") == "DRV-1", _pend)
chk("…y lo dice: «is in Drive, but it is not in Files yet» con el motivo",
    any("is in Drive, but it is not in Files yet" in w.value and "503" in w.value for w in at.warning),
    [w.value for w in at.warning])
chk("…con «Retry registering» y «Discard it»", _b(at, "upreg_P1") is not None and _b(at, "updesc_P1") is not None)
_b(at, "upreg_P1").click()
at.run()
chk("reintentar y fallar otra vez: sigue pendiente, sin subir de nuevo",
    [x for x in _log(at) if x[0] == "subir"] == [("subir", "foto obra.jpg")]
    and "_updoc_sinreg_P1" in at.session_state, _log(at))
at.session_state["_FILA_OK"] = True
_b(at, "upreg_P1").click()
at.run()
chk("⚠️ «Retry registering» escribe la fila del MISMO archivo (DRV-1) y NO lo sube otra vez",
    _log(at)[-1] == ("fila", "DRV-1") and [x for x in _log(at) if x[0] == "subir"] == [("subir", "foto obra.jpg")],
    _log(at))
chk("…y entonces sí: «Document uploaded.» y nada pendiente",
    any("uploaded" in x for x in _cola(at)) and "_updoc_sinreg_P1" not in at.session_state, _cola(at))

at = AppTest.from_string(GUION_SUBIR, default_timeout=60)
at.run()
_b(at, "upbtn_P1").click()
at.run()
at.session_state["_DELETE_OK"] = False
_b(at, "updesc_P1").click()
at.run()
chk("«Discard it» con Drive que NO borra: lo dice y sigue pendiente",
    ("borrar_drive", "DRV-1") in _log(at) and "_updoc_sinreg_P1" in at.session_state
    and any("did not delete" in e.value for e in at.error), [e.value for e in at.error])
at.session_state["_DELETE_OK"] = True
_b(at, "updesc_P1").click()
at.run()
chk("«Discard it» con Drive que borra: el archivo fuera de Drive y nada pendiente",
    _log(at).count(("borrar_drive", "DRV-1")) == 2 and "_updoc_sinreg_P1" not in at.session_state, _log(at))

GUION_BORRAR = r'''
import streamlit as st
from core import projects_ui as PU, projects as P, drive_store as D, toolruns, auth
st.session_state.setdefault("auth", {"usuario": "jefa", "rol": "administrator", "grupo": "G"})
LOG = st.session_state.setdefault("_LOG", [])
D.is_configured = lambda: True
D.delete = lambda did: (LOG.append(("drive", did)) or st.session_state.get("_DELETE_OK", False))
D.download = lambda did: b"x"
toolruns.is_configured = lambda: False
auth.list_users = lambda *a, **k: [{"User": "ana", "Name": "Ana Ruiz"}]
DOCS = [{"ProjectID": "P1", "Name": "plano.pdf", "Type": "plano", "DriveID": "D1",
         "UploadedBy": "ana", "Date": "2026-10-08 05:54:00"}]
P.list_documents = lambda pid: list(DOCS)
P.delete_document_record = lambda pid, did, rev=None: (LOG.append(("hoja", did)) or (True, "Document deleted."))  # v748 · CADUCADO: Files borra SOLO la revisión elegida y pasa su letra (`rev`, vacía en una fila de antes); un doble de dos argumentos revienta y la app dice «It could not be deleted»
PU._archivos_section("P1")
PU._acciones_archivo("P1", {"did": "D1", "nombre": "plano.pdf", "doc": DOCS[0], "run": None}, True)
'''
sec("4. Files → Delete: si Drive no lo borra, la fila se queda")
at = AppTest.from_string(GUION_BORRAR, default_timeout=60)
at.run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_b(at, "arch_del_P1_D1").click()
at.run()
_b(at, "arch_delok_P1_D1").click()
at.run()
chk("⚠️ Drive no borró → la fila NO se toca (se borraba y el archivo seguía en Drive sin salir en Files)",
    _log(at) == [("drive", "D1")], _log(at))
chk("…y lo dice: «Drive did not delete «plano.pdf»: it is still in Files. Try again.»",
    any("Drive did not delete «plano.pdf»" in x and "still in Files" in x for x in _cola(at)), _cola(at))
at.session_state["_DELETE_OK"] = True
_b(at, "arch_del_P1_D1").click()
at.run()
_b(at, "arch_delok_P1_D1").click()
at.run()
chk("Drive borró → entonces la fila", _log(at)[-2:] == [("drive", "D1"), ("hoja", "D1")], _log(at))

# ══════════════════════════════════════════════════════════════════════════════
sec("5. Pre-Start y false car: firmar sin que el PDF nuevo entre en Files")
from core import prestart as PS, falsecar as FC, clock               # noqa: E402

HOY = datetime.date(2026, 11, 1)
clock.today = lambda *a: HOY
clock.now = lambda *a: datetime.datetime(2026, 11, 1, 7, 0)


class Hoja:
    def __init__(self, filas=None):
        self.filas, self.altas, self.celdas = filas or [], [], []

    def get_all_records(self, **k):
        return self.filas

    def append_row(self, fila, **k):
        self.altas.append(fila)

    def batch_update(self, datos, *a, **k):          # v770 · CAM-05: quién firmó y su PDF, en UNA escritura
        import re
        for d in datos:
            m, c = re.match(r"([A-Z]+)(\d+)", d["range"]), 0
            for ch in m.group(1):
                c = c * 26 + ord(ch) - 64
            self.update_cell(int(m.group(2)), c, d["values"][0][0])

    def update_cell(self, r, c, v):
        self.celdas.append((r, c, v))


_bak = (DS.is_available, DS.download, DS.upload, DS.delete, P.add_document, P.delete_document_record)
_BOR, _REC = [], []
DS.is_available = lambda: True
DS.upload = lambda *a, **k: "NUEVO"
DS.delete = lambda d: _BOR.append(d) or True
from pypdf import PdfWriter                                        # noqa: E402
_w = PdfWriter()
_w.add_blank_page(width=200, height=200)
_b0 = io.BytesIO()
_w.write(_b0)
DS.download = lambda d: _b0.getvalue()


def _monta_ps():
    h = Hoja([{"ID": "PS-0009", "ProjectID": "PRJ-1", "Date": HOY.isoformat(), "Attendees": "[]",
               "DriveID": "VIEJO", "File": "a.pdf", "Location": "", "FacilitatedBy": "x"}])
    PS._ws = lambda: h
    PS._records = lambda: h.filas
    PS._invalidate = lambda: None
    return h


_monta_ps()
P.add_document = lambda *a, **k: (False, "APIError 503")
P.delete_document_record = lambda pid, did: _REC.append(did) or (True, "")
r = PS.firmar("PS-0009", "cliente1", "Mei Chen", "MC", None, "mei1")
chk("⚠️ Pre-Start: la firma consta y dice `sin_files` (el PDF nuevo no entró en Files)",
    r["ok"] and r.get("sin_files") is True, r)
chk("⚠️ …y el VIEJO se queda, archivo y línea (Files se quedaba sin ninguno)", _BOR == [] and _REC == [], (_BOR, _REC))
_monta_ps()
P.add_document = lambda *a, **k: (True, "")
P.delete_document_record = lambda pid, did: _REC.append(did) or (False, "Record not found.")
r = PS.firmar("PS-0009", "cliente1", "Mei Chen", "MC", None, "mei1")
chk("⚠️ Pre-Start: si la línea vieja no se borra, su ARCHIVO tampoco (Files enseñaría uno que no abre)",
    r["ok"] and not r.get("sin_files") and _REC == ["VIEJO"] and _BOR == [], (r, _REC, _BOR))
_monta_ps()
_REC.clear()
P.delete_document_record = lambda pid, did: _REC.append(did) or (True, "")
r = PS.firmar("PS-0009", "cliente1", "Mei Chen", "MC", None, "mei1")
chk("Pre-Start: todo bien → la línea vieja y su archivo se van (como v623)", _REC == ["VIEJO"] and _BOR == ["VIEJO"],
    (_REC, _BOR))

_BOR.clear()
_REC.clear()


def _monta_fc():
    h = Hoja([{"ID": "FC-0001", "ProjectID": "PRJ-1", "Date": HOY.isoformat(), "Signers": "[]",
               "DriveID": "VIEJO", "File": "fc.pdf"}])
    FC._ws = lambda: h
    FC._records = lambda: h.filas
    FC._invalidate = lambda: None
    return h


_monta_fc()
P.add_document = lambda *a, **k: (False, "APIError 503")
r = FC.firmar("FC-0001", "cliente1", "Mei Chen", "MC", None, "mei1")
chk("⚠️ false car: igual — `sin_files` y el viejo se queda", r.get("ok") and r.get("sin_files") is True
    and _BOR == [] and _REC == [], (r, _BOR, _REC))
DS.is_available, DS.download, DS.upload, DS.delete, P.add_document, P.delete_document_record = _bak

_src = {m: io.open(os.path.join(RAIZ, "core", m), encoding="utf-8").read()
        for m in ("prestart_ui.py", "falsecar_ui.py", "tool_save_ui.py", "jobs_ui.py")}
chk("las dos pantallas lo DICEN (la firma y el resultado del día)",
    all(_src[m].count('r.get("sin_files")') == 2 for m in ("prestart_ui.py", "falsecar_ui.py")),
    {m: _src[m].count('r.get("sin_files")') for m in ("prestart_ui.py", "falsecar_ui.py")})
chk("…y «Save to the project» de las herramientas", 'hecho.get("sin_files")' in _src["tool_save_ui.py"])

# ══════════════════════════════════════════════════════════════════════════════
sec("6. Inventory, órdenes, facturas, cotizaciones")
from core import inventory as INV                                 # noqa: E402
_bak_inv = (INV._ws, INV._next_mov_id, INV._invalidate, INV.get_activo, INV.avisos_pendientes, INV._log_mov,
            INV.en_uso_categoria, INV.categorias, INV.update_activo)
INV._ws = lambda nombre: (HojaQueCae(), None)
INV._next_mov_id = lambda: "MOV-1"
INV._invalidate = lambda: None
try:
    _r = INV._log_mov("cliente1", "ACT-1", "check-out")
    chk("⚠️ _log_mov con la hoja caída NO lanza: (False, …)", _r[0] is False and "503" in _r[1], _r)
except Exception as e:
    chk("⚠️ _log_mov con la hoja caída NO lanza", False, repr(e))
INV.get_activo = lambda aid: {"ID": aid, "Group": "cliente1"}
INV.avisos_pendientes = lambda g, aid: [{"id": "MOV-7", "usuario": "otro", "tipo": "problem"}]
INV._log_mov = lambda *a, **k: (False, "APIError 503")
_r = INV.avisar_desde_campo("ACT-1", "cliente1", "campo000", "problem", "la escalera cojea")
chk("⚠️ el aviso del campo con la hoja caída: «Not sent: your note is still in the box» (decía «Sent»)",
    _r[0] is False and "Not sent" in _r[1] and "still in the box" in _r[1], _r)
_r = INV.dar_por_visto("ACT-1", "cliente1", "MOV-7")
chk("⚠️ «dismissed» solo si su línea se escribió", _r[0] is False, _r)
INV._log_mov = lambda *a, **k: (True, "ok")
_r = INV.dar_por_visto("ACT-1", "cliente1", "MOV-7")
chk("…y con ella, «Notice dismissed.»", _r == (True, "Notice dismissed."), _r)
_r = INV._historial((False, "x"), "Check-out recorded.")
chk("los movimientos: el activo YA cambió; sin su línea del historial, se dice", _r.startswith("Check-out recorded.")
    and "history could not be written" in _r and INV._historial((True, "ok"), "Hecho.") == "Hecho.", _r)
INV.en_uso_categoria = lambda g, n: [{"ID": "ACT-0008"}, {"ID": "ACT-0009"}]
INV.categorias = lambda g: ["Keys", "Tools"]
INV.update_activo = lambda aid, c: (True, "") if aid == "ACT-0008" else (False, "APIError 503")
_r = INV.del_categoria("cliente1", "Keys", mover_a="Tools")
chk("⚠️ retirar una categoría a medias dice cuántos y cuáles: «1 of 2 moved to Tools (ACT-0008). Still in Keys: "
    "ACT-0009»", _r[0] is False and "1 of 2 moved to Tools (ACT-0008)" in _r[1] and "Still in Keys: ACT-0009" in _r[1],
    _r)
(INV._ws, INV._next_mov_id, INV._invalidate, INV.get_activo, INV.avisos_pendientes, INV._log_mov,
 INV.en_uso_categoria, INV.categorias, INV.update_activo) = _bak_inv

from core import orders as O, expenses as E                       # noqa: E402
_bak_o = (O._ws, O._fila, O._set, O._invalidate, O._crear_gasto, E._records)
_ORD = {"ID": "ORD-00007", "ProjectID": "PRJ-1", "Group": "cliente1", "Amount": "500", "Status": O.RECIBIDA,
        "ExpenseID": ""}
_SETS, _CREADOS = [], []
O._ws = lambda: object()
O._fila = lambda w, oid: (5, dict(_ORD))
O._set = lambda w, row, c: _SETS.append(c) or (True, "")
O._invalidate = lambda: None
O._crear_gasto = lambda r, v, por="": _CREADOS.append(v) or (True, "G-0099")
E._records = lambda: [{"ID": "G-0043", "ProjectID": "PRJ-2", "Description": "Order ORD-00007 · Cable"},
                      {"ID": "G-0044", "ProjectID": "PRJ-1", "Description": "Order ORD-000071 · Otro"},
                      {"ID": "G-0042", "ProjectID": "PRJ-1", "Description": "Order ORD-00007 · Cable"}]
chk("el gasto de una orden se reconoce por su obra y «Order <ID>» (no el de otra obra ni ORD-000071)",
    O.gasto_de_la_orden(_ORD) == "G-0042", O.gasto_de_la_orden(_ORD))
_r = O.completar_gasto("ORD-00007")
chk("⚠️ «Record the cost now» con su gasto YA escrito lo ENLAZA (antes, un doble cargo)",
    _r[0] and "G-0042" in _r[1] and _SETS == [{"ExpenseID": "G-0042"}] and not _CREADOS, (_r, _SETS, _CREADOS))
E._records = lambda: []
_SETS.clear()
_r = O.completar_gasto("ORD-00007")
chk("…sin gasto, lo crea (como siempre)", _r[0] and _CREADOS == [500.0] and _SETS == [{"ExpenseID": "G-0099"}],
    (_r, _SETS, _CREADOS))
(O._ws, O._fila, O._set, O._invalidate, O._crear_gasto, E._records) = _bak_o

from core import invoices as I, claims as CL                       # noqa: E402
_bak_i = (I.get_factura, I.lineas_de, I._anular_factura, CL.es_ultima, CL.anular)
I.get_factura = lambda fid: {"ID": fid}
I.lineas_de = lambda f: [{"reclamacion": "CLM-3"}]
I._anular_factura = lambda f, fid, d, q: (True, "Invoice voided.")
CL.es_ultima = lambda c: (True, {"Status": "issued", "Number": 3})
CL.anular = lambda c, _con_factura=True: (False, "APIError 503")
_r = I.anular(fid="INV-1")
chk("⚠️ anular la factura de una certificación: si la certificación NO se anula, se dice (decía «cancelled too»)",
    _r[0] and "NOT cancelled" in _r[1] and "CLM-3" in _r[1] and "cancelled too" not in _r[1], _r)
CL.anular = lambda c, _con_factura=True: (True, "ok")
_r = I.anular(fid="INV-1")
chk("…y si se anula, «Its claim was cancelled too.»", _r[0] and _r[1].endswith("Its claim was cancelled too."), _r)
(I.get_factura, I.lineas_de, I._anular_factura, CL.es_ultima, CL.anular) = _bak_i

_q = io.open(os.path.join(RAIZ, "core", "quotes.py"), encoding="utf-8").read()
chk("⚠️ aceptar la cotización: el enlace con la obra / el trabajo se MIRA (si falla, otro clic creaba OTRA obra)",
    _q.count('_set(w, row, {"Status": ACEPTADA, "ProjectID": res})[0]') == 2)
_c = io.open(os.path.join(RAIZ, "core", "claims.py"), encoding="utf-8").read()
chk("una certificación sin factura que no se pudo anular lo dice (se quedaba emitida y contando)",
    # ⚠️ v770 · al día (COB-02): la anulación vive en UN sitio (`_factura_fallida`), que antes mira si la factura llegó
    _c.count('_anulada = bool(fila) and _set(w, _CCOL, fila, {"Status": ANULADA})[0]') == 1
    and _c.count("_factura_fallida(w, pid, grupo, _cid_n, n)") == 2
    and "Claim #{n} stays issued" in _c and "Release #{n} stays" in _c)

# ══════════════════════════════════════════════════════════════════════════════
sec("7. Trabajos, cálculos de las herramientas y el puente de WhatsApp")
from core import jobs as J, jobs_ui as JU, toolruns as TR           # noqa: E402
_bak_j = (J.get, J._guardar, DS.is_configured, DS.is_available, DS.upload, P.add_document, P.nombre_libre,
          TR._ws, TR._next_id, TR._invalidate)
_DOC_OK = {"n": 0, "fallan": {2}}


def _doc(*a, **k):
    _DOC_OK["n"] += 1
    return (False, "APIError 503") if _DOC_OK["n"] in _DOC_OK["fallan"] else (True, "ok")


J.get = lambda jid: {"ID": jid, "Status": J.PROGRAMADO, "JobJSON": "{}"}
J._guardar = lambda jid, d, c=None: (True, "Marked as done.")
DS.is_configured = lambda: True
DS.is_available = lambda: True
DS.upload = lambda pid, n, b, m="": "DRV-%s" % n
P.nombre_libre = lambda pid, n: n
P.add_document = _doc
_r = J.marcar_hecho("JOB-0001", "campo000", "Entregado", [("a.jpg", b"1", "image/jpeg"), ("b.jpg", b"2", "image/jpeg")])
chk("⚠️ un trabajo hecho con una foto sin su línea en Files: queda hecho y LO DICE",
    _r[0] and "1 photo(s)" in _r[1] and "did not reach its Files" in _r[1], _r)


class _Adj:
    def __init__(self, n):
        self.name, self.type = n, "image/jpeg"

    def getvalue(self):
        return b"x"


_DOC_OK.update(n=0, fallan={2})
chk("⚠️ los adjuntos del alta cuentan SOLO los que quedaron en Files (2 de 3; decía «3 attachment(s) saved»)",
    JU._subir_adjuntos("JOB-0002", [_Adj("a.jpg"), _Adj("b.jpg"), _Adj("c.jpg")]) == 2)
DS.upload = lambda pid, n, b, m="": (_ for _ in ()).throw(RuntimeError("Drive caído")) if n == "a.jpg" else "DRV-" + n
_DOC_OK.update(n=0, fallan=set())
chk("…y uno que no sube no corta los demás (antes, el primer fallo dejaba el resto sin subir)",
    JU._subir_adjuntos("JOB-0002", [_Adj("a.jpg"), _Adj("b.jpg"), _Adj("c.jpg")]) == 2)
_ju = io.open(os.path.join(RAIZ, "core", "jobs_ui.py"), encoding="utf-8").read()
chk("…y el alta dice cuántos NO", "if adj and _subidos < len(adj):" in _ju and "could not be saved" in _ju)

DS.upload = lambda pid, n, b, m="": "DRV-T"
P.add_document = lambda *a, **k: (False, "APIError 503")
_FILAS = []
TR._ws = lambda: types.SimpleNamespace(append_row=lambda fila, **k: _FILAS.append(fila))
TR._next_id = lambda: "CAL-0099"
TR._invalidate = lambda: None
_r = TR.registrar(pid="PRJ-1", grupo="cliente1", herramienta="plumb", resumen="x", datos={}, usuario="jefa",
                  pdf=b"%PDF", filename="plomada.pdf")
chk("⚠️ «Save to the project»: guardado, el PDF en Drive y SIN su línea en Files → `sin_files`",
    _r.get("ok") and _r.get("id") == "CAL-0099" and _r.get("drive_id") == "DRV-T" and _r.get("sin_files") is True, _r)
(J.get, J._guardar, DS.is_configured, DS.is_available, DS.upload, P.add_document, P.nombre_libre,
 TR._ws, TR._next_id, TR._invalidate) = _bak_j

import importlib.util                                             # noqa: E402
_spec = importlib.util.spec_from_file_location("whatsapp_puente_v742", os.path.join(RAIZ, "whatsapp_puente.py"))
WP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WP)
_bak_w = (DS.upload, P.list_documents, P.add_document, WP._drive_desde)
DS.upload = lambda pid, nombre, datos, mime: "FID-1"
P.list_documents = lambda pid: []
P.add_document = lambda *a, **k: (False, "APIError 503")
WP._drive_desde = lambda g: None
_tmpd = tempfile.mkdtemp(prefix="wa742_")
_foto = os.path.join(_tmpd, "86FD28_2026-12-01-08-14-42.jpg")
open(_foto, "wb").write(b"\xff\xd8foto")
try:
    WP.subir_archivo("cliente1", "PRJ-38", _foto, {"time": 1764576882000, "sender": "Vic",
                                                    "extra": '{"mimetype": "image/jpeg"}'})
    chk("⚠️ el puente: subida sin línea en Files → `SinFiles` con su ID (no un fallo que la vuelva a subir)", False,
        "no lanzó")
except WP.SinFiles as e:
    chk("⚠️ el puente: subida sin línea en Files → `SinFiles` con su ID (no un fallo que la vuelva a subir)",
        e.fid == "FID-1")
(DS.upload, P.list_documents, P.add_document, WP._drive_desde) = _bak_w
_wp = io.open(os.path.join(RAIZ, "whatsapp_puente.py"), encoding="utf-8").read()
_trozo = _wp.split("except SinFiles as e:", 1)[-1][:400]
chk("…y la pasada la guarda como subida (el chat la enlaza) y la cuenta en `sin_files`",
    "sin_files" in WP.CUENTAS and "except SinFiles as e:" in _wp and 'cuentas["sin_files"] += 1' in _trozo
    and 'fid = e.fid' in _trozo and 'est["subidos"][clave] = fid' in _wp, _trozo[:200])

# ══════════════════════════════════════════════════════════════════════════════
print("\n%s · %d ok · %d FALLOS" % ("TODO OK" if not FALLOS else "HAY FALLOS", N_OK, len(FALLOS)))
for f in FALLOS:
    print("  ✗", f)
sys.exit(1 if FALLOS else 0)
