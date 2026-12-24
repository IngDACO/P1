# -*- coding: utf-8 -*-
"""v744 · B1, B2, B3, B5, B6, B7 de la validación de Codex del 13/12 (C:\\CopeX\\reportes_codex\\validacion_2026-12-13.md).

B1 · To-do: reabrir borraba quién la hizo y cuándo, y nadie sabía quién la reabrió (R07) → un comentario en su hilo.
B2 · Absences: la solicitud recién enviada quedaba debajo (S04) → la primera, con «Just sent» y su ID.
B3 · Contacts: el menú dice «Contacts» y la pantalla decía «Clients» (Q01).
B5 · Inventory: tras retirar una categoría, las etiquetas pegadas dicen la vieja → «Download the new labels (n)».
B6 · Files: quién ve cada documento no se decía en ningún sitio → «Visible to field» / «Office only».
B7 · Absences: «Reject» era un toque y la persona recibía el aviso al momento (S05–S08) → con confirmación.
Y lo visto al MEDIR v743: el apóstrofo tipográfico (’, el del iPhone) no casaba con el recto en ningún buscador, y
en la ficha de un trabajo «Purchases», el coste por persona e «It cost … so far» seguían con dos decimales fijos.
"""
import ast
import io
import os
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "campo000", "nombre": "Field Test", "rol": "field", "grupo": "cliente1"}
from streamlit.testing.v1 import AppTest                          # noqa: E402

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


def fuente(rel):
    with open(os.path.join(RAIZ, rel.replace("/", os.sep)), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def func(rel, nombre):
    src = fuente(rel)
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre:
            return ast.get_source_segment(src, n) or ""
    return ""


FAKE = r'''
class HojaFalsa:
    def __init__(self, cab):
        self.cab, self.filas, self.escrituras = list(cab), [], 0
    def get_all_records(self, **k):
        return [dict(zip(self.cab, f + [""] * (len(self.cab) - len(f)))) for f in self.filas]
    def append_row(self, fila, value_input_option=None):
        if getattr(self, "falla", False):
            raise RuntimeError("sin red")
        assert value_input_option == "RAW" and len(fila) == len(self.cab), fila
        self.filas.append([str(x) for x in fila]); self.escrituras += 1
    def batch_update(self, lote, value_input_option=None):
        assert value_input_option == "RAW"
        import re
        for d in lote:
            col, fila = re.match(r"([A-Z]+)(\d+)$", d["range"]).groups()
            c = 0
            for ch in col:
                c = c * 26 + ord(ch) - 64
            self.filas[int(fila) - 2][c - 1] = str(d["values"][0][0])
        self.escrituras += 1
'''
exec(FAKE)

# ═════════════════════════════════════════════════════════════════
sec("1. B1 · reabrir deja rastro en el hilo de la tarea (el módulo, con las hojas sustituidas)")
from core import tareas as T, hojas as H, auth as AUTH              # noqa: E402
_o = (T._ws, T._ws_com, T._records, T._registros_com, T._invalidate, T._invalidate_com, H.siguiente_id_libre,
      AUTH.list_users)


def tarea(tid, hecha="", por="", cuando=""):
    return [tid, "cliente1", "PRJ-1", "Tarea " + tid, "campo000", "2026-12-01 09:00:00", hecha, por, cuando, "", "", ""]


_w, _wc = HojaFalsa(T.HEADERS), HojaFalsa(T.HEADERS_COM)          # noqa: F821
_w.filas = [tarea("TSK-1", "YES", "helper 1", "2026-12-12 14:05:33"), tarea("TSK-2"),
            tarea("TSK-3", "YES", "ghost9", "2026-12-10 08:00:00"), tarea("TSK-4", "YES", "", "")]
T._ws, T._ws_com = (lambda: _w), (lambda: _wc)
T._records, T._registros_com = (lambda: _w.get_all_records()), (lambda: _wc.get_all_records())
T._invalidate = T._invalidate_com = lambda: None
H.siguiente_id_libre = lambda pref, n, propia=None, ancho=4: "%s%04d" % (pref, n + 1)
AUTH.list_users = lambda grupo=None: [{"User": "helper 1", "Name": "Luis Ayudante"},
                                      {"User": "campo000", "Name": "Carlos Campo"}]
try:
    ok, m = T.marcar("TSK-1", "PRJ-1", False, "campo000")
    _c = _wc.get_all_records()
    chk("reabrir: vuelve a pendiente y se limpia quién/cuándo (como siempre)",
        ok and m == "" and _w.filas[0][6:9] == ["", "", ""], (ok, m, _w.filas[0]))
    chk("⚠️ …y deja UN comentario en su hilo: de quién la reabre (su autor) y con quién la había hecho y cuándo",
        len(_c) == 1 and _c[0]["TaskID"] == "TSK-1" and _c[0]["ProjectID"] == "PRJ-1" and _c[0]["CreatedBy"] == "campo000"
        and _c[0]["Text"] == "Reopened (it was done by Luis Ayudante on 12/12/2026 14:05)." and len(_c[0]["Created"]) == 19,
        _c)
    chk("…con su NOMBRE, no el login (v559)", "helper 1" not in _c[0]["Text"] if _c else False)
    _e = (_w.escrituras, _wc.escrituras)
    chk("reabrir la que ya está pendiente no escribe nada (ni comentario)",
        T.marcar("TSK-2", "PRJ-1", False, "campo000") == (True, "") and (_w.escrituras, _wc.escrituras) == _e)
    chk("marcarla HECHA no deja comentario", T.marcar("TSK-2", "PRJ-1", True, "campo000")[0]
        and _wc.escrituras == _e[1])
    chk("sin nombre en Users, el login (como `_nombre` en pantalla)",
        T.marcar("TSK-3", "PRJ-1", False, "campo000")[0]
        and _wc.get_all_records()[-1]["Text"] == "Reopened (it was done by ghost9 on 10/12/2026 08:00).",
        _wc.get_all_records()[-1:])
    chk("sin quién la hizo (una fila vieja), «Reopened.»", T.texto_reabierta({"DoneBy": "", "DoneAt": ""}) == "Reopened."
        and T.texto_reabierta(None) == "Reopened.")
    _wc.falla = True
    ok, m = T.marcar("TSK-4", "PRJ-1", False, "campo000")
    chk("⚠️ si el comentario NO se escribe: la tarea sí se reabre (lo pedido es verdad) y SE DICE lo que falta",
        ok is True and _w.filas[3][6] == "" and "was not saved" in m, (ok, m))
    _wc.falla = False
finally:
    (T._ws, T._ws_com, T._records, T._registros_com, T._invalidate, T._invalidate_com, H.siguiente_id_libre,
     AUTH.list_users) = _o

_tu = func("core/tareas_ui.py", "_atender")
chk("la pantalla: un aviso si se reabrió sin su nota (`flash.aviso`)",
    "            elif r:\n                flash.aviso(r)" in _tu)
_ct = func("core/chat_tools.py", "_marcar_tarea")
chk("el asistente: hecho, y la advertencia en lo que devuelve", '**({"warning": str(r)} if r else {})' in _ct)
# v747 · al día: B1 (reabrir) no añadió columnas y sigue sin añadirlas; D1 («For» y «By», v747) añade DOS al final
# de Tasks (AssignedTo, Due): las 12 de siempre, iguales y en su sitio, y TaskComments como estaba.
chk("sin columna nueva por B1: las 12 de Tasks como estaban (D1 añade dos AL FINAL) y TaskComments igual",
    T.HEADERS[:12] == ["ID", "Group", "ProjectID", "Text", "CreatedBy", "Created", "Done", "DoneBy", "DoneAt", "Active",
                       "DeletedBy", "DeletedAt"] and T.HEADERS[12:] == ["AssignedTo", "Due"] and len(T.HEADERS_COM) == 10)

# ═════════════════════════════════════════════════════════════════
sec("2. B1 en pantalla · desmarcar en «Done» y el comentario sale en su hilo (AppTest, el módulo REAL)")
APP = FAKE + r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
ss = st.session_state
st.session_state.setdefault("auth", {"usuario": "campo000", "nombre": "X", "rol": "field", "grupo": "cliente1"})
from core import auth, flash, hojas, tareas as T, tareas_ui as TU
if "_hoja" not in ss:
    ss["_hoja"], ss["_hojac"] = HojaFalsa(T.HEADERS), HojaFalsa(T.HEADERS_COM)
    ss["_hoja"].filas = [["TSK-01", "cliente1", "PRJ-9", "Fix the door", "campo000", "2026-12-01 09:00:00", "YES",
                          "helper 1", "2026-12-12 14:05:00", "", "", ""]]
T._ws = lambda: ss["_hoja"]
T._ws_com = lambda: ss["_hojac"]
T._records = lambda: ss["_hoja"].get_all_records()
T._registros_com = lambda: ss["_hojac"].get_all_records()
T._invalidate = T._invalidate_com = lambda: None
T.is_configured = lambda: True
hojas.siguiente_id_libre = lambda pref, n, propia=None, ancho=4: "%s%04d" % (pref, n + 1)
auth.list_users = lambda grupo=None: [{"User": "campo000", "Name": "Carlos Campo"}, {"User": "helper 1", "Name": "Luis Ayudante"}]
flash.mostrar()
TU.render("PRJ-9", "cliente1", "campo000", gestor=False, key_prefix="fld")
'''
at = AppTest.from_string(APP, default_timeout=90).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_cb = next((c for c in at.checkbox if c.key == "fld_tdd_PRJ-9_TSK-01"), None)
chk("la tarea, en «Done» y marcada", _cb is not None and _cb.value is True)
if _cb is not None:
    _cb.uncheck().run()
    at.run()
_txt = [str(m.value) for m in at.markdown] + [str(c.value) for c in at.caption] + \
    [str(e.label) for e in list(at.expander) + list(at.status)]
chk("⚠️ desmarcada: vuelve a pendiente y su hilo dice «Comments (1)»", "Comments (1)" in _txt
    and not any(c.key == "fld_tdd_PRJ-9_TSK-01" for c in at.checkbox), [x for x in _txt if "Comment" in x])
chk("…con «Reopened (it was done by Luis Ayudante on 12/12/2026 14:05).» y de quién la reabrió",
    any("Reopened" in x and "Luis Ayudante" in x and "12/12/2026 14:05" in x for x in _txt)
    and any(x.startswith("Carlos Campo · ") for x in _txt), [x for x in _txt if "Reopen" in x or "Carlos" in x])
chk("…sin excepción", not at.exception, [e.value for e in at.exception][:1])

# ═════════════════════════════════════════════════════════════════
sec("3. B2 · «My requests»: la recién enviada, la PRIMERA, con «Just sent» y su ID (AppTest)")
APP_AUS = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
ss = st.session_state
st.session_state.setdefault("auth", {"usuario": "campo000", "nombre": "X", "rol": "field", "grupo": "cliente1"})
from core import ausencias as AU, ausencias_ui as AUI
_F = [{"ID": "AUS-0011", "Group": "cliente1", "User": "campo000", "Name": "X", "Type": AU.VACACIONES,
       "From": "2026-12-16", "To": "2026-12-17", "Days": "2", "Status": AU.CANCELADA, "Reason": ""},
      {"ID": "AUS-0012", "Group": "cliente1", "User": "campo000", "Name": "X", "Type": AU.VACACIONES,
       "From": "2026-12-12", "To": "2026-12-12", "Days": "1", "Status": AU.CANCELADA, "Reason": ""}]
AU.list_group = lambda grupo, estado=None, usuario=None: sorted(_F, key=lambda r: r["From"], reverse=True)
AU.exceso_de = lambda r: {"dias": [], "decision": ""}
AUI._mis_solicitudes("cliente1", "campo000")
'''


def mis(recien=None, vista_ant=None):
    a = AppTest.from_string(APP_AUS, default_timeout=60)
    if recien:
        a.session_state["_aus_recien"] = recien
    if vista_ant is not None:
        a.session_state["_vista_ant"] = vista_ant
    return a.run()


def _md(a):
    return [str(m.value) for m in a.markdown]


a = mis()
_ids = [x[1:9] for x in _md(a) if x.startswith("`AUS-")]
chk("sin nada recién enviado: por la fecha de inicio, como siempre (la del 16/12 arriba)",
    _ids == ["AUS-0011", "AUS-0012"] and not any("Just sent" in x for x in _md(a)), _ids)
chk("⚠️ cada tarjeta lleva su ID (el aviso de envío lo dice y la tarjeta no)",
    any(x.startswith("`AUS-0012` · ") for x in _md(a)), _md(a))
a = mis(recien="AUS-0012")
_ids = [x[1:9] for x in _md(a) if x.startswith("`AUS-")]
chk("⚠️ recién enviada: la PRIMERA (S04: salía debajo de una cancelada del 16/12)", _ids == ["AUS-0012", "AUS-0011"], _ids)
_js = [i for i, x in enumerate(_md(a)) if "Just sent" in x]
chk("…con «Just sent», una vez, justo encima de su línea", len(_js) == 1 and _md(a)[_js[0] + 1].startswith("`AUS-0012`"),
    _md(a))
chk("…y la marca sigue mientras no se salga", a.session_state["_aus_recien"] == "AUS-0012")
from core import home_ui as HU                                       # noqa: E402
a = mis(recien="AUS-0012", vista_ant=(("otra_seccion", None), False, ()))
_ids = [x[1:9] for x in _md(a) if x.startswith("`AUS-")]
chk("⚠️ viniendo de OTRA pantalla, se olvida: el orden de siempre y sin «Just sent»",
    _ids == ["AUS-0011", "AUS-0012"] and not any("Just sent" in x for x in _md(a))
    and "_aus_recien" not in a.session_state, _ids)
_aui = fuente("core/ausencias_ui.py")
chk("al enviar: se apunta el ID y se quita un filtro de tipo que la taparía",
    'st.session_state["_aus_recien"] = str(res)' in _aui and 'st.session_state.pop("_aus_mia_filtro", None)' in _aui)
chk("la marca de sesión no se llama `_x_nuevo` ni `_x_open` (trampa 43)", "_aus_recien" in _aui)
# v785 · una línea por solicitud: el ID va en la segunda, con el motivo
chk("la bandeja de la oficina también lleva el ID en cada pendiente",
    'pie = [(" · ".join(x for x in (aid, str(r.get("Reason", "")).strip()) if x), "")]' in _aui, func("core/ausencias_ui.py", "_tarjeta_pendiente")[:900])

# ═════════════════════════════════════════════════════════════════
sec("4. B7 · «Reject» con confirmación (el Home, AppTest; Absences, el mismo código)")
APP_NEC = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "X", "rol": "administrator", "grupo": "cliente1"})
from core import ausencias as AU, necesita_ui as NU
c = {"ID": "AUS-0020", "Group": "cliente1", "User": "ana1", "Name": "Ana Torres", "Type": AU.VACACIONES,
     "From": "2026-12-12", "To": "2026-12-14", "Days": "2", "Status": AU.PENDIENTE, "Reason": ""}
NU._p_ausencias(c, "cliente1", "opsn_aus_0")
'''
at = AppTest.from_string(APP_NEC, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])


def _b(a, k):
    return next((b for b in a.button if b.key == k), None)


chk("Approve y Reject, como antes", _b(at, "opsn_aus_0_si") is not None and _b(at, "opsn_aus_0_no") is not None)
at.text_input(key="opsn_aus_0_n").set_value("We are short that week")
_b(at, "opsn_aus_0_no").click()
at.run()
_w = [str(w.value) for w in at.warning]
chk("⚠️ Reject NO decide: pregunta a quién, qué días y lo que va a leer",
    "_opsn_accion" not in at.session_state and len(_w) == 1 and "Reject Ana Torres's request for" in _w[0]
    and "12/12/2026" in _w[0] and "They will see your note: «We are short that week»." in _w[0], _w)
chk("…con «Yes, reject» y «Back» (y sin Approve/Reject debajo)", _b(at, "opsn_aus_0_nook") is not None
    and _b(at, "opsn_aus_0_noatras") is not None and _b(at, "opsn_aus_0_si") is None)
_b(at, "opsn_aus_0_noatras").click()
at.run()
chk("«Back» vuelve a Approve/Reject sin decidir nada", _b(at, "opsn_aus_0_no") is not None
    and "_opsn_accion" not in at.session_state and not at.warning)
_b(at, "opsn_aus_0_no").click()
at.run()
_b(at, "opsn_aus_0_nook").click()
at.run()
_acc = at.session_state["_opsn_accion"] if "_opsn_accion" in at.session_state else None
chk("⚠️ «Yes, reject» pide el rechazo, con su nota (la misma acción diferida de siempre)",
    _acc == {"a": "ausencia", "id": "AUS-0020", "aprobar": False, "nota": "We are short that week"}, _acc)
from core import ausencias_ui as AUI                                 # noqa: E402
chk("sin nota, lo dice («They will be told, with no note.»)",
    AUI.pregunta_rechazo({"Name": "Ana", "From": "2026-12-12", "To": "2026-12-12"}, "  ").endswith(
        "They will be told, with no note."))
chk("el texto de la persona va escapado (una nota con `*` no se pinta como negrita)",
    "\\*" in AUI.pregunta_rechazo({"Name": "Ana", "From": "2026-12-12", "To": "2026-12-12"}, "*urgent*"))
_tp = func("core/ausencias_ui.py", "_tarjeta_pendiente")
chk("Absences (la bandeja): Reject → `_aus_rechazar` → la MISMA pregunta → «Yes, reject» / «Back»",
    'ss["_aus_rechazar"] = aid' in _tp and "st.warning(pregunta_rechazo(r, nota))" in _tp
    and 'key=f"ausnook_{aid}"' in _tp and 'key=f"ausnono_{aid}"' in _tp
    and '{"aid": aid, "aprobar": False, "nota": nota}' in _tp)
chk("…y el rechazo solo lo pide «Yes, reject» (una sola vez en la tarjeta)", _tp.count('"aprobar": False') == 1)
chk("…Approve quita una pregunta de rechazo a medias", 'ss.pop("_aus_rechazar", None)\n'
    '            ss["_aus_accion"] = {"aid": aid, "aprobar": True' in _tp)

# ═════════════════════════════════════════════════════════════════
sec("5. B3 · Contacts: el título, como el menú")
_cl = fuente("core/clientes_ui.py")
chk("«## Contacts» (decía «Clients»)", 't("## :material/contacts: Contacts")' in _cl
    and "material/contacts: Clients" not in _cl)

# ═════════════════════════════════════════════════════════════════
sec("6. B5 · Inventory: las etiquetas nuevas tras retirar una categoría")
from core import asset_label_pdf as ALP, inventory as INV          # noqa: E402
from pypdf import PdfReader                                         # noqa: E402
_a1 = {"ID": "ACT-0101", "Name": "Chain hoist 1t", "Category": "Lifting gear", "Serial": "S1"}
_a2 = {"ID": "ACT-0102", "Name": "Chain hoist 2t", "Category": "Lifting gear", "Serial": "S2"}
_pdf = ALP.generate_labels_pdf([(_a1, INV.qr_png("ACT-0101")), (_a2, INV.qr_png("ACT-0102"))], "Acme Lifts Pty Ltd")
_tx = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(_pdf)).pages)
chk("⚠️ un PDF con las DOS etiquetas, cada una con su categoría NUEVA",
    _pdf[:4] == b"%PDF" and "ACT-0101" in _tx and "ACT-0102" in _tx and _tx.count("Lifting gear") == 2, _tx[:300])
_pdf1 = ALP.generate_label_pdf(_a1, INV.qr_png("ACT-0101"), "Acme Lifts Pty Ltd")
_tx1 = PdfReader(io.BytesIO(_pdf1)).pages[0].extract_text()
chk("la de UNO sigue igual (nombre, ID, categoría, serie y empresa)",
    all(x in _tx1 for x in ("Chain hoist 1t", "ACT-0101", "Category: Lifting gear", "Serial: S1", "Acme Lifts Pty Ltd")),
    _tx1)
APP_INV = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "X", "rol": "administrator", "grupo": "cliente1"})
from core import inventory as INV, inventory_ui as IU, contable as CB
_A = {"ACT-0101": {"ID": "ACT-0101", "Name": "Hoist 1", "Category": "Lifting gear", "Active": "SI"},
      "ACT-0102": {"ID": "ACT-0102", "Name": "Hoist 2", "Category": "Lifting gear", "Active": "SI"},
      "ACT-0103": {"ID": "ACT-0103", "Name": "Old hoist", "Category": "Lifting gear", "Active": "NO"}}
INV.get_activo = lambda aid: _A.get(aid, {})
CB.identidad = lambda g: {"legal": "Acme Lifts Pty Ltd"}
# cuántas veces se GENERA el PDF (debe ser una: se guarda con la marca y Inventory se pinta en cada pasada). El original,
# guardado en el módulo una sola vez (trampa 48: lo sustituido sigue puesto en la pasada siguiente)
from core import asset_label_pdf as ALP
ALP._orig_glp = getattr(ALP, "_orig_glp", ALP.generate_labels_pdf)
def _cuenta(*a, **k):
    st.session_state["_n_pdf"] = st.session_state.get("_n_pdf", 0) + 1
    return ALP._orig_glp(*a, **k)
ALP.generate_labels_pdf = _cuenta
# ⚠️ La marca, SOLO en la primera pasada: un `setdefault` la volvía a poner en cada una y «Done» parecía no quitarla
# (la sonda, no el código: trampa 40)
if not st.session_state.get("_ya_puesta"):
    st.session_state["_ya_puesta"] = True
    st.session_state["_inv_cat_etiq"] = {"ids": ["ACT-0101", "ACT-0102", "ACT-0103"], "cat": "Lifting gear"}
if st.session_state.get("_inv_cat_etiq"):
    IU._etiquetas_nuevas("cliente1", st.session_state["_inv_cat_etiq"])
'''
at = AppTest.from_string(APP_INV, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_md = [str(m.value) for m in at.markdown]
chk("dice cuántas etiquetas pegadas dicen la vieja y a cuál fueron (las de BAJA no cuentan: 2)",
    any("2 asset(s)" in x and "Lifting gear" in x for x in _md), _md)
_dl = [d for d in at.get("download_button") if getattr(d, "key", None) == "inv_cat_etiq_dl"] \
    if hasattr(at, "get") else []
chk("⚠️ «Download the new labels (2)» (un PDF con las dos)",
    bool(_dl) and "Download the new labels (2)" in str(_dl[0].proto.label), [str(d.proto.label) for d in _dl])
chk("el PDF se guarda con la marca", isinstance(at.session_state["_inv_cat_etiq"].get("pdf"), bytes))
at.run()
chk("⚠️ …y se hace UNA vez: otra pasada (Inventory se pinta en cada una) no lo genera de nuevo",
    at.session_state["_n_pdf"] == 1, at.session_state["_n_pdf"])
_b(at, "inv_cat_etiq_fuera").click()
at.run()
chk("«Done» lo quita", "_inv_cat_etiq" not in at.session_state or not at.session_state["_inv_cat_etiq"])
ALP.generate_labels_pdf = getattr(ALP, "_orig_glp", ALP.generate_labels_pdf)     # lo real, otra vez
_iu = fuente("core/inventory_ui.py")
_ce = func("core/inventory_ui.py", "_categorias_expander")
chk("al retirar: se apuntan los activos ANTES de moverlos, y la marca solo si había alguno",
    '_movidos = [str(a.get("ID", "")) for a in _uso]\n            ok, msg = INV.del_categoria(' in _ce
    # v768 · A17 (Codex AHL02; al día con su razón): la marca lleva TODOS los movidos, también los de un intento
    # cortado a medias (`_todos`), y sigue saliendo solo si hay alguno
    and '_todos = sorted(set(_prev.pop(_quitar, [])) | set(_movidos))' in _ce
    and 'if _todos:' in _ce
    and 'st.session_state["_inv_cat_etiq"] = {"ids": _todos, "cat": _dest}' in _ce)
chk("⚠️ el aviso se pinta ANTES del `return` de «no tienes categorías propias» (retirar la última también lo deja)",
    0 < _ce.find("_etiquetas_nuevas(grupo") < _ce.find("if not _propias:"))

# ═════════════════════════════════════════════════════════════════
sec("7. B6 · Files: quién ve cada documento")
from core import projects_ui as PU                                  # noqa: E402
chk("los tipos que ve el campo: «Visible to field»; el resto, «Office only»",
    all(PU._quien_ve(x) == "Visible to field" for x in PU._CAMPO_VER)
    and all(PU._quien_ve(x) == "Office only" for x in ("informe_admin", "certificado", "otro")))
_sd = func("core/projects_ui.py", "_subir_documento")
chk("al subir (la oficina), junto al tipo: el chip que lo dice",
    '_quien_ve(tipo))' in _sd and '":material/visibility: " if tipo in _CAMPO_VER else ":material/lock: "' in _sd)
_ds = fuente("core/projects_ui.py")
chk("en la lista: la columna «Who sees it» para la oficina, no para el campo (solo ve lo suyo)",
    '**({} if es_campo else {"Who sees it": _quien_ve(e["tipo"])}),' in _ds)

# ═════════════════════════════════════════════════════════════════
sec("8. Visto al medir v743 · la puntuación TIPOGRÁFICA cuenta como la recta (`busqueda`)")
from core import busqueda as BQ                                     # noqa: E402
chk("⚠️ la sonda sabe ver un NO: «o’brian» no encuentra «Helen O'Brien» (caso conocido-malo)",
    not BQ.contiene("o’brian", "Helen O'Brien"))
chk("«o’brien» (el apóstrofo que pone el teclado del iPhone) encuentra «Helen O'Brien», y al revés",
    BQ.contiene("o’brien", "Helen O'Brien") and BQ.contiene("o'brien", "Helen O’Brien")
    and BQ.contiene("O‘BRIEN", "Helen O'Brien"))
chk("las comillas, los guiones largos y el espacio que no parte (U+00A0), igual",
    BQ.contiene("“lift 4”", 'The "Lift 4" job') and BQ.contiene("bondi - lift", "Bondi \u2013 Lift 1")
    and BQ.contiene("bondi - lift", "Bondi \u2014 Lift 1") and BQ.contiene("lift 1", "Lift\u00a01"))
# ⚠️ v783 · desde v782 `contiene` va palabra a palabra y `split()` ya parte por el U+00A0: la línea de arriba no lo veía (lo
# cazó la pasada de noche del 23/12). Donde sigue haciendo falta es en lo EXACTO: `home_ui.buscar` pone primero `cn == qn`.
chk("...y para lo exacto y lo que «empieza por» (el buscador de arriba), también: «Lift\\u00a01» es «lift 1»",
    BQ.normalizar("Lift\u00a01") == BQ.normalizar("Lift\u202f1") == "lift 1")
chk("...y lo de v743 sigue: sin tildes ni mayúsculas",
    BQ.contiene("MÉRÍDIAN", "Meridian Property Group") and BQ.normalizar("Straße") == "strasse"
    and BQ.normalizar("Peñalolén") == "penalolen")

# ═════════════════════════════════════════════════════════════════
sec("9. Visto al medir v743 · Jobs: el dinero de la ficha, con los céntimos que tiene")
_jb = fuente("core/jobs_ui.py")
_llamadas = []
for _n in ast.walk(ast.parse(_jb)):
    if (isinstance(_n, ast.Call) and isinstance(_n.func, ast.Attribute) and _n.func.attr in ("dinero", "dinero_html")
            and getattr(_n.func.value, "id", "") == "T"):
        _llamadas.append(ast.get_source_segment(_jb, _n))
chk("la red ve lo que debe: hay llamadas a `T.dinero…` que mirar (no pasa en vacío)",
    any("dinero" in x for x in [ast.get_source_segment(_jb, n) or "" for n in ast.walk(ast.parse(_jb))
                                if isinstance(n, ast.Call) and getattr(n.func, "attr", "").startswith("dinero")]))
chk("⚠️ en Jobs ya solo redondea a propósito el TOTAL de la lista (todo lo demás, `dinero_justo`)",
    _llamadas == ['T.dinero_html(_x.get("total", 0), 0)'], _llamadas)
chk("«Purchases»: como «Cost so far» encima (era «$0.00» junto a «$0»)",
    'T.section(t("Purchases"), T.dinero_justo(c["compras"]) + (' in _jb)
chk("el coste de cada persona en «Labour», igual (con su tarifa)",
    'T.dinero_justo(x.get("tarifa"), html=True), T.dinero_justo(x.get("costo"), html=True))' in _jb)
chk("«It cost {c} so far» al pedir el precio, igual", "c=T.dinero_justo(_c)))" in _jb)
from core import theme as _TH                                       # noqa: E402
chk("y la cifra: «$0» y «$12.50», nunca «$0.00»",
    _TH.dinero_justo(0, html=True) == "$0" and _TH.dinero_justo(12.5, html=True) == "$12.50",
    (_TH.dinero_justo(0, html=True), _TH.dinero_justo(12.5, html=True)))

print("\n" + ("TODO OK · %d ok · 0 FALLOS" % N_OK if not FALLOS else "%d FALLO(S): %s" % (len(FALLOS), FALLOS)))
sys.exit(1 if FALLOS else 0)
