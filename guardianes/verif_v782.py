# -*- coding: utf-8 -*-
"""v782 · las mejoras que salieron de validar los informes de Codex (la sección B del informe del 21/12/2026: fricciones, no fallos).

A · navegar y buscar (B4 las tareas en el buscador, B6 «←» a la pestaña de la obra, B9 la burbuja no tapa lo último). B · los documentos (B3, B16,
B32). C · facturas y certificaciones (B10, B11, B14, B28). D · Finance (B5, B13, B20, B31). E · clientes, catálogo, trabajos y cotizaciones (B17,
B18, B19, B30). F · las horas (B21, B22). G · las herramientas (B7, B8, B23, B24, B25, B27, B33). H · Pre-Start y biblioteca (B29, B34).
Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import io
import os
import re
import sys
from datetime import date, datetime, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import pandas as pd                                                           # noqa: E402
import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MAESTRO, MUNDO, limpia_caches, monta, soy         # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:700],)))
    if not bien:
        fallos.append(q)


def fuente(rel):
    with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
        return f.read()


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


def pdf(b):
    from pypdf import PdfReader
    return re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages))


_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
from core import (busqueda, catalogo as CAT, claims_ui as CLU, clientes as C, clock, drive_store as DS, estado_vivo as EV, expenses as E,       # noqa: E402
                  finance as F, handover_pack as HP, handover_ui as HU, home_ui as HO, invoices as I, invoices_ui as IU, jobs as J,
                  library as LIB, plan_store as PST, projects as P, projects_ui as PU, tareas as TA, timeclock as TC)

L = {}


def mundo():
    global L
    L = monta()
    soy("ofia")
    MUNDO.sano()
    limpia_caches()


def pant(guion, **k):
    limpia_caches()
    at = AppTest.from_string(guion, default_timeout=120)
    at.session_state["auth"] = dict(k.pop("auth", None) or _AUTH)
    for a, v in k.items():
        at.session_state[a] = v
    return at.run()


def boton(at, clave):
    return next((b for b in at.button if str(b.key) == clave or str(b.key).startswith(clave)), None)


def hoja(nombre):
    return L[LA].h[nombre].dicts() if nombre in L[LA].h else []


def proyecto(nombre="Tower", **k):
    ok, pid = P.create_project("empA", nombre, k.pop("cliente", "C"), ns=4, **k)
    assert ok, pid
    limpia_caches()
    return pid


# ═══════════════════ A · navegar y buscar ═══════════════════
print("\n== A · B4/B6/B9 · navegar y buscar ==")
mundo()
pid = proyecto("Harbour Tower")
P.update_project(pid, {"FieldAssigned": "ana"})
limpia_caches()
ok, tid = TA.crear(pid, "empA", "Order the landing door shims", "ofia", para="ana")
assert ok, tid
ok2, tid2 = TA.crear(pid, "empA", "Old shims to the store", "ofia")
limpia_caches()
TA.marcar(tid2, pid, True, "ofia")
limpia_caches()
_r = [x for x in HO.buscar("landing shims", "empA") if x["tipo"] == "tarea"]
chk("⚠️ B4 · el buscador encuentra una tarea por palabras de su texto, con su obra y para quién es", len(_r) == 1 and _r[0]["titulo"] == "Order the landing door shims"
    and "Harbour Tower" in _r[0]["pie"] and "Ana" in _r[0]["pie"] and _r[0]["id"] == pid, _r)
chk("…y por su ID", [x["uid"] for x in HO.buscar(tid, "empA") if x["tipo"] == "tarea"] == [tid], HO.buscar(tid, "empA"))
_hechas = {str(r["ID"]) for r in TA._records() if TA.hecha(r)}
chk("…las hechas no salen", tid2 in _hechas and not [x for x in HO.buscar("old shims store", "empA") if x["tipo"] == "tarea"], (_hechas, HO.buscar("old shims", "empA")))
_ab = """
import streamlit as st
from core import home_ui as H
if st.session_state.pop("abre", None):
    H._abrir_resultado({"tipo": "tarea", "id": "%s", "uid": "%s"})
""" % (pid, tid)
at = pant(_ab, abre=True)
_ss = at.session_state.to_dict()
chk("…y tocarla abre su obra en To-do", _ss.get("_admin_open_proj") == pid and _ss.get("_prj_sec_pending") == "✅ Tareas" and _ss.get("_admin_nav_pending", ("",))[0] in ("proyectos",),
    {k: v for k, v in _ss.items() if "nav" in k or "prj" in k})
_mia = dict(_AUTH, usuario="ana", rol="field", nombre="Ana")
soy("ana", "field", nombre="Ana")
chk("…y al campo no se le enseñan las de todos", not [x for x in HO.buscar("landing shims", "empA") if x["tipo"] == "tarea"])
soy("ofia")

_AUS = """
import streamlit as st
from core import ausencias_ui as AUI, projects_ui as PU
_o = PU._bajar_a
def _b(k, m, **kw):
    if st.session_state.get(m): st.session_state["_FUE"] = k
    return _o(k, m, **kw)
PU._bajar_a = _b
AUI.registrar = lambda *a, **k: (True, "AUS-0012", "")
try:
    AUI.render_mis_ausencias()
finally:
    PU._bajar_a = _o
"""
at = pant(_AUS, auth=_mia)
chk("(la pantalla de ausencias sale y no baja sola)", boton(at, "aus_enviar") is not None and "_FUE" not in at.session_state.to_dict() and not at.exception, textos(at)[:400])
boton(at, "aus_enviar").click().run()
chk("⚠️ B1 · al enviar una solicitud la página baja a ella (el aviso la nombraba y quedaba fuera de la vista)",
    at.session_state.to_dict().get("_FUE") == "cpx_aus_lista" and not at.exception, textos(at)[:300])

_NAV = '''
import streamlit as st
from core import home_ui as H, projects_ui as PU
sec = H.sidebar_menu("empA")
H.render_topbar("empA")
if st.session_state.get("_admin_open_proj") and sec == "proyectos":
    if "_prj_sec_pending" in st.session_state:
        st.session_state["cpxseg_prj_sec"] = st.session_state.pop("_prj_sec_pending")
    st.radio("sec", ["📊 Resumen", "💰 Costos", "✅ Tareas"], key="cpxseg_prj_sec")
    if st.button("a finance", key="fin"):
        PU._ir_a("finanzas", "🧾 Facturas")
H.fin_de_pasada() if hasattr(H, "fin_de_pasada") else None
'''
_fh = fuente("core/home_ui.py")
_apunta = _fh[_fh.index("def _track_history"):]
at = AppTest.from_string("""
import streamlit as st
from core import home_ui as H
for k, v in (st.session_state.pop("pon", None) or {}).items():
    st.session_state[k] = v
for k in st.session_state.pop("quita", None) or []:
    st.session_state.pop(k, None)
if st.session_state.pop("vuelve", None):
    st.session_state["destino"] = st.session_state["guardada"]
    H._ir_a_pantalla(st.session_state["guardada"])
else:
    H.apuntar_historial() if hasattr(H, "apuntar_historial") else H.%s()
    st.session_state.setdefault("guardada", H._completa(H._compacta(H._pantalla())))
""" % re.search(r"\ndef (\w+)\([^)]*\)[^\n]*:\n(?:(?!\ndef ).)*?_track_history\(st\.session_state", _fh, re.S).group(1), default_timeout=120)
at.session_state["auth"] = dict(_AUTH)
_nav_p = next(l for k, l in HO._SECCIONES if k == "proyectos")
_nav_f = next(l for k, l in HO._SECCIONES if k == "finanzas")
at.session_state["pon"] = {"admin_nav": _nav_p, "_admin_sec": "proyectos", "_admin_open_proj": pid, "cpxseg_prj_sec": "💰 Costos"}
at.run()
at.session_state["pon"], at.session_state["quita"] = {"admin_nav": _nav_f, "_admin_sec": "finanzas"}, ["_admin_open_proj", "cpxseg_prj_sec"]
at.run()
at.session_state["vuelve"] = True
at.run()
_ss = at.session_state.to_dict()
chk("⚠️ B6 · «←» desde Finance vuelve a la obra en la pestaña de donde se salió (Costs), no en Status", not at.exception and _ss.get("_prj_sec_pending") == "💰 Costos"
    and _ss.get("_admin_open_proj") == pid, ([e.value for e in at.exception], {k: v for k, v in _ss.items() if "prj" in k or "nav" in k or k == "destino"}))

_css = fuente("core/theme.py")
_pie = float(re.search(r"padding-top: 2\.2rem; padding-bottom: ([\d.]+)rem", _css).group(1)) * 16
_burb = re.search(r"cpx_chat_burbuja\)?\s*\{+[^}]*?bottom:\s*(\d+)px", _css + fuente("core/chat_ui.py"), re.S)
_alto = re.search(r"cpx_chat_burbuja[^}]*?button[^}]*?height:\s*(\d+)px", _css + fuente("core/chat_ui.py"), re.S)
chk("⚠️ B9 · debajo de lo último de la página cabe la burbuja del asistente", _burb and _alto and _pie > int(_burb.group(1)) + int(_alto.group(1)),
    (_pie, _burb and _burb.group(1), _alto and _alto.group(1)))

_fdl = fuente("core/daily_log_ui.py")
_xd = _fdl[_fdl.index('with st.expander(t("It is not for today")'):][:260]
chk("⚠️ B12 · plegado, «It is not for today» dice el día elegido (el parte iba a otro día sin verse)", "_dsel.strftime('%d/%m/%Y')" in _xd and "_dsel and _dsel != _hoy" in _xd, _xd)

# ═══════════════════ B · los documentos ═══════════════════
print("\n== B · B3/B16/B32 · los documentos ==")
_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"
chk("⚠️ B3 · un «.pdf» que no lo es se reconoce; uno de verdad (también con unos bytes delante) y lo que no dice ser PDF pasan",
    DS.no_es_lo_que_dice("cert.PDF", b"<html>login</html>") and not DS.no_es_lo_que_dice("cert.pdf", _PDF) and not DS.no_es_lo_que_dice("cert.pdf", b"\r\n\r\n" + _PDF)
    and not DS.no_es_lo_que_dice("nota.txt", b"hola") and DS.no_es_lo_que_dice("vacio.pdf", b""))


class Falso:
    def __init__(self, nombre, datos):
        self.name, self.type, self._d = nombre, "application/pdf", datos

    def getvalue(self):
        return self._d


_sub = []
_ou = DS.upload
DS.upload = lambda pid_, nom, dat, mime=None: (_sub.append(nom), "FAKE1")[1]
_ok, _m = HU._subir(pid, Falso("cert.pdf", b"<html>"), "TUV")
chk("⚠️ …y no se adjunta al expediente", not _ok and "not a readable PDF" in _m and _sub == [], (_ok, _m, _sub))
_ok, _m = HU._subir(pid, Falso("cert.pdf", _PDF), "TUV")
chk("…uno bueno, sí", _ok and _sub == ["cert.pdf"], (_ok, _m, _sub))
DS.upload = _ou
_fp = fuente("core/projects_ui.py")
chk("…y las dos subidas de Files (archivo y revisión) lo miran antes de Drive", _fp.count("drive_store.no_es_lo_que_dice(up.name, up.getvalue())") == 2)
_idx = pdf(HP.indice_obra({"ID": pid, "Name": "Tower"}, [{"letra": "C", "clave": "x", "nombre": "TUV", "estado": "ok", "detalle": "1 file"}], {"ok": 1, "parcial": 0, "falta": 0, "total": 1},
                          [], [], {}, [], "Empresa A", "Ofi A", "23/12/2026"))
chk("⚠️ B3 · el índice del expediente dice que «On file» es que el archivo está, no que alguien lo haya leído", "The app does not check what the file says" in _idx, _idx[-500:])

_GU = '''
import streamlit as st
from core import drive_store as DS, projects_ui as PU
DS.is_configured = lambda: True
PU._subir_documento(st.session_state["pid"], False, PU._DOC_SUBIR, "ofia")
'''
_loc = P.create_project("empA", "Main store", tipo="Warehouse")
limpia_caches()
chk("(la sede del ensayo es una sede)", _loc[0] and P.es_interno(P.get_project(_loc[1]) or {}), _loc)
at = pant(_GU, pid=_loc[1])
_tp = next(s for s in at.selectbox if str(s.key).startswith("uptipo_"))
chk("⚠️ B16 · en una sede el documento nace interno («Client report», que ve el campo, venía puesto)", _tp.value == "informe_admin" and not at.exception, (_tp.value, textos(at)[:300]))
at = pant(_GU, pid=pid)
chk("…en una obra, como siempre", next(s for s in at.selectbox if str(s.key).startswith("uptipo_")).value == "informe_cliente")
chk("⚠️ B16 · sin archivo, «Save to the project» espera (el «Choose a file first.» se quedaba después de elegirlo)", boton(at, "upbtn_").disabled)
for _nd, _td in (("Shaft drawing.pdf", "plano"), ("Load test.pdf", "certificado"), ("Lift one.pdf", "plano")):
    P.add_document(pid, _nd, _td, "DRV-" + _nd[:4], "ofia")
limpia_caches()
_GAR = """
import streamlit as st
from core import drive_store as DS, projects_ui as PU
DS.is_configured = lambda: True
if st.session_state.get("fuera"):
    st.write("the tool")
else:
    PU._archivos_section(st.session_state["pid"])
"""
at = pant(_GAR, pid=pid)
at.text_input(key="arch_q_" + pid).set_value("lift").run()
at.selectbox(key="arch_t_" + pid).set_value("plano").run()
at.selectbox(key="arch_o_" + pid).set_value("Name A–Z").run()
_antes = (at.text_input(key="arch_q_" + pid).value, at.selectbox(key="arch_t_" + pid).value, at.selectbox(key="arch_o_" + pid).value)
at.session_state["fuera"] = True
at.run()
_otra = "the tool" in textos(at) and not at.text_input
at.session_state["fuera"] = False
at.run()
chk("⚠️ B6 · al volver de un cálculo, Files conserva la búsqueda, el tipo y el orden (V15)", _otra and _antes == ("lift", "plano", "Name A–Z") and not at.exception
    and (at.text_input(key="arch_q_" + pid).value, at.selectbox(key="arch_t_" + pid).value, at.selectbox(key="arch_o_" + pid).value) == _antes,
    (_antes, _otra, [x.value for x in at.text_input], [x.value for x in at.selectbox], [e.value for e in at.exception]))
_f0 = _fp[_fp.index("_pend = st.session_state.pop(_kb, None)"):]
chk("⚠️ B32 · borrar un archivo dice que está trabajando ANTES de ir a Drive (13 s sin nada a la vista)",
    0 < _f0.index("st.toast(t(\"Deleting") < _f0.index("drive_store.delete(_did)"), _f0[:300])

# la cabecera de las sedes
_GL = "import streamlit as st\nfrom core import projects_ui as PU\nPU.render_localizaciones('empA')" if hasattr(PU, "render_localizaciones") else None
_nomloc = next((x for x in dir(PU) if "localizaciones" in x and callable(getattr(PU, x)) and "render" in x), None)
if _nomloc:
    _tl2 = str((P.get_project(_loc[1]) or {}).get("Type"))
    ok, _l2 = P.create_project("empA", "Old store", tipo=_tl2)
    P.update_project(_l2, {"Status": "Archived", "ManualStatus": "Archived"})
    limpia_caches()
    at = pant("import streamlit as st\nfrom core import projects_ui as PU\nPU.%s('empA')" % _nomloc)
    for c in at.toggle:
        if "rchiv" in str(c.label):
            c.set_value(True).run()
    for c in at.checkbox:
        if "rchiv" in str(c.label):
            c.set_value(True).run()
    chk("⚠️ B16 · la cabecera de las sedes cuenta las que se ven («2 · 1 open · 1 archived»; decía 1)", "**Locations — 2** · 1 open · 1 archived" in textos(at), re.findall(r"\*\*Locations[^\n]{0,60}", textos(at)))
else:
    chk("⚠️ B16 · la pantalla de sedes se encuentra", False, [x for x in dir(PU) if "ocali" in x])

# ═══════════════════ C · facturas ═══════════════════
print("\n== C · B10/B11/B14/B28 · facturas y certificaciones ==")
mundo()
ok, cid = C.create_cliente("empA", "Harbour Client", creado_por="ofia")
limpia_caches()
ok, f1 = I.create_factura("empA", cid, "Harbour Client", [{"concepto": "Works", "importe": 1000}], 10, creado_por="ofia")
ok, f2 = I.create_factura("empA", cid, "Harbour Client", [{"concepto": "More", "importe": 500}], 10, creado_por="ofia")
ok, f3 = I.create_factura("empA", cid, "Harbour Client", [{"concepto": "Void me", "importe": 70}], 10, creado_por="ofia")
I.registrar_cobro(f1, 300)
I.anular(f3)
_GF = "import streamlit as st\nfrom core import invoices_ui as U, flash\nflash.mostrar()\nU.render_facturas('empA')"
at = pant(_GF, _fac_open=f1)
boton(at, "fac_anul_" + f1).click().run()
_rad = next(r for r in at.radio if str(r.key).startswith("fac_anul_dest_"))
_si = boton(at, "fac_anul_si_")
chk("⚠️ B10 · al anular una cobrada, qué pasa con el dinero no viene elegido, y sin decirlo no se puede", _rad.value is None and _si.disabled and "Choose above what happens" in textos(at), (_rad.value, _si.disabled))
_rad.set_value(I.DEVOLVER).run()
chk("…elegido, sí", not boton(at, "fac_anul_si_").disabled)
boton(at, "fac_anul_si_").click().run()
limpia_caches()
chk("…y se anula", str(I.get_factura(f1)["Status"]).lower() == "anulada" or I.estado_cobro(I.get_factura(f1)) == "anulada", I.get_factura(f1))
at = pant(_GF, _fac_open=f2)
boton(at, "fac_anul_" + f2).click().run()
chk("…una sin cobrar se anula como siempre", boton(at, "fac_anul_si_") is not None and not boton(at, "fac_anul_si_").disabled)

at = pant(_GF)
boton(at, "cpxkpi_fac_fac").click().run()
_fl = next(r for r in at.radio if str(r.key) == "cpxseg_fac_filt" or "Invoiced" in [str(o) for o in r.options])
_nums = [str(x) for d in at.dataframe for x in d.value.get("Nº", [])]
_vivas = {str(f["Number"]) for f in I.list_facturas("empA") if I.estado_cobro(f) != "anulada"}
chk("⚠️ B28 · la tarjeta «Invoiced» enseña lo que suma: sin las anuladas", _fl.value == "Emitidas" and set(_nums) == _vivas and len(_vivas) == 1, (_fl.value, _nums, _vivas))
chk("⚠️ B20 · con la lista filtrada, se dice que las cifras de arriba son las de todo", "The figures above count everything" in textos(at))
chk("…y sin filtro, no", "The figures above count everything" not in textos(pant(_GF)))

at = pant(_GF, _fac_nueva=True)
chk("(el alta sale)", not at.exception and boton(at, "fac_new_back") is not None, textos(at)[:300])
boton(at, "fac_new_back").click().run()
chk("B11 · sin nada tecleado, «Cancel» sale sin preguntar", not at.session_state.to_dict().get("_fac_nueva"))
at = pant(_GF, _fac_nueva=True)
at.text_input(key="fac_nota").set_value("Second stage, agreed by phone").run()
boton(at, "fac_new_back").click().run()
chk("⚠️ B11 · con algo tecleado, «Cancel» pregunta antes de tirarlo", at.session_state.to_dict().get("_fac_nueva") and "What you typed is lost" in textos(at), textos(at)[:300])
boton(at, "fac_salir_no").click().run()
chk("…«Keep editing» lo deja donde estaba", at.session_state.to_dict().get("_fac_nueva") and "What you typed is lost" not in textos(at) and at.text_input(key="fac_nota").value.startswith("Second stage"))
boton(at, "fac_new_back").click().run()
boton(at, "fac_salir_si").click().run()
_ss = at.session_state.to_dict()
chk("…y «Yes, leave it» sale, y la próxima no hereda la pregunta", not _ss.get("_fac_nueva") and not _ss.get("_fac_salir_conf") and not _ss.get("_fac_borrador"))

_n = IU._adelanto({"ID": "PRJ-1", "Name": "Tower"}, 0.0, 10000.0, "TODO")
_ln = lambda x, p="PRJ-1": [{"proyecto_id": p, "importe": x}]                                                  # noqa: E731
chk("⚠️ B14 · el aviso de adelanto: con la línea propuesta, el de siempre; con $500 tecleados, el de $500; con otra obra o en 0, ninguno",
    IU._texto_adelanto(_n, _ln(10000)) == "TODO" and "\\$500.00 of these lines is **in advance**" in IU._texto_adelanto(_n, _ln(500))
    and IU._texto_adelanto(_n, _ln(500, "PRJ-2")) == "" and IU._texto_adelanto(_n, []) == "", IU._texto_adelanto(_n, _ln(500)))
_n2 = IU._adelanto({"ID": "PRJ-1", "Name": "Tower"}, 4000.0, 4000.0, "INFO")
_t2 = IU._texto_adelanto(_n2, _ln(6000))
chk("…con obra hecha, solo lo que pasa de ella es adelanto", "2,000.00" in _t2 and "4,000.00" in _t2 and IU._texto_adelanto(_n2, _ln(3000)) == "", _t2)
ok, cp = C.create_cliente("empA", "Adv Client", creado_por="ofia")
from core import quotes as Q                                                  # noqa: E402
_linq = {"catalogo_id": "", "tipo": "product", "concepto": "Lift", "descripcion": "", "unidad": "unit", "cantidad": 1.0, "horas": 0.0, "costo_unit": 600.0,
         "costo_total": 600.0, "margen_pct": 0.0, "precio_total": 10000.0, "costo_unit_x": 600.0, "horas_unit": 0.0, "ganancia_unit": 9400.0, "tarifa_venta": 0.0}
ok, cot = Q.crear("empA", cp, "Adv Client", [_linq], impuesto_pct=10, creado_por="ofia")
Q.set_estado(cot, Q.ENVIADA), Q.set_estado(cot, Q.ACEPTADA)
ok, pq = Q.aceptar_y_crear_proyecto(cot, nombre="Adv Tower", ns=4)
at = pant(_GF, _fac_nueva=True, _fac_prj_pending=pq, _fac_cli_pending="Adv Client")
_sel = at.selectbox(key="fac_cli") if any(str(s.key) == "fac_cli" for s in at.selectbox) else None
if _sel is not None and _sel.value != "Adv Client":
    _sel.set_value("Adv Client").run()
_tx = textos(at)
chk("⚠️ B14 · en pantalla: el aviso sale ENCIMA de la tabla con las líneas de ahora", "has no progress yet" in _tx and "10,000.00" in _tx and not at.exception,
    ([e.value for e in at.exception], re.findall(r".{60}in advance.{40}", _tx)[:3], _tx[:300]))

chk("⚠️ B14 · el porcentaje de una certificación, con los decimales que tiene", [CLU._pc(x) for x in (33.33, 33.34, 50, 33.3, 0, 5)] == ["33.33", "33.34", "50.0", "33.3", "0.0", "5.0"],
    [CLU._pc(x) for x in (33.33, 33.34, 50, 33.3)])
_fc = fuente("core/claims_ui.py")
chk("…en los avisos y el resumen (ninguno queda a un decimal)", '"%.1f" %' not in _fc and _fc.count("_pc(") >= 9, _fc.count("_pc("))

# ═══════════════════ D · Finance ═══════════════════
print("\n== D · B5/B13/B20/B31 · Finance ==")
mundo()
pid = proyecto("Harbour Tower")
_hoy = clock.today("empA")
E.HEADERS and L[LA].pon(E.SHEET if hasattr(E, "SHEET") else "Purchases", E.HEADERS)
_hx = next(h for t_, h in L[LA].h.items() if h.cab == E.HEADERS)
for i, (cat, m) in enumerate((("Materials", 110), ("Transport", 55), ("Transport", 11), ("", 22)), 1):
    _hx.filas.append([str({"ID": f"EXP-{i:04d}", "ProjectID": pid, "Group": "empA", "Date": _hoy.isoformat(), "Category": cat, "Supplier": "Bolts Co", "Description": "Anchors",
                           "Amount": m, "CreatedBy": "ofia"}.get(h, "")) for h in E.HEADERS])
limpia_caches()
d_ = F.pnl("empA")
chk("⚠️ B13 · el resumen trae las compras por categoría, y suman lo que dice la cifra", set(d_["compras_por_categoria"]) == {"Materials", "Transport", E.SIN_CATEGORIA}
    and abs(sum(d_["compras_por_categoria"].values()) - d_["compras"]) < 0.02 and d_["compras"] > 0, (d_["compras_por_categoria"], d_["compras"]))
from core import contable as CT                                               # noqa: E402
_occ, CT.criterio_compras = CT.criterio_compras, lambda g: (10.0, True)
limpia_caches()
_d2 = F.pnl("empA")
CT.criterio_compras = _occ
limpia_caches()
chk("⚠️ …sin el impuesto, como la cifra, cuando los recibos lo llevan dentro (110 → 100)", _d2["compras_por_categoria"].get("Materials") == 100.0
    and _d2["compras_por_categoria"].get("Transport") == 60.0 and abs(sum(_d2["compras_por_categoria"].values()) - _d2["compras"]) < 0.02, (_d2["compras_por_categoria"], _d2["compras"]))
at = pant("import streamlit as st\nfrom core import projects_ui as PU\nPU.render_pnl('empA')", _pnl_tool="comp")
_ts = textos(at)
chk("⚠️ …y «Breakdown» las enseña aunque en el periodo solo haya compras (sin nóminas no hay reparto que pintar)", "Purchases by category" in _ts and "Transport" in _ts
    and "there is nothing to split" in _ts and not at.exception, (_ts[-900:], [e.value for e in at.exception]))
chk("…y un trozo pequeño no es «0%» (ni el grande «100%»)", "&lt;1%" in PU._barras_html([("Fuel", 56.0), ("Materials", 73546.0)], 73602.0) and "99%" in PU._barras_html([("Fuel", 56.0), ("Materials", 73546.0)], 73602.0)
    and "&lt;1%" in PU._torta_html([("Fuel", 56.0), ("Materials", 73546.0)], 73602.0) and "100%" in PU._barras_html([("All", 5.0)], 5.0))
chk("⚠️ B20 · «Invoiced by client» dice que va con GST («Income» no)", "GST included; «Income» above is without it" in _fp)
_bl = _fp[_fp.index('st.warning(t("Delete this receipt of {m}? It cannot be undone."'):][:500]
chk("⚠️ B13 · borrar un recibo dice CUÁL (fecha, categoría, proveedor y descripción), no solo su importe", '+ "  \\n" + _lbl)' in _bl, _bl[:300])

ok, cid = C.create_cliente("empA", "Won Client", creado_por="ofia")
ok, cot = Q.crear("empA", cid, "Won Client", [dict(_linq, precio_total=1234.56)], impuesto_pct=0, creado_por="ofia")
Q.set_estado(cot, Q.ENVIADA), Q.set_estado(cot, Q.ACEPTADA)
at = pant("import streamlit as st\nfrom core import quotes_ui as U\nU.render_cotizaciones('empA')")
_bk = boton(at, "cpxkpi_cot_gan")
chk("⚠️ B5 · «Won» enseña su importe exacto al pasar por encima", _bk is not None and "1,234.56" in str(_bk.help).replace("\\", ""), _bk and _bk.help)
_CO = fuente("core/contable_ui.py")
_GC = '''
import streamlit as st
from datetime import date
from core import contable_ui as U
U._bot = []
U.render_contable("empA") if hasattr(U, "render_contable") else U.render("empA")
'''
at = pant(_GC)
_db = [str(getattr(b, "label", "")) for b in at.get("download_button")]
if not _db:
    _db = [str(b.proto.label) for b in at.get("download_button")]
_v = next((x for x in _db if "Invoices (CSV)" in x), "")
_c = next((x for x in _db if "Expenses (CSV)" in x), "")
chk("⚠️ B31 · los botones de ventas y gastos dicen de qué fechas es el fichero", re.search(r"· (\d\d/\d\d/\d{4} – \d\d/\d\d/\d{4}|all dates)$", _v) and re.search(r"· (\d\d/\d\d/\d{4} – \d\d/\d\d/\d{4}|all dates)$", _c),
    (_db, [e.value for e in at.exception]))

# ═══════════════════ E · clientes, catálogo, trabajos y cotizaciones ═══════════════════
print("\n== E · B17/B18/B19/B30 · clientes, catálogo, trabajos y cotizaciones ==")
chk("⚠️ B17 · dos palabras en cualquier orden, como en la biblioteca", busqueda.contiene("park hotel", "Hotel Park Sydney") and busqueda.contiene("hotel park", "Hotel Park Sydney")
    and not busqueda.contiene("park motel", "Hotel Park Sydney") and busqueda.contiene("", "x") and busqueda.contiene("grua torre", "Torre", "Grúa"))
mundo()
ok, ca = C.create_cliente("empA", "Hotel Park", creado_por="ofia")
C.set_activo(ca, False)
C.create_cliente("empA", "Live Lifts", creado_por="ofia")
limpia_caches()
chk("(la archivada se reconoce por su nombre; una activa, no)", C.archivado_igual("empA", " hotel  PARK ") == ca and C.archivado_igual("empA", "Live Lifts") == "")
_GCL = "import streamlit as st\nfrom core import clientes_ui as U, flash\nflash.mostrar()\nU.render_contactos('empA')"
at = pant(_GCL)
_b = lambda a, txt: next((b for b in a.button if txt in str(b.label)), None)                                     # noqa: E731
at.text_input(key="cli_new_nom_0").set_value("Hotel Park")
_b(at, "Create client").click().run()
chk("⚠️ B17 · dar de alta uno que está archivado lo dice, y ofrece recuperarlo", "already exists, archived" in textos(at) and boton(at, "cli_new_restaurar") is not None, textos(at)[:500])
boton(at, "cli_new_restaurar").click().run()
limpia_caches()
chk("…y lo recupera y lo abre, sin crear otro", str(C.get_cliente(ca)["Active"]).upper() == "SI" and at.session_state.to_dict().get("_cli_open") == ca and len(hoja("Clientes") or hoja("Clients")) == 2,
    (C.get_cliente(ca), at.session_state.to_dict().get("_cli_open")))

ok, c1 = CAT.crear("empA", "Handrail", costo_unit=100, categoria="Materials", creado_por="ofia")
ok, c2 = CAT.crear("empA", "Skirting", costo_unit=50, categoria="Materials", creado_por="ofia")
limpia_caches()
_i1, _i2 = [x["ID"] for x in CAT.list_items("empA")][:2]
_GCA = "import streamlit as st\nfrom core import catalogo_ui as U, flash\nflash.mostrar()\nU.render_catalogo('empA')"
at = pant(_GCA)
at.text_input(key="cat_q").set_value("skirt").run()
at.session_state["_cat_open"] = _i1
at.run()
_enf = not [x for x in at.text_input if x.key == "cat_q"]
boton(at, "cat_back").click().run()
chk("⚠️ B6 · al volver de un artículo, el catálogo conserva la búsqueda (BE13)", _enf and at.text_input(key="cat_q").value == "skirt" and not at.exception,
    (_enf, [x.value for x in at.text_input], textos(at)[:200]))
at = pant(_GCA, _cat_open=_i2)
_nm = next(x for x in at.text_input if str(x.label) == "Name")
_nm.set_value("handrail")
_b(at, "Save changes").click().run()
chk("⚠️ B30 · guardar un artículo con el nombre de otro avisa, y no guarda todavía", "already an item called" in textos(at) and _i1 in textos(at) and CAT.get_item(_i2)["Name"] == "Skirting", (textos(at)[-400:], CAT.get_item(_i2)["Name"]))
_b(at, "Save changes").click().run()
limpia_caches()
chk("…guardar otra vez, sí (el nombre puede repetirse: la identidad es el ID)", CAT.get_item(_i2)["Name"] == "handrail", CAT.get_item(_i2)["Name"])

_GT = '''
import streamlit as st
from core import jobs_ui as U, flash
flash.mostrar()
U._hacer_pendiente("empA")
'''
at = pant(_GT, _job_accion={"a": "tipo_nuevo", "jid": "", "datos": {"nombre": "", "modo": J.MODO_AISLADO}}, _jobt_gen=0)
chk("⚠️ B18 · un tipo de trabajo rechazado conserva lo escrito (el formulario no cambia de generación)", at.session_state.to_dict().get("_jobt_gen") == 0, at.session_state.to_dict().get("_jobt_gen"))
at = pant(_GT, _job_accion={"a": "tipo_nuevo", "jid": "", "datos": {"nombre": "Scaffold", "modo": J.MODO_AISLADO}}, _jobt_gen=0)
limpia_caches()
_ts = J.list_tipos("empA")
chk("…y creado, se vacía", at.session_state.to_dict().get("_jobt_gen") == 1 and [x["Name"] for x in _ts] == ["Scaffold"], (at.session_state.to_dict().get("_jobt_gen"), _ts))
ok, jid = J.crear("empA", _ts[0]["ID"], "Take down the scaffold", cliente="C", creado_por="ofia")
J.cancelar(jid, "ofia", "") if hasattr(J, "cancelar") else None
limpia_caches()
at = pant(_GT, _job_accion={"a": "restaurar", "jid": jid})
chk("⚠️ B18 · restaurar uno cancelado dice qué toca ahora", J.estado(J.get(jid)) == J.POR_PROGRAMAR and "give it a date and its crew" in textos(at), (J.estado(J.get(jid)), textos(at)))
J.cancelar(jid, "ofia", "")
limpia_caches()
J.archivar(jid, "ofia")
limpia_caches()
at = pant(_GT, _job_accion={"a": "restaurar", "jid": jid})
limpia_caches()
chk("⚠️ …y uno archivado que estaba cancelado, que hay que darle otra vez", J.estado(J.get(jid)) == J.CANCELADO and "press «Restore» again" in textos(at), (J.estado(J.get(jid)), textos(at)))

_GP = '''
import streamlit as st
from core import jobs_ui as U
st.session_state["sale"] = U._precio("empA", {}, "px", st.session_state.get("actual") or {})
'''
at = pant(_GP)
_g = next((c for c in at.checkbox if str(c.key) == "px_gratis"), None)
chk("⚠️ B18 · un precio en 0 es «todavía sin precio»; que NO se cobra se dice aparte", _g is not None and _g.value is False and at.session_state["sale"] == {}, at.session_state["sale"])
_g.set_value(True).run()
chk("…y se guarda dicho", at.session_state["sale"] == {"origen": "typed", "horas": 0.0, "precio": 0.0, "gratis": True}, at.session_state["sale"])
at.number_input(key="px_precm").set_value(500.0).run()
chk("…con precio, la casilla se va y es un trabajo normal", not [c for c in at.checkbox if str(c.key) == "px_gratis"] and at.session_state["sale"] == {"origen": "typed", "horas": 0.0, "precio": 500.0}, at.session_state["sale"])
at = pant(_GP, actual={"origen": "typed", "horas": 0.0, "precio": 0.0, "gratis": True})
chk("…y abrir uno sin cargo no lo cambia", at.session_state["sale"] is None and next(c for c in at.checkbox if str(c.key) == "px_gratis").value is True, at.session_state["sale"])
J.restaurar(jid, "ofia")
J.editar(jid, "ofia", precio={"origen": "typed", "horas": 0.0, "precio": 0.0, "gratis": True})
limpia_caches()
chk("⚠️ …`sin_cargo` lo reconoce en la hoja, y no pide precio al cerrarlo", J.sin_cargo(J.get(jid)) and not J.sin_cargo({"JobJSON": ""}) and "if aislado and not J.sin_cargo(job):" in fuente("core/jobs_ui.py")
    and "if _aisl and not J.sin_cargo(c):" in fuente("core/necesita_ui.py"), J.get(jid).get("JobJSON") or J.datos(J.get(jid)))

_GQ = '''
import streamlit as st
from core import quotes_ui as U, flash
flash.mostrar()
st.session_state["new_lineas"] = U._editor_lineas("empA", "new", st.session_state.get("new_lineas", []))
'''
_l = lambda nom, cat, cant=1.0: dict(_linq, concepto=nom, catalogo_id=cat, cantidad=cant)                        # noqa: E731
at = pant(_GQ, new_lineas=[_l("Handrail", _i1, 3.0), _l("Skirting", "")])
_ms = next(m for m in at.multiselect if str(m.key).startswith("new_sel_"))
_ms.set_value([_i1]).run()
boton(at, "new_add").click().run()
chk("⚠️ B19 · añadir otra vez el mismo artículo lo dice, con la cantidad que tiene", "is already on the quote, with quantity 3" in textos(at) and len(at.session_state["new_lineas"]) == 2, textos(at)[:400])
_ked = "new_ed_%s" % at.session_state.to_dict().get("new_edgen", 0)
at.session_state[_ked] = {"edited_rows": {0: {"Quitar": True}}, "added_rows": [], "deleted_rows": []}
try:
    at.run()
except Exception:
    pass
_FQ = fuente("core/quotes_ui.py")
_quitada = at.session_state.to_dict().get("new_quitada")
if not _quitada:                       # AppTest no edita un `data_editor`: se quita como lo hace la tabla
    at = pant(_GQ.replace("st.session_state[\"new_lineas\"] = ", "import streamlit as _s\n_o = _s.data_editor\n"
                          "def _de(df, **k):\n    df = df.copy()\n    if st.session_state.pop('quita0', None):\n        df.loc[0, 'Quitar'] = True\n    return df\n"
                          "_s.data_editor = _de\nst.session_state[\"new_lineas\"] = "), new_lineas=[_l("Handrail", _i1, 3.0), _l("Skirting", "")], quita0=True)
    _quitada = at.session_state.to_dict().get("new_quitada")
_quedan = [x["concepto"] for x in at.session_state["new_lineas"]]
chk("⚠️ B19 · «Remove» quita la línea y ofrece devolverla", _quedan == ["Skirting"] and "«Handrail» was removed from the quote" in textos(at) and boton(at, "new_deshacer") is not None, (_quedan, textos(at)[:300]))
boton(at, "new_deshacer").click().run()
_quedan = [(x["concepto"], x["cantidad"]) for x in at.session_state["new_lineas"]]
chk("…a su sitio y con su cantidad", _quedan == [("Handrail", 3.0), ("Skirting", 1.0)] and boton(at, "new_deshacer") is None, _quedan)
chk("…y una cotización nueva no hereda la quitada", '"new_quitada"' in _FQ[_FQ.index("_CLAVES_NUEVA = "):][:120])

# ═══════════════════ F · las horas ═══════════════════
print("\n== F · B21/B22 · las horas ==")
chk("⚠️ B21 · 0,02 h no es «0.0 h»", [PU._horas_txt(x) for x in (0, 0.02, 0.004, 0.45, 9.96, 12.4)] == ["0 h", "0.02 h", "0.01 h", "0.5 h", "10.0 h", "12 h"]
    and [PU._h1(x) for x in (0, 0.02, 7.98, -0.03)] == ["0.0 h", "0.02 h", "8.0 h", "-0.03 h"], [PU._horas_txt(x) for x in (0, 0.02, 0.004, 0.45, 9.96, 12.4)])
_ph = _fp[_fp.index('st.markdown(t("**Company hours by project**"))'):][:1700]
chk("⚠️ B21 · las horas por obra, con dos decimales: la suma de las filas da la tarjeta", 'round(h, 2)' in _ph and 'format="%.2f h"' in _ph and "_pct_tabla(100 * h / _tot)" in _ph, _ph[-600:])
chk("…y el coste por persona dice que usa el tiempo exacto", "The cost uses the exact time clocked" in _fp)
chk("⚠️ B15 · el avance de cada ascensor, con la regla de la ficha («<1%») al lado de su barra", '"Avance txt": _pct(p.get("Progress")) + "%"' in _fp)

mundo()
pid = proyecto("Harbour Tower")
ok, alm = P.create_project("empA", "Main store", tipo="Warehouse")
limpia_caches()
_ahora = clock.now("empA")
_h0 = L[MAESTRO].h["Sheet1"] if "Sheet1" in L[MAESTRO].h else L[LA].sheet1
_hoja_fich = next((h for lib in (L[LA], L[MAESTRO]) for h in lib.h.values() if h.cab == TC.HEADERS), None)


def ficha(tipo, pid_, nom, a, b):
    _hoja_fich.filas.append([str({"Name": "Ana", "User": "ana", "Group": "empA", "Project": nom, "ProjectID": pid_, "Type": tipo, "Clock In": a.strftime("%Y-%m-%d %H:%M:%S"),
                                  "Clock Out": b.strftime("%Y-%m-%d %H:%M:%S"), "ID": "F%d" % len(_hoja_fich.filas)}.get(h, "")) for h in TC.HEADERS])


_m0 = _ahora.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
_min = max(4, int((_ahora.replace(tzinfo=None) - _m0).total_seconds() // 60) - 1)
_u = _min // 4
_t = lambda k: _m0 + timedelta(minutes=_u * k)                                                                  # noqa: E731
ficha(TC.TIPO_GENERAL, "", "", _t(0), _t(4))
ficha(TC.TIPO_PROYECTO, pid, "Harbour Tower", _t(0), _t(2))
ficha(TC.TIPO_PROYECTO, alm, "Main store", _t(2), _t(3))
limpia_caches()
_rh = TC.resumen_hoy("Ana", "empA", "ana")
_e = lambda x, k: abs(x - _u * k / 60.0) < 0.02                                                                # noqa: E731
chk("⚠️ B22 · el resumen de hoy separa lo del almacén", _e(_rh["proyecto"], 3) and _e(_rh["interno"], 1) and _e(_rh["general"], 4) and _e(_rh["sin_asignar"], 1), (_rh, _u))
at = pant("import streamlit as st\nfrom core import timeclock_ui as U, timeclock as T\nU._hoy_caja('Ana', 'ana', 'empA', T.resumen_hoy('Ana', 'empA', 'ana'), T.resumen_semana('Ana', 'empA', 'ana'))",
          auth=_mia)
_lb = str(getattr(boton(at, "tcfig_proy"), "label", ""))
chk("⚠️ B22 · en su tarjeta, «On sites» es la obra, y el almacén va aparte", TC.hm(_u * 2 / 60) in _lb and "in the office or store" in _lb and TC.hm(_u / 60) in _lb, (_lb, [e.value for e in at.exception]))

# ═══════════════════ G · las herramientas ═══════════════════
print("\n== G · B7/B8/B23/B24/B25/B27/B33 · las herramientas ==")
_GS = '''
import streamlit as st
from core import plan_store as PS
if st.session_state.pop("pon", None):
    PS.guardar("rev A.pdf", b"%PDF-1.4 a")
f = PS.selector("Drawing", "rc_pdf")
st.session_state["da"] = getattr(f, "name", None)
'''
at = pant(_GS, pon=True, rc_pdf_name="rev A.pdf#1", rc_pdf_name_obra="PRJ-1", rc_lfkk=1200.0)
chk("(el plano de la sesión se ofrece)", at.session_state["da"] == "rev A.pdf")
boton(at, "rc_pdf_olvidar").click().run()
_ss = at.session_state.to_dict()
chk("⚠️ B7 · «Forget this drawing» lo olvida: no se ofrece, no manda sobre el de la obra, y lo tecleado se queda", _ss.get("da") is None and PST._K_BYT not in _ss and "rc_pdf_name" not in _ss
    and "rc_pdf_name_obra" not in _ss and _ss.get("rc_lfkk") == 1200.0 and _ss.get("_plano_gen") == 1, {k: v for k, v in _ss.items() if k != "auth"})
chk("…y el cargador estrena clave (conservaba el archivo y lo volvía a guardar)", 'key=key + (f"_{_g}" if _g else "")' in fuente("core/plan_store.py"))

mundo()
p1, p2 = proyecto("Tower One", tipo="Installation"), proyecto("Tower Two", tipo="Installation")
_GSP = '''
import streamlit as st
from core import plan_ui as U
prj, datos = U.selector_proyecto("bc")
st.session_state["obra"] = str((prj or {}).get("ID", ""))
'''
at = pant(_GSP, _admin_open_proj=p2)
chk("⚠️ B8 · desde una obra abierta, la herramienta entra con ESA obra", at.session_state["obra"] == p2 and not at.exception, (at.session_state["obra"], [e.value for e in at.exception]))
chk("…sin ninguna abierta, como siempre: sin obra", pant(_GSP).session_state["obra"] == "")
from core import plan_ui as PLU                                               # noqa: E402
chk("…y si ya se había elegido, no se cambia sola (perdería lo tecleado)", pant(_GSP, _admin_open_proj=p2, pl_prj_bc=PLU.SIN_PROYECTO).session_state["obra"] == "")
_ea = [dict(P.get_project(x), FieldAssigned="ana") for x in (p1, p2)]
_opl, P.list_projects_for_field = P.list_projects_for_field, lambda *a, **k: _ea
from core import roster as RO                                                 # noqa: E402
_oad, RO.asignaciones_dia = RO.asignaciones_dia, lambda g, u, *a, **k: [{"proyecto_id": p2, "es_estado": False}]
at = pant(_GSP, auth=_mia)
chk("⚠️ B8 · el campo, sin fichar y con varias: la del tablero de hoy", at.session_state["obra"] == p2, (at.session_state["obra"], [e.value for e in at.exception]))
P.list_projects_for_field, RO.asignaciones_dia = _opl, _oad

_fs = fuente("core/survey_ui.py")
_xs = _fs[_fs.index('_imp_todo = sc2.checkbox(t("Also load its parameters")'):][:3600]
chk("⚠️ B23 · marcar «Also load its parameters» con el archivo ya cargado dice que hay que reimportar", 'if uploaded_excel is not None and _imp_todo and st.session_state.get("last_excel_id") and not st.session_state.get("_xls_todo", True)' in _xs
    and 'st.session_state["_xls_todo"] = bool(_imp_todo)' in _xs, _xs[600:1400])

_GRC = '''
import streamlit as st
from core import rail_cut_ui as U
U.render_rail_cut_tab()
'''
at = pant(_GRC, rc_n=3)
_d = at.session_state["rc_L_df"].copy()
_d["L (mm)"] = [41000.0, 42000.0, 43000.0]
at.session_state["rc_L_df"] = _d
at.session_state["_ev_gen_rc"] = 7
at.run()
at.number_input(key="rc_n").set_value(1).run()
_uno = list(at.session_state["rc_L_df"]["L (mm)"])
at.run()
at.number_input(key="rc_n").set_value(3).run()
_tres = [float(x) for x in at.session_state["rc_L_df"]["L (mm)"]]
chk("⚠️ B24 · bajar a 1 ascensor y volver a 3 conserva las longitudes", [float(x) for x in _uno] == [41000.0] and _tres == [41000.0, 42000.0, 43000.0] and not at.exception, (_uno, _tres, [e.value for e in at.exception]))
from pypdf import PdfReader                                                 # noqa: E402
from core import rail_cut as RC, rail_cut_ui as RU, tool_pdf as TP             # noqa: E402
rail_cut_svg = RC.rail_cut_svg
_pg1 = {}
for _k in (1, 3):
    _r1 = RC.compute_case1(1200.0, 1000.0, 2, 7, [41000.0 + i for i in range(_k)])
    _pd = TP.tool_pdf("Rail cutting", meta={x: "1" for x in "abcd"}, svgs=[rail_cut_svg(_r1, caso=1, n2500=2, n5000=7, proyecto="Tower")],
                      tablas=[("Cuts per lift", [{"Lift": str(i), "L": "1"} for i in range(_k)])], notas=["Note one.", "Note two."], siglas=RU.SIGLAS_PDF_1)
    _pg1[_k] = len(PdfReader(io.BytesIO(_pd)).pages)
chk("⚠️ B24 · el PDF de un ascensor, en una página, como el de tres (el dibujo alto mandaba la tabla a la segunda)", _pg1 == {1: 1, 3: 1}, _pg1)
_lar = TP.tool_pdf("Rail cutting", svgs=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 140" width="100" height="140"><rect width="100" height="140" fill="#eee"/></svg>'],
                   tablas=[("T", [{"A": str(i)} for i in range(18)])])
chk("…y uno que no cabría ni a 6 décimos no se encoge (las cotas no se leerían)", len(PdfReader(io.BytesIO(_lar)).pages) > 1)
EV_n = EV.TABLAS["rc"]
chk("…y viven en la tabla que otra obra olvida", "rc_L_df" in EV_n and "rc_L_fuera" not in fuente("core/rail_cut_ui.py"))

_GB2 = '''
import streamlit as st
from core import belting_ui as U
U.render_belting_tab()
'''
at = pant(_GB2, belt_caso="Case II", belt_pos_0="Lower", belt_dcs_0=12.5)
_opts = [str(k) for k in __import__("core.belting", fromlist=["x"]).POSICIONES]
_caja = next((x for x in at.number_input if str(x.key) == "belt_dcs_0"), None)
chk("(el caso II enseña la distancia)", _caja is not None and _caja.value == 12.5, ([str(x.key) for x in at.number_input], [e.value for e in at.exception]))
at.session_state["belt_pos_0"] = "Level"
at.run()
_caja = next((x for x in at.number_input if str(x.key) == "belt_dcs_0"), None)
chk("⚠️ B25 · «Level» deja la distancia en 0 (enseñaba 12,50 apagado)", "Level" in _opts and _caja.value == 0.0 and _caja.disabled, (_opts, _caja and _caja.value))

_GBC = '''
import streamlit as st
from core import buffer_cut_ui as U
U.render_buffer_cut_tab()
'''
from core import buffer_cut as BC                                             # noqa: E402
_res = dict(BC.compute_buffer_cut(500, [480, 520, 500], hidraulico=True))
_pend = sum(1 for b in _res["buffers"] if b["warn"] or BC.accion(b, _res) in ("quitar", "poner"))
_fbc = fuente("core/buffer_cut_ui.py")
chk("⚠️ B27 · un hidráulico con dos suplementos por cambiar dice «To adjust 2», no «To check 0»", _pend == 2 and sum(1 for b in _res["buffers"] if b["warn"]) == 0
    and 'b["warn"] or (_rhyd and BC.accion(b, res) in ("quitar", "poner"))' in _fbc and '("rev", t("To adjust") if _rhyd else t("To check")' in _fbc, _pend)

at = pant(_GBC, bc_tipo="car", bc_clase="hyd", bc_hkp=500.0, bc_n=3, bc_df=pd.DataFrame({"Buffer": ["Buffer 1", "Buffer 2", "Buffer 3"], "HKPR (mm)": [480.0, 520.0, 500.0]}))
boton(at, "bc_calc").click().run()
_tj = [str(b.label) for b in at.button if str(b.key).startswith("cpxkpi_")]
chk("⚠️ …y en pantalla: la tarjeta «To adjust» con un 2", any("To adjust" in x and "2" in x for x in _tj) and not at.exception, (_tj, [e.value for e in at.exception]))

_fpb = fuente("core/plumb_ui.py")
chk("⚠️ B33 · un RW negativo dice qué quiere decir el signo", 'if float(r0["rw"]) < 0:' in _fpb and "**RW is negative**" in _fpb and "towards the landing" in _fpb)
from core import plumb as PL                                                  # noqa: E402
_in = {"BKS": 1500, "RAIL": 60, "TKSW": 900, "LengthTemplate": 800, "SF1": 100, "SF2": 100, "BSR": 1900, "BS": 1900}
at = pant("import streamlit as st\nfrom core import plumb_ui as U\nU.render_plumb_tab()", plb_bks=1500.0, plb_rail=60.0, plb_tksw=900.0, plb_lt=800.0, plb_sf1=100.0,
          plb_sf2=100.0, plb_bs=1900.0, plb_bsr_df=pd.DataFrame({"Elevador": ["Lift 1"], "BSR (mm)": [1900.0]}), plb_n=1)
boton(at, "plb_calc").click().run()
chk("⚠️ …y sale en pantalla al calcular («50.0 mm past the front wall»)", "RW is negative" in textos(at) and "50.0 mm past the front wall" in textos(at) and not at.exception, textos(at)[:600])
at.number_input(key="plb_lt").set_value(700.0).run()
boton(at, "plb_calc").click().run()
chk("…con uno positivo, no", "RW is negative" not in textos(at) and not at.exception and "plb_res_multi" in at.session_state, textos(at)[:300])
chk("…y es lo que dice la cuenta: la plantilla pasa de la pared frontal en RW mm", PL.compute_plumb(_in)["rw"] == -50 and PL.compute_plumb(dict(_in, LengthTemplate=700))["rw"] == 50, PL.compute_plumb(_in)["rw"])

# ═══════════════════ H · Pre-Start y biblioteca ═══════════════════
print("\n== H · B29/B34 · Pre-Start y biblioteca ==")
chk("⚠️ B29 · lo escrito en un Pre-Start a medias aguanta al cambiar de obra; las respuestas y las firmas, no", all(EV.es_entrada(k + "PRJ-1_0") for k in ("ps_loc_", "ps_act_", "ps_gen_", "ps_nmdesc_", "ps_fac_"))
    and not any(EV.es_entrada(k + "PRJ-1_0") for k in ("ps_s1_", "ps_s3_", "ps_nm_", "ps_firma_", "ps_submit_", "ps_forzar_", "ps_att_ini_")))
_GPS = '''
import streamlit as st
from core import estado_vivo as EV
EV.pasada()
if st.session_state.get("obra", "A") == "A":
    st.text_area("General notes", key="ps_gen_PRJ-A_0")
else:
    st.text_area("General notes", key="ps_gen_PRJ-B_0")
'''
at = pant(_GPS)
at.text_area(key="ps_gen_PRJ-A_0").set_value("Wet floor at level 3").run()
at.session_state["obra"] = "B"
at.run()
_enb = at.text_area(key="ps_gen_PRJ-B_0").value
at.run()
at.session_state["obra"] = "A"
at.run()
chk("⚠️ …ir a la obra B y volver a la A: la nota sigue, y no pasó a la B", at.text_area(key="ps_gen_PRJ-A_0").value == "Wet floor at level 3" and not _enb, (at.text_area(key="ps_gen_PRJ-A_0").value, _enb))
_GH = '''
import streamlit as st
from core import prestart as PS, prestart_ui as U
_d = {"near_miss": "", "n_no": 0, "asistentes": ["Ana"], "checks": [], "drive_id": "", "hora": "07:00", "act_notes": "", "gen_notes": "", "near_miss_desc": ""}
PS.list_prestarts = lambda pid, *a, **k: [dict(_d, id="PS-0003", fecha="2026-12-22", facilitador="Ana"), dict(_d, id="PS-0002", fecha="2026-12-21", facilitador="Bob")]
PS.leer = lambda r: r
U._historial("PRJ-1")
'''
at = pant(_GH)
_ex0 = [bool(e.proto.expanded) for e in at.expander]
boton(at, "cpxkpi_ps_ult").click().run()
at.run()
_ex1 = [bool(e.proto.expanded) for e in at.expander]
chk("⚠️ B29 · «Latest» abre la última acta (enseñaba la lista plegada)", _ex0[:2] == [False, False] and _ex1[:2] == [True, False] and not at.exception, (_ex0, _ex1, [e.value for e in at.exception]))
boton(at, "cpxkpi_ps_todas").click().run()
at.run()
chk("…y «Recorded» la vuelve a plegar", [bool(e.proto.expanded) for e in at.expander][:2] == [False, False])
chk("…y el PDF dice que se baja al tocar", "It is fetched when you tap" in fuente("core/prestart_ui.py"))

_or = LIB._records
LIB._records = lambda: [{"ID": "LIB-%04d" % i, "Title": "Landing door — manual page", "Section": s, "Type": t_} for i, (s, t_) in
                        enumerate((("Doors", "manual"), ("Doors", "manual"), ("Rails", "manual"), ("Doors", "photo")), 1)]
_pg = LIB.paginas()
LIB._records = _or
chk("⚠️ B34 · «2/3» no cuenta una pieza de otra sección o de otro tipo", _pg == {"LIB-0001": (1, 2), "LIB-0002": (2, 2)}, _pg)

print(f"\n{n - len(fallos)}/{n} comprobaciones" + ("" if not fallos else " · FALLAN: " + "; ".join(fallos)))
sys.exit(1 if fallos else 0)
