# -*- coding: utf-8 -*-
"""v754 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 4ª tanda.
«Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

#8     «New project»: quitar el PDF (la ✕) no soltaba lo leído: seguía «Drawing read» y la obra se habría creado con
       los datos de un plano que ya no está. Ahora se suelta; lo que el plano PUSO en las paradas y el modelo vuelve a
       su valor (ASIGNADO, trampa 31), y lo que la persona cambió después se queda.
#9/D6  Con las 17 cotas leídas y el riel fuera del catálogo decía «Drawing partly read (17 of 17 dimensions)», que se
       contradice → «All 17 dimensions read. Rail X is not in the rail catalogue, so RAIL (its tooth height) is
       missing…». La oficina escribe la altura del diente de ESE riel para SU obra («Use for this project», en New
       project y en Files → Drawing data), guardada en el plano de la obra (`rail_altura` + `rail_mano`: quién y
       cuándo) y conservada al subir otro plano con el mismo riel. El catálogo no se toca (solo lo edita el
       propietario): su campana lo avisa y lleva a Rails con «Add rail» ya rellenado; al añadirlo, el aviso se va.
(visto al medir v753) un PDF subido A MANO en Plumb, Rails o Belting no nombraba los ascensores → `ascensores_pdf`.
(visto de paso) el desplegable «See the N drawing parameters» de Files iba sin `t()`.

Sin red ni escrituras: lo sustituido vive dentro de los guiones de AppTest (cada uno arranca con su `from_string`) o se
restaura al acabar cada prueba en el proceso.
"""
import ast
import io
import os
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS = []
N_OK = [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


def funcion(rel, nombre):
    src = fuente(rel)
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.FunctionDef) and n.name == nombre:
            return n, src
    return None, src


def llamadas_en(nodo, nombre):
    return [n for n in ast.walk(nodo) if isinstance(n, ast.Call)
            and (getattr(n.func, "attr", None) == nombre or getattr(n.func, "id", None) == nombre)]


from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import plan_data as PD                                              # noqa: E402

_P17 = {k: 100.0 for k in ("TKSW", "BKS", "TKA", "TKS", "TSW", "BGS", "BKF1", "BKF2", "BS", "BT", "BK", "TK", "TS",
                           "SF1", "SF2", "SG", "TG")}
_P17["BS"] = 332.0      # v775 · CADUCADO (SUR-02): con el riel (16) el ancho tiene que cuadrar, SF1 + BKS + 2·RAIL + SF2, o se avisa
_FALTA = "RAIL (code T98-7/Z is not in the rail catalogue)"
PLANO17 = {"params": dict(_P17), "n_params": 17, "n_total": 17, "ns": 10, "rail": "T98-7/Z", "rail_altura": None,
           "modelo": "ES1_R2", "hq": 14045.0, "hgp": 85.0, "hkp": 150.0, "lfkk": 1250.0, "lfgk": 1180.0,
           "lifts": ["Lift 1B.1", "Lift 1B.2"], "faltan": [_FALTA]}

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n1. El riel fuera del catálogo, en los datos del plano (`plan_data`)")
chk("`riel_sin_catalogo`: el código, si el catálogo no dio su altura", PD.riel_sin_catalogo(PLANO17) == "T98-7/Z")
chk("...y «» con altura, sin riel o sin datos", PD.riel_sin_catalogo(dict(PLANO17, rail_altura=62.0)) == ""
    and PD.riel_sin_catalogo(dict(PLANO17, rail=None)) == "" and PD.riel_sin_catalogo(None) == "")
_n = PD.poner_altura_riel(PLANO17, 16, "Admin2", "2026-12-15 09:00")
chk("⚠️ `poner_altura_riel`: RAIL = 16 en ESTA obra, con quién y cuándo, y deja de faltar",
    _n.get("rail_altura") == 16.0 and _n.get("rail_mano") == {"altura": 16.0, "por": "Admin2",
                                                              "fecha": "2026-12-15 09:00"}
    and _n.get("faltan") == [] and PD.calidad(_n) == "completo", _n)
chk("...sin tocar el dict de entrada (la sesión no cambia hasta que se asigna)",
    PLANO17.get("rail_altura") is None and PLANO17["faltan"] == [_FALTA] and "rail_mano" not in PLANO17)
chk("...las demás faltas se quedan", PD.poner_altura_riel(dict(PLANO17, faltan=[_FALTA, "LFKK"]), 16)["faltan"]
    == ["LFKK"])
_mal = [PD.poner_altura_riel(PLANO17, v) for v in (0, -3, None, "", float("nan"), "abc")]
chk("0, negativo, vacío, NaN o un texto no cambian nada", all(m == PLANO17 for m in _mal),
    [m.get("rail_altura") for m in _mal])
chk("sin riel en el plano, tampoco", PD.poner_altura_riel(dict(PLANO17, rail=None), 16).get("rail_altura") is None)
chk("con fecha vacía pone la de ahora", bool(PD.poner_altura_riel(PLANO17, 16, "x")["rail_mano"]["fecha"]))

_viejo = _n
chk("⚠️ `conservar_altura_riel`: otro plano con el MISMO riel conserva la altura escrita a mano",
    PD.conservar_altura_riel(dict(PLANO17), _viejo).get("rail_altura") == 16.0
    and PD.conservar_altura_riel(dict(PLANO17), _viejo).get("rail_mano", {}).get("por") == "Admin2")
chk("...con OTRO riel, no", PD.conservar_altura_riel(dict(PLANO17, rail="T90-9/Z"), _viejo).get("rail_altura") is None)
chk("...ni si el catálogo ya lo tiene (manda el catálogo)",
    PD.conservar_altura_riel(dict(PLANO17, rail_altura=62.0), _viejo).get("rail_altura") == 62.0
    and "rail_mano" not in PD.conservar_altura_riel(dict(PLANO17, rail_altura=62.0), _viejo))
chk("...ni si el de antes no se escribió a mano", PD.conservar_altura_riel(dict(PLANO17), PLANO17).get("rail_altura")
    is None and PD.conservar_altura_riel(dict(PLANO17), {}).get("rail_altura") is None)

print("\n2. El aviso de lectura (#9)")
_niv, _txt = PD.aviso_lectura(PLANO17)
chk("⚠️ 17 de 17 + riel fuera del catálogo: «All 17 dimensions read» y el riel, NUNCA «partly read (17 of 17)»",
    _niv == "aviso" and "All 17 dimensions read" in _txt and "partly read" not in _txt
    and "T98\\-7/Z" in _txt and "RAIL" in _txt and "type it for this project" in _txt, _txt)
_niv2, _txt2 = PD.aviso_lectura(dict(PLANO17, faltan=[_FALTA, "LFKK", "LFGK"]))
chk("...y lo que tampoco trae, dicho aparte", "Not on the drawing either: LFKK, LFGK" in _txt2, _txt2)
_niv3, _txt3 = PD.aviso_lectura(dict(PLANO17, n_params=12, params={k: 1.0 for k in list(_P17)[:12]}))
chk("con cotas que faltan: «partly read (12 of 17)» como siempre, y el riel también",
    "partly read" in _txt3 and "12 of 17" in _txt3 and "T98\\-7/Z" in _txt3, _txt3)
_niv4, _txt4 = PD.aviso_lectura(_n)
chk("con la altura puesta: leído entero (éxito)", _niv4 == "exito", (_niv4, _txt4))
_ph = PD.por_herramienta(_n)
_tx = str(_ph)
chk("lo que el plano da a cada herramienta dice «typed by hand» en el riel", "typed by hand" in _tx, _tx[:600])
chk("...y un riel del catálogo, no", "typed by hand" not in str(PD.por_herramienta(dict(PLANO17, rail_altura=62.0,
                                                                                       faltan=[]))))

print("\n3. Los rieles escritos a mano, para el propietario (`rieles_a_mano`)")
import json as _json                                                          # noqa: E402
from core import projects as _P, rails as _R                                  # noqa: E402
_orig = (_P.list_projects, _R.get_rail)
try:
    _P.list_projects = lambda *a, **k: [
        {"ID": "PRJ-1", "Group": "cliente1", "DrawingJSON": _json.dumps(_n)},
        {"ID": "PRJ-2", "Group": "otra", "DrawingJSON": _json.dumps(dict(_n, rail_mano={"altura": 16.0}))},
        {"ID": "PRJ-3", "Group": "cliente1", "DrawingJSON": _json.dumps(PLANO17)},
        {"ID": "PRJ-4", "Group": "cliente1", "DrawingJSON": "{roto"},
        {"ID": "PRJ-5", "Group": "cliente1", "DrawingJSON": ""}]
    _R.get_rail = lambda ref: None
    _am = PD.rieles_a_mano()
    chk("⚠️ un riel escrito a mano en dos obras: una entrada, con sus dos obras y su altura",
        _am == [{"rail": "T98-7/Z", "altura": 16.0, "obras": [("PRJ-1", "cliente1"), ("PRJ-2", "otra")]}], _am)
    _R.get_rail = lambda ref: {"referencia": ref, "altura": 16.0, "ancho": 9.0}
    chk("...y cuando el catálogo ya lo tiene, se va solo", PD.rieles_a_mano() == [])
    def _boom(ref):
        raise RuntimeError("sin hoja")
    _R.get_rail = _boom
    chk("si no se puede mirar el catálogo, no avisa (no se inventa una falta)", PD.rieles_a_mano() == [])
finally:
    _P.list_projects, _R.get_rail = _orig

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. «New project» (AppTest, sin hoja)")
G_NP = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import projects_ui as PU, projects as P, clientes as C, notify, flash, rails
P.create_project = lambda *a, **k: (True, "PRJ-9999")
P.list_projects = lambda *a, **k: []
C.list_clientes = lambda *a, **k: []
notify.notify_assignment = lambda *a, **k: {}
rails.is_configured = lambda: False
PU._field_users = lambda g: []
flash.mostrar()
PU._nuevo_proyecto_form("cliente1", key="adm")
'''


def np_app(estado):
    at = AppTest.from_string(G_NP, default_timeout=90)
    for k, v in estado.items():
        at.session_state[k] = v
    at.run()
    return at


def avisos(at):
    return " | ".join(str(x.value) for x in list(at.warning) + list(at.success) + list(at.error) + list(at.info))


_ANT = {"np_plano_adm": dict(PLANO17), "np_plano_adm_id": "plano.pdf:1832", "np_plano_adm_bytes": b"%PDF",
        "np_plano_adm_puso": {"ns": 10, "mod": "ES1_R2"}, "np_ns_adm": 10, "np_mod_adm": "ES1_R2"}
at = np_app(_ANT)
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
chk("⚠️ #8: sin el PDF, lo leído se SUELTA (los datos, los bytes, la identidad y lo que puso)",
    all(k not in at.session_state for k in ("np_plano_adm", "np_plano_adm_id", "np_plano_adm_bytes",
                                            "np_plano_adm_puso")))
_ns = at.number_input(key="np_ns_adm")
chk("⚠️ ...las paradas que puso el plano vuelven a 2, ASIGNADAS (el navegador lo recibe: `proto.set_value`)",
    _ns.value == 2 and _ns.proto.set_value is True, (_ns.value, _ns.proto.set_value))
_md = at.text_input(key="np_mod_adm")
chk("⚠️ ...y el modelo que puso el plano, vacío y ASIGNADO (va en el formulario, sin `setdefault` que lo reponga)",
    _md.value == "" and _md.proto.set_value is True, (_md.value, _md.proto.set_value))
chk("...lo dice («Drawing removed…») y ya no hay aviso de lectura", "Drawing removed" in avisos(at)
    and "dimensions" not in avisos(at) and "Drawing read" not in avisos(at), avisos(at))
at = np_app(dict(_ANT, np_ns_adm=12, np_mod_adm="S5000 custom"))
chk("⚠️ lo que la persona CAMBIÓ después de leer el plano se queda (12 paradas, su modelo)",
    at.number_input(key="np_ns_adm").value == 12 and at.text_input(key="np_mod_adm").value == "S5000 custom"
    and "np_plano_adm" not in at.session_state,
    (at.number_input(key="np_ns_adm").value, at.text_input(key="np_mod_adm").value))
at = np_app({"np_ns_adm": 7})
chk("sin plano ni PDF, nada cambia ni se avisa", at.number_input(key="np_ns_adm").value == 7
    and "Drawing removed" not in avisos(at), avisos(at))

# El ciclo ENTERO, por el camino de la app: subir el PDF (el selector y el lector, sustituidos en el guion) y quitarlo.
# Sin esto, «lo que puso el plano» lo preparaba el guardián a mano y su apunte podía faltar sin que nada lo viera
# (romper_v754, 1ª tanda: escapó).
import streamlit as _stmod                                                    # noqa: E402
from core import plan_data as _PDm                                            # noqa: E402
_orig_up, _orig_ext = _stmod.file_uploader, _PDm.extraer_todo
G_NP_PDF = G_NP.replace("flash.mostrar()", r'''from core import plan_data
class _PDF:
    name, size = "plano.pdf", 1832
    def getvalue(self):
        return b"%PDF-1.4"
if not hasattr(st, "_up_v754"):
    st._up_v754 = st.file_uploader            # el de verdad, una vez (lo sustituido sigue en el proceso, trampa 48)
def _up(label, *a, **k):
    if k.get("key") == "np_pdf_adm":
        return _PDF() if st.session_state.get("_CON_PDF") else None
    return st._up_v754(label, *a, **k)
st.file_uploader = _up
plan_data.extraer_todo = lambda pdf, progreso=None: dict(st.session_state["_PL17"])
flash.mostrar()''')
try:
    at = AppTest.from_string(G_NP_PDF, default_timeout=90)
    at.session_state["_CON_PDF"] = True
    at.session_state["_PL17"] = dict(PLANO17)
    at.run()
    _ss = at.session_state
    chk("subir el PDF (por la app): lee, pone 10 paradas y el modelo, y APUNTA lo que puso",
        not at.exception and _ss["np_plano_adm_puso"] == {"ns": 10, "mod": "ES1_R2"}
        and at.number_input(key="np_ns_adm").value == 10 and at.text_input(key="np_mod_adm").value == "ES1_R2",
        ([e.value for e in at.exception][:1],
         _ss["np_plano_adm_puso"] if "np_plano_adm_puso" in _ss else None))
    at.session_state["_CON_PDF"] = False
    at.run()
    _ns, _md = at.number_input(key="np_ns_adm"), at.text_input(key="np_mod_adm")
    chk("⚠️ ...y quitarlo (la ✕) suelta lo leído y DEVUELVE lo que puso: 2 paradas y el modelo vacío, asignados",
        "np_plano_adm" not in at.session_state and _ns.value == 2 and _md.value == ""
        and _md.proto.set_value is True and "Drawing removed" in avisos(at),
        (_ns.value, _md.value, _md.proto.set_value, avisos(at)))
finally:
    _stmod.file_uploader = getattr(_stmod, "_up_v754", _orig_up)
    _PDm.extraer_todo = _orig_ext

at = np_app({"np_plano_adm": dict(PLANO17)})
chk("⚠️ #9: con el plano leído, «All 17 dimensions read» + el riel, sin «partly read»",
    "All 17 dimensions read" in avisos(at) and "partly read" not in avisos(at) and "T98" in avisos(at),
    avisos(at))
_ni = [n for n in at.number_input if n.key == "rail_mano_np_adm"]
chk("D6: la caja «Tooth height from the back (mm)» del riel, con su (?) del glosario", len(_ni) == 1
    and "tooth" in str(_ni[0].help or "").lower(), [(n.key, n.help) for n in at.number_input])
at.button(key="rail_mano_ok_np_adm").click().run()
chk("con 0: «Type the tooth height first.» y el plano sin tocar", "Type the tooth height first" in avisos(at)
    and at.session_state["np_plano_adm"].get("rail_altura") is None, avisos(at))
at.number_input(key="rail_mano_np_adm").set_value(16.0).run()
at.button(key="rail_mano_ok_np_adm").click().run()
_pl = at.session_state["np_plano_adm"]
chk("⚠️ con 16: el plano de la obra que se va a crear lleva RAIL 16, quién lo escribió, y ya no falta",
    _pl.get("rail_altura") == 16.0 and (_pl.get("rail_mano") or {}).get("por") == "Admin2"
    and _pl.get("faltan") == [], _pl)
chk("...lo dice, el aviso pasa a «leído» y la caja se va",
    "the project will be created with it" in avisos(at) and not [n for n in at.number_input
                                                                if n.key == "rail_mano_np_adm"], avisos(at))
chk("...y la lista de las herramientas dice «typed by hand»",
    "typed by hand" in " ".join(str(m.value) for m in at.markdown))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n5. Files → Drawing data (AppTest, sin hoja)")
G_FD = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import projects_ui as PU, plan_data, flash
st.session_state.setdefault("_GUARDADO", [])
plan_data.del_proyecto = lambda pid: st.session_state.get("_PL")
def _g(pid, d):
    st.session_state["_GUARDADO"].append((pid, d))
    st.session_state["_PL"] = d
    return True, "ok"
plan_data.guardar = _g
PU._cargar_plano = lambda pid: st.write("CARGAR")
flash.mostrar()
PU._plano_section("PRJ-7", {"ID": "PRJ-7"})
'''
at = AppTest.from_string(G_FD, default_timeout=90)
at.session_state["_PL"] = dict(PLANO17)
at.run()
chk("se pinta sin excepción, con la caja del riel", not at.exception
    and [n for n in at.number_input if n.key == "rail_mano_PRJ-7"], [e.value for e in at.exception][:1])
chk("el desplegable de las cotas, por `t()`", any("See the 17 drawing parameters" in str(e.label)
                                                 for e in list(at.expander)), [str(e.label) for e in at.expander])
at.number_input(key="rail_mano_PRJ-7").set_value(16.5).run()
at.button(key="rail_mano_ok_PRJ-7").click().run()
_gd = at.session_state["_GUARDADO"]
chk("⚠️ «Use for this project» GUARDA en la obra: RAIL 16.5, quién, y sin la falta",
    len(_gd) == 1 and _gd[0][0] == "PRJ-7" and _gd[0][1].get("rail_altura") == 16.5
    and (_gd[0][1].get("rail_mano") or {}).get("por") == "Admin2" and _gd[0][1].get("faltan") == [], _gd)
chk("...lo dice y la caja se va", "RAIL 16.5 mm for T98-7/Z: saved with this project" in avisos(at)
    and not [n for n in at.number_input if n.key == "rail_mano_PRJ-7"], avisos(at))
at = AppTest.from_string(G_FD, default_timeout=90)
at.session_state["_PL"] = dict(PLANO17, rail_altura=62.0, faltan=[])
at.run()
chk("un riel del catálogo: sin caja", not at.exception and not [n for n in at.number_input
                                                               if str(n.key).startswith("rail_mano")])

_f, _src = funcion("core/projects_ui.py", "_cargar_plano")
_cons = llamadas_en(_f, "conservar_altura_riel") if _f else []
_guar = llamadas_en(_f, "guardar") if _f else []
chk("⚠️ subir OTRO plano a la obra conserva la altura escrita a mano (`conservar_altura_riel` antes de `guardar`)",
    _cons and _guar and min(c.lineno for c in _cons) < min(g.lineno for g in _guar),
    ([c.lineno for c in _cons], [g.lineno for g in _guar]))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n6. El propietario: su campana y Rails")
G_BELL = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "dueno", "rol": "owner", "grupo": ""})
from core import home_ui as H, plan_data, admin_digest
admin_digest.owner_digest = lambda *a, **k: []
plan_data.rieles_a_mano = lambda: st.session_state.get("_AM", [])
st.session_state["_IT"] = H._alertas_items("")
_ir = st.session_state.pop("_IR", None)          # una vez: `_ir_alerta` relanza la página
if _ir:
    H._ir_alerta(_ir, "")
'''
at = AppTest.from_string(G_BELL, default_timeout=60)
at.session_state["_AM"] = [{"rail": "T98-7/Z", "altura": 16.0, "obras": [("PRJ-1", "cliente1")]}]
at.run()
_it = at.session_state["_IT"]
_lim = lambda x: str(x).replace("\\", "")      # `literal_md` escapa «-» y «()» (trampa 48): se busca sin escapes
chk("⚠️ la campana del propietario: el riel escrito a mano, con su obra y su altura, y a dónde lleva",
    not at.exception and len(_it) == 1 and "T98-7/Z" in _lim(_it[0]["texto"])
    and "PRJ-1 (cliente1)" in _lim(_it[0]["texto"])
    and "RAIL 16 mm" in _it[0]["texto"] and _it[0]["destino"] == ("riel", "T98-7/Z", 16.0),
    ([e.value for e in at.exception][:1], _it))
at.session_state["_AM"] = []
at.run()
chk("...sin rieles a mano, nada", at.session_state["_IT"] == [], at.session_state["_IT"])
at.session_state["_IR"] = ("riel", "T98-7/Z", 16.0)
at.run()
chk("tocarla: lleva a Administration → Rails con el riel pedido",
    at.session_state["_riel_pedido"] == ("T98-7/Z", 16.0)
    and "administracion" in str(at.session_state["_admin_nav_pending"])
    and "Rieles" in str(at.session_state["_admin_nav_pending"]),
    (at.session_state["_riel_pedido"] if "_riel_pedido" in at.session_state else None,
     at.session_state["_admin_nav_pending"] if "_admin_nav_pending" in at.session_state else None))

G_RIEL = r'''
import streamlit as st
from core import auth_ui, rails, plan_data, flash
st.session_state.setdefault("_ADD", [])
rails.is_configured = lambda: True
rails.list_rieles = lambda: [{"Reference": "T75-3/B", "ToothHeight": "62", "ToothWidth": "16"}]
rails.get_rail = lambda r: {}
def _add(*a):
    st.session_state["_ADD"].append(a)
    return True, "Added"
rails.add_riel = _add
plan_data.rieles_a_mano = lambda: st.session_state.get("_AM", [])
flash.mostrar()
auth_ui._owner_rieles()
'''
at = AppTest.from_string(G_RIEL, default_timeout=60)
at.session_state["_AM"] = [{"rail": "T98-7/Z", "altura": 16.0, "obras": [("PRJ-1", "cliente1")]}]
at.run()
chk("Rails del propietario: pinta sin excepción y lista el riel escrito a mano", not at.exception
    and "T98" in " ".join(str(m.value) for m in at.markdown) and "Add to the catalogue" in [b.label for b in at.button],
    ([e.value for e in at.exception][:1], [b.label for b in at.button]))
_cab = list(at.dataframe[0].value.columns) if at.dataframe else []
chk("la tabla del catálogo, como siempre (claves de siempre; `tabla.cfg` pone las cabeceras en inglés)",
    _cab == ["Referencia", "Altura diente desde espalda (RAIL)", "Ancho diente"], _cab)
at.button(key=next(b.key for b in at.button if str(b.key or "").startswith("riel_amano_"))).click().run()      # v771: por el riel
_g = at.session_state["_form_riel_gen"] if "_form_riel_gen" in at.session_state else None
chk("⚠️ «Add to the catalogue»: «Add rail» con el código y la altura PUESTOS (otra generación del formulario)",
    _g == 1 and at.text_input(key="fr_ref_1").value == "T98-7/Z" and at.number_input(key="fr_alt_1").value == 16.0,
    (_g, [(x.key, x.value) for x in list(at.text_input) + list(at.number_input)]))
_ex = [e for e in list(at.expander) if "Add rail" in str(e.label)]
chk("...y el desplegable «Add rail» ABIERTO (otra clave: nace con `expanded`)",
    len(_ex) == 1 and _ex[0].proto.expanded is True, [(str(e.label), e.proto.expanded) for e in at.expander])
# ⚠️ AppTest lee el `expanded` que manda el servidor; el NAVEGADOR solo lo respeta al crear el desplegable (con la misma
# clave conserva el cerrado). Que se abra de verdad depende de que la clave cambie con el pedido: se mira en el fuente.
chk("...la clave del desplegable cambia con el pedido (lleva su condición y la generación)",
    'expanded=_exp_add,\n                     key=f"exp_own_addrail_{_exp_add}_{_abrir}"' in fuente("core/auth_ui.py")
    and "_exp_add = (not data) or bool(_abrir)" in fuente("core/auth_ui.py"))
[b for b in at.button if str(b.label) == "Add"][0].click().run()
chk("«Add» lo añade al catálogo con su altura", at.session_state["_ADD"] == [("T98-7/Z", 0.0, 16.0)],
    at.session_state["_ADD"])
chk("...y el desplegable deja de forzarse abierto", "_riel_abrir" not in at.session_state)
at = AppTest.from_string(G_RIEL, default_timeout=60)
at.session_state["_riel_pedido"] = ("T98-7/Z", 16.0)
at.run()
chk("⚠️ llegando desde la campana (`_riel_pedido`), lo mismo: «Add rail» rellenado", not at.exception
    and at.text_input(key="fr_ref_1").value == "T98-7/Z" and at.number_input(key="fr_alt_1").value == 16.0
    and "_riel_pedido" not in at.session_state)
at = AppTest.from_string(G_RIEL, default_timeout=60)
at.run()
chk("sin nada pedido ni escrito a mano: como antes (formulario 0, cerrado con catálogo)", not at.exception
    and at.text_input(key="fr_ref_0").value == "" and not [b for b in at.button if b.label == "Add to the catalogue"])

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n7. Los ascensores de un PDF subido A MANO (visto al medir v753)")
from reportlab.pdfgen import canvas as _cv                                    # noqa: E402
from reportlab.lib.pagesizes import A3, landscape                             # noqa: E402
_buf = io.BytesIO()
_c = _cv.Canvas(_buf, pagesize=landscape(A3))
_y = 780
for _l in ["DUPLEX", "A B C LIFT NUMBER (S)", "2400 630 1060 Lift 1B.1", "2400 630 1060 Lift 1B.2", "LFKK=1250",
           "LFGK=1180", "HQ=14045", "HKP/HGP [mm] 120 85"]:
    _c.drawString(60, _y, _l)
    _y -= 45
_c.save()
PDF_LIFTS = _buf.getvalue()
from extractors import schindler as _S                                        # noqa: E402
chk("el PDF de prueba nombra dos ascensores (la sonda ve lo que debe)",
    _S.extract_lift_numbers(io.BytesIO(PDF_LIFTS)) == ["Lift 1B.1", "Lift 1B.2"])

G_TOOL = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, plan_ui, incrustar, toolruns, tool_save_ui, estado_vivo
PRJ = {"ID": "PRJ-1", "Name": "Obra uno", "Type": "Installation", "Status": "In progress", "Group": "cliente1", "NS": "10"}
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: [PRJ]
P.list_projects_for_field = lambda *a, **k: [PRJ]
P.head_installers_label = lambda *a, **k: "Head"
plan_data.del_proyecto = lambda pid: st.session_state.get("_PLANO", {})
incrustar.dibujo = lambda html, *a, **k: None
incrustar.script = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
tool_save_ui.render_guardar = lambda **kw: None
estado_vivo.pasada()
'''


def herramienta(mod, fn, plano=None, obra=None, pdf=True):
    at = AppTest.from_string(G_TOOL + f"from core.{mod} import {fn}\n{fn}()\n", default_timeout=120)
    if plano is not None:
        at.session_state["_PLANO"] = plano
    if obra:
        at.session_state[obra[0]] = obra[1]
    if pdf:
        at.session_state["_plano_nombre"] = "C1_TEST_lifts.pdf"
        at.session_state["_plano_bytes"] = PDF_LIFTS
    at.run()
    return at


def caps(at):
    return " | ".join(str(x.value) for x in list(at.caption) + list(at.markdown))


at = herramienta("rail_cut_ui", "render_rail_cut_tab")
chk("⚠️ Rails sin obra, con el plano subido a mano: 2 ascensores y sus nombres", not at.exception
    and at.number_input(key="rc_n").value == 2 and "Lift 1B.1" in caps(at),
    ([e.value for e in at.exception][:1], at.number_input(key="rc_n").value))
_df = at.session_state["rc_L_df"] if "rc_L_df" in at.session_state else None
chk("...la tabla de L con los nombres, y LFKK/LFGK del MISMO PDF (leerlo dos veces no lo agota)",
    _df is not None and list(_df["Elevador"]) == ["Lift 1B.1", "Lift 1B.2"]
    and at.number_input(key="rc_lfkk").value == 1250.0 and at.number_input(key="rc_lfgk").value == 1180.0,
    (None if _df is None else list(_df["Elevador"]), at.number_input(key="rc_lfkk").value))
at.number_input(key="rc_n").set_value(3).run()
chk("después manda lo tecleado (3: el 3º, «Lift 3»)", at.number_input(key="rc_n").value == 3
    and list(at.session_state["rc_L_df"]["Elevador"]) == ["Lift 1B.1", "Lift 1B.2", "Lift 3"],
    list(at.session_state["rc_L_df"]["Elevador"]))
at = herramienta("belting_ui", "render_belting_tab")
chk("Belting sin obra, con el plano a mano: 2 ascensores con su nombre en cada HGPR", not at.exception
    and at.number_input(key="belt_ns").value == 2
    and [n.label for n in at.number_input if n.label.startswith("HGPR")] == ["HGPR · Lift 1B.1", "HGPR · Lift 1B.2"],
    ([e.value for e in at.exception][:1], [n.label for n in at.number_input]))
at = herramienta("plumb_ui", "render_plumb_tab")
chk("Plumb sin obra, con el plano a mano: 2 ascensores", not at.exception and at.number_input(key="plb_n").value == 2
    and list(at.session_state["plb_bsr_df"]["Elevador"]) == ["Lift 1B.1", "Lift 1B.2"],
    ([e.value for e in at.exception][:1], at.number_input(key="plb_n").value))
at = herramienta("rail_cut_ui", "render_rail_cut_tab", pdf=False)
chk("sin PDF: 1 ascensor, como siempre", not at.exception and at.number_input(key="rc_n").value == 1)
_SOLO = {"params": {}, "lifts": ["Lift A"], "faltan": ["LFKK", "LFGK"], "n_params": 0, "n_total": 17}
at = herramienta("rail_cut_ui", "render_rail_cut_tab", plano=_SOLO, obra=("pl_prj_rc", "Obra uno (PRJ-1)"))
chk("con una obra cuyo plano SÍ nombra los ascensores, mandan los de la obra («Lift A»)", not at.exception
    and list(at.session_state["rc_L_df"]["Elevador"])[:1] == ["Lift A"],
    ([e.value for e in at.exception][:1], list(at.session_state["rc_L_df"]["Elevador"])
     if "rc_L_df" in at.session_state else None))

_usos = {m: len(llamadas_en(ast.parse(fuente(m)), "ascensores_pdf"))
         for m in ("core/plumb_ui.py", "core/rail_cut_ui.py", "core/belting_ui.py")}
chk("las tres herramientas lo usan tras su `plan_store.selector`", all(v == 1 for v in _usos.values()), _usos)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n8. Redes estáticas")
_toc = ["core/plan_data.py", "core/projects_ui.py", "core/home_ui.py", "core/auth_ui.py", "core/plan_ui.py",
        "core/plumb_ui.py", "core/rail_cut_ui.py", "core/belting_ui.py"]
chk("lo tocado en v754, en LF (sin «\\r\\n»)", not [r for r in _toc if "\r\n" in fuente(r)],
    [r for r in _toc if "\r\n" in fuente(r)])
_f, _src = funcion("core/projects_ui.py", "_nuevo_proyecto_form")
_pops = [n for n in ast.walk(_f) if isinstance(n, ast.Tuple)
         and any(isinstance(e, ast.JoinedStr) and "_puso" in ast.get_source_segment(_src, e) for e in n.elts)]
chk("al CREAR la obra también se suelta `_puso` (con lo demás del plano)", len(_pops) >= 2, len(_pops))
_np_txt = ast.get_source_segment(_src, _f)
chk("⚠️ #8: lo de quitar va ANTES de leer otro PDF (si no, un PDF nuevo no pisaría lo viejo)",
    _np_txt.index("_pdf is None and st.session_state.get(f\"{_kd}_id\")") < _np_txt.index("plan_data.extraer_todo"))

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
