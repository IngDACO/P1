# -*- coding: utf-8 -*-
"""v712 · El paquete del expediente de entrega (`core/handover_pack.py`), decidido por el usuario el 30/11: un ZIP con
el índice en PDF y una carpeta por requisito, por OBRA y por EDIFICIO (una agrupación: una carpeta por ascensor y un
índice conjunto), con las credenciales de quien trabajó dentro. Era «comes next» desde v506 (hallazgo E-06/ENT-01 de
los reportes de uso de Codex).

Nada sale a la red ni escribe: la descarga de Drive y las lecturas, sustituidas; el PDF se lee con pypdf.
"""
import io
import os
import sys
import zipfile

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
FALLOS = []


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if not cond:
        FALLOS.append(nombre)


def _sustituir(obj, **kw):
    viejo = {k: getattr(obj, k) for k in kw}
    for k, v in kw.items():
        setattr(obj, k, v)
    return lambda: [setattr(obj, k, v) for k, v in viejo.items()]


def _fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read().replace("\r\n", "\n")


from core import handover as H, handover_pack as HP                                # noqa: E402

print("== 1 · qué va en cada carpeta (sin red) ==")
_FILAS = [dict(it, estado=H.FALTA, detalle="x") for it in H.ITEMS]
_FILAS_FC = _FILAS + [dict(H.ITEM_FALSE_CAR, estado=H.PARCIAL, detalle="x")]
_DOCS = [{"Name": "O&M manual.pdf", "Type": "certificado", "HandoverItem": "om_manuals", "DriveID": "d1"},
         {"Name": "28112026 H.pdf", "Type": "prestart", "HandoverItem": "", "DriveID": "d2"},
         {"Name": "28112026 H.pdf", "Type": "prestart", "HandoverItem": "", "DriveID": "d3"},
         {"Name": "22112026 False Car H.pdf", "Type": "falsecar", "HandoverItem": "", "DriveID": "d4"},
         {"Name": "client_report.pdf", "Type": "informe_cliente", "HandoverItem": "", "DriveID": "d5"},
         {"Name": "survey_matrix.csv", "Type": "matriz_survey", "HandoverItem": "", "DriveID": "d6"},
         {"Name": "foto.jpg", "Type": "foto", "HandoverItem": "", "DriveID": "d7"},
         {"Name": "sin drive.pdf", "Type": "certificado", "HandoverItem": "wiring", "DriveID": ""}]
_CREDS = [{"User": "ana", "Type": "White Card", "ExpiryDate": "2027-03-05", "DriveID": "c1", "File": "ana wc.jpg"},
          {"User": "bob", "Type": "White Card", "ExpiryDate": "2027-01-01", "DriveID": "c2", "File": "bob.pdf"},
          {"User": "ana", "Type": "Working at Heights", "ExpiryDate": "", "DriveID": "", "File": ""}]
_f = HP.ficheros_de(_FILAS, _DOCS, _CREDS, {"ana": "2026-11-28"}, {"ana": "Ana Pérez"})
_n = {k: [x["nombre"] for x in v] for k, v in _f.items()}
chk("un adjunto contra un requisito, a ese requisito", _n.get("om_manuals") == ["O&M manual.pdf"], _n)
chk("los Pre-Start, al de riesgos (j), y uno repetido sale con « (2)»",
    _n.get("risk") == ["28112026 H.pdf", "28112026 H (2).pdf"], _n.get("risk"))
chk("el informe del cliente (a) y la matriz (f)", _n.get("check_sheets") == ["client_report.pdf"]
    and _n.get("as_built") == ["survey_matrix.csv"], _n)
chk("sin false car en la obra, sus checklists no tienen carpeta", "false_car" not in _f, _n)
chk("una foto no es de ningún requisito; un adjunto sin archivo en Drive, tampoco",
    "d7" not in str(_f) and "wiring" not in _f)
chk("las credenciales SOLO de quien trabajó, con nombre, tipo, vencimiento DD-MM-YYYY y su extensión",
    _n.get("installer_certs") == ["Ana Pérez - White Card - exp 05-03-2027.jpg"], _n.get("installer_certs"))
_n2 = {k: [x["nombre"] for x in v] for k, v in HP.ficheros_de(_FILAS_FC, _DOCS, [], {}).items()}
chk("con false car, sus checklists a «FC»", _n2.get("false_car") == ["22112026 False Car H.pdf"], _n2)
chk("seguro(): fuera lo que no vale en un nombre", HP.seguro('a/b:c*d?"e<f>|g') == "a b c d e f g", HP.seguro('a/b:c*d?"e<f>|g'))

print("\n== 2 · el ZIP y el índice de una obra ==")
from core import handover_ui as HU, projects as P, credentials as CR, clock, contable          # noqa: E402
from datetime import date                                                                    # noqa: E402
_CTX = {"params": {}, "matrix": [], "plumb_ok": False,
        "acts": [{"Order": "1", "Name": "Set Up", "Progress": "100", "ActualStartDate": "2026-11-20",
                  "ActualEndDate": "2026-11-24"}],
        "prestarts": [], "sin_prestart": [], "false_car": False, "checks_fc": [], "sin_falsecar": [],
        "trabajaron": {"ana": "2026-11-28"}, "dias_fichados": {}, "credenciales": {}, "docs": {"om_manuals": "O&M manual.pdf"},
        "asignados": ["ana"], "nombres": {"ana": "Ana Pérez"}}
_PRJ = {"ID": "PRJ-9", "Name": "Torre QA — Lift 1", "Client": "Cliente QA", "Location": "1 Test St", "NS": "6",
        "Status": "In progress", "StartDate": "2026-11-20", "EndDateEst": "2027-01-10"}
_bajados = []


def _bajar(fid):
    _bajados.append(fid)
    if fid == "d3":
        raise RuntimeError("Drive caído")
    return b"%PDF-1.4 " + fid.encode()


_r = [_sustituir(HU, contexto=lambda pid, g, prj, **k: dict(_CTX)),
      _sustituir(P, list_documents=lambda pid: list(_DOCS), get_project=lambda pid: dict(_PRJ)),
      _sustituir(CR, is_configured=lambda: True, list_group=lambda g: list(_CREDS)),
      _sustituir(clock, today=lambda *a, **k: date(2026, 11, 30)),
      _sustituir(contable, identidad=lambda g: {"legal": "QA Lifts Pty Ltd"})]
try:
    R = HP.paquete_obra("PRJ-9", "G", dict(_PRJ), preparado="Bobo", bajar=_bajar)
    z = zipfile.ZipFile(io.BytesIO(R["zip"]))
    nombres = z.namelist()
    chk("nombre del ZIP «Handover PRJ-9 2026-11-30.zip»", R["nombre"] == "Handover PRJ-9 2026-11-30.zip", R["nombre"])
    chk("el índice dentro, «00 Index PRJ-9.pdf»", "00 Index PRJ-9.pdf" in nombres, nombres)
    chk("cada documento en la carpeta de su requisito («letra nombre/»)",
        "b Operation and Maintenance manuals/O&M manual.pdf" in nombres
        and "j Hazard and risk assessment/28112026 H.pdf" in nombres
        and "l Installer's statutory certificates/Ana Pérez - White Card - exp 05-03-2027.jpg" in nombres, nombres)
    chk("lo que no se pudo bajar queda FUERA y contado (no rompe el paquete)",
        R["fuera"] == ["28112026 H (2).pdf"] and "j Hazard and risk assessment/28112026 H (2).pdf" not in nombres,
        R["fuera"])
    chk("lo que falta no lleva carpeta (p. ej. «m Safe-to-Operate…»)", not [n for n in nombres if n.startswith("m ")])
    from pypdf import PdfReader                                                    # noqa: E402
    txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(z.read("00 Index PRJ-9.pdf"))).pages)
    chk("el índice: cabecera con la obra, la empresa y quién lo preparó",
        "Handover file" in txt and "Torre QA" in txt and "QA Lifts Pty Ltd" in txt and "Prepared 30/11/2026 by Bobo" in txt,
        txt[:300])
    _ia, _ib, _im = txt.find("Project specification"), txt.find("Operation and Maintenance"), txt.find("Safe-to-Operate")
    _ic = txt.find("Commissioning records")
    # ⚠️ b ANTES que c: con el orden interno (a, c, f, j, l, b, d…) también sale a < b < m (lo cazó la batería)
    chk("los requisitos, por letra (a, b, c… m)", 0 <= _ia < _ib < _ic and _ib < _im, (_ia, _ib, _ic, _im))
    chk("…con lo que va en el paquete («O&M manual.pdf») y lo que quedó fuera («Not included»)",
        "O&M manual.pdf" in txt and "Not included" in txt and "28112026 H (2).pdf" in txt)
    chk("…las fechas reales de las actividades (requisito c)",
        "Commissioning records" in txt and "20/11/2026" in txt and "24/11/2026" in txt)
    chk("…y al pie, que NO es un certificado", "not a compliance certificate" in txt)
finally:
    for _x in _r:
        _x()

print("\n== 3 · el paquete del edificio ==")
_PS = [dict(_PRJ, ID="PRJ-1", Name="Torre — Lift 1"), dict(_PRJ, ID="PRJ-2", Name="Torre — Lift 2")]
_r = [_sustituir(HU, contexto=lambda pid, g, prj, **k: dict(_CTX)),
      _sustituir(P, list_documents=lambda pid: [x for x in _DOCS if pid == "PRJ-1" and x["DriveID"] == "d1"]),
      _sustituir(CR, is_configured=lambda: False),
      _sustituir(clock, today=lambda *a, **k: date(2026, 11, 30)),
      _sustituir(contable, identidad=lambda g: {"legal": "QA Lifts Pty Ltd"})]
try:
    R2 = HP.paquete_agrupacion({"ID": "AGR-9", "Name": "Torre QA"}, "G", preparado="Bobo", bajar=_bajar, proys=_PS)
    n2 = zipfile.ZipFile(io.BytesIO(R2["zip"])).namelist()
    chk("una carpeta por ascensor, cada una con su índice",
        "PRJ-1 Torre — Lift 1/00 Index PRJ-1.pdf" in n2 and "PRJ-2 Torre — Lift 2/00 Index PRJ-2.pdf" in n2, n2)
    chk("…sus documentos DENTRO de su carpeta (no se mezclan)",
        "PRJ-1 Torre — Lift 1/b Operation and Maintenance manuals/O&M manual.pdf" in n2
        and not [n for n in n2 if n.startswith("b ")], n2)
    chk("y el índice del edificio en la raíz", "00 Index Torre QA.pdf" in n2 and R2["nombre"] == "Handover Torre QA 2026-11-30.zip",
        (n2, R2["nombre"]))
    from pypdf import PdfReader                                                    # noqa: E402
    t2 = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(
        zipfile.ZipFile(io.BytesIO(R2["zip"])).read("00 Index Torre QA.pdf"))).pages)
    chk("el índice del edificio: cada ascensor con lo que le falta (letras) y el total",
        "Torre — Lift 1" in t2 and "Torre — Lift 2" in t2 and "Still missing" in t2 and "2 lifts" in t2, t2[:400])
    chk("…y la leyenda de las letras", "The items" in t2 and "a Project specification check sheets" in t2)
    # con este contexto, b (adjunto) y c (actividades cerradas) están; falta el resto, en orden
    chk("…las letras de lo que le falta a cada ascensor, por orden", t2.count("a d e f g h i j k l m") == 2, t2[:600])
finally:
    for _x in _r:
        _x()

print("\n== 4 · los botones ==")
from streamlit.testing.v1 import AppTest                                           # noqa: E402
_G = '''
import sys
sys.path.insert(0, r"C:\\Users\\diego\\P1\\survey_app")
import streamlit as st
from core import handover_ui as HU, handover_pack as HP
HU.contexto = lambda pid, g, prj, **k: {"acts": [], "trabajaron": {}, "docs": {}, "nombres": {}, "false_car": False}
HP.paquete_obra = lambda pid, g, prj=None, preparado="", bajar=None: {"zip": b"PK", "nombre": "Handover P1 2026-11-30.zip",
                                                                       "n": 3, "fuera": [], "res": {}}
st.session_state["auth"] = {"usuario": "u", "nombre": "Bobo", "rol": "administrator", "grupo": "G"}
HU.render("P1", "G", {"ID": "P1"}, editable=EDIT)
'''
_at = AppTest.from_string(_G.replace("EDIT", "True"), default_timeout=60).run()
chk("oficina: pinta sin errores", not _at.exception, [e.value for e in _at.exception][:2])
_b = [b for b in _at.button if b.key == "ho_paq_P1"]
chk("oficina: «Prepare the handover package» en el expediente", bool(_b), [b.key for b in _at.button])
if _b:
    _b[0].click().run()
    _dl = [e for e in _at.get("download_button")]
    chk("…al pulsarlo, el botón de descarga con el nombre del ZIP", bool(_dl) and "Handover P1 2026-11-30.zip" in str(_dl[0].proto),
        [str(e.proto)[:120] for e in _dl])
_at2 = AppTest.from_string(_G.replace("EDIT", "False"), default_timeout=60).run()
chk("sin edición (no oficina): ni el botón ni el paquete", not [b for b in _at2.button if b.key == "ho_paq_P1"])
HO_SRC, PU_SRC = _fuente("core/handover_ui.py"), _fuente("core/projects_ui.py")
# ⚠️ por AST, en la LLAMADA: el texto `on_click="ignore"` está también en un docstring (lo cazó la batería, trampa 2)
import ast                                                                         # noqa: E402
_dls = [n for n in ast.walk(ast.parse(HO_SRC)) if isinstance(n, ast.Call)
        and getattr(n.func, "attr", "") == "download_button"]
chk("la descarga no relanza la página (`on_click=\"ignore\"` en la llamada)",
    bool(_dls) and all(any(k.arg == "on_click" and getattr(k.value, "value", None) == "ignore" for k in c.keywords)
                       for c in _dls), len(_dls))
# (en el CÓDIGO pintado, no en el comentario que lo recuerda: trampa 2)
chk("ya no dice «… comes next» en pantalla", 't("Generating the full file' not in HO_SRC)
chk("el panel de la agrupación ofrece el paquete del edificio", "_HO.boton_paquete_agrupacion(ag, grupo, proys)" in PU_SRC)

print()
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
