# -*- coding: utf-8 -*-
"""v749 · Lo visto al medir v748 (validación de Codex del 13/12, C:\\CopeX\\reportes_codex\\validacion_2026-12-13.md).

1. El filtro «Type» de Files decía «All (18)» con 19 archivos justo tras subir uno, y en el clic SIGUIENTE volvía a «All»
   aunque estuviera elegido otro tipo. Streamlit 1.67 (medido en una mini-app): con la clave fija, la caja CERRADA de un
   selectbox conserva la etiqueta de antes tras la pasada que la cambia, y el navegador, que no la encuentra entre las
   nuevas, vuelve a la PRIMERA opción. La cura (`ui_common.etiquetas_al_dia`): cuando cambian las etiquetas, se ASIGNA el
   valor que ya tenía (el navegador solo recibe un valor asignado, trampa 31). Lo mismo en el selector de la credencial
   (corregir su número cambia SU etiqueta) y en el del ascensor de la plomada («Lift 2 of 3» → «of 4»).
2. Una revisión ANTERIOR decía «Visible to field» y el campo solo ve la vigente (D2a): ahora «Field sees it only if made
   current» (y «Office only» la de un tipo de oficina).
3. Borrar una revisión decía ««x» deleted.» con el MISMO nombre que una que se queda (Make current copia el archivo):
   ahora «Rev C of «x» deleted. Rev B is the current one again.».
"""
import ast
import datetime
import io
import os
import re
import sys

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
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:600]) if det != "" else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


import streamlit as st                                            # noqa: E402
from streamlit.testing.v1 import AppTest                          # noqa: E402

# ══════════════════════════════════════════════════════════════════════════════
sec("1. `ui_common.etiquetas_al_dia`: asigna el valor que ya tenía cuando cambian las etiquetas (AppTest)")
MINI = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import ui_common as ui
ss = st.session_state
ss.setdefault("n", 18)
OPS = ["Todos", "b"] if ss.get("sin_a") else ["Todos", "a", "b"]
N = ss.n      # la etiqueta cierra sobre su dato, como las de la app (AppTest la llama fuera del guion)
def lab(o):
    return "All (%%d)" %% N if o == "Todos" else "%%s (%%d)" %% (o, N - 17)
ui.etiquetas_al_dia("selx", OPS, lab)
st.selectbox("Type", OPS, format_func=lab, key="selx")
''' % RAIZ


def _sb(a):
    return a.selectbox(key="selx")


m = AppTest.from_string(MINI, default_timeout=60)
m.run()
chk("la primera pasada: sin excepción y sin asignar nada (aún no hay valor que conservar)",
    not m.exception and _sb(m).proto.set_value is False, ([e.value for e in m.exception][:1], _sb(m).proto.set_value))
_sb(m).set_value("a")
m.run()
chk("elegido «a»: la pasada del clic no asigna (las etiquetas no cambiaron)",
    _sb(m).value == "a" and _sb(m).proto.set_value is False, (_sb(m).value, _sb(m).proto.set_value))
m.session_state["n"] = 19
m.run()
chk("⚠️ cambia el recuento (19): ASIGNA «a» (`proto.set_value`), así el navegador pinta «a (2)» y no lo pierde",
    _sb(m).value == "a" and _sb(m).proto.set_value is True, (_sb(m).value, _sb(m).proto.set_value))
chk("…y las opciones ya dicen el recuento nuevo: «All (19)», «a (2)»",
    list(_sb(m).options)[:2] == ["All (19)", "a (2)"], _sb(m).options)
m.run()
chk("otra pasada sin cambios: ya no asigna (la marca guarda la firma de las etiquetas)",
    _sb(m).value == "a" and _sb(m).proto.set_value is False, (_sb(m).value, _sb(m).proto.set_value))
m.session_state["sin_a"] = True
m.session_state["n"] = 20
m.run()
chk("la opción elegida desaparece: sin excepción, vuelve a la primera",
    not m.exception and _sb(m).value == "Todos", ([e.value for e in m.exception][:1], _sb(m).value))
from core import ui_common as UI                                  # noqa: E402
_src_ui = io.open(os.path.join("core", "ui_common.py"), encoding="utf-8").read()
chk("la firma es el texto de las etiquetas, no `hash()` (cambia de un proceso a otro)",
    "hash(" not in ast.get_source_segment(_src_ui, next(n for n in ast.walk(ast.parse(_src_ui))
                                                        if isinstance(n, ast.FunctionDef)
                                                        and n.name == "etiquetas_al_dia")))

# ══════════════════════════════════════════════════════════════════════════════
sec("2. Los tres selectores, cada uno con el ayudante JUSTO antes y con su misma clave, opciones y etiqueta")


def _llamada(n, nombre):
    return isinstance(n, ast.Call) and (getattr(n.func, "attr", None) == nombre
                                        or getattr(n.func, "id", None) == nombre)


def _sitios(mod):
    """[(selectbox, la sentencia de antes o None, src)] de un módulo."""
    src = io.open(os.path.join("core", mod), encoding="utf-8").read()
    arbol = ast.parse(src)
    out = []
    for padre in ast.walk(arbol):
        for campo in ("body", "orelse", "finalbody"):
            cuerpo = getattr(padre, campo, None)
            if not isinstance(cuerpo, list):
                continue
            for i, s in enumerate(cuerpo):
                for n in ast.walk(s):
                    if _llamada(n, "selectbox") and not isinstance(s, (ast.FunctionDef, ast.If, ast.For, ast.With,
                                                                          ast.Try, ast.While)):
                        out.append((n, cuerpo[i - 1] if i else None, src))
    return out, src


def _seg(src, n):
    return ast.get_source_segment(src, n) if n is not None else None


def _con_ayudante(mod, clave_src):
    sitios, src = _sitios(mod)
    for sb, antes, _ in sitios:
        kw = {k.arg: k.value for k in sb.keywords}
        if _seg(src, kw.get("key")) != clave_src:
            continue
        ops = sb.args[1] if len(sb.args) > 1 else kw.get("options")
        ayu = antes.value if isinstance(antes, ast.Expr) and _llamada(antes.value, "etiquetas_al_dia") else None
        if ayu is None:
            return False, "sin el ayudante justo antes"
        a = [_seg(src, x) for x in ayu.args]
        quiere = [clave_src, _seg(src, ops), _seg(src, kw.get("format_func"))]
        return a == quiere, (a, quiere)
    return False, "no está el selectbox con key=%s" % clave_src


for _mod, _clave, _que in (("projects_ui.py", 'f"arch_t_{pid}"', "Files · Type (el recuento al subir o borrar)"),
                           ("auth_ui.py", 'f"{key_prefix}_eselid"', "la credencial (corregir su número)"),
                           ("plumb_ui.py", '"plb_sel_e"', "el ascensor de la plomada («Lift 2 of 3»)")):
    _ok, _det = _con_ayudante(_mod, _clave)
    chk("%s: %s" % (_mod, _que), _ok, _det)

# ══════════════════════════════════════════════════════════════════════════════
sec("3. La red: todo selectbox cuya etiqueta lleva un dato que cambia (recuento, número, «n») → ayudante o EXENTO")
# La forma que buscó los tres a mano (`scan_recuentos`): un dato entre paréntesis, un `len(`, un recuento, una «n».
DATO = re.compile(r"\(\{[^}]*\}\)|\(%d\)|\(%s\)|len\(|Counter|cuenta|\{n\}|\bn=")
EXENTOS = {
    ("jobs_ui.py", 'f"{pref}_obra"'): "la etiqueta es el nombre de una obra y su ID: nada de esta pantalla los cambia",
    ("jobs_ui.py", 'f"jobe_obra_{jid}"'): "ídem, en la ficha del trabajo",
    ("survey_ui.py", 'f"sol_activa_{_n_calc}"'): "las opciones son índices y la clave lleva `_n_calc`: cada cálculo "
                                                 "nuevo es una clave nueva",
    ("dias_empresa_ui.py", 'f"aus_alta_type_{g}"'): "v785 · los tipos de ausencia y su nombre son fijos del código: ningún dato los cambia",
}


def red(src, mod):
    """Los selectbox con un dato en la etiqueta y SIN el ayudante delante: [(mod, clave)]."""
    arbol = ast.parse(src)
    defs = {n.name: n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)}
    previa = {}
    for padre in ast.walk(arbol):
        for campo in ("body", "orelse", "finalbody"):
            cuerpo = getattr(padre, campo, None)
            if isinstance(cuerpo, list):
                for i, s in enumerate(cuerpo):
                    for n in ast.walk(s):      # ast.walk va de fuera a dentro: se queda la sentencia INMEDIATA
                        previa[id(n)] = cuerpo[i - 1] if i else None
    malos = []
    for n in ast.walk(arbol):
        if not _llamada(n, "selectbox"):
            continue
        kw = {k.arg: k.value for k in n.keywords}
        partes = []
        if kw.get("format_func") is not None:
            ff = kw["format_func"]
            partes.append(_seg(src, ff))
            if isinstance(ff, ast.Name) and ff.id in defs:
                partes.append(_seg(src, defs[ff.id]))
        ops = n.args[1] if len(n.args) > 1 else kw.get("options")
        if ops is not None:
            partes.append(_seg(src, ops))
        if not any(DATO.search(p or "") for p in partes):
            continue
        antes = previa.get(id(n))
        if isinstance(antes, ast.Expr) and _llamada(antes.value, "etiquetas_al_dia"):
            continue
        malos.append((mod, _seg(src, kw.get("key")) or "(sin key)"))
    return malos


# ⚠️ trampa 12 · la red se valida antes con un caso conocido-malo y uno conocido-bueno
_malo = ('import streamlit as st\ndef f(cuenta, ops):\n'
         '    st.selectbox("T", ops, format_func=lambda o: f"{o} ({cuenta[o]})", key="k")\n')
_bueno = ('import streamlit as st\nfrom core import ui_common as ui\ndef f(cuenta, ops):\n'
          '    _l = lambda o: f"{o} ({cuenta[o]})"\n    ui.etiquetas_al_dia("k", ops, _l)\n'
          '    st.selectbox("T", ops, format_func=_l, key="k")\n')
chk("la red VE un selector con recuento sin el ayudante", red(_malo, "x") == [("x", '"k"')], red(_malo, "x"))
chk("…y no ve el mismo con el ayudante delante", red(_bueno, "x") == [], red(_bueno, "x"))
_hall = []
_n_mod = 0
for _f in sorted(os.listdir("core")) + ["../app.py"]:
    if _f.endswith(".py"):
        _n_mod += 1
        _hall += red(io.open(os.path.join("core", _f), encoding="utf-8").read(), os.path.basename(_f))
chk("barridos todos los módulos de `core` y `app.py` (%d)" % _n_mod, _n_mod > 60, _n_mod)
_sin = [h for h in _hall if h not in EXENTOS]
chk("⚠️ en toda la app, ningún selector con un dato en la etiqueta sin el ayudante (salvo los EXENTOS, con su razón)",
    not _sin, _sin)
chk("…y cada exento sigue existiendo (si se fue, fuera de la lista)", set(EXENTOS) <= set(_hall),
    sorted(set(EXENTOS) - set(_hall)))

# ══════════════════════════════════════════════════════════════════════════════
sec("4. Files (AppTest, el módulo REAL): el filtro tras subir, quién ve una revisión anterior y el aviso al borrar")
# ⚠️ trampa 48 · los guiones corren en ESTE proceso: lo que sustituyen sigue puesto después. Se guarda lo real.
from core import clock as _CK, projects as _P, drive_store as _D, toolruns as _TR, auth as _AU   # noqa: E402
_REALES = [(m, x, getattr(m, x)) for m, xs in ((_CK, ("now",)), (_P, ("_documents_ws", "_invalidate", "list_documents")),
                                               (_D, ("is_configured", "upload", "delete", "download")),
                                               (_TR, ("is_configured", "decidir_por_drive")), (_AU, ("list_users",)))
           for x in xs]


def fila(nombre, tipo, did, fecha, docid="", rev="", por="ana", pid="P1", item=""):
    return {"ProjectID": pid, "Name": nombre, "Type": tipo, "DriveID": did, "UploadedBy": por, "Date": fecha,
            "HandoverItem": item, "DocID": docid, "Rev": rev}


SEMILLA = [fila("informe v1.pdf", "informe_admin", "D1", "2026-12-01 09:00:00"),
           fila("informe v2.pdf", "informe_admin", "D2", "2026-12-05 10:00:00", "D1", "B"),
           fila("informe v1.pdf", "informe_admin", "D1", "2026-12-08 11:00:00", "D1", "C", por="jefa"),
           fila("plano.pdf", "plano", "D4", "2026-11-20 08:00:00"),
           fila("cert.pdf", "certificado", "D5", "2026-11-25 08:00:00"),
           fila("viejo cliente.pdf", "informe_cliente", "D6", "2026-11-26 08:00:00"),
           fila("nuevo admin.pdf", "informe_admin", "D7", "2026-12-09 08:00:00", "D6", "B")]

GUION = r'''
import datetime, types
import streamlit as st
from core import projects_ui as PU, projects as P, drive_store as D, toolruns, auth, clock, flash
st.session_state.setdefault("auth", {"usuario": "jefa", "rol": "administrator", "grupo": "G"})
LOG = st.session_state.setdefault("_LOG", [])
FILAS = st.session_state.setdefault("_FILAS", [dict(r) for r in st.session_state["_SEMILLA"]])
class Hoja:
    def get_all_records(self, **k): return [dict(r) for r in FILAS]
    def append_row(self, f, **k):
        LOG.append(("fila", list(f))); FILAS.append(dict(zip(P.DOCUMENTS_HEADERS, f)))
    def delete_rows(self, i):
        LOG.append(("borra_fila", FILAS[i - 2].get("DriveID"), FILAS[i - 2].get("Rev"))); del FILAS[i - 2]
P._documents_ws = lambda: (Hoja(), None)
P._invalidate = lambda: None
P.list_documents = lambda pid: [dict(r) for r in FILAS if r["ProjectID"] == pid]
clock.now = lambda *a, **k: datetime.datetime(2026, 12, 14, 10, 30, 0)
D.is_configured = lambda: True
D.upload = lambda pid, nombre, datos, mime="": (LOG.append(("subir", nombre, datos)) or "NUEVO-%d" % len(LOG))
D.delete = lambda did: (LOG.append(("drive_borra", did)) or True)
D.download = lambda did: (LOG.append(("bajar", did)) or b"x")
toolruns.is_configured = lambda: False
toolruns.decidir_por_drive = lambda did, *a, **k: LOG.append(("decidir", did))
auth.list_users = lambda *a, **k: [{"User": "ana", "Name": "Ana Ruiz"}, {"User": "jefa", "Name": "Jefa Pérez"}]
if not hasattr(st, "_df_real_v749"):
    st._df_real_v749 = st.dataframe
def _df(*a, **k):
    st._df_real_v749(*a, **{x: y for x, y in k.items() if x not in ("on_select", "selection_mode")})
    _s = st.session_state.get("_SEL")
    _ok = _s is not None and str(k.get("key")).startswith(str(st.session_state.get("_SEL_KEY")) + "_")      # v771: + las filas que se ven
    return types.SimpleNamespace(selection=types.SimpleNamespace(cells=[(_s, 0)] if _ok else [], rows=[]))
st.dataframe = _df
flash.mostrar()
PU._archivos_section("P1")
'''


def fresco(semilla=None):
    a = AppTest.from_string(GUION, default_timeout=90)
    a.session_state["_SEMILLA"] = semilla or SEMILLA
    a.run()
    return a


def tabla(a):
    return a.dataframe[0].value if len(a.dataframe) else None


def elegir(a, nombre):
    df = tabla(a)
    i = list(df["Archivo"]).index(nombre)
    gen = a.session_state["_arch_gen_P1"] if "_arch_gen_P1" in a.session_state else 0
    a.session_state["_SEL"] = i
    a.session_state["_SEL_KEY"] = "arch_tbl_P1_%d" % gen
    a.run()


def _b(a, key):
    return next((x for x in a.button if x.key == key), None)


def _cola(a):
    return [str(x) for x in (a.session_state["_flash_cola"] if "_flash_cola" in a.session_state else [])]


def _exitos(a):
    return [s.value for s in a.success] + _cola(a)


def _caps(a):
    return [c.value for c in a.caption]


at = fresco()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_ft = at.selectbox(key="arch_t_P1")
chk("el filtro: «All (4)» y «Admin report (2)» (4 documentos, 2 de ellos informes de la oficina)",
    "All (4)" in _ft.options and "Admin report (2)" in _ft.options, _ft.options)
_ft.set_value("informe_admin").run()
chk("elegido «Admin report»: la tabla, solo sus dos documentos",
    sorted(tabla(at)["Archivo"]) == ["informe v1.pdf", "nuevo admin.pdf"], list(tabla(at)["Archivo"]))
chk("…y esa pasada no asigna nada (las etiquetas no cambiaron)", at.selectbox(key="arch_t_P1").proto.set_value is False)
at.selectbox(key="uptipo_P1").set_value("informe_admin")
at.file_uploader(key="updoc_P1").set_value(("otro admin.pdf", b"%PDFPDF9", "application/pdf"))
at.run()
_b(at, "upbtn_P1").click().run()
_ft = at.selectbox(key="arch_t_P1")
chk("subido un informe de la oficina: su fila en la hoja",
    [r[1][1] for r in at.session_state["_LOG"] if r[0] == "fila"] == ["otro admin.pdf"], at.session_state["_LOG"])
chk("⚠️ el filtro dice el recuento NUEVO («All (5)», «Admin report (3)») y SIGUE en «Admin report»",
    "All (5)" in _ft.options and "Admin report (3)" in _ft.options and _ft.value == "informe_admin",
    (_ft.options, _ft.value))
chk("⚠️ …ASIGNADO (`proto.set_value`): sin eso la caja cerrada decía «Admin report (2)» y el clic siguiente volvía "
    "a «All»", _ft.proto.set_value is True, _ft.proto.set_value)
chk("…y la tabla, los tres", sorted(tabla(at)["Archivo"]) == ["informe v1.pdf", "nuevo admin.pdf", "otro admin.pdf"],
    list(tabla(at)["Archivo"]))
at.run()
chk("la pasada siguiente ya no asigna", at.selectbox(key="arch_t_P1").proto.set_value is False)

# 2 · quién ve una revisión ANTERIOR
at = fresco()
elegir(at, "nuevo admin.pdf")
_bl = [c for c in _caps(at) if "replaced by" in c]
chk("⚠️ la A de «nuevo admin.pdf» es un informe del CLIENTE: «Field sees it only if made current» (no «Visible to "
    "field»: el campo solo ve la vigente)",
    _bl == ["Client report · Field sees it only if made current · Ana Ruiz · 26/11/2026 · replaced by Rev B on "
            "09/12/2026"], _bl)
chk("…en la tabla, la VIGENTE sigue diciendo quién la ve (v744): «Office only»",
    dict(zip(tabla(at)["Archivo"], tabla(at)["Who sees it"])).get("nuevo admin.pdf") == "Office only")
elegir(at, "informe v1.pdf")
_bl = [c for c in _caps(at) if "replaced by" in c]
chk("las anteriores de un tipo de la oficina: «Office only», como antes",
    len(_bl) == 2 and all(" · Office only · " in c for c in _bl), _bl)
from core import projects_ui as PU                                # noqa: E402
chk("`_quien_ve_antes`: los tipos que ve el campo → «Field sees it only if made current»; el resto, «Office only»",
    all(PU._quien_ve_antes(x) == "Field sees it only if made current" for x in PU._CAMPO_VER)
    and all(PU._quien_ve_antes(x) == "Office only" for x in ("informe_admin", "certificado", "otro")))

# 3 · el aviso al borrar una revisión
_b(at, "arch_del_P1_D1_C").click().run()
_b(at, "arch_delok_P1_D1_C").click().run()
chk("borrada la C: se va su fila (el archivo se queda, lo usa la A)",
    [x for x in at.session_state["_LOG"] if x[0] in ("borra_fila", "drive_borra")] == [("borra_fila", "D1", "C")],
    at.session_state["_LOG"])
chk("⚠️ el aviso dice CUÁL: «Rev C of «informe v1.pdf» deleted. Rev B is the current one again.»",
    any("Rev C of «informe v1.pdf» deleted. Rev B is the current one again." in x for x in _exitos(at)), _exitos(at))
chk("…y no ««informe v1.pdf» deleted.» a secas (la A, del mismo nombre, sigue en la lista)",
    not any(x.startswith("«informe v1.pdf» deleted.") for x in _exitos(at)), _exitos(at))
elegir(at, "plano.pdf")
_b(at, "arch_del_P1_D4").click().run()
_b(at, "arch_delok_P1_D4").click().run()
chk("un documento sin revisiones, como siempre: ««plano.pdf» deleted.»",
    any(x.startswith("«plano.pdf» deleted.") for x in _exitos(at)) and not any("Rev" in x and "plano" in x
                                                                               for x in _exitos(at)), _exitos(at))

for _m, _x, _v in _REALES:
    setattr(_m, _x, _v)
if hasattr(st, "_df_real_v749"):
    st.dataframe = st._df_real_v749

# ══════════════════════════════════════════════════════════════════════════════
sec("5. La credencial: corregir su número cambia SU etiqueta, y el selector la conserva ASIGNADA (AppTest)")
CRED = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import auth_ui as U, credentials as C
st.session_state.setdefault("auth", {"rol": "administrator", "usuario": "Admin2", "nombre": "Bobo", "grupo": "g"})
F = st.session_state["_F"]
C.is_configured = lambda: True
C.list_for = lambda u: F
def _upd(i, c):
    for r in F:
        if r["ID"] == i:
            r.update(c)
    return True, "ok"
C.update = _upd
C.delete = lambda i: (True, "ok")
from core import flash
flash.mostrar()
U.render_credenciales("u1", "g", editable=True, key_prefix="zz")
''' % RAIZ
_hoy = datetime.date(2026, 12, 14)
_F = [{"ID": "CR-1", "Type": "White Card", "Number": "W1", "IssueDate": "2024-02-01", "ExpiryDate": "", "Note": "",
       "DriveID": ""},
      {"ID": "CR-3", "Type": "First Aid", "Number": "A1", "IssueDate": "2023-02-01", "ExpiryDate": "2029-09-30",
       "Note": "", "DriveID": ""}]
c = AppTest.from_string(CRED, default_timeout=60)
c.session_state["_F"] = [dict(r) for r in _F]
c.run()
chk("abre sin excepción", not c.exception, [e.value for e in c.exception][:1])
c.selectbox(key="zz_eselid").select("CR-3").run()
c.text_input(key="zz_enum_CR-3").input("A2").run()
next(b for b in c.button if b.key == "zz_eupd").click().run()
_s = c.selectbox(key="zz_eselid")
chk("guardado: la etiqueta dice el número nuevo, «First Aid · A2 (CR-3)»", "First Aid · A2 (CR-3)" in _s.options,
    _s.options)
chk("⚠️ …y la credencial elegida sigue siendo la CR-3, ASIGNADA (sin eso el clic siguiente saltaba a la primera)",
    _s.value == "CR-3" and _s.proto.set_value is True, (_s.value, _s.proto.set_value))

print("\n" + "=" * 70)
print("verif_v749: %d ok, %d FALLOS" % (N_OK, len(FALLOS)))
for f in FALLOS:
    print("  FALLO:", f)
print("TODO OK" if not FALLOS else "HAY FALLOS")
sys.exit(1 if FALLOS else 0)
