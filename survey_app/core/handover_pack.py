# -*- coding: utf-8 -*-
"""El paquete del expediente de entrega (v712): un ZIP con el índice en PDF y una carpeta por requisito.

Decidido por el usuario el 29-30/11/2026 (era el «Generating the full file with every document embedded comes next»
de v506, y el hallazgo E-06/ENT-01 de los reportes de uso de Codex): **por obra** (un ascensor) y **por edificio**
(una agrupación: una carpeta por ascensor y un índice conjunto), y con los tickets de quien trabajó dentro.

    Handover PRJ-0049 2026-11-30.zip
    ├ 00 Index PRJ-0049.pdf          qué hay, qué está a medias, qué falta, lo que no cuadra y las fechas reales
    ├ b Operation and Maintenance manuals/   lo que se adjuntó contra ese requisito
    ├ j Hazard and risk assessment/          los PDF de los Pre-Start
    └ l Installer's statutory certificates/  las credenciales de quien FICHÓ en la obra

⚠️ Lo que falta NO lleva carpeta: va en el índice, con su razón (es lo que el constructor tiene que ver).
⚠️ No certifica nada (ver `core/handover.py`): el índice lo dice al pie, como la pantalla.
⚠️ `ficheros_de` no toca la red ni Sheets: decide QUÉ va en cada carpeta y se prueba sola. La descarga se le pasa
   (`bajar`), así un guardián no baja nada de Drive.
"""
import io
import logging
import re
import zipfile

from core import handover as H
from core.i18n import d
from core.num import num
from core.pdf_texto import esc_pdf
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)

# Documentos de la obra que evidencian un requisito por su TIPO (los de terceros van por `HandoverItem`)
POR_TIPO = {"prestart": "risk", "falsecar": "false_car", "informe_cliente": "check_sheets",
            "matriz_survey": "as_built",
            "calculo": "check_sheets"}       # v779 · PRB-05: los de Rails, Buffers y Belting; el de Plumb line va a (f)
# Un paquete enorme no cabe en la memoria del Cloud: a partir de aquí se para y se dice qué quedó fuera
LIMITE_BYTES = 150 * 1024 * 1024


def seguro(nombre, tope=110) -> str:
    """Un nombre que vale como carpeta o fichero en Windows y dentro del ZIP (sin «/:*?"<>|», ni espacios al borde)."""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", str(nombre or "")).strip().strip(".")
    s = re.sub(r"\s+", " ", s)
    # ⚠️ v779 · PRB-16: se recorta la RAÍZ. Un nombre de control documental de más de 110 letras perdía el «.pdf» y no se abría
    e = _ext(s)
    return ((s[:-len(e)] if e else s)[:tope - len(e)].rstrip() + e) or "file"


def carpeta(it) -> str:
    return seguro("%s %s" % (it["letra"], it["nombre"]))


def _ext(nombre) -> str:
    m = re.search(r"\.[A-Za-z0-9]{1,5}$", str(nombre or ""))
    return m.group(0) if m else ""


def ficheros_de(filas, docs, creds, trabajaron, nombres=None, calculos=None) -> dict:
    """`{clave del requisito: [{"nombre", "drive"}]}`: QUÉ va en cada carpeta. Sin red, sin Sheets.

    - un documento adjuntado contra un requisito (`HandoverItem`) va a ese requisito;
    - uno sin requisito, por su tipo (`POR_TIPO`: Pre-Start → j, false car → FC, informe del cliente → a, matriz → f);
    - las credenciales con archivo de quien TRABAJÓ en la obra (`trabajaron`, de los fichajes) → l.
    Solo requisitos que la obra tiene (`filas`: el false car, si lo lleva), solo lo que tiene archivo en Drive, y un
    nombre repetido dentro de la misma carpeta sale con « (2)». `calculos` = {DriveID: herramienta} (`toolruns`).
    """
    claves = {f["clave"] for f in filas}
    nombres = nombres or {}
    out = {}

    def _poner(clave, nombre, drive):
        if clave not in claves or not str(drive or "").strip():
            return
        lst = out.setdefault(clave, [])
        base = seguro(nombre)
        n, k = base, 2
        usados = {x["nombre"].lower() for x in lst}
        while n.lower() in usados:
            raiz, ext = (base[:-len(_ext(base))], _ext(base)) if _ext(base) else (base, "")
            n, k = "%s (%d)%s" % (raiz, k, ext), k + 1
        lst.append({"nombre": n, "drive": str(drive).strip()})

    for doc in docs or []:
        clave = str(doc.get("HandoverItem", "") or "").strip() or POR_TIPO.get(str(doc.get("Type", "")).strip(), "")
        if (calculos or {}).get(str(doc.get("DriveID", "") or "").strip()) == "plomada" and not str(doc.get("HandoverItem", "") or "").strip():
            clave = "as_built"
        if clave:
            _poner(clave, doc.get("Name", ""), doc.get("DriveID", ""))
    quien = {str(u).strip().lower() for u in (trabajaron or {})}
    for c in creds or []:
        u = str(c.get("User", "") or "").strip()
        if u.lower() not in quien:
            continue
        _venc = _fecha(c.get("ExpiryDate")).replace("/", "-") if str(c.get("ExpiryDate", "") or "").strip() else ""
        _nom = "%s - %s%s%s" % (nombres.get(u, u), c.get("Type", "") or "credential",
                                (" - exp %s" % _venc) if _venc else "", _ext(c.get("File", "")))
        _poner("installer_certs", _nom, c.get("DriveID", ""))
    return out


def no_van(docs, plan) -> list:
    """Lo que hay en Files y NO va en el paquete, por su nombre; las fotos, contadas (v779 · PRB-05: un certificado subido sin decir a qué
    requisito responde ni iba en el ZIP ni salía en ningún sitio)."""
    van = {x["drive"] for v in plan.values() for x in v}
    fuera = [doc for doc in docs or [] if str(doc.get("DriveID", "") or "").strip() and str(doc["DriveID"]).strip() not in van]
    fotos = sum(1 for doc in fuera if str(doc.get("Type", "")) == "foto")
    out = [str(doc.get("Name", "") or doc.get("Type", "")) for doc in fuera if str(doc.get("Type", "")) != "foto"]
    return out + ([d("{n} site photo(s)", n=fotos)] if fotos else [])


def _calculos(pid) -> dict:
    from core import toolruns as TR
    return {str(r.get("DriveID", "") or "").strip(): str(r.get("Tool", "")) for r in TR.list_for(pid) if str(r.get("DriveID", "") or "").strip()}


# ═════════════════════════════════════════════════════════════════
# El índice en PDF
# ═════════════════════════════════════════════════════════════════
def _estilos():
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    b = getSampleStyleSheet()
    return {"t": ParagraphStyle("t", parent=b["Title"], fontSize=17, spaceAfter=2, alignment=0),
            "s": ParagraphStyle("s", parent=b["Normal"], fontSize=9, textColor="#555555"),
            "n": ParagraphStyle("n", parent=b["Normal"], fontSize=9, leading=11.5),
            "c": ParagraphStyle("c", parent=b["Normal"], fontSize=8, leading=10),
            "h": ParagraphStyle("h", parent=b["Heading3"], fontSize=11, spaceBefore=8, spaceAfter=3),
            "pie": ParagraphStyle("pie", parent=b["Normal"], fontSize=7.5, textColor="#666666", leading=9.5)}


_COLOR = {H.OK: "#3b6d11", H.PARCIAL: "#854f0b", H.FALTA: "#a32d2d"}


def _txt_estado(e) -> str:
    return {H.OK: d("On file"), H.PARCIAL: d("Partial"), H.FALTA: d("Missing")}.get(e, str(e))


def _fecha(v) -> str:
    try:
        from core.num import dmy
        return dmy(v) or ""
    except Exception:
        return str(v or "")[:10]


def _tabla(filas_tabla, anchos, cabecera=True):
    from reportlab.platypus import Table, TableStyle
    tb = Table(filas_tabla, colWidths=anchos, repeatRows=1 if cabecera else 0)
    est = [("VALIGN", (0, 0), (-1, -1), "TOP"),
           ("LINEABOVE", (0, 0), (-1, -1), 0.4, "#cccccc"),
           ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    if cabecera:
        est.append(("BACKGROUND", (0, 0), (-1, 0), "#f1f0ec"))
    tb.setStyle(TableStyle(est))
    return tb


# v767 · Codex BGL05: con 97 actas o más en un requisito, sus nombres en UNA celda no cabían en una página y el ZIP
# no salía (reportlab no parte una celda). En la celda, hasta estos; si hay más, los primeros y «and N more», y la
# lista entera en párrafos debajo (un párrafo sí se parte entre páginas).
_EN_CELDA = 4
_LARGO_CELDA = 80


def _corto(nombre, n=_LARGO_CELDA) -> str:
    s = str(nombre or "")
    return s if len(s) <= n else s[:n - 1] + "…"


def en_celda(nombres) -> str:
    """v767 · BGL05 · Lo que va en la celda «In this package» de un requisito."""
    nombres = list(nombres or [])
    if not nombres:
        return "—"
    if len(nombres) <= _EN_CELDA:
        return ", ".join(_corto(x) for x in nombres)
    return d("{n} files: {l}, and {m} more (listed below)", n=len(nombres),
             l=", ".join(_corto(x) for x in nombres[:3]), m=len(nombres) - 3)


def nota_credenciales(trabajaron, creds, nombres=None) -> str:
    """v767 · Codex BGL04 · Lo que (l) comprueba y lo que adjunta, dicho en el índice: se comprobaban dos y se
    adjuntaba una sin explicar por qué."""
    nombres = nombres or {}
    quien = {str(u).strip() for u in (trabajaron or {}) if str(u).strip()}
    if not quien:
        return ""
    con = {str(c.get("User", "") or "").strip().lower() for c in (creds or [])
           if str(c.get("DriveID", "") or "").strip()}
    sin = sorted(nombres.get(u, u) for u in quien if u.lower() not in con)
    txt = d("(l) checks the credentials of the {n} people who clocked in here or signed a Pre-Start, and attaches "
            "the credential files that are in the app.", n=len(quien))
    if sin:
        txt += " " + d("No credential file in the app for: {l}.", l=", ".join(sin))
    # v779 · PRB-05: y de quien tiene alguna con archivo, las que no lo tienen
    algunas = {}
    for c in creds or []:
        u = str(c.get("User", "") or "").strip()
        if u.lower() in con and u.lower() in {x.lower() for x in quien} and not str(c.get("DriveID", "") or "").strip():
            algunas.setdefault(nombres.get(u, u), []).append(str(c.get("Type", "") or "credential"))
    if algunas:
        txt += " " + d("Recorded with no file: {l}.", l="; ".join("%s (%s)" % (q, ", ".join(sorted(v))) for q, v in sorted(algunas.items())))
    return txt


def indice_obra(prj, filas, res, malos, acts, incluidos, fuera, empresa, preparado, fecha,
                nota_l="", resto=()) -> bytes:
    """El índice de UNA obra: cabecera, el resumen, los requisitos con lo que va en el paquete, lo que no cuadra, las
    fechas reales de las actividades (el requisito c) y el aviso de que no es un certificado."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    E = _estilos()
    P_ = lambda s, e="n": Paragraph(esc_pdf(s), E[e])            # noqa: E731
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title="Handover file %s" % prj.get("ID", ""))
    pid = str(prj.get("ID", ""))
    h = [P_(d("Handover file"), "t"),
         P_("%s · %s" % (prj.get("Name", ""), pid), "s"),
         P_("%s · %s" % (empresa, d("Prepared {f} by {q}", f=fecha, q=preparado)), "s"),
         Spacer(1, 4)]
    _dat = [x for x in (
        (d("Client: {c}", c=prj.get("Client"))) if prj.get("Client") else "",
        (d("Address: {a}", a=prj.get("Location"))) if prj.get("Location") else "",
        (d("{n} stops", n=prj.get("NS"))) if str(prj.get("NS", "") or "").strip() else "",
        (d("Status: {s}", s=prj.get("Status"))) if prj.get("Status") else "",
        (d("Planned {a} → {b}", a=_fecha(prj.get("StartDate")), b=_fecha(prj.get("EndDateEst"))))
        if prj.get("StartDate") else "") if x]
    if _dat:
        h.append(P_(" · ".join(_dat)))
    h.append(Spacer(1, 4))
    h.append(Paragraph('<font color="%s">%s</font> · <font color="%s">%s</font> · <font color="%s">%s</font> %s'
                       % (_COLOR[H.OK], esc_pdf(d("{n} on file", n=res["ok"])),
                          _COLOR[H.PARCIAL], esc_pdf(d("{n} partial", n=res["parcial"])),
                          _COLOR[H.FALTA], esc_pdf(d("{n} missing", n=res["falta"])),
                          esc_pdf(d("of {n}", n=res["total"]))), E["n"]))
    h.append(Spacer(1, 5))
    filas_t = [[P_("", "c"), P_(d("Item"), "c"), P_(d("Status"), "c"), P_(d("Detail"), "c"),
                P_(d("In this package"), "c")]]
    _largas = []
    for f in sorted(filas, key=lambda x: (x["letra"] == "FC", x["letra"])):
        _inc = incluidos.get(f["clave"]) or []
        _en = en_celda(_inc)                              # la carpeta es la del requisito: solo los nombres (v767)
        if len(_inc) > _EN_CELDA:
            _largas.append((f, _inc))
        filas_t.append([P_(f["letra"], "c"), P_(f["nombre"], "c"),
                        Paragraph('<font color="%s">%s</font>' % (_COLOR.get(f["estado"], "#333333"),
                                                                  esc_pdf(_txt_estado(f["estado"]))), E["c"]),
                        P_(f["detalle"], "c"), P_(_en, "c")])
    h.append(_tabla(filas_t, [9 * mm, 42 * mm, 17 * mm, 58 * mm, 54 * mm]))
    if nota_l and "installer_certs" in {f["clave"] for f in filas}:
        h.append(Spacer(1, 3))
        h.append(P_(nota_l, "c"))                         # v767 · BGL04
    if _largas:                                           # v767 · BGL05: la lista entera, en párrafos
        h.append(P_(d("Files in this package"), "h"))
        for f, _inc in _largas:
            h.append(P_("%s · %s (%d): %s" % (f["letra"], f["nombre"], len(_inc), ", ".join(_inc)), "c"))
    if malos:
        h.append(P_(d("What does not add up"), "h"))
        for m in malos:
            h.append(P_("• " + str(m.get("texto", m) if isinstance(m, dict) else m)))
    if fuera:
        h.append(P_(d("Not included"), "h"))
        h.append(P_(d("Could not be added to this package (download them from the app): {l}", l=", ".join(fuera))))
    if resto:                                             # v779 · PRB-05
        h.append(P_(d("Files of this project that are not in the package"), "h"))
        h.append(P_(", ".join(_corto(x) for x in resto), "c"))
    _acts = [a for a in (acts or []) if str(a.get("Name", "") or "").strip()]
    if _acts:
        h.append(P_(d("Commissioning records (c) — real dates per activity"), "h"))
        _ta = [[P_("#", "c"), P_(d("Activity"), "c"), P_(d("Progress"), "c"), P_(d("Actual start"), "c"),
                P_(d("Actual finish"), "c")]]
        for a in sorted(_acts, key=lambda x: num(x.get("Order"))):          # v779 · PRB-16: un «1a» tecleado en la hoja impedía sacarlo
            _ta.append([P_(str(a.get("Order", "")), "c"), P_(a.get("Name", ""), "c"),
                        P_("%s%%" % str(a.get("Progress", "") or 0), "c"),
                        P_(_fecha(a.get("ActualStartDate")) or "—", "c"),
                        P_(_fecha(a.get("ActualEndDate")) or "—", "c")])
        h.append(_tabla(_ta, [10 * mm, 88 * mm, 20 * mm, 31 * mm, 31 * mm]))
    h.append(Spacer(1, 8))
    # v782 · B3 (TL02 de Codex): que un archivo esté no dice que alguien lo haya leído
    h.append(P_(d("«On file» means that a file is attached to that item. The app does not check what the file says: read it "
                  "before handing over."), "pie"))
    h.append(P_(d("This is the installer's handover file, not a compliance certificate. The certifier's, the "
                  "electrical and the Safe-to-Operate certificates are issued by third parties."), "pie"))
    doc.build(h)
    return buf.getvalue()


def indice_edificio(nombre, ascensores, empresa, preparado, fecha) -> bytes:
    """El índice del EDIFICIO: una fila por ascensor con lo que tiene, lo que está a medias y lo que falta."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    E = _estilos()
    P_ = lambda s, e="n": Paragraph(esc_pdf(s), E[e])            # noqa: E731
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title="Handover file %s" % nombre)
    h = [P_(d("Handover file"), "t"), P_(nombre, "s"),
         P_("%s · %s" % (empresa, d("Prepared {f} by {q}", f=fecha, q=preparado)), "s"), Spacer(1, 6)]
    _tot = {k: sum(a["res"][k] for a in ascensores) for k in ("ok", "parcial", "falta", "total")}
    h.append(Paragraph('%s · <font color="%s">%s</font> · <font color="%s">%s</font> · <font color="%s">%s</font>'
                       % (esc_pdf(d("{n} lifts", n=len(ascensores))),
                          _COLOR[H.OK], esc_pdf(d("{n} on file", n=_tot["ok"])),
                          _COLOR[H.PARCIAL], esc_pdf(d("{n} partial", n=_tot["parcial"])),
                          _COLOR[H.FALTA], esc_pdf(d("{n} missing", n=_tot["falta"]))), E["n"]))
    h.append(Spacer(1, 5))
    t_ = [[P_(d("Lift"), "c"), P_(d("On file"), "c"), P_(d("Partial"), "c"), P_(d("Missing"), "c"),
           P_(d("Still missing (items)"), "c")]]
    for a in ascensores:
        r = a["res"]
        _falta = " ".join(a.get("faltan") or []) or "—"
        _parc = (" · " + d("partial: {l}", l=" ".join(a["parciales"]))) if a.get("parciales") else ""
        t_.append([Paragraph("%s<br/><font size=7 color='#666666'>%s</font>"
                             % (esc_pdf(a["nombre"]), esc_pdf(a["carpeta"] + "/")), E["c"]),
                   P_(str(r["ok"]), "c"), P_(str(r["parcial"]), "c"), P_(str(r["falta"]), "c"),
                   P_(_falta + _parc, "c")])
    h.append(_tabla(t_, [70 * mm, 16 * mm, 16 * mm, 16 * mm, 62 * mm]))
    h.append(Spacer(1, 6))
    h.append(P_(d("Each lift's folder has its own index with every item, what is in the package and what is "
                  "missing."), "n"))
    # la leyenda de las letras: «b d e g…» solo no le dice nada a quien recibe el paquete
    h.append(P_(d("The items"), "h"))
    h.append(P_(" · ".join("%s %s" % (it["letra"], it["nombre"])
                           for it in sorted(H.ITEMS + [H.ITEM_FALSE_CAR], key=lambda x: (x["letra"] == "FC", x["letra"]))),
                "c"))
    h.append(Spacer(1, 8))
    h.append(P_(d("This is the installer's handover file, not a compliance certificate. The certifier's, the "
                  "electrical and the Safe-to-Operate certificates are issued by third parties."), "pie"))
    doc.build(h)
    return buf.getvalue()


# ═════════════════════════════════════════════════════════════════
# El ZIP
# ═════════════════════════════════════════════════════════════════
def _bajar_drive(fid) -> bytes:
    from core import drive_store as DS
    return DS.download(fid)


def _empresa(grupo) -> str:
    try:
        from core import contable
        return str((contable.identidad(grupo) or {}).get("legal") or grupo)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return str(grupo)


def _meter_obra(z, pid, grupo, prj, preparado, fecha, bajar, prefijo="", acumulado=0) -> dict:
    """Mete en el ZIP `z` la carpeta de UNA obra (con `prefijo`): sus documentos y su índice."""
    from core import handover_ui as HU
    from core import projects as P
    ctx = HU.contexto(pid, grupo, prj, estricto=True)
    filas = H.estado(ctx)
    res = H.resumen(filas)
    malos = H.incoherencias(ctx)
    try:
        docs = P.documentos_vigentes(pid) or []        # v748 · solo la revisión vigente de cada documento (D2a)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("handover_pack: documentos de %s: %s", pid, e)
        docs = []
    creds = []
    try:
        from core import credentials as CR
        if CR.is_configured():
            creds = CR.list_group(grupo) or []
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("handover_pack: credenciales de %s: %s", grupo, e)
    _quien = H.quienes_trabajaron(ctx)               # v767 · BGL04: los mismos que comprueba (l)
    plan = ficheros_de(filas, docs, creds, _quien, ctx.get("nombres") or {}, _calculos(pid))
    resto = no_van(docs, plan)
    incluidos, fuera, n = {}, [], 0
    por_clave = {f["clave"]: f for f in filas}
    for f in filas:                                 # en el orden del índice
        for x in plan.get(f["clave"], []):
            if acumulado >= LIMITE_BYTES:
                fuera.append(x["nombre"])
                continue
            try:
                datos = bajar(x["drive"])
            except Exception as e:
                logger.warning("handover_pack: no se pudo bajar %s: %s", x["nombre"], e)
                fuera.append(x["nombre"])
                continue
            if not datos:
                fuera.append(x["nombre"])
                continue
            z.writestr("%s%s/%s" % (prefijo, carpeta(por_clave[f["clave"]]), x["nombre"]), datos)
            incluidos.setdefault(f["clave"], []).append(x["nombre"])
            acumulado += len(datos)
            n += 1
    pdf = indice_obra(prj, filas, res, malos, ctx.get("acts") or [], incluidos, fuera,
                      _empresa(grupo), preparado, fecha,
                      nota_l=nota_credenciales(_quien, creds, ctx.get("nombres") or {}), resto=resto)
    z.writestr("%s00 Index %s.pdf" % (prefijo, seguro(pid)), pdf)
    _orden = sorted(filas, key=lambda x: (x["letra"] == "FC", x["letra"]))
    return {"res": res, "n": n, "fuera": fuera, "resto": resto, "incluidos": incluidos, "bytes": acumulado,
            "faltan": [f["letra"] for f in _orden if f["estado"] == H.FALTA],
            "parciales": [f["letra"] for f in _orden if f["estado"] == H.PARCIAL]}


def huella_obra(pid, grupo, prj=None) -> str:
    """v761 · A1 · Lo que decide el contenido del paquete de UNA obra, sin bajar nada de Drive (todo de lecturas ya
    cacheadas): los requisitos con su estado, lo que no cuadra, QUÉ archivo va en cada carpeta (con su DriveID: una
    revisión o un borrado lo cambian), las fechas reales, la cabecera, la empresa y el día (el índice lo lleva).
    Un error de lectura se propaga: sin comprobarlo, `preparado.vigente` no ofrece el archivo."""
    from core import clock
    from core import handover_ui as HU
    from core import preparado
    from core import projects as P
    prj = prj or P.get_project(pid) or {}
    ctx = HU.contexto(pid, grupo, prj, estricto=True)
    filas = H.estado(ctx)
    docs = P.documentos_vigentes(pid) or []
    creds = []
    from core import credentials as CR
    if CR.is_configured():
        creds = CR.list_group(grupo) or []
    plan = ficheros_de(filas, docs, creds, H.quienes_trabajaron(ctx), ctx.get("nombres") or {}, _calculos(pid))    # v767
    acts = [[a.get(k) for k in ("Order", "Name", "Progress", "ActualStartDate", "ActualEndDate")]
            for a in (ctx.get("acts") or [])]
    cab = [prj.get(k) for k in ("ID", "Name", "Client", "Location", "NS", "Status", "StartDate", "EndDateEst")]
    return preparado.huella(cab, [[f["clave"], f["estado"], f["detalle"]] for f in filas],
                            [str(m.get("texto", m) if isinstance(m, dict) else m) for m in H.incoherencias(ctx)],
                            plan, acts, clock.today(grupo).isoformat(), _empresa(grupo), no_van(docs, plan),
                            nota_credenciales(H.quienes_trabajaron(ctx), creds, ctx.get("nombres") or {}))


def huella_agrupacion(ag, grupo, proys) -> str:
    """v761 · A1 · La del EDIFICIO: su nombre y, en orden, la de cada ascensor (quitar uno del grupo la cambia)."""
    from core import preparado
    return preparado.huella(str(ag.get("ID", "")), str(ag.get("Name", "")),
                            [[str(p.get("ID", "")), str(p.get("Name", "")), huella_obra(str(p.get("ID", "")), grupo, p)]
                             for p in (proys or [])])


def paquete_obra(pid, grupo, prj=None, preparado="", bajar=None) -> dict:
    """`{zip, nombre, n, fuera, res}` del paquete de UNA obra."""
    from core import clock
    from core import projects as P
    prj = prj or P.get_project(pid) or {}
    hoy = clock.today(grupo)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        r = _meter_obra(z, pid, grupo, prj, preparado, hoy.strftime("%d/%m/%Y"), bajar or _bajar_drive)
    return {"zip": buf.getvalue(), "nombre": "Handover %s %s.zip" % (seguro(pid), hoy.isoformat()),
            "n": r["n"], "fuera": r["fuera"], "resto": r["resto"], "res": r["res"]}


def paquete_agrupacion(ag, grupo, preparado="", bajar=None, proys=None) -> dict:
    """`{zip, nombre, n, fuera, ascensores}` del paquete de un EDIFICIO: una carpeta por ascensor y un índice."""
    from core import clock
    from core import projects as P
    aid = str(ag.get("ID", ""))
    proys = proys if proys is not None else P.list_projects(grupo=grupo, agrupacion_id=aid, incluir_archivados=True)
    hoy = clock.today(grupo)
    fecha = hoy.strftime("%d/%m/%Y")
    buf = io.BytesIO()
    ascensores, fuera, n, acum = [], [], 0, 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in proys:
            pid = str(p.get("ID", ""))
            car = seguro("%s %s" % (pid, p.get("Name", "")), 90)
            r = _meter_obra(z, pid, grupo, p, preparado, fecha, bajar or _bajar_drive, prefijo=car + "/",
                            acumulado=acum)
            acum = r["bytes"]
            n += r["n"]
            fuera += ["%s: %s" % (pid, x) for x in r["fuera"]]
            ascensores.append({"pid": pid, "nombre": str(p.get("Name", "") or pid), "carpeta": car, "res": r["res"],
                               "faltan": r["faltan"], "parciales": r["parciales"]})
        _nom = str(ag.get("Name", "") or aid)
        z.writestr("00 Index %s.pdf" % seguro(_nom), indice_edificio(_nom, ascensores, _empresa(grupo), preparado, fecha))
    return {"zip": buf.getvalue(), "nombre": "Handover %s %s.zip" % (seguro(_nom), hoy.isoformat()),
            "n": n, "fuera": fuera, "ascensores": ascensores}
