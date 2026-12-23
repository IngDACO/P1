# -*- coding: utf-8 -*-
"""Expediente de entrega: la pantalla y el recolector de hechos (v506).

`core/handover.py` es puro y no busca nada. Aquí se reúne el contexto de la obra desde
las hojas que ya están cacheadas y se pinta el resultado.

⚠️ El texto de la pantalla dice lo que el expediente ES: el registro del instalador con
sus huecos señalados, **no** un certificado. Prometer cumplimiento en la interfaz sería
la forma más rápida de meter a un cliente en un problema.
"""
import json
import logging

import streamlit as st

from core import flash
from core import handover as H
from core import projects as P
from core.fallos import LecturaFallida
from core.i18n import t
from core.maps import literal_md

logger = logging.getLogger(__name__)


def _params(prj) -> dict:
    try:
        return json.loads(prj.get("ParamsJSON", "") or "{}") or {}
    except Exception:
        return {}


def asistencia(pid, grupo, prj, estricto=False) -> dict:
    """v694 · H25 del ciclo 6: las charlas con sus asistentes (`prestarts`), quién fichó aquí con su último día
    (`trabajaron`) y TODOS sus días (`dias_fichados`). Aparte del expediente para que la ficha diga quién firmó la
    charla sin fichar sin leer lo demás. Cada fuente en su `try`, como `contexto`."""
    # Pre-starts: `Attendees` trae el LOGIN de cada asistente; un invitado o
    # subcontratista lo trae vacío y no se le exige certificado propio.
    prestarts = []
    try:
        from core import prestart as PS
        if PS.is_configured():
            for r in (PS.list_prestarts(pid) or []):
                try:
                    _a = json.loads(r.get("Attendees", "") or "[]") or []
                except Exception:
                    _a = []
                prestarts.append({"Date": r.get("Date", ""), "DriveID": str(r.get("DriveID", "") or "").strip(),
                                  "Attendees": [str(x.get("usuario", "") or "").strip()
                                                for x in _a if isinstance(x, dict)
                                                and str(x.get("usuario", "") or "").strip()]})
    except Exception as e:
        _sin_dato(e, estricto)
    trabajaron, dias = {}, {}
    try:
        from core import timeclock as TC
        _nom = P.nombre_de_respaldo(pid, prj.get("Name", "") or "", grupo)    # v767 · AIL04
        for r in (P._fichajes_visibles(grupo) or []):
            if not TC.es_del_proyecto(r, pid, _nom):
                continue
            _u = str(r.get("User", "") or "").strip()
            _d = str(r.get("Clock In", "") or "")[:10]
            if _u and _d:
                trabajaron[_u] = max(trabajaron.get(_u, ""), _d)
                dias.setdefault(_u, set()).add(_d)
    except Exception as e:
        _sin_dato(e, estricto)
    return {"prestarts": prestarts, "trabajaron": trabajaron,
            "dias_fichados": {u: sorted(v) for u, v in dias.items()}}


def _sin_dato(e, estricto) -> None:
    """Una fuente del expediente que falla. En PANTALLA resta un dato (v506). En el PAQUETE (`estricto`), si no se pudo
    LEER, se para: v769 · PRB-12, el PDF que se manda al constructor decía «Not uploaded yet» con el certificado en Files."""
    if estricto and isinstance(e, LecturaFallida):
        raise e
    logger.warning("handover_ui: una fuente del expediente: %s", e)


def _con_plomada(pid) -> bool:
    try:
        from core import toolruns as TR
        return any(str(r.get("Tool", "")) == "plomada" for r in TR.list_for(pid))
    except Exception as e:
        logger.warning("handover_ui: los cálculos de %s: %s", pid, e)
        return False


def contexto(pid, grupo, prj, estricto=False) -> dict:
    """Los hechos de la obra, reunidos de lo que ya está cacheado.

    ⚠️ Cada fuente va en su propio `try`: el expediente es justo la pantalla que se abre
    cuando algo va mal, así que una hoja caída tiene que restarle un dato, no tumbarla.
    """
    _p = _params(prj)
    try:
        _mx = json.loads(prj.get("MatrixJSON", "") or "[]") or []
    except Exception:
        _mx = []

    acts = []
    try:
        acts = P.list_activities(pid) or []
    except Exception as e:
        _sin_dato(e, estricto)

    _as = asistencia(pid, grupo, prj, estricto)             # v694 · las charlas y los días fichados, aparte
    prestarts = _as["prestarts"]

    # v636 · Los días trabajados sin su registro, y los checklists del false car
    false_car, checks_fc, sin_ps, sin_fc = False, [], [], []
    try:
        from core import falsecar as FC
        false_car = FC.tiene(prj)
        checks_fc = [dict(r) for r in FC.de_obra(pid)] if false_car else []
        _dias = FC.dias_sin_registro(grupo, dias=None, pid=pid)
        sin_ps = [x["fecha"] for x in _dias if "prestart" in x["falta"]]
        sin_fc = [x["fecha"] for x in _dias if "falsecar" in x["falta"]]
    except Exception as e:
        _sin_dato(e, estricto)

    # Quién trabajó de verdad aquí, con su último día
    trabajaron = _as["trabajaron"]

    # Credenciales de esa gente: {login: [vencimiento, …]}
    creds = {}
    try:
        from core import credentials as CR
        if CR.is_configured():
            for c in (CR.list_group(grupo) or []):
                _u = str(c.get("User", "") or "").strip()
                if _u:
                    creds.setdefault(_u, []).append((str(c.get("Type", "") or "").strip(), c.get("ExpiryDate", "")))     # v779 · PRB-06
    except Exception as e:
        _sin_dato(e, estricto)

    # Documentos subidos contra un ítem del expediente
    docs = {}
    try:
        _vig = P.documentos_vigentes(pid) or []            # v748 · la revisión vigente (D2a)
        # v779 · PRB-05: un registro cuenta con su PDF si ese PDF está en Files (no basta con la fila)
        _en_files = {str(d.get("DriveID", "") or "").strip() for d in _vig}
        for x in prestarts + checks_fc:
            x["PDF"] = str(x.get("DriveID", "") or "").strip() in _en_files - {""}
        for d in _vig:
            _it = str(d.get("HandoverItem", "") or "").strip()
            if _it:
                docs[_it] = str(d.get("Name", "") or "")
    except Exception as e:
        _sin_dato(e, estricto)

    # v559 · los NOMBRES de la gente, para los textos («no certificate: Admin2» salía con el
    # login). `handover` es módulo HOJA y no busca nada: se le pasan aquí.
    nombres = {}
    try:
        from core import auth as _A
        nombres = _A.etiqueta_usuarios(_A.list_users())
    except Exception as e:
        _sin_dato(e, estricto)

    return {
        "params": _p, "matrix": _mx,
        # La plomada se calcula del survey: si hay `LengthTemplate`, se midió.
        # v779 · PRB-05: o si hay un cálculo de Plumb line guardado en la obra (el índice decía «no plumb verification» con él dentro)
        "plumb_ok": bool(P._num(_p.get("LengthTemplate"))) or _con_plomada(pid),
        "certs_req": [x.strip() for x in str(prj.get("RequiredCerts", "") or "").split(";") if x.strip()],
        "acts": acts, "prestarts": prestarts, "sin_prestart": sin_ps,
        "false_car": false_car, "checks_fc": checks_fc, "sin_falsecar": sin_fc,
        "trabajaron": trabajaron, "dias_fichados": _as["dias_fichados"],      # v694 · H25
        "credenciales": creds, "docs": docs,
        "asignados": [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()],
        "nombres": nombres,
    }


_ICONO = {H.OK: ":green[:material/check_circle:]",
          H.PARCIAL: ":orange[:material/pending:]",
          H.FALTA: ":red[:material/cancel:]"}


def render(pid, grupo, prj, editable=True, key_prefix="ho"):
    """Sección «Handover file» del detalle de la obra."""
    ctx = contexto(pid, grupo, prj)
    filas = H.estado(ctx)
    res = H.resumen(filas)
    malos = H.incoherencias(ctx)

    _tit = t("Handover file — {ok} of {n} items on file", ok=res["ok"], n=res["total"])
    with st.expander(f":material/inventory: {_tit}", expanded=False, key=f"{key_prefix}_exp_ho_{pid}"):
        st.caption(t("What this company has to keep for five years, gathered here with the "
                     "gaps flagged. ⚠️ This is **not** a compliance certificate: the "
                     "certifier's, the electrical and the Safe-to-Operate certificates are "
                     "issued by third parties."))

        c1, c2, c3 = st.columns(3)
        c1.metric(t("On file"), res["ok"])
        c2.metric(t("Partial"), res["parcial"])
        c3.metric(t("Missing"), res["falta"])

        # ⚠️ Los cruces van ARRIBA: una contradicción entre dos datos que sí tenemos es
        # más grave que un documento que aún no ha llegado, y es lo único que nadie más
        # puede decir. Enterrarla bajo la tabla sería desperdiciarla.
        if malos:
            st.markdown(t("**:material/warning: What does not add up**"))
            for m in malos:
                st.warning(":material/priority_high: " + m["texto"])

        st.markdown(t("**The thirteen items, plus the false car**") if ctx.get("false_car")
                    else t("**The thirteen items**"))
        for f in filas:
            _org = t("we can evidence it") if f["fuente"] == H.COPEX else t("third party")
            st.markdown("%s **(%s)** %s — %s  \n&nbsp;&nbsp;&nbsp;:gray[%s · %s]"
                        % (_ICONO[f["estado"]], f["letra"], f["nombre"],
                           f["detalle"], _org, f.get("nota", "") or _org),
                        unsafe_allow_html=True)

        _faltan = [f for f in filas if f["fuente"] == H.TERCERO and f["estado"] != H.OK]
        if editable and _faltan:
            st.markdown(t("**Attach a third-party document**"))
            # ⚠️ v770 · PRB-03: con GENERACIÓN en la clave (como «Upload document», v559) y sin requisito elegido de entrada. Al
            # guardar, ese requisito sale de la lista, el selector pasaba al siguiente y el archivo seguía puesto: otro toque
            # lo adjuntaba al SIGUIENTE, y el expediente daba por entregado un documento que no existe.
            _kg = f"_{key_prefix}_upgen_{pid}"
            _gen = int(st.session_state.get(_kg, 0))
            with st.form(f"{key_prefix}_up_{pid}_{_gen}", enter_to_submit=False):
                _op = {f["nombre"]: f["clave"] for f in _faltan}
                _sel = st.selectbox(t("Which item does it evidence?"), list(_op.keys()), index=None,
                                    placeholder=t("— choose the item —"), key=f"{key_prefix}_item_{pid}_{_gen}")
                _fh = st.file_uploader(t("File"), key=f"{key_prefix}_file_{pid}_{_gen}")
                if st.form_submit_button(t(":material/upload: Attach"), width="stretch"):
                    if not _sel:
                        st.error(t("Choose which item it evidences."))
                    elif not _fh:
                        st.error(t("Choose a file first."))
                    else:
                        ok, msg = _subir(pid, _fh, _op[_sel])
                        if ok:
                            st.session_state[_kg] = _gen + 1
                        (flash.exito if ok else st.error)(msg)
                        if ok:
                            st.rerun()

        # v712 · el paquete (era «Generating the full file with every document embedded comes next»): decidido por el
        # usuario el 30/11, por obra y por edificio, con los tickets de quien trabajó (`core/handover_pack.py`)
        if editable:
            boton_paquete(pid, grupo, prj, key_prefix)


def _quien() -> str:
    a = st.session_state.get("auth") or {}
    return str(a.get("nombre") or a.get("usuario") or "")


def _descarga(clave, key, calcular):
    """El botón de bajar lo ya preparado (sin relanzar la página: `on_click="ignore"`) y lo que quedó fuera.

    ⚠️ v761 · A1 (Codex, T/V/AG/AW/BG: más de 20 casos): se ofrecía SIEMPRE lo preparado, aunque luego se añadiera un
    anexo, se subiera una revisión o se borrara un documento. Ahora va con la huella de lo que entró
    (`preparado.vigente`, `calcular` = la de AHORA): si cambió, el botón desaparece y se dice."""
    from core import preparado
    p, caducado, hora = preparado.vigente(clave, calcular)
    if caducado:
        st.warning(t(":material/update: The package changed since you prepared it at {h}: prepare it again.",
                     h=hora or "—"))
        return
    if not p:
        return
    st.download_button(t(":material/download: Download {f}", f=p["nombre"]), p["zip"], file_name=p["nombre"],
                       mime="application/zip", key=key, on_click="ignore", width="stretch")
    st.caption(t("{n} document(s) and the index PDF. What is missing is listed in the index.", n=p["n"]))
    if p.get("fuera"):
        st.warning(t(":material/warning: Not included (they could not be downloaded): {l}",
                     l=", ".join(p["fuera"][:8]) + (" …" if len(p["fuera"]) > 8 else "")))
    if p.get("resto"):                      # v779 · PRB-05: lo de Files que no va, dicho (un certificado subido sin su requisito…)
        st.caption(t(":material/folder_off: In Files and not in the package: {l}. To include one, upload it against its item above.",
                     l=", ".join(literal_md(x) for x in p["resto"][:12]) + (" …" if len(p["resto"]) > 12 else "")))


def boton_paquete(pid, grupo, prj, key_prefix="ho"):
    """«Prepare the handover package»: lo junta al pulsar (baja de Drive) y deja el botón de descarga."""
    from core import handover_pack as HP
    from core import preparado
    _k = f"_{key_prefix}_paq_{pid}"
    st.markdown(t("**:material/folder_zip: Handover package**"))
    st.caption(t("A ZIP with the index PDF (what is on file, partial and missing) and a folder per item with its "
                 "documents, including the certificates of everyone who worked here."))
    if st.button(t(":material/folder_zip: Prepare the handover package"), key=f"{key_prefix}_paq_{pid}",
                 width="stretch"):
        with st.spinner(t("Gathering the documents from Drive…")):
            try:
                _h = HP.huella_obra(pid, grupo, prj)          # v761 · ANTES de juntarlo: lo que entra
                preparado.guardar(_k, HP.paquete_obra(pid, grupo, prj, preparado=_quien()), _h, grupo)
            except Exception as e:
                logger.warning("handover_ui.boton_paquete %s: %s", pid, e)
                st.error(t("The package could not be prepared: {e}", e=e))
    _descarga(_k, f"{key_prefix}_paqdl_{pid}", lambda: HP.huella_obra(pid, grupo, prj))


def boton_paquete_agrupacion(ag, grupo, proys=None):
    """El paquete del EDIFICIO (una agrupación): una carpeta por ascensor y un índice conjunto (v712)."""
    from core import handover_pack as HP
    from core import preparado
    aid = str(ag.get("ID", ""))
    _k = f"_ag_paq_{aid}"
    if proys is None:
        proys = P.list_projects(grupo=grupo, agrupacion_id=aid, incluir_archivados=True)
    st.markdown(t("**:material/folder_zip: Handover package for the building**"))
    st.caption(t("One ZIP with a folder per lift (each with its index and documents) and an index for the "
                 "whole building."))
    if st.button(t(":material/folder_zip: Prepare the building's handover package"), key=f"ag_paq_{aid}",
                 width="stretch"):
        with st.spinner(t("Gathering the documents of every lift from Drive…")):
            try:
                _h = HP.huella_agrupacion(ag, grupo, proys)
                preparado.guardar(_k, HP.paquete_agrupacion(ag, grupo, preparado=_quien(), proys=proys), _h, grupo)
            except Exception as e:
                logger.warning("handover_ui.boton_paquete_agrupacion %s: %s", aid, e)
                st.error(t("The package could not be prepared: {e}", e=e))
    _descarga(_k, f"ag_paqdl_{aid}", lambda: HP.huella_agrupacion(ag, grupo, proys))


def _subir(pid, fh, item) -> tuple:
    """Sube el documento a Drive y lo registra contra su ítem del expediente."""
    try:
        from core import drive_store as DS
        if DS.no_es_lo_que_dice(fh.name, fh.getvalue()):
            return False, t("«{x}» is not a readable PDF: open it on your computer and export it again.", x=fh.name)
        did = DS.upload(pid, fh.name, fh.getvalue(), fh.type or "application/octet-stream")
        if not did:
            return False, t("The file could not be uploaded to Drive.")
        return P.add_document(pid, fh.name, "certificado", did,
                              st.session_state.get("auth", {}).get("usuario", ""),
                              handover_item=item)
    except Exception as e:
        return False, "%s: %s" % (t("Error attaching the document"), e)
