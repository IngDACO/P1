# -*- coding: utf-8 -*-
"""v748 · D2 · Files con REVISIONES (validación de Codex del 13/12, C:\\CopeX\\reportes_codex\\validacion_2026-12-13.md;
D2a–D2d decididas el 14/12: «Como recomiendas»).

D2a · una revisión nueva pasa a ser la VIGENTE; las anteriores se guardan, plegadas, solo para la oficina.
D2b · «Make current» vuelve a poner una anterior como revisión NUEVA (C = copia de A) y no borra nada.
D2c · borrar quita SOLO la vigente y vuelve la anterior; con una sola, como siempre.
D2d · letras A, B, C…
Solo los tipos que se suben a mano (`REVISABLES`); fotos, Pre-Start, false car, cálculos y el plano, igual que antes.

1. Las columnas `DocID` y `Rev`, AL FINAL (las de antes, en su sitio).
2. Las letras.
3. Agrupar: una fila sin `DocID` es un documento ella sola (y la A); la vigente, la de letra más alta.
4. Escribir con las funciones REALES sobre una hoja falsa (add_revision, make_current, delete con `rev`).
5. Quien lee la lista para fuera (asistente, expediente) ve solo la vigente.
6. La oficina en Files (AppTest, el módulo REAL y las funciones REALES del modelo sobre la hoja falsa).
7. El campo en Files: solo la vigente, y solo si es de lo suyo.
8. La caja de subir: pasos numerados, «Save to the project» en azul y la pista de «Add revision».
"""
import ast
import datetime
import io
import os
import sys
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
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:600]) if det != "" else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "jefa", "nombre": "Jefa", "rol": "administrator", "grupo": "cliente1"}
from core import projects as P                                    # noqa: E402
from core import clock                                            # noqa: E402

# ══════════════════════════════════════════════════════════════════════════════
sec("1. Las columnas: DocID y Rev AL FINAL (v363), las de antes en su sitio")
chk("las 7 de antes, iguales y en su orden",
    P.DOCUMENTS_HEADERS[:7] == ["ProjectID", "Name", "Type", "DriveID", "UploadedBy", "Date", "HandoverItem"],
    P.DOCUMENTS_HEADERS)
chk("…y detrás, `DocID` y `Rev`", P.DOCUMENTS_HEADERS[7:] == ["DocID", "Rev"], P.DOCUMENTS_HEADERS)
chk("los tipos con revisiones: los que se suben a mano, sin la foto",
    P.REVISABLES == ("informe_cliente", "informe_admin", "matriz_survey", "certificado", "otro"), P.REVISABLES)

# ══════════════════════════════════════════════════════════════════════════════
sec("2. Las letras (D2d)")
chk("vacía → A (una fila de antes de v748)", P.rev_de({}) == "A" and P.rev_de({"Rev": ""}) == "A")
chk("«b» → B, «Z» → 26, «AA» → 27", P.rev_de({"Rev": "b"}) == "B" and P.rev_num("Z") == 26 and P.rev_num("AA") == 27)
chk("una letra rara cuenta como A (no revienta)", P.rev_num("3") == 1 and P.rev_num("á") == 1)
chk("la siguiente: A → B, Z → AA", P.rev_siguiente("A") == "B" and P.rev_siguiente("Z") == "AA"
    and P.rev_siguiente("") == "B")

# ══════════════════════════════════════════════════════════════════════════════
sec("3. Agrupar en documentos")


def fila(nombre, tipo, did, fecha, docid="", rev="", por="ana", pid="P1", item=""):
    return {"ProjectID": pid, "Name": nombre, "Type": tipo, "DriveID": did, "UploadedBy": por, "Date": fecha,
            "HandoverItem": item, "DocID": docid, "Rev": rev}


F = [fila("informe v1.pdf", "informe_admin", "D1", "2026-12-01 09:00:00"),
     fila("plano.pdf", "plano", "D4", "2026-11-20 08:00:00"),
     fila("informe v2.pdf", "informe_admin", "D2", "2026-12-05 10:00:00", "D1", "B"),
     fila("informe v1.pdf", "informe_admin", "D1", "2026-12-08 11:00:00", "D1", "C", por="jefa"),
     fila("foto.jpg", "foto", "D9", "2026-12-02 07:00:00"),
     fila("otra.pdf", "otro", "D9", "2026-12-03 07:00:00")]
_D = P.documentos("P1", F)
chk("4 documentos en el orden de la hoja (la fila de antes se junta con sus revisiones; las otras, solas)",
    [d["id"] for d in _D] == ["D1", "D4", "D9", "D9"] and [len(d["revs"]) for d in _D] == [3, 1, 1, 1],
    [(d["id"], len(d["revs"])) for d in _D])
chk("la vigente del informe es la C (la copia de A), las anteriores B y A, de la más nueva a la más vieja",
    P.rev_de(_D[0]["actual"]) == "C" and [P.rev_de(r) for r in _D[0]["anteriores"]] == ["B", "A"]
    and [P.rev_de(r) for r in _D[0]["revs"]] == ["A", "B", "C"])
chk("⚠️ dos filas de antes con el MISMO archivo y sin `DocID` NO se juntan (nadie las nombró)",
    _D[2]["actual"]["Name"] == "foto.jpg" and _D[3]["actual"]["Name"] == "otra.pdf")
chk("`documentos_vigentes` = la vigente de cada uno (P.list_documents sustituido)",
    (lambda _o: (setattr(P, "list_documents", lambda pid: [r for r in F if r["ProjectID"] == pid]),
                 [r["Name"] + "/" + P.rev_de(r) for r in P.documentos_vigentes("P1")],
                 setattr(P, "list_documents", _o))[1])(P.list_documents)
    == ["informe v1.pdf/C", "plano.pdf/A", "foto.jpg/A", "otra.pdf/A"])
chk("un documento de una sola fila sigue siendo el de antes (sin letra en la hoja = A)",
    P.documentos("P1", [F[1]])[0]["anteriores"] == [] and P.rev_de(P.documentos("P1", [F[1]])[0]["actual"]) == "A")

# ══════════════════════════════════════════════════════════════════════════════
sec("4. Escribir: las funciones REALES sobre una hoja falsa")
_ws_real, _inv_real, _now_real = P._documents_ws, P._invalidate, clock.now
ABIERTAS = []


class Hoja:
    def __init__(self, filas, cae=False):
        self.filas, self.cae, self.log = filas, cae, []

    def get_all_records(self, **k):
        return [dict(r) for r in self.filas]

    def append_row(self, f, **k):
        if self.cae:
            raise RuntimeError("APIError 503 de prueba")
        self.log.append(("append", list(f), k.get("value_input_option")))
        self.filas.append(dict(zip(P.DOCUMENTS_HEADERS, f)))

    def delete_rows(self, i):
        self.log.append(("delete", i))
        del self.filas[i - 2]


H = Hoja([dict(fila("informe v1.pdf", "informe_admin", "D1", "2026-12-01 09:00:00", item="HI-3")),
          dict(fila("plano.pdf", "plano", "D4", "2026-11-20 08:00:00")),
          dict(fila("ajena.pdf", "otro", "DX", "2026-11-20 08:00:00", pid="P2"))])


def _abrir():
    ABIERTAS.append(1)
    return H, None


P._documents_ws, P._invalidate = _abrir, (lambda: None)
clock.now = lambda: datetime.datetime(2026, 12, 14, 10, 30, 0)
P.list_documents = lambda pid: [r for r in H.filas if r["ProjectID"] == pid]
try:
    _r = P.add_revision("P1", "D1", "informe v2.pdf", "informe_cliente", "D2", "jefa")
    chk("D2a · add_revision → (True, «B»)", _r == (True, "B"), _r)
    chk("…la fila nueva con las 9 columnas, en su orden, RAW: DocID = el DriveID del documento de antes, Rev B",
        H.log[-1] == ("append", ["P1", "informe v2.pdf", "informe_cliente", "D2", "jefa", "2026-12-14 10:30:00",
                                 "HI-3", "D1", "B"], "RAW"), H.log[-1:])
    chk("…lo que acredita en la entrega (HandoverItem) pasa a la revisión nueva: es del DOCUMENTO",
        H.filas[-1]["HandoverItem"] == "HI-3")
    chk("…y la fila de antes NO se toca (las anteriores se guardan)", H.filas[0]["DocID"] == "" and len(H.filas) == 4)
    _v = {r["Name"]: P.rev_de(r) for r in P.documentos_vigentes("P1")}
    chk("…la vigente es la B; el plano sigue solo", _v == {"informe v2.pdf": "B", "plano.pdf": "A"}, _v)
    _n = len(ABIERTAS)
    _r = P.add_revision("P1", "D1", "x.jpg", "foto", "DF", "jefa")
    chk("⚠️ una revisión de tipo foto se rechaza ANTES de abrir la hoja (trampa 59)",
        _r[0] is False and len(ABIERTAS) == _n and len(H.filas) == 4, (_r, len(ABIERTAS) - _n))
    _r = P.add_revision("P1", "D4", "plano2.pdf", "otro", "DP", "jefa")
    chk("⚠️ el plano (su vigente no es de los revisables) no tiene revisiones", _r[0] is False and len(H.filas) == 4, _r)
    _r = P.add_revision("P1", "NOEXISTE", "a.pdf", "otro", "DA", "jefa")
    chk("un documento que ya no está → (False, …) sin escribir", _r[0] is False and len(H.filas) == 4, _r)
    _r = P.add_revision("P2", "D1", "a.pdf", "otro", "DA", "jefa")
    chk("⚠️ el documento de OTRA obra no se toca (se busca por obra)", _r[0] is False and len(H.filas) == 4, _r)

    _r = P.make_current("P1", "D1", "A", "bobo")
    chk("D2b · «Make current» de la A → (True, «C»)", _r == (True, "C"), _r)
    chk("…una fila NUEVA: el archivo, el nombre y el tipo de la A, quien lo pidió, DocID D1, Rev C",
        H.log[-1][1] == ["P1", "informe v1.pdf", "informe_admin", "D1", "bobo", "2026-12-14 10:30:00", "HI-3", "D1", "C"],
        H.log[-1:])
    chk("…sin borrar nada", not [x for x in H.log if x[0] == "delete"] and len(H.filas) == 5)
    chk("la vigente es la C; las anteriores B y A",
        [P.rev_de(r) for r in P.documentos("P1")[0]["revs"]] == ["A", "B", "C"])
    chk("«Make current» de la vigente (C) → (False, …), sin escribir",
        P.make_current("P1", "D1", "C", "bobo")[0] is False and len(H.filas) == 5)
    chk("«Make current» de una que no existe → (False, …)", P.make_current("P1", "D1", "Q", "bobo")[0] is False)

    _r = P.delete_document_record("P1", "D1", rev="C")
    chk("D2c · borrar la C (el MISMO archivo que la A): se va SU fila, no la de la A",
        _r[0] is True and [P.rev_de(r) for r in P.documentos("P1")[0]["revs"]] == ["A", "B"]
        and H.log[-1] == ("delete", 6), (_r, H.log[-1:]))
    chk("…y vuelve la B", P.rev_de(P.documentos("P1")[0]["actual"]) == "B")
    _r = P.delete_document_record("P1", "D2", rev="B")
    chk("borrar la B → vuelve la A, la fila de antes (sin letra)",
        _r[0] is True and P.documentos("P1")[0]["actual"]["Name"] == "informe v1.pdf"
        and P.documentos("P1")[0]["anteriores"] == [])
    H.filas.append(dict(fila("informe v1.pdf", "informe_admin", "D1", "2026-12-14 11:00:00", "D1", "B")))
    _r = P.delete_document_record("P1", "D1", rev="")
    chk("`rev=\"\"` borra la fila SIN letra (la A de antes), no la B con el mismo archivo",
        _r[0] is True and [r.get("Rev") for r in H.filas if r["DriveID"] == "D1"] == ["B"], H.filas)
    chk("sin `rev`, como siempre: la primera que case (Pre-Start, false car, cálculos)",
        P.delete_document_record("P1", "D4")[0] is True and not [r for r in H.filas if r["DriveID"] == "D4"])
    chk("una revisión que no está → (False, «Record not found.»)",
        P.delete_document_record("P1", "D1", rev="Z") == (False, "Record not found."))

    # ⚠️ el lector fresco canonizaba con los valores de PROJECTS: «otro» salía «other» (el `Type` de un trabajo), y un
    # documento «Other» no admitía revisiones y «Make current» habría copiado el tipo cambiado (visto con este guardián)
    H2 = Hoja([dict(fila("acta.pdf", "otro", "DO", "2026-12-01 09:00:00"))])
    P._documents_ws = lambda: (H2, None)
    _r = P.add_revision("P1", "DO", "acta2.pdf", "otro", "DO2", "jefa")
    _r2 = P.make_current("P1", "DO", "A", "jefa")
    chk("⚠️ un documento «Other» (tipo `otro`) admite revisiones y «Make current» COPIA `otro`, no `other`",
        _r == (True, "B") and _r2 == (True, "C") and [x[1][2] for x in H2.log] == ["otro", "otro"], (_r, _r2, H2.log))
    P._documents_ws = lambda: (Hoja([dict(fila("a.pdf", "otro", "D1", "2026-12-01"))], cae=True), None)
    try:
        _r = P.add_revision("P1", "D1", "b.pdf", "otro", "D2", "jefa")
        chk("con la hoja caída NO lanza: (False, …) y dice que el archivo SÍ está en Drive (v742)",
            _r[0] is False and "in Drive" in _r[1] and "503" in _r[1], _r)
    except Exception as e:
        chk("con la hoja caída NO lanza", False, repr(e))
    try:
        _r = P.make_current("P1", "D1", "A", "jefa")
        chk("make_current con la hoja caída: (False, …), sin lanzar", _r[0] is False, _r)
    except Exception as e:
        chk("make_current con la hoja caída: sin lanzar", False, repr(e))
    P._documents_ws = lambda: (None, "sin hoja de prueba")
    chk("sin hoja, (False, motivo)", P.add_revision("P1", "D1", "b.pdf", "otro", "D2")[0] is False
        and P.make_current("P1", "D1", "A")[0] is False)
finally:
    P._documents_ws, P._invalidate, clock.now = _ws_real, _inv_real, _now_real

# ══════════════════════════════════════════════════════════════════════════════
sec("5. Lo que sale fuera de Files ve SOLO la vigente (asistente, expediente de entrega)")


def _llamadas(mod):
    _src = io.open(os.path.join("core", mod), encoding="utf-8").read()
    out = []
    for n in ast.walk(ast.parse(_src)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) \
                and n.func.value.id == "P":
            out.append(n.func.attr)
    return out


for _m in ("chat_tools.py", "handover_pack.py", "handover_ui.py"):
    _ll = _llamadas(_m)
    chk("%s: lee `P.documentos_vigentes` y NUNCA `P.list_documents`" % _m,
        "documentos_vigentes" in _ll and "list_documents" not in _ll, sorted(set(_ll)))

# ══════════════════════════════════════════════════════════════════════════════
from streamlit.testing.v1 import AppTest                          # noqa: E402

GUION = r'''
import datetime, types
import streamlit as st
from core import projects_ui as PU, projects as P, drive_store as D, toolruns, auth, clock
st.session_state.setdefault("auth", {"usuario": "jefa", "rol": st.session_state.get("_ROL", "administrator"),
                                     "grupo": "G"})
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
clock.now = lambda: datetime.datetime(2026, 12, 14, 10, 30, 0)
D.is_configured = lambda: True
D.upload = lambda pid, nombre, datos, mime="": (LOG.append(("subir", nombre, datos)) or "NUEVO-%d" % len(LOG))
D.delete = lambda did: (LOG.append(("drive_borra", did)) or True)
D.download = lambda did: (LOG.append(("bajar", did)) or b"x")
toolruns.is_configured = lambda: False
toolruns.decidir_por_drive = lambda did, *a, **k: LOG.append(("decidir", did))
auth.list_users = lambda *a, **k: [{"User": "ana", "Name": "Ana Ruiz"}, {"User": "jefa", "Name": "Jefa Pérez"}]
if not hasattr(st, "_df_real_v748"):
    st._df_real_v748 = st.dataframe
def _df(*a, **k):
    st._df_real_v748(*a, **{x: y for x, y in k.items() if x not in ("on_select", "selection_mode")})
    _s = st.session_state.get("_SEL")
    _ok = _s is not None and str(k.get("key")).startswith(str(st.session_state.get("_SEL_KEY")) + "_")      # v771: + las filas que se ven
    return types.SimpleNamespace(selection=types.SimpleNamespace(cells=[(_s, 0)] if _ok else [], rows=[]))
st.dataframe = _df
PU._archivos_section("P1")
'''


def fresco(rol="administrator", semilla=None):
    a = AppTest.from_string(GUION, default_timeout=90)
    a.session_state["_ROL"] = rol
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


def _log(a):
    return list(a.session_state["_LOG"])


def _exps(a):
    return [x.label for x in list(a.expander) + list(a.status)]


def _caps(a):
    return [c.value for c in a.caption]


def _dl(a):
    return [(x.proto.label, x.proto.id) for x in a.get("download_button")]


SEMILLA = [fila("informe v1.pdf", "informe_admin", "D1", "2026-12-01 09:00:00"),
           fila("informe v2.pdf", "informe_admin", "D2", "2026-12-05 10:00:00", "D1", "B"),
           fila("informe v1.pdf", "informe_admin", "D1", "2026-12-08 11:00:00", "D1", "C", por="jefa"),
           fila("plano.pdf", "plano", "D4", "2026-11-20 08:00:00"),
           fila("cert.pdf", "certificado", "D5", "2026-11-25 08:00:00"),
           fila("viejo cliente.pdf", "informe_cliente", "D6", "2026-11-26 08:00:00"),
           fila("nuevo admin.pdf", "informe_admin", "D7", "2026-12-09 08:00:00", "D6", "B")]

# ══════════════════════════════════════════════════════════════════════════════
sec("6. La oficina en Files (AppTest)")
at = fresco()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_t = tabla(at)
chk("UNA fila por documento: 4 (las 7 filas de la hoja), cada una con su vigente",
    _t is not None and sorted(_t["Archivo"]) == ["cert.pdf", "informe v1.pdf", "nuevo admin.pdf", "plano.pdf"],
    None if _t is None else list(_t["Archivo"]))
_rev = dict(zip(_t["Archivo"], _t["Rev"])) if _t is not None and "Rev" in _t else {}
chk("columna «Rev»: «C · 3 revs», «B · 2 revs» y vacía en los de una sola",
    _rev == {"informe v1.pdf": "C · 3 revs", "nuevo admin.pdf": "B · 2 revs", "plano.pdf": "", "cert.pdf": ""}, _rev)
chk("…«Rev» va justo detrás del nombre, y «Who sees it» sigue (v744)",
    _t is not None and list(_t.columns)[:3] == ["Archivo", "Rev", "Tipo"] and "Who sees it" in _t.columns,
    None if _t is None else list(_t.columns))
chk("nada se descarga al pintar la lista (la descarga es solo de la elegida)", not [x for x in _log(at) if x[0] == "bajar"])

at.text_input(key="arch_q_P1").set_value("viejo cliente").run()
chk("buscar por el nombre de una revisión ANTERIOR encuentra su documento (oficina)",
    list(tabla(at)["Archivo"]) == ["nuevo admin.pdf"], list(tabla(at)["Archivo"]))
at.text_input(key="arch_q_P1").set_value("").run()

elegir(at, "informe v1.pdf")
chk("elegido: «Download informe v1.pdf» baja SOLO la vigente (D1, la C)",
    [x for x in _log(at) if x[0] == "bajar"] == [("bajar", "D1")], _log(at))
chk("«Rev C, the current one · since 08/12/2026 · Jefa Pérez · the same file as Rev A»",
    any(c.startswith("Rev C, the current one · since 08/12/2026 · Jefa Pérez") and "the same file as Rev A" in c
        for c in _caps(at)), _caps(at))
chk("desplegables «Add revision · it will be Rev D» y «Earlier revisions (2)»",
    "Add revision · it will be Rev D" in _exps(at) and "Earlier revisions (2)" in _exps(at), _exps(at))
_sb = next((s for s in at.selectbox if s.key and s.key.startswith("arch_revtipo_P1_D1_")), None)
chk("el tipo de la revisión empieza en el del documento (Admin report), sin la foto",
    _sb is not None and _sb.value == "informe_admin" and "foto" not in _sb.options
    and len(_sb.options) == 5, None if _sb is None else (_sb.value, _sb.options))
chk("…y debajo, quién la verá: «Office only»", any(c.endswith("Office only") for c in _caps(at)), _caps(at))
_sb.set_value("informe_cliente").run()
chk("al cambiarlo a Client report: «Visible to field — from Rev D the field will see this document»",
    any("from Rev D the field will see this document" in c for c in _caps(at)), _caps(at))
_bl = [c for c in _caps(at) if "replaced by" in c]
chk("las anteriores, de la más nueva a la más vieja, cada una con tipo · quién lo ve · quién · fecha · cuándo se reemplazó",
    len(_bl) == 2 and _bl[0] == "Admin report · Office only · Ana Ruiz · 05/12/2026 · replaced by Rev C on 08/12/2026"
    and _bl[1] == "Admin report · Office only · Ana Ruiz · 01/12/2026 · replaced by Rev B on 05/12/2026", _bl)
chk("…«**Rev B** · informe v2.pdf» y «**Rev A** · informe v1.pdf»",
    [m.value for m in at.markdown if m.value.startswith("**Rev ")] == ["**Rev B** · informe v2.pdf",
                                                                       "**Rev A** · informe v1.pdf"],
    [m.value for m in at.markdown if m.value.startswith("**Rev ")])
_d = _dl(at)
chk("un «Download» por revisión anterior, PEREZOSO: no bajó ni la B ni la A al pintar",
    len([x for x in _d if "arch_revdl_P1_D1_" in x[1]]) == 2
    and not [x for x in _log(at) if x[0] == "bajar" and x[1] == "D2"], (_d, _log(at)))
chk("«Make current» en la B; en la A, «The same file as the current one.» (la C ya es ella)",
    _b(at, "arch_revact_P1_D1_B") is not None and _b(at, "arch_revact_P1_D1_A") is None
    and "The same file as the current one." in _caps(at))

_b(at, "arch_revact_P1_D1_B").click().run()
_f = [r for r in _log(at) if r[0] == "fila"]
chk("D2b · «Make current» de la B: una fila NUEVA (Rev D, el archivo de la B, quien lo pidió), sin borrar",
    _f and _f[-1][1][3] == "D2" and _f[-1][1][7:] == ["D1", "D"] and _f[-1][1][4] == "jefa"
    and not [x for x in _log(at) if x[0] in ("borra_fila", "drive_borra")], _log(at))
chk("…«Rev B («informe v2.pdf») is the current one again, as Rev D. Nothing was deleted.»",
    any("Rev B («informe v2.pdf») is the current one again, as Rev D. Nothing was deleted." in x for x in _cola(at)),
    _cola(at))
chk("…y la tabla con clave nueva (la fila elegida por número ya no vale, trampa 31)",
    (at.session_state["_arch_gen_P1"] if "_arch_gen_P1" in at.session_state else 0) == 1
    and not [x for x in _exps(at) if x.startswith("Add revision")])
_rev = dict(zip(tabla(at)["Archivo"], tabla(at)["Rev"]))
chk("…«informe v2.pdf» vuelve arriba como «D · 4 revs»", _rev.get("informe v2.pdf") == "D · 4 revs", _rev)

# «Add revision» con un archivo
at = fresco()
elegir(at, "informe v1.pdf")
_b(at, "arch_revok_P1_D1").click().run()
chk("«Save as Rev D» sin archivo: «Choose a file first.», sin subir", any(e.value == "Choose a file first."
                                                                         for e in at.error)
    and not [x for x in _log(at) if x[0] == "subir"], [e.value for e in at.error])
_up = next((u for u in at.get("file_uploader") if "arch_revup_P1_D1_" in u.proto.id), None)
chk("hay una caja para el archivo nuevo, por DOCUMENTO", _up is not None)
at.file_uploader(key="arch_revup_P1_D1_0").set_value(("informe v3.pdf", b"%PDF3", "application/pdf"))
at.run()
_b(at, "arch_revok_P1_D1").click().run()
_s = [x for x in _log(at) if x[0] == "subir"]
_f = [r for r in _log(at) if r[0] == "fila"]
chk("D2a · «Save as Rev D»: sube el archivo UNA vez y escribe su fila: DocID D1, Rev D, el tipo elegido",
    _s == [("subir", "informe v3.pdf", b"%PDF3")] and _f and _f[-1][1][1:4] == ["informe v3.pdf", "informe_admin",
                                                                                 "NUEVO-%d" % (_log(at).index(_s[0]) + 1)]
    and _f[-1][1][7:] == ["D1", "D"], _log(at))
chk("…«informe v3.pdf» is now Rev D, the current one. The earlier ones are under «Earlier revisions».",
    any("«informe v3.pdf» is now Rev D, the current one." in x for x in _cola(at)), _cola(at))
chk("⚠️ trampa 37 · se ejecutó DIFERIDO (arriba, con la caja ya fuera): nada pendiente en la sesión",
    "_arch_revnueva_P1" not in at.session_state and not [x for x in _exps(at) if x.startswith("Add revision")])
_rev = dict(zip(tabla(at)["Archivo"], tabla(at)["Rev"]))
chk("…«informe v3.pdf» · «D · 4 revs»", _rev.get("informe v3.pdf") == "D · 4 revs", _rev)

# registro pendiente de una revisión (el archivo en Drive sin su fila)
at = fresco()
at.session_state["_arch_revsinreg_P1"] = {"fid": "DRV-9", "nombre": "r.pdf", "tipo": "certificado", "doc": "D5",
                                          "de": "cert.pdf", "error": "APIError 503"}
at.run()
chk("una revisión en Drive sin su fila: lo dice arriba, con el documento y el motivo",
    any("«r.pdf» is in Drive, but it is not in Files yet as the new revision of «cert.pdf»: APIError 503" in w.value
        for w in at.warning), [w.value for w in at.warning])
_b(at, "arch_revreg_P1").click().run()
_f = [r for r in _log(at) if r[0] == "fila"]
chk("«Retry registering» escribe la fila del MISMO archivo (DRV-9) como Rev B de cert.pdf, sin subir nada",
    _f and _f[-1][1][3] == "DRV-9" and _f[-1][1][7:] == ["D5", "B"] and not [x for x in _log(at) if x[0] == "subir"]
    and "_arch_revsinreg_P1" not in at.session_state, _log(at))

# D2c · borrar la vigente
at = fresco()
elegir(at, "informe v1.pdf")
_b(at, "arch_del_P1_D1_C").click().run()
chk("D2c · borrar la C pregunta: «Delete Rev C of «informe v1.pdf»? Rev B becomes the current one again. The file "
    "itself stays: an earlier revision uses it.»",
    any(w.value == "Delete Rev C of «informe v1.pdf»? Rev B becomes the current one again. The file itself stays: "
                   "an earlier revision uses it." for w in at.warning), [w.value for w in at.warning])
_b(at, "arch_delok_P1_D1_C").click().run()
chk("…«Yes, delete it»: se va SOLO la fila de la C, y el archivo se queda en Drive (lo usa la A)",
    [x for x in _log(at) if x[0] in ("borra_fila", "drive_borra", "decidir")] == [("borra_fila", "D1", "C")], _log(at))
# ⚠️ v749 · CADUCADO a propósito: ««informe v1.pdf» deleted.» llevaba el mismo nombre que la A, que se queda (Make
# current copia el archivo; visto al medir v748). Ahora dice CUÁL se borró (verif_v749 § 4).
chk("…«Rev C of «informe v1.pdf» deleted. Rev B is the current one again.»",
    any("Rev C of «informe v1.pdf» deleted. Rev B is the current one again." in x for x in _cola(at)), _cola(at))
_rev = dict(zip(tabla(at)["Archivo"], tabla(at)["Rev"]))
chk("…la fila del documento es ahora «informe v2.pdf» · «B · 2 revs»", _rev.get("informe v2.pdf") == "B · 2 revs", _rev)
elegir(at, "informe v2.pdf")
_b(at, "arch_del_P1_D2_B").click().run()
chk("borrar la B (su archivo es SOLO suyo): «… It is removed from Drive too and cannot be recovered.»",
    any(w.value.startswith("Delete Rev B of «informe v2.pdf»? Rev A becomes the current one again.")
        and w.value.endswith("It is removed from Drive too and cannot be recovered.") for w in at.warning),
    [w.value for w in at.warning])
_b(at, "arch_delok_P1_D2_B").click().run()
chk("…entonces sí: el archivo de Drive y su fila (y lo de su cálculo, si lo hubiera)",
    [x for x in _log(at) if x[0] in ("borra_fila", "drive_borra", "decidir")][-3:]
    == [("drive_borra", "D2"), ("borra_fila", "D2", "B"), ("decidir", "D2")], _log(at))
_rev = dict(zip(tabla(at)["Archivo"], tabla(at)["Rev"]))
chk("…y queda la A sola, sin columna de revisiones para ella", _rev.get("informe v1.pdf") == "", _rev)
elegir(at, "plano.pdf")
chk("el plano: ni «Add revision» ni anteriores (no tiene revisiones)",
    not [x for x in _exps(at) if x.startswith(("Add revision", "Earlier revisions"))], _exps(at))
_b(at, "arch_del_P1_D4").click().run()
chk("…y su borrado, el de siempre", any(w.value == "Delete «plano.pdf»? It is removed from Drive too and cannot be "
                                                   "recovered." for w in at.warning), [w.value for w in at.warning])
_b(at, "arch_delok_P1_D4").click().run()
chk("…«Yes, delete it» con la fila de antes: `rev=\"\"` borra ESA fila (la del plano)",
    [x for x in _log(at) if x[0] in ("borra_fila", "drive_borra")][-2:]
    == [("drive_borra", "D4"), ("borra_fila", "D4", "")], _log(at))

# ══════════════════════════════════════════════════════════════════════════════
sec("7. El campo en Files: solo la vigente, y solo si es de lo suyo")
SEM_C = SEMILLA + [fila("cliente v1.pdf", "informe_cliente", "D8", "2026-11-01 08:00:00"),
                   fila("cliente v2.pdf", "informe_cliente", "D9", "2026-12-10 08:00:00", "D8", "B"),
                   fila("acta v1.pdf", "matriz_survey", "D10", "2026-11-02 08:00:00"),
                   fila("acta v2.pdf", "matriz_survey", "D11", "2026-11-03 08:00:00", "D10", "B"),
                   fila("acta v1.pdf", "matriz_survey", "D10", "2026-11-04 08:00:00", "D10", "C")]
at = fresco("field", SEM_C)
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_t = tabla(at)
chk("⚠️ el campo ve el plano, la B del informe del cliente y la C del acta; NO «viejo cliente.pdf» (su vigente es "
    "Office only)",
    _t is not None and sorted(_t["Archivo"]) == ["acta v1.pdf", "cliente v2.pdf", "plano.pdf"],
    None if _t is None else list(_t["Archivo"]))
chk("…con la letra sola en «Rev» y sin «Who sees it»",
    _t is not None and dict(zip(_t["Archivo"], _t["Rev"])) == {"cliente v2.pdf": "B", "plano.pdf": "",
                                                                "acta v1.pdf": "C"}
    and "Who sees it" not in _t.columns, None if _t is None else _t.to_dict())
at.text_input(key="arch_q_P1").set_value("cliente v1").run()
chk("⚠️ buscar el nombre de una anterior NO la encuentra para el campo", tabla(at) is None or len(tabla(at)) == 0,
    None if tabla(at) is None else list(tabla(at)["Archivo"]))
at.text_input(key="arch_q_P1").set_value("").run()
elegir(at, "cliente v2.pdf")
chk("elegida: baja la vigente (D9) y nada más", [x for x in _log(at) if x[0] == "bajar"] == [("bajar", "D9")], _log(at))
chk("⚠️ ni «Add revision» ni «Earlier revisions», ni un botón de borrar",
    not [x for x in _exps(at) if x.startswith(("Add revision", "Earlier revisions"))]
    and not [b for b in at.button if (b.key or "").startswith(("arch_del", "arch_rev"))], (_exps(at),
                                                                                         [b.key for b in at.button]))
chk("…solo «Rev B, the current one · since 10/12/2026 · Ana Ruiz»",
    "Rev B, the current one · since 10/12/2026 · Ana Ruiz" in _caps(at), _caps(at))
elegir(at, "acta v1.pdf")
chk("⚠️ la vigente del acta es la copia de la A, y al campo NO se le dice («the same file as Rev A» delataría las "
    "anteriores)", "Rev C, the current one · since 04/11/2026 · Ana Ruiz" in _caps(at)
    and not [c for c in _caps(at) if "the same file" in c], _caps(at))
at.session_state["_arch_hacer_P1"] = {"doc": "D8", "rev": "A", "nombre": "cliente v1.pdf"}
at.session_state["_arch_revnueva_P1"] = {"bytes": b"x", "nombre": "z.pdf", "mime": "application/pdf",
                                         "tipo": "otro", "doc": "D8", "de": "cliente v2.pdf"}
at.run()
chk("⚠️ las acciones diferidas solo las ejecuta la oficina (un campo con ellas en la sesión no escribe ni sube)",
    not [x for x in _log(at) if x[0] in ("fila", "subir")], _log(at))

# ══════════════════════════════════════════════════════════════════════════════
sec("8. La caja de subir: los pasos, «Save to the project» y la pista de «Add revision»")
at = fresco()
chk("oficina: «1 · Choose the file», «2 · Type» y el botón «3 · Save to the project» en azul",
    any(u.proto.label == "1 · Choose the file" for u in at.get("file_uploader"))
    and at.selectbox(key="uptipo_P1").label == "2 · Type"
    and _b(at, "upbtn_P1").label == ":material/save: 3 · Save to the project"
    and _b(at, "upbtn_P1").proto.type == "primary",                # `.type` es el del ELEMENTO («button»)
    (_b(at, "upbtn_P1").label, _b(at, "upbtn_P1").proto.type))
chk("…y la pista: «A new version of a file in the list? Tap it and use «Add revision».»",
    "A new version of a file in the list? Tap it and use «Add revision»." in _caps(at))
at.file_uploader(key="updoc_P1").set_value(("nuevo.pdf", b"%PDF-N", "application/pdf"))
at.run()
_b(at, "upbtn_P1").click().run()
chk("subir un documento nuevo: su fila con las 9 columnas, DocID y Rev VACÍAS (un documento él solo, la A)",
    [r for r in _log(at) if r[0] == "fila"][-1][1][1] == "nuevo.pdf"
    and len([r for r in _log(at) if r[0] == "fila"][-1][1]) == 9
    and [r for r in _log(at) if r[0] == "fila"][-1][1][7:] == ["", ""], _log(at))
chk("⚠️ …y la tabla con clave nueva (trampa 31: la fila elegida por número señalaría a otro archivo)",
    (at.session_state["_arch_gen_P1"] if "_arch_gen_P1" in at.session_state else 0) == 1)
at = fresco("field", SEM_C)
chk("campo: «1 · Choose the photo» y «2 · Save to the project», sin la pista de revisiones",
    any(u.proto.label == "1 · Choose the photo" for u in at.get("file_uploader"))
    and _b(at, "upbtn_P1").label == ":material/save: 2 · Save to the project"
    and not [c for c in _caps(at) if "Add revision" in c], _caps(at))

# ══════════════════════════════════════════════════════════════════════════════
sec("9. Lo que dice antes de guardar quién verá la revisión (O04/O09 de Codex)")
from core import projects_ui as PU                                # noqa: E402
_a = PU._audiencia_revision
chk("Client → Client: «the field will see Rev C instead of Rev B»",
    _a("informe_cliente", "informe_cliente", "C", "B").endswith("the field will see Rev C instead of Rev B"))
chk("Admin → Client: «from Rev C the field will see this document»",
    _a("informe_cliente", "informe_admin", "C", "B").endswith("from Rev C the field will see this document"))
chk("Client → Admin: «the field will no longer see this document»",
    _a("informe_admin", "informe_cliente", "C", "B").endswith("the field will no longer see this document"))
chk("Admin → Certificate: «Office only»", _a("certificado", "informe_admin", "C", "B").endswith("Office only"))

print("\n" + "=" * 70)
print("verif_v748: %d ok, %d FALLOS" % (N_OK, len(FALLOS)))
for f in FALLOS:
    print("  FALLO:", f)
print("TODO OK" if not FALLOS else "HAY FALLOS")
sys.exit(1 if FALLOS else 0)
