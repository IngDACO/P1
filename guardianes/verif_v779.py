# -*- coding: utf-8 -*-
"""v779 · 11ª de la auditoría del 22/12/2026: seguridad en obra, entrega, documentos y borrado de obras.

CAM-04 un registro de seguridad sin PDF se dice y se archiva. CAM-06 los asistentes, los de ESE día. CAM-08 PRB-16 los nombres se leen en
el papel. CAM-09 unas notas largas no impiden registrar la charla. CAM-12/14 el parte. DAT-09 PRB-08/09 borrar una obra. PRA-07 PRB-04
PRB-05/06 PRB-14 PRB-17 XER-09. Sin red ni escrituras: libros y Drive en memoria (mundo_falso.py)."""
import base64
import inspect
import io
import json
import os
import re
import sys
import zipfile
from datetime import timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import requests                                                               # noqa: E402
from pypdf import PdfReader                                                   # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MUNDO, limpia_caches, monta, soy                  # noqa: E402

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
    return re.sub(r"\s+", " ", " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages))


from core import (auditoria as AD, clock, credentials as CR, daily_log as DL, daily_log_ui as DLU, drive_store as DS, falsecar as FC,          # noqa: E402
                  falsecar_pdf, handover as H, handover_pack as HP, handover_ui as HU, library_ui as LUI, notify, orders as OR, pdf_texto as PT,
                  prestart as PS, prestart_pdf, prestart_ui as PSU, projects as P, projects_ui as PU, roster as R, stage_progress as SP, tareas as TA,
                  timeclock as TC, toolruns as TR)
notify.notify_user = lambda *a, **k: {"email": False, "telegram": False}
_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
DRIVE = {"vivo": True, "a": {}, "n": 0, "bajadas": 0}


def _sube(pid, nombre, datos, mime="application/pdf"):
    DRIVE["n"] += 1
    DRIVE["a"]["D%d" % DRIVE["n"]] = (nombre, datos)
    return "D%d" % DRIVE["n"]


DS.is_available = DS.is_configured = lambda: DRIVE["vivo"]
DS.upload, DS.download, DS.delete = _sube, lambda d: DRIVE["a"][d][1], lambda d: DRIVE["a"].pop(d, None) is not None or True
L = {}
monta()
HOY = clock.today("empA")
AYER = HOY - timedelta(days=1)


def mundo(*proys, rol="administrator", quien="ofia"):
    global L
    L = monta()
    soy(quien, rol, "empA", {"ofia": "Ofi A", "ana": "Ana", "bob": "Bob"}[quien])
    DRIVE.update(vivo=True, a={}, n=0, bajadas=0)
    for p in proys:
        L[LA].h["Projects"].filas.append([str(dict({"Group": "empA", "Status": "In progress", "Type": "Installation", "FieldAssigned": "ana;bob", "Client": "C"}, **p).get(h, ""))
                                          for h in P.PROJECTS_HEADERS])
    limpia_caches()


def hoja(titulo, cab, *ds):
    L[LA].pon(titulo, cab, *ds)
    limpia_caches()


# ═══════════════════ A · el papel ═══════════════════
print("\n== A · CAM-08/09 PRB-16 · lo que se lee en el papel ==")
_QU = ("Nguyễn Văn Đức", "Łukasz Żak", "Ağır İşık", "Иван Щукин")
chk("⚠️ CAM-08 · los nombres que Helvetica no sabe escribir salen legibles, no en cuadros negros", [PT.letras(x) for x in _QU]
    == ["Nguyen Van Duc", "Lukasz Zak", "Agir Isik", "Ivan Shchukin"], [PT.letras(x) for x in _QU])
_si = "José Núñez Müller — «a» → b ≤ 3 − 2 • … “q” € ± × ° α"
chk("…y lo que ya salía bien no se toca", PT.letras(_si) == _si, PT.letras(_si))
chk("…un emoji no deja un cuadro, y el marcado sigue escapado", PT.esc_pdf("Tower 🏗 <b>") == "Tower  &lt;b&gt;", PT.esc_pdf("Tower 🏗 <b>"))
_ps = {"grupo": "empA", "proyecto_nombre": "Torre Łódź", "id": "PS-0001", "fecha": HOY, "hora": "07:00", "location": "Łódź", "facilitador": "Nguyễn Văn Đức", "near_miss": "NO", "s1": {}, "s3": {},
       "attendees": [{"name": "Nguyễn Văn Đức", "initial": "NĐ", "usuario": "nvd"}, {"name": "王伟", "initial": "WW", "usuario": "wwei"}]}
_t = pdf(prestart_pdf.generate_prestart_pdf(_ps))
chk("⚠️ el Pre-Start dice quién asistió; de un nombre chino, también su usuario (hay visores sin esa letra)", "■" not in _t and _t.count("Nguyen Van Duc") == 2 and "王伟" in _t and "(wwei)" in _t and "(nvd)" not in _t, _t[-500:])
_an = {"marca": "empA", "ps_id": "PS-0001", "fecha": "", "proyecto": "PRJ-0001", "location": "", "firmas": [{"name": "Łukasz 王", "usuario": "luk", "initial": "L", "hora": "9:00"}]}
_t2 = pdf(prestart_pdf.generate_anexo_firmas_pdf(_an))
_t3 = pdf(falsecar_pdf.generate_pdf({"id": "FC-1", "grupo": "G", "proyecto_nombre": "Łódź", "fecha": HOY, "hora": "7:00", "resultados": {}, "nombre": "Łukasz 王", "usuario": "luk", "iniciales": "Ł"}))
chk("…el anexo de firmas y el false car, igual", all("■" not in x and "Lukasz" in x and "(luk)" in x for x in (_t2, _t3)), (_t2[-200:], _t3[-200:]))
_ur, _rp = fuente("core/user_report.py"), fuente("core/report.py")
chk("…la portada del informe del cliente y los dibujos, también", _ur.count("dibuja(") >= 4 and "svg_letras(svg_str)" in _rp and PT.svg_letras("<svg><text x='1'>Łódź</text></svg>") == "<svg><text x='1'>Lódz</text></svg>"
    and 'font-family="STSong-Light">王' in PT.svg_letras("<svg><text x='1'>王</text></svg>"))
_largo = "\n".join("SWMS line %d of the builder's toolbox" % i for i in range(120))
try:
    _t = pdf(prestart_pdf.generate_prestart_pdf(dict(_ps, activities_notes=_largo, general_notes=("x" * 90 + " ") * 90)))
except Exception as e:                                                        # noqa: BLE001
    _t = repr(e)[:200]
chk("⚠️ CAM-09 · 120 renglones pegados en las notas: la charla se registra, y salen todos", "SWMS line 119" in _t and "SWMS line 0 of" in _t and "5. Attendees" in _t, _t[:300])
_l = HP.seguro("A" * 128 + ".pdf")
chk("PRB-16 · un nombre larguísimo conserva su «.pdf»", _l.endswith("A.pdf") and len(_l) == 110 and HP.seguro("plano.pdf") == "plano.pdf" and HP.seguro("x" * 200) == "x" * 110, _l)

# ═══════════════════ B · CAM-04 ═══════════════════
print("\n== B · CAM-04/06 · un registro de seguridad sin su PDF ==")
_S1, _S3 = {k: "YES" for k, _x in PS.CHECKS_S1}, {k: "N/A" for k, _x in PS.CHECKS_S3}
_PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def charla(**k):
    return PS.submit(dict({"grupo": "empA", "proyecto_id": "PRJ-0001", "proyecto_nombre": "Torre de A", "fecha": HOY, "hora": "07:00", "location": "Site", "facilitador": "Ana", "activities_notes": "Rails today",
                           "s1": _S1, "s3": _S3, "near_miss": "NO", "near_miss_desc": "", "general_notes": "", "creado_por": "ana", "gestor": True,
                           "attendees": [{"name": "Ana", "initial": "AN", "sig": _PNG, "usuario": "ana"}]}, **k))


def files():
    limpia_caches()
    return [(d["Name"], d["DriveID"]) for d in P.list_documents("PRJ-0001")]


def fila(titulo):
    return L[LA].h[titulo].dicts()[0]


def sin_drive(**k):
    """Una charla de las 7:00 con Drive caído; al acabar, Drive ya ha vuelto."""
    mundo(**k)
    hoja(PS.SHEET, PS.HEADERS)
    DRIVE["vivo"] = False
    r = charla()
    DRIVE["vivo"] = True
    return r


_r = sin_drive(rol="field", quien="ana")
chk("(emitido con Drive caído: registrado, sin documento)", _r["ok"] and not _r["drive_id"] and fila(PS.SHEET)["DriveID"] == "" and files() == [], _r["error"])
DRIVE["vivo"] = False
_a = PS.archivar(_r["id"], "empA", "ana", pdf=_r["pdf"])
DRIVE["vivo"] = True
chk("…sin Drive todavía, archivarlo lo dice", not _a["ok"] and "Drive is not connected" in _a["error"], _a)
_a = PS.archivar(_r["id"], "empA", "ana", pdf=_r["pdf"])
chk("⚠️ CAM-04 · «File it again»: el ORIGINAL, en Files y en su fila", _a["ok"] and not _a["rehecho"] and DRIVE["a"][_a["drive_id"]][1] == _r["pdf"] and fila(PS.SHEET)["DriveID"] == _a["drive_id"] and files() == [(_r["filename"], _a["drive_id"])], (_a, files()))
_n = DRIVE["n"]
chk("…y otra vez no lo repite", PS.archivar(_r["id"], "empA", "ana", pdf=_r["pdf"])["ok"] and DRIVE["n"] == _n)

_r = sin_drive()
_f = PS.firmar(_r["id"], "empA", "Bob", "BO", _PNG, "bob")
_fs = files()
_t = pdf(DRIVE["a"][_fs[0][1]][1]) if _fs else ""
chk("⚠️ CAM-04 · firma alguien después: en Files queda el documento ENTERO (rehecho, y lo dice) con su hoja detrás; quedaba solo la hoja, con el nombre del original",
    _f["ok"] and _f["archivado"] and _f.get("rehecho") and len(_fs) == 1 and "Daily Pre-Start" in _t and "Rails today" in _t and "rebuilt from the record" in _t and "Ana" in _t and "signed" in _t and "Bob" in _t, (_f, _fs, _t[:400]))
_f2 = PS.firmar(_r["id"], "empA", "Cy", "CY", _PNG, "")
_t = pdf(DRIVE["a"][files()[0][1]][1])
chk("…y la siguiente va sobre ese, sin rehacer nada", _f2["ok"] and not _f2.get("rehecho") and "Cy" in _t and "Bob" in _t, _f2)

_RES = {k: {"res": FC.PASA, "nota": ""} for k, _x in FC.CHECKS}
mundo()
hoja(FC.SHEET, FC.HEADERS)
DRIVE["vivo"] = False
_r = FC.submit({"grupo": "empA", "proyecto_id": "PRJ-0001", "proyecto_nombre": "Torre de A", "fecha": HOY, "resultados": _RES, "nombre": "Ana", "iniciales": "AN", "usuario": "ana", "firma": _PNG, "gestor": True})
DRIVE["vivo"] = True
_f = FC.firmar(_r["id"], "empA", "Bob", "BO", _PNG, "bob")
_fs = files()
_t = pdf(DRIVE["a"][_fs[0][1]][1]) if _fs else ""
chk("⚠️ …el false car, igual (sin PDF no se archivaba NUNCA ninguna firma)", _r["ok"] and _f["ok"] and _f["archivado"] and _f.get("rehecho") and "False Car" in _t and "rebuilt from the record" in _t and "Bob" in _t and fila(FC.SHEET)["DriveID"] == _fs[0][1], (_r["error"], _f, _t[:300]))
mundo()
hoja(FC.SHEET, FC.HEADERS, {"ID": "FC-0001", "ProjectID": "PRJ-0001", "Group": "empA", "Date": HOY.isoformat(), "Time": "7:00", "ResultsJSON": json.dumps(_RES), "Signers": json.dumps([{"name": "Ana", "initial": "AN", "firmado": True}]), "File": "f.pdf"})
_a = FC.archivar("FC-0001", "empA", "ofia")
chk("…y la oficina lo puede rehacer sin que firme nadie", _a["ok"] and _a["rehecho"] and files() == [("f.pdf", _a["drive_id"])], (_a, files()))

_GH = '''
import streamlit as st
from core import prestart_ui as PSU, flash
flash.mostrar()
ss = st.session_state
if ss["que"] == "hist":
    PSU._historial("PRJ-0001")
else:
    PSU._resultado(ss["r"], "empA")
'''


def pinta(que, rol="administrator", **ss_):
    a = AppTest.from_string(_GH, default_timeout=120)
    a.session_state["auth"], a.session_state["que"] = dict(_AUTH, rol=rol), que
    for k, v in ss_.items():
        a.session_state[k] = v
    return a.run()


_r = sin_drive()
at = pinta("hist", "field")
chk("⚠️ en el historial se ve que no tiene PDF; el campo no lo rehace", "No PDF filed for this record" in textos(at) and "Tell the office" in textos(at) and not [b for b in at.button if str(b.key).startswith("archivar_")], textos(at)[-400:])
at = pinta("hist")
next(b for b in at.button if str(b.key).startswith("archivar_ps_h_")).click().run()
chk("⚠️ …y la oficina lo rehace desde ahí, diciéndolo", len(files()) == 1 and "rebuilt from the record" in textos(at) and "No PDF filed" not in textos(at), (files(), textos(at)[:400]))
_r = sin_drive(rol="field", quien="ana")
at = pinta("res", "field", r=dict(_r))
next(b for b in at.button if str(b.key).startswith("archivar_ps_")).click().run()
chk("⚠️ …y quien la hizo, con el original que aún tiene en pantalla", files() and DRIVE["a"][files()[0][1]][1] == _r["pdf"] and "Filed in the project documents" in textos(at), (files(), textos(at)[:300]))

_pd = TC.proyectos_por_usuario_dia
TC.proyectos_por_usuario_dia = lambda g, d: {HOY: {"ana": [{"pid": "PRJ-0001"}]}, AYER: {"bob": [{"pid": "PRJ-0001"}]}}.get(d, {})
try:
    _c = {q: [a["usuario"] for a in PSU._cuadrilla({"FieldAssigned": "ana"}, "PRJ-0001", "empA", *x) if a["ficho"]] for q, x in (("hoy", ()), ("ayer", (AYER,)))}
    _q = [a["usuario"] for a in PSU._cuadrilla({"FieldAssigned": ""}, "PRJ-0001", "empA", AYER)]
finally:
    TC.proyectos_por_usuario_dia = _pd
chk("⚠️ CAM-06 · los asistentes de un día pasado son los que ficharon ESE día (salían los de hoy, y a los de aquel día ni se les ofrecía)", _c == {"hoy": ["ana"], "ayer": ["bob"]} and _q == ["bob"], (_c, _q))
_pu = fuente("core/prestart_ui.py")
chk("…y la pantalla le pasa el día elegido, con su propia lista de firmas", "_cuadrilla(prj, pid, pgrupo, f_fecha)" in _pu and 'kp if f_fecha == hoy else f"{kp}_{f_fecha.isoformat()}"' in _pu and "clocked in here that day" in _pu)

# ═══════════════════ C · borrar una obra ═══════════════════
print("\n== C · DAT-09 PRB-08/09 · borrar una obra ==")
_HIJAS = (P.ACTIVITIES_SHEET, SP.SHEET, DL.SHEET, TA.SHEET, FC.SHEET)


def obra_llena():
    mundo(dict(ID="PRJ-0002", Name="Otra"), dict(ID="JOB-0001", Name="Scaffold", ParentID="PRJ-0001", Type="Scaffolding"))

    def mix(cab, k):
        return [{**{c: "" for c in cab}, "ID": "x%d" % i, "ProjectID": "PRJ-0002" if i % 5 == 4 else "PRJ-0001", "Group": "empA"} for i in range(k)]
    for h, cab, k in ((P.ACTIVITIES_SHEET, P.ACTIVITIES_HEADERS, 14), (SP.SHEET, SP.HEADERS, 144), (DL.SHEET, DL.HEADERS, 10), (TA.SHEET, TA.HEADERS, 5), (FC.SHEET, FC.HEADERS, 5)):
        hoja(h, cab, *mix(cab, k))
    hoja(OR.SHEET, OR.HEADERS, {"ID": "ORD-1", "ProjectID": "PRJ-0001", "Group": "empA", "Total": "5000"})
    hoja(R.ROSTER_SHEET, R.ROSTER_HEADERS, {"ID": "ROS-1", "Group": "empA", "Week": R.lunes_de(HOY).isoformat(), "User": "ana",
                                            "DataJSON": json.dumps({"lun": {"items": [{"a": "PRJ-0001"}], "nota": ""}, "mar": {"items": [{"a": "PRJ-0002"}], "nota": ""}})})
    hoja(AD.SHEET, AD.HEADERS)


obra_llena()
_d = P.datos_asociados("PRJ-0001")
chk("⚠️ PRB-08 · antes de borrar se cuenta también lo que se callaba: órdenes, trabajos, partes, tareas y días del tablero", tuple(_d.get(k) for k in ("Purchase orders", "Jobs", "Daily logs", "To-do tasks", "Days on the board", "False car checks")) == (1, 1, 8, 4, 1, 4), _d)
chk("…y qué se borra con ella y qué no", set(P.SE_BORRAN) >= {"Activities", "False car checks", "Daily logs", "To-do tasks", "Days on the board"} and not {"Purchase orders", "Jobs", "Invoices", "Expenses", "Time entries"} & set(P.SE_BORRAN))
MUNDO.escrito.clear()
_ok, _m = P.delete_project("PRJ-0001")
_bo = [x for x in MUNDO.escrito if x[1] == "delete"]
_q = {k: (len(L[LA].h[k].filas), {r.get("ProjectID") for r in L[LA].h[k].dicts()}) for k in _HIJAS}
chk("⚠️ DAT-09 · una llamada por hoja (eran 159), y solo lo suyo", _ok and len(_bo) == 6 and all(v[1] == {"PRJ-0002"} for v in _q.values()) and [v[0] for v in _q.values()] == [2, 28, 2, 1, 1], (_m, _bo, _q))
chk("⚠️ …la fila de la obra, la última", _bo and _bo[-1][0] == "Projects" and [d["ID"] for d in L[LA].h["Projects"].dicts()] == ["PRJ-0002", "JOB-0001"], _bo)
_ro = json.loads(L[LA].h[R.ROSTER_SHEET].dicts()[0]["DataJSON"])
chk("…y sus días del tablero, fuera (salían como «?»); los de otra obra, no", R._norm_cell(_ro.get("lun"))["asigs"] == [] and R._norm_cell(_ro.get("mar"))["asigs"] == ["PRJ-0002"], _ro)
_au = L[LA].h[AD.SHEET].dicts()
chk("⚠️ …y queda apuntado quién y cuándo", len(_au) == 1 and "PRJ-0001" in str(_au[0]) and "Torre de A" in str(_au[0]) and "ofia" in str(_au[0]), _au)
for _h in (OR.SHEET, R.ROSTER_SHEET, AD.SHEET) + _HIJAS:
    L[LA].h[_h].filas = []
L[LA].h["Projects"].filas = [[("PRJ-0007" if c == "PRJ-0001" else c) for c in f] for f in L[LA].h["Projects"].filas if f[0] == "JOB-0001"]
limpia_caches()
_ok, _id = P.create_project("empA", "Obra nueva")
chk("⚠️ PRB-09 · el ID de una obra borrada no se vuelve a dar aunque solo la nombre un trabajo suyo (la nueva heredaba el andamio y sus $1,000)", _ok and _id == "PRJ-0008", _id)
for _cae in (SP.SHEET, TA.SHEET, "Projects"):
    obra_llena()
    MUNDO.no_escribe = {_cae}
    _ok, _m = P.delete_project("PRJ-0001")
    _sigue = "PRJ-0001" in [d["ID"] for d in L[LA].h["Projects"].dicts()]
    MUNDO.sano()
    limpia_caches()
    _ok2, _m2 = P.delete_project("PRJ-0001")
    chk("⚠️ PRB-08 · si Google corta en «%s»: se dice, la obra sigue ahí y el segundo intento la termina" % _cae, not _ok and "NOT deleted" in _m and _sigue and _ok2
        and not [1 for k in _HIJAS for r in L[LA].h[k].dicts() if r["ProjectID"] == "PRJ-0001"], (_ok, _m, _sigue, _ok2, _m2))
_pj = fuente("core/projects_ui.py")
chk("la pantalla separa lo que se borra de lo que queda sin obra, y dice lo que está abierto", "It will be deleted with it:" in _pj and "k not in P.SE_BORRAN" in _pj and "_ab = lista_abierta(pid, grupo, prj)" in _pj and "its false car checks and its days on the board" in _pj)

# ═══════════════════ D · el expediente ═══════════════════
print("\n== D · PRB-05/06 · el expediente ==")


def ctx_de(creds, req=(), ps=()):
    return {"trabajaron": {"ana": "2026-12-10"}, "credenciales": {"ana": creds}, "certs_req": list(req), "nombres": {"ana": "Ana"}, "prestarts": list(ps)}


_WH, _WC, _FA = ("Working at Heights", "2026-06-01"), ("White card", ""), ("First Aid", "2027-01-01")
_e = H._ev_installer_certs(ctx_de([_WH, _WC]))
chk("⚠️ PRB-06 · con Working at Heights vencido y una White card que no caduca, no es «valid certificate»", _e[0] == H.PARCIAL and "Ana (Working at Heights 01/06/2026)" in _e[1], _e)
chk("…ni con un First Aid vigente", H._ev_installer_certs(ctx_de([_WH, _FA]))[0] == H.PARCIAL)
chk("…renovado, sí", H._ev_installer_certs(ctx_de([_WH, ("Working at Heights", "2028-06-01"), _WC])) == (H.OK, "1 worker with a valid certificate"))
_e = [H._ev_installer_certs(ctx_de(c, ["Working at Heights"])) for c in ([_WC], [_WH, _WC], [("Working at Heights", ""), ("Forklift", "2020-01-01")])]
chk("⚠️ …con lo que EXIGE la obra: lo que falta, lo vencido, y lo demás no cuenta", _e[0][0] == H.PARCIAL and "required here and not on file: Ana (Working at Heights)" in _e[0][1] and _e[1][0] == H.PARCIAL and _e[2][0] == H.OK, _e)
_i = [m["texto"] for m in H.incoherencias(ctx_de([_WH, _FA], ps=[{"Date": "2026-12-10", "Attendees": ["ana"]}])) if m["tipo"] == "cert_vencido"]
chk("⚠️ …y el aviso de «firmó con el ticket vencido» sale aunque tenga otro vigente, con su tipo", _i == ["Ana signed the pre-start of 10/12/2026, but their Working at Heights certificate expired on 01/06/2026"], _i)
_v = [H._ev_installer_certs(ctx_de(x)) for x in (["2020-01-01", "2028-01-01"], ["2020-01-01"])]
chk("(las fechas sueltas, sin tipo, igual que antes)", _v[0][0] == H.OK and _v[1] == (H.PARCIAL, "expired before their last day: Ana"), _v)

mundo()
P.update_project("PRJ-0001", {"MatrixJSON": json.dumps([[1]]), "ParamsJSON": json.dumps({"BS": 1})})
_d3 = [(HOY - timedelta(days=i)).isoformat() for i in range(3)]
hoja(PS.SHEET, PS.HEADERS, *[{"ID": "PS-%d" % i, "ProjectID": "PRJ-0001", "Group": "empA", "Date": x, "Attendees": "[]", "DriveID": {0: "D1", 1: "", 2: "D99"}[i]} for i, x in enumerate(_d3)])


def doc(i, tipo, nom):
    return {"ID": "DOC-%d" % i, "ProjectID": "PRJ-0001", "Name": nom, "Type": tipo, "DriveID": "D%d" % i, "Date": HOY.isoformat(), "HandoverItem": ""}


hoja(P.DOCUMENTS_SHEET, P.DOCUMENTS_HEADERS, doc(1, "prestart", "PreStart.pdf"), doc(2, "calculo", "Plumb.pdf"), doc(3, "calculo", "Rails.pdf"), doc(4, "certificados", "Electrical certificate.pdf"), doc(5, "foto", "a.jpg"), doc(6, "foto", "b.jpg"))
hoja(TR.SHEET, TR.HEADERS, {"ID": "CAL-1", "ProjectID": "PRJ-0001", "Group": "empA", "Tool": "plomada", "DriveID": "D2"}, {"ID": "CAL-2", "ProjectID": "PRJ-0001", "Group": "empA", "Tool": "rieles", "DriveID": "D3"})
hoja(CR.SHEET, CR.HEADERS, {"ID": "C1", "Group": "empA", "User": "ana", "Type": "White card", "DriveID": "D7", "File": "w.pdf"}, {"ID": "C2", "Group": "empA", "User": "ana", "Type": "Forklift"})
DRIVE["a"] = {"D%d" % i: ("x", b"%PDF") for i in range(1, 8)}
_ctx = HU.contexto("PRJ-0001", "empA", P.get_project("PRJ-0001"), estricto=True)
_es = {f["clave"]: (f["estado"], f["detalle"]) for f in H.estado(_ctx)}
chk("⚠️ PRB-05 · «3 pre-starts on file» con uno dentro: ahora dice cuántos no tienen su PDF (ni el que se borró de Files)", _es["risk"][0] == H.PARCIAL and "3 pre-starts on file, 2 with no PDF filed" in _es["risk"][1], _es["risk"])
chk("⚠️ …con un cálculo de Plumb line guardado, hay verificación de plomada", _es["as_built"][0] == H.OK, _es["as_built"])
_p = HP.paquete_obra("PRJ-0001", "empA", P.get_project("PRJ-0001"), preparado="Ofi A")
_z = zipfile.ZipFile(io.BytesIO(_p["zip"]))
_no = _z.namelist()
chk("⚠️ …los cálculos van: el de Plumb line en (f) y los demás en (a)", any(x.startswith("f ") and x.endswith("Plumb.pdf") for x in _no) and any(x.startswith("a ") and x.endswith("Rails.pdf") for x in _no), _no)
_ix = pdf(_z.read(next(x for x in _no if "Index" in x)))
chk("⚠️ …y lo de Files que no va, dicho en el índice y en la pantalla", _p.get("resto") == ["Electrical certificate.pdf", "2 site photo(s)"] and "not in the package" in _ix and "Electrical certificate.pdf" in _ix and 'p["resto"]' in fuente("core/handover_ui.py"), (_p.get("resto"), _ix[-600:]))
_nl = HP.nota_credenciales({"ana": ""}, CR.list_group("empA"), {"ana": "Ana"})
chk("…y de quien tiene un certificado con archivo, los que no lo tienen", "Recorded with no file: Ana (Forklift)" in _nl, _nl)
_h0 = HP.huella_obra("PRJ-0001", "empA")
L[LA].h[P.DOCUMENTS_SHEET].filas.append([str(doc(8, "certificados", "Otro.pdf").get(c, "")) for c in P.DOCUMENTS_HEADERS])
limpia_caches()
chk("…y un archivo nuevo en Files caduca lo ya preparado", HP.huella_obra("PRJ-0001", "empA") != _h0)
_ac = [{"Name": "x", "Order": o, "Progress": 0} for o in ("2", "1a", "")]
chk("PRB-16 · un «1a» tecleado en el orden no impide sacar el índice", b"%PDF" in HP.indice_obra({"ID": "P"}, H.estado(_ctx), H.resumen(H.estado(_ctx)), [], _ac, {}, [], "E", "Q", "f")[:8])

# ═══════════════════ E · lo demás ═══════════════════
print("\n== E · CAM-12/14 PRA-07 PRB-04/14/17 XER-09 ==")
_tx = DLU._tarea_de({"pruebas": ["The landing door on level 7 still needs its " + "very " * 40 + "long adjustment"]})
chk("⚠️ CAM-12 · una frase larga cabe con su fecha detrás (se rechazaba siempre)", _tx.endswith("…") and len(_tx + " (from the log of 22/12/2026)") <= TA.MAX_TEXTO and len(_tx) > 150, len(_tx))
_GT = '''
import streamlit as st
from core import daily_log_ui as DLU, tareas as TA
TA.pendientes = lambda pid: [{"Text": x} for x in st.session_state["lista"]]
DLU._boton_tarea({"pruebas": ["Bolts"]}, ("LOG-1", "PRJ-0001"), "k")
'''


def hay_boton(*lista):
    a = AppTest.from_string(_GT, default_timeout=60)
    a.session_state["lista"] = list(lista)
    return bool(a.run().button)


chk("⚠️ …«Bolts» no consta porque haya «Bolts for the pit ladder»", hay_boton("Bolts for the pit ladder (from the log of 22/12/2026)") and not hay_boton("bolts (from the log of 22/12/2026)") and not hay_boton("Bolts"))
_dlu = fuente("core/daily_log_ui.py")
chk("⚠️ CAM-14 · el texto del parte se pinta tal cual («$50 … $20» salía como fórmula)", 'st.markdown(literal_md(str(r.get("Text", ""))).replace("\\n", "  \\n"))' in _dlu and '"“%s”" % y ' not in _dlu)
chk("⚠️ PRA-07 · las dos subidas del plano miran si se GUARDÓ", _pj.count("plan_data.guardar(") == 4 and not re.search(r"^\s+plan_data\.guardar\(", _pj, re.M) and "its data could NOT be saved" in _pj)

_sig = [p for p in inspect.signature(PU.render_field_projects).parameters if p in ("usuario", "grupo", "nombre")]
_llama = "from core import projects_ui as PU\nPU.render_field_projects(%s)" % ", ".join("%s=%r" % (p, {"usuario": "ana", "grupo": "empA", "nombre": "Ana"}[p]) for p in _sig)
_os, _abre = TC.open_sessions, {}
for _q, _ses in (("con ID", {"proyecto_id": "PRJ-0003", "proyecto": "Tower"}), ("sin ID", {"proyecto": "Tower"})):
    mundo(dict(ID="PRJ-0002", Name="Tower (East)"), dict(ID="PRJ-0003", Name="Tower"), rol="field", quien="ana")
    TC.open_sessions = lambda *a, _s=_ses, **k: {TC.TIPO_PROYECTO: dict(_s, entrada=HOY.isoformat() + " 07:00:00")}
    a = AppTest.from_string(_llama, default_timeout=120)
    a.session_state["auth"] = {"usuario": "ana", "rol": "field", "grupo": "empA", "nombre": "Ana", "token": "t"}
    a.run()
    _abre[_q] = a.session_state["fieldproj_sel"] if "fieldproj_sel" in a.session_state else [e.value for e in a.exception]
TC.open_sessions = _os
chk("⚠️ PRB-04 · fichado en «Tower» se abre «Tower», no «Tower (East)»", _abre == {"con ID": "PRJ-0003", "sin ID": "PRJ-0003"}, _abre)
chk("PRB-14 · la oficina puede borrar una foto, con pregunta; el campo no", "puede_borrar=_oficina)" in _pj and "Delete this photo? It cannot be undone." in _pj and "if puede_borrar and did:\n" in _pj)
chk("PRB-17 · las listas del Resumen enseñan todas («Show all»), y las compras sin obra se dicen aunque no quede ninguna obra", _pj.count("in _primeras(") == 4 and "purchase(s) point to no project" in _pj)
chk("…y un peso 0 en el edificio es 0, no 1", '_num(p.get("WeightInGrouping"), 1.0)' in fuente("core/projects.py"))

_im = {x: LUI._es_imagen({"MimeType": m, "FileName": x}) for x, m in (("IMG_1.HEIC", "image/heic"), ("p.dwg", "image/vnd.dwg"), ("a.svg", "image/svg+xml"), ("a.jpg", "image/jpeg"), ("b.PNG", ""), ("c.jpg", "image/heic"))}
chk("⚠️ XER-09 · un HEIC, un .dwg o un .svg no se intentan pintar (rompían la ficha para todos)", _im == {"IMG_1.HEIC": False, "p.dwg": False, "a.svg": False, "a.jpg": True, "b.PNG": True, "c.jpg": False}, _im)
_GL = '''
import streamlit as st
from core import library_ui as LUI, library as LIB
LIB.get_item = lambda i: {"ID": "LIB-1", "Title": "Foto", "Section": "Rails", "Type": "photo", "DriveID": "D1", "FileName": "a.jpg", "MimeType": "image/jpeg", "Notes": ""}
LIB.paginas = lambda: {}
LUI._drive = lambda: object()
LUI._bajar = lambda d, dr: b"esto no es una imagen"
LUI._puede_subir = lambda: True
LUI._detalle("LIB-1")
'''
at = AppTest.from_string(_GL, default_timeout=60).run()
chk("⚠️ …y un archivo que no es lo que dice no corta la ficha: se puede descargar y QUITAR", not at.exception and "cannot be shown here" in textos(at) and [b for b in at.button if b.key == "lib_del"], textos(at)[-300:])
_rg, _hd, _mono, _tt = requests.get, DS._headers, DS.time.monotonic, [5000.0]


class _Resp:
    content = b"no es una imagen"

    def raise_for_status(self):
        pass


def _baja(*a, **k):
    DRIVE["bajadas"] += 1
    return _Resp()


DRIVE["bajadas"] = 0
requests.get, DS._headers, DS.time.monotonic = _baja, lambda: {}, lambda: _tt[0]
try:
    for _i in range(3):
        DS.miniaturas(["pdf1"])
    _uno = DRIVE["bajadas"]
    _tt[0] += DS._MINIATURA_REINTENTO_S + 1
    DS.miniaturas(["pdf1"])
finally:
    requests.get, DS._headers, DS.time.monotonic = _rg, _hd, _mono
chk("⚠️ XER-09 · una miniatura que falla no se vuelve a bajar en cada pasada (hasta 50 MB cada vez); al rato, se reintenta", (_uno, DRIVE["bajadas"]) == (1, 2), (_uno, DRIVE["bajadas"]))

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
for f in fallos:
    print("  · " + f)
sys.exit(1 if fallos else 0)
