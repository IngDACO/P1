"""
UI de login, barra de usuario y paneles de gestión (propietario / administrador).
"""
from core.i18n import t, etiqueta as _etq
import functools
import time
from datetime import date, timedelta
from html import escape as _esc_html
import streamlit as st

from core.num import dmy as _dmy
import pandas as pd

from core import auth
from core import ui_common as ui
from core import clock
from core.maps import literal_md as _lit
from core import flash          # v365: mensajes que sobreviven al st.rerun()
from core import edicion, tabla
import logging

logger = logging.getLogger(__name__)   # v677 · `logger.warning`, la forma que los barridos de idioma saben que no es texto


def _contacto_uno(sel, key_prefix="cc"):
    """Email + vinculación de Telegram de UN usuario. El Telegram lo vincula el
    admin después de que el usuario pulse Start en el bot."""
    from core import notify
    rec = auth.get_user(sel)
    em  = st.text_input(t(":material/mail: Email"), value=str(rec.get("Email", "")), key=f"{key_prefix}_em")
    # ⚠️ v557 · lo que NO es un correo se dice al momento (también el que ya estaba
    # guardado: «driver 1»), y una probable errata se pregunta antes de guardarla.
    _rv = auth.revisar_email(em)
    _forzar = False
    if not _rv["ok"]:
        st.error(":material/error: " + _rv["motivo"])
    elif _rv["sugerencia"]:
        st.warning(t(":material/help: Did you mean **{x}**?", x=_rv["sugerencia"]))
        _forzar = st.checkbox(t("The address is correct as written"), key=f"{key_prefix}_emok")
    if st.button(t("Save email"), key=f"{key_prefix}_emb"):
        if _rv["sugerencia"] and not _forzar:
            st.error(t("Check the address, or tick «The address is correct as written»."))
        else:
            ok, msg = auth.set_contact(sel, email=em)
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()
    st.markdown(t("**:material/send: Telegram**"))
    tg = str(rec.get("TelegramChatID", "")).strip()
    if not notify.telegram_configured() or not notify.bot_username():
        # ⚠️ v368: antes esto era un callejón sin salida. Decía «no configurado» y ya:
        # ningún botón para vincular, y el usuario de campo quedaba bloqueado en la
        # entrada exigiéndosele justo esto. Ahora se dice que NO se le exige (el
        # bloqueo de `app.py` solo pide los canales que existen) y se ofrece la salida
        # manual, por si el chat_id se consiguió por otra vía.
        st.caption(t(":material/info: Telegram is not configured on this installation (the bot is missing from Secrets), so it is **not required** to sign in. Email is enough."))
        with st.expander(t("Enter the chat_id by hand"), icon=":material/edit:", key=f"{key_prefix}_exp_tgman"):
            _man = st.text_input(t("Telegram chat ID"), value=tg, key=f"{key_prefix}_tgman",
                                 help=t("Only if you already have it another way. With no bot configured the app cannot send them anything."))
            if st.button(t("Save chat_id"), key=f"{key_prefix}_tgmanb"):
                ok, msg = auth.set_contact(sel, telegram=_man.strip())
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
    elif tg:
        st.success(t(":material/check_circle: Telegram linked."))
        if st.button(t("Unlink Telegram"), key=f"{key_prefix}_tgu"):
            _okt, _mt = auth.set_contact(sel, telegram="")
            if not _okt:                    # v742 · decía nada y seguía vinculado
                flash.error(t("Telegram was not unlinked: {e}", e=_mt))
            st.rerun()
    else:
        bot  = notify.bot_username()
        # v653 · un código ALEATORIO por persona y sesión, de un solo uso (era el nombre de
        # usuario, que se adivina: ver `notify.codigo_vinculo`)
        _kcod = f"_tg_codigo_{sel}"
        if not st.session_state.get(_kcod):
            st.session_state[_kcod] = notify.codigo_vinculo()
        code = st.session_state[_kcod]
        if not notify.exige_telegram_campo():
            # v613 · decisión del usuario: POR AHORA no se exige para entrar (pruebas con usuarios
            # ficticios); vincularlo sigue sirviendo para que les lleguen los avisos por Telegram.
            st.caption(t(":material/info: For now Telegram is **optional** to sign in (the email is "
                         "enough). Link it so their notices also arrive by Telegram."))
        st.caption(t("1) The user opens the bot and presses **Start** (send them this link):"))
        st.code(f"https://t.me/{bot}?start={code}")
        # ⚠️ Telegram SOLO manda el `/start <código>` cuando el chat es NUEVO. Si esa
        # persona ya había hablado con el bot, al abrir el enlace no hay botón Start
        # —hay caja de texto— y no se envía nada: por eso «ya di start» y no conecta.
        # v653 · el emparejado es EXACTO: el código a secas o «/start código».
        st.caption(t("If they had already used the bot there is no **Start** button: "
                     "then they just send this text as a normal message in the chat:"))
        st.code(code)
        st.caption(t("2) Once they have, press:"))
        if st.button(t(":material/link: Link this user's Telegram"), key=f"{key_prefix}_tgl"):
            _d = notify.telegram_diagnostico(code)
            _okt, _mt = (auth.set_contact(sel, telegram=_d["chat_id"]) if _d.get("chat_id") else (False, ""))
            if _d.get("chat_id") and not _okt:  # v742 · lo encontró y NO se guardó: decía «linked»
                st.error(t("Telegram found, but it could not be saved: {e}. Press it again.", e=_mt))
            elif _d.get("chat_id"):
                st.session_state.pop(_kcod, None)       # v653 · de un solo uso
                # v653 · de QUIÉN es el chat que quedó, para que se vea si no es esa persona
                flash.exito(t(":material/check_circle: Telegram linked: {n}.",
                              n=_d.get("nombre") or t("(no name on Telegram)")))
                st.rerun()
            elif _d.get("motivo") == "webhook":
                # ⚠️ El caso que no daba NI TRAZA: con un webhook activo Telegram
                # responde 409 y `getUpdates` no puede leer nada, nunca.
                st.error(t("The bot has a **webhook** active, so the app cannot read its "
                           "messages: linking will never work until it is removed "
                           "(deleteWebhook). Meanwhile you can enter the chat_id by hand."))
            elif _d.get("motivo") == "sin_token":
                st.error(t("There is no bot configured (TELEGRAM_BOT_TOKEN)."))
            elif _d.get("motivo") == "sin_mensajes":
                st.error(t("Telegram has no pending message for the bot: nothing arrived. "
                           "Check they opened THIS bot and sent the text above."))
            elif _d.get("motivo") == "sin_codigo":
                st.error(t("{n} message(s) arrived, but none carries the code **{c}**. "
                           "The most common reason: they had already used the bot, so "
                           "pressing the link sends nothing — ask them to send the text "
                           "above as a normal message.", n=_d.get("n_updates", 0), c=code))
            else:
                st.error(t("Telegram could not be reached: {e}",
                           e=_d.get("detalle", "") or "?"))


def _fecha_input(col, label, valor_actual="", *, key):
    """Selector de fecha OPCIONAL para credenciales (v185). Precarga `valor_actual`
    (texto de la hoja) y devuelve ISO 'YYYY-MM-DD', o '' si se deja vacío. Al guardar
    siempre en ISO, un typo ya no puede desactivar en silencio la alerta de vencimiento."""
    from core import credentials as C
    import datetime as _dt
    lo, hi = _dt.date(2000, 1, 1), _dt.date(2100, 12, 31)
    ini = C._parse(valor_actual) if valor_actual else None
    if ini and not (lo <= ini <= hi):
        ini = None
    d = col.date_input(label, value=ini, key=key, format="DD/MM/YYYY",   # v557
                       min_value=lo, max_value=hi)
    return d.isoformat() if d else ""


_MOTIVO_LECTURA = {
    "no_key": "The assistant is not available here: fill it in by hand.",
    "unreadable": "The assistant could not see a credential in that file: fill it in by hand.",
    "nothing": "The assistant could not read anything useful on that card: fill it in by hand.",
    "image": "That photo could not be opened: try a JPG or PNG, or fill it in by hand.",
    "too_big": "That PDF is too big to read (over 5 MB): fill it in by hand.",
}


def _poner_lectura(kp, cg, lec) -> None:
    """v757 · D9: lo leído de la tarjeta, ASIGNADO a los campos del alta antes de pintarse (trampa 31). Solo lo que se
    leyó: un campo vacío en la lectura no pisa lo que ya hubiera."""
    if lec.get("tipo"):
        st.session_state[f"{kp}_tipo"] = lec["tipo"]
    if lec.get("tipo_otro"):
        st.session_state[f"{kp}_tipootro"] = lec["tipo_otro"]
    if lec.get("numero"):
        st.session_state[f"{kp}_num_{cg}"] = lec["numero"]
    if lec.get("clase"):
        st.session_state[f"{kp}_clase"] = lec["clase"]
    if lec.get("emision"):
        st.session_state[f"{kp}_emi_{cg}"] = lec["emision"]
    if lec.get("vencimiento"):
        st.session_state[f"{kp}_ven_{cg}"] = lec["vencimiento"]


def lectura_tarjeta(arch, clave, grupo) -> tuple:
    """v757 · D9 del tracker: la IA lee la foto de una credencial UNA vez por archivo (por su huella: cada pasada lo
    trae otra vez). `(lectura | None, motivo | None, recien_leida)`. La usan el alta (aquí) y «Renew» del Home."""
    import hashlib
    from core import credencial_lectura as CLX
    if arch is None:
        st.session_state.pop(clave, None)
        return None, None, False
    datos = arch.getvalue()
    sha = hashlib.sha256(datos).hexdigest()
    lec = st.session_state.get(clave) or {}
    nueva = lec.get("sha") != sha
    if nueva:
        if not CLX.disponible():
            lec = {"sha": sha, "motivo": "no_key"}
        else:
            with st.spinner(t("Reading the card…")):
                _l, _i = CLX.leer(datos, getattr(arch, "type", "") or "", hoy=clock.today(grupo))
            lec = {"sha": sha, "lectura": _l, "motivo": None if _l else _i}
        st.session_state[clave] = lec
    return lec.get("lectura"), lec.get("motivo"), nueva


def aviso_sin_lectura(motivo) -> None:
    """Por qué no hay lectura de la tarjeta, y que se rellena a mano (v757)."""
    _m = str(motivo or "")
    st.caption(":material/edit: " + (t(_MOTIVO_LECTURA[_m]) if _m in _MOTIVO_LECTURA else
                                      t("The card could not be read right now ({m}): fill it in by hand.", m=_m)))


def aviso_titular(titular, nombre) -> None:
    """El nombre impreso en la tarjeta, y un aviso si no se parece al de la persona (v757)."""
    from core import credencial_lectura as CLX
    if not titular:
        return
    if CLX.parecido_nombre(titular, nombre):
        st.caption(t(":material/badge: Name on the card: {n}.", n=_lit(titular)))
    else:
        st.warning(t(":material/person_alert: The name on the card is **{n}**, not {p}: is it this person's "
                     "card?", n=_lit(titular), p=_lit(nombre)))


def _leer_tarjeta(arch, kp, cg, grupo, usuario) -> None:
    """v757 · D9 del tracker: lee la tarjeta subida en el alta y rellena los campos UNA vez (luego manda lo que la
    persona corrija); dice qué leyó, el nombre de la tarjeta, las otras clases de la misma tarjeta y lo que no valía.
    Sin clave o sin lectura, se rellena a mano."""
    _l, _m, nueva = lectura_tarjeta(arch, f"_crlec_{kp}_{cg}", grupo)
    if arch is None:
        return
    if not _l:
        aviso_sin_lectura(_m)
        return
    if nueva:
        _poner_lectura(kp, cg, _l)
    _partes = [x for x in (
        (_l.get("tipo_otro") or _l.get("tipo", "")) if _l.get("tipo") else "",
        t("No. {n}", n=_l["numero"]) if _l.get("numero") else "",
        f"{t('class')} {_l['clase']}" if _l.get("clase") else "",
        t("issued {d}", d=_dmy(_l["emision"].isoformat())) if _l.get("emision") else "",
        t("expires {d}", d=_dmy(_l["vencimiento"].isoformat())) if _l.get("vencimiento") else "",
    ) if x]
    st.info(t(":material/auto_awesome: **Read from the card:** {x}. Check it below and press **Add**.",
              x=_lit(" · ".join(_partes)) if _partes else "—"))
    try:
        _nom = str((auth.get_user(usuario) or {}).get("Name") or usuario)
    except Exception:
        _nom = usuario
    aviso_titular(str(_l.get("titular") or ""), _nom)
    if _l.get("otras"):
        st.caption(t(":material/library_add: The same card also shows {x}: add each one as its own credential.",
                     x=", ".join(_l["otras"])))
    if _l.get("descartado"):
        st.caption(t(":material/help: Some of what was read did not make sense and was left empty ({x}): fill it in "
                     "from the card.", x=", ".join({"type": t("Type"), "issued": t("Issued"), "expiry": t("Expiry")}.get(x, x)
                                         for x in _l["descartado"])))


def _estado_cred(C, vence) -> str:
    """v627 · El estado de una credencial, dicho con su fecha: «expiring» no decía cuándo, y es lo
    primero que se pregunta en una obra."""
    _s, _n, _f = C.status(vence), C.dias_para(vence), _dmy(vence)
    # v756 · #16 del tracker: y su nivel de aviso, «Important» (vencida o ≤ 30 d) o «Low» (de 31 d a 2 meses)
    _imp = " · " + t(":red[**Important**]")
    if _s == "vencido":
        return t(":red[:material/cancel:] **Expired** on {f}", f=_f) + _imp
    if _s == "por_vencer":
        return (t(":orange[:material/schedule:] **Expires today**") if _n == 0 else
                t(":orange[:material/schedule:] **Expires tomorrow**") if _n == 1 else
                t(":orange[:material/schedule:] **Expires in {n} days** · {f}", n=_n, f=_f)) + _imp
    if _s == "vigente" and C.nivel(_n) == C.NIVEL_BAJO:
        return t(":blue[:material/event_upcoming:] Valid until {f} · expires in {n} days", f=_f, n=_n) + " · " + t(":blue[Low]")
    if _s == "vigente":
        return t(":green[:material/check_circle:] Valid until {f}", f=_f)
    return t(":material/all_inclusive: No expiry")


def _boton_doc(r, clave, etiqueta):
    """El documento de una credencial. ⚠️ v627 · DIFERIDO (`data` es una función, v623): con los
    bytes se bajaban de Drive TODOS en cada pasada, y el que fallaba desaparecía sin decir nada."""
    from core import drive_store
    _did = str(r.get("DriveID", "")).strip()
    st.download_button(etiqueta, data=lambda: drive_store.download(_did),
                       file_name=r.get("File") or f"{r.get('ID')}", mime="application/octet-stream",
                       key=clave, on_click="ignore")


def _tarjetas_cred(C, creds, key_prefix):
    """v627 · El campo, una tarjeta por credencial con lo vencido primero: es lo que se enseña en
    una obra, y en la tabla a 375 px el número salía cortado."""
    _orden = {"vencido": 0, "por_vencer": 1, "vigente": 2}
    for r in sorted(creds, key=lambda x: (_orden.get(C.status(x.get("ExpiryDate")), 3),
                                          C.dias_para(x.get("ExpiryDate")) or 0)):
        with st.container(border=True):
            st.markdown(f"**{_lit(r.get('Type'))}**")
            st.markdown(_estado_cred(C, r.get("ExpiryDate")) if C.completa(r) else
                        t(":orange[:material/report:] **Incomplete**: ask the office to fix it"))
            _d = []
            if str(r.get("Number", "")).strip():
                _d.append(t("No. {x}", x=_lit(r.get("Number"))))
            if str(r.get("Class", "")).strip():
                _d.append(t("Class {x}", x=_lit(r.get("Class"))))
            if str(r.get("IssueDate", "")).strip():
                _d.append(t("Issued {f}", f=_dmy(r.get("IssueDate"))))
            if _d:
                st.caption(" · ".join(_d))
            if str(r.get("DriveID", "")).strip():
                _boton_doc(r, f"{key_prefix}_dl_{r.get('ID')}",
                           t(":material/download: Download the document"))


def render_credenciales(usuario, grupo, editable=False, key_prefix="cr"):
    """Tickets/credenciales de un usuario. editable=True → admin gestiona (agregar/editar/
    eliminar, subir foto/documento); editable=False → solo lectura (el propio usuario)."""
    from core import credentials as C
    from core import theme as T
    if not C.is_configured():
        st.info(t("Credentials need Google Sheets configured."))
        return
    creds = C.list_for(usuario)
    if creds:
        # KPIs de un vistazo (v186): vigentes / por vencer / vencidas.
        # v627 · ACTIVAS, y de 2 en 2 en el móvil: las cuatro apiladas empujaban la tabla a 834 px.
        # v633 · Por FILA: lo que no vence no entraba en ninguna cifra (1 + 1 + 1 de 4).
        _sts = [C.estado(r) for r in creds]
        _kf = f"_cred_filtro_{usuario}"
        _f = st.session_state.get(_kf, "")
        # ⚠️ v628 · TRES líneas: el tema solo agranda la cifra si lleva pie (`p:nth-child(2):not(
        # :last-child)`); con dos, el número salía a 12 px y en gris, como un pie (medido).
        _kp = [("", t("Credentials"), len(creds), t("on record")),
               ("vigente", t(":material/check_circle: Valid"), _sts.count("vigente"),
                t("up to date")),
               ("por_vencer", t(":material/schedule: Expiring"), _sts.count("por_vencer"),
                t("within 30 days · Important")),
               # v756 · #16: el nivel bajo, de 31 días a 2 meses (siguen vigentes: también cuentan en «Valid»)
               ("bajo", t(":material/event_upcoming: Soon"), sum(1 for r in creds if C.nivel_de(r) == C.NIVEL_BAJO),
                t("within 2 months · Low")),
               ("vencido", t(":material/cancel: Expired"), _sts.count("vencido"),
                t("need renewing"))]
        if _sts.count("incompleta"):
            _kp.append(("incompleta", t(":material/report: Incomplete"), _sts.count("incompleta"),
                        t("need fixing")))
        st.markdown(T.por_fila("cpx_cred_kpis", len(_kp) if len(_kp) <= 5 else 3), unsafe_allow_html=True)
        with st.container(key="cpx_cred_kpis"):
            for _col, (_s, _l, _v, _pie) in zip(st.columns(len(_kp)), _kp):
                if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_cred_{_s or 'todas'}",
                               width="stretch"):
                    st.session_state[_kf] = "" if _f == _s else _s
                    st.rerun()
        _vis = [r for r in creds if not _f or (C.nivel_de(r) == C.NIVEL_BAJO if _f == "bajo" else C.estado(r) == _f)]
        if _f and not _vis:
            st.caption(t("None in this state."))
        if not editable:
            _tarjetas_cred(C, _vis, key_prefix)
        elif _vis:
            # ⚠️ v478 · ORDEN pensado para el móvil: lo que se mira primero, primero
            # (Tipo · Estado · Vence), y lo de contexto detrás. No se oculta ninguna: es
            # priorizar, no encoger — a 375 px encoger recorta el texto SIN avisar (v408).
            st.dataframe(pd.DataFrame([{
                "Tipo": r.get("Type"),
                "Estado": (_etq(C.estado(r)).capitalize() if r.get("ExpiryDate") or not C.completa(r)
                           else t("No expiry")),
                "Vence": _dmy(r.get("ExpiryDate")),
                "Alert": C.etiqueta_nivel(C.nivel_de(r)) or "—",          # v756 · #16: Important / Low
                "Number": r.get("Number"),
                "Clase": r.get("Class"), "Issued": _dmy(r.get("IssueDate")),
            } for r in _vis]), hide_index=True, width="stretch",
                # ⚠️ `Tipo` ANCLADA: es la identidad, y sin anclar se escapa por la
                # izquierda justo cuando alguien se desplaza a mirar la fecha.
                column_config=tabla.cfg(extra={"Tipo": st.column_config.TextColumn(
                    t("Type"), pinned=True)}))
        # Documentos adjuntos agrupados (antes: botones sueltos apilados bajo la tabla)
        _docs = [r for r in creds if str(r.get("DriveID", "")).strip()]
        if _docs and editable:
            with st.expander(t(":material/download: Documents ({n})", n=len(_docs)),
                             key=f"{key_prefix}_exp_docs"):
                for r in _docs:
                    _boton_doc(r, f"{key_prefix}_dl_{r.get('ID')}",
                               f":material/download: {_lit(r.get('Type'))} — {_lit(r.get('File'))}")
    else:
        st.caption(t("No credentials recorded."))

    if not editable:
        return
    admin_usr = st.session_state.get("auth", {}).get("usuario", "")

    with st.expander(t("Add credential"), icon=":material/add_circle:", key=f"{key_prefix}_exp_addcred"):
        # ⚠️ v557 · como el alta de usuarios: `clear_on_submit=True` borraba lo escrito
        # también cuando `C.add` fallaba. Se conserva, y se vacía solo al guardar
        # (formulario por generación).
        _cg = st.session_state.get(f"_crgen_{key_prefix}", 0)
        # ⚠️ v757 · D9 del tracker: la foto va PRIMERO y FUERA del formulario. Al subirla, la IA lee la tarjeta y
        # rellena los campos de abajo (se ASIGNAN antes de pintarse, trampa 31); la persona los comprueba y pulsa
        # «Add»: nada se guarda solo. Dentro del formulario no habría pasada hasta el envío.
        arch = st.file_uploader(t("Photo or document of the card (optional)"),
                                type=["pdf", "png", "jpg", "jpeg"], key=f"{key_prefix}_file_{_cg}",
                                help=t("The assistant reads it and fills in the fields below. Check them and "
                                       "press Add: nothing is saved until you do."))
        _leer_tarjeta(arch, key_prefix, _cg, grupo, usuario)
        # 'Tipo' va FUERA del form (v189): así, al cambiarlo, la app se re-renderiza
        # y podemos mostrar solo los campos que aplican — "especifica" para 'Otro' y
        # "Clase" solo para licencia de conducir. Dentro de un form no hay rerun hasta
        # el submit, así que ahí no se puede condicionar. El Tipo queda seleccionado
        # tras agregar (cómodo para cargar varias del mismo tipo).
        tipo = st.selectbox(t("Type"), C.CATALOGO, key=f"{key_prefix}_tipo")
        _es_otro = (tipo == "Other")
        _es_lic  = (tipo == "Driver License")
        tipo_otro = (st.text_input(t("Specify the type"), key=f"{key_prefix}_tipootro")
                     if _es_otro else "")
        with st.form(f"{key_prefix}_add_{usuario}_{_cg}", clear_on_submit=False, enter_to_submit=False):
            if _es_lic:
                c1, c2 = st.columns(2)
                num   = c1.text_input(t("Number"), key=f"{key_prefix}_num_{_cg}")
                clase = c2.selectbox(t("Class (licence)"), C.CLASES_LICENCIA, key=f"{key_prefix}_clase")
            else:
                num   = st.text_input(t("Number"), key=f"{key_prefix}_num_{_cg}")
                clase = ""
            c3, c4 = st.columns(2)
            emi = _fecha_input(c3, t("Issued"), key=f"{key_prefix}_emi_{_cg}")
            ven = _fecha_input(c4, t("Expiry"), key=f"{key_prefix}_ven_{_cg}")
            nota = st.text_input(t("Note"), key=f"{key_prefix}_nota_{_cg}")
            if st.form_submit_button(t("Add")):
                _tp = tipo_otro.strip() if (_es_otro and tipo_otro.strip()) else tipo
                did, fname = "", ""
                if arch is not None:
                    fname = arch.name
                    did = C.upload_file(usuario, _tp, arch.name, arch.getvalue(),
                                        arch.type or "application/octet-stream")
                    if not did:
                        st.warning(t("The file could not be uploaded to Drive; everything else is saved."))
                # ⚠️ `_tp` es el tipo elegido. Aquí ponía `t`, que desde la migración de
                # i18n es la FUNCIÓN de traducción: la credencial se guardaba con
                # «<function t at 0x…>» como tipo (v498).
                ok, msg = C.add(usuario, grupo, _tp, num, clase, emi, ven, did, fname,
                                nota, admin_usr)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.session_state[f"_crgen_{key_prefix}"] = _cg + 1
                    st.rerun()

    if creds:
        with st.expander(t("Edit / delete credential"), icon=":material/edit:", key=f"{key_prefix}_exp_editcred"):
            # ⚠️ v633 · Por ID: con la etiqueta como opción, corregir el número la cambiaba y el
            # selector saltaba a otra credencial. Y se corrige todo: el tipo y la emisión no se podían.
            idmap = {str(r.get("ID")): r for r in creds}

            def _etq_cred(k):
                return f"{idmap[k].get('Type')} · {idmap[k].get('Number') or t('no number')} ({k})"

            # v749 · al corregir el número cambia la etiqueta de la ELEGIDA: sin esto, el clic siguiente saltaba a la
            # primera credencial (el navegador no encuentra la etiqueta vieja), lo que v633 quiso evitar
            ui.etiquetas_al_dia(f"{key_prefix}_eselid", list(idmap), _etq_cred)
            sel = st.selectbox(t("Credential"), list(idmap), key=f"{key_prefix}_eselid",
                               format_func=_etq_cred)
            r = idmap[sel]
            _kid = str(r.get("ID", ""))
            _tp0 = str(r.get("Type", ""))
            _tipos = C.CATALOGO if _tp0 in C.CATALOGO else [_tp0] + C.CATALOGO
            etipo = st.selectbox(t("Type"), _tipos, index=_tipos.index(_tp0),
                                 key=f"{key_prefix}_etipo_{_kid}")
            eclase = ""
            if etipo == "Driver License":
                _cl0 = str(r.get("Class", ""))
                _clases = C.CLASES_LICENCIA if _cl0 in C.CLASES_LICENCIA else [_cl0] + C.CLASES_LICENCIA
                eclase = st.selectbox(t("Class (licence)"), _clases, index=_clases.index(_cl0),
                                      key=f"{key_prefix}_eclase_{_kid}")
            c1, c2 = st.columns(2)
            enum = c1.text_input(t("Number"), value=r.get("Number", ""), key=f"{key_prefix}_enum_{_kid}")
            eemi = _fecha_input(c2, t("Issued"), r.get("IssueDate", ""), key=f"{key_prefix}_eemi_{_kid}")
            c3, c4 = st.columns(2)
            even = _fecha_input(c3, t("Expiry"), r.get("ExpiryDate", ""), key=f"{key_prefix}_even_{_kid}")
            enota = c4.text_input(t("Note"), value=r.get("Note", ""), key=f"{key_prefix}_enota_{_kid}")
            _kb = f"_{key_prefix}_borrar"
            if st.session_state.get(_kb) == _kid:
                # ⚠️ v633 · Se iba de un toque, con su documento en Drive.
                st.warning(t("Delete this credential? Its document is deleted too."))
                b1, b2 = st.columns(2)
                if b1.button(t(":material/delete: Yes, delete it"), key=f"{key_prefix}_edelok",
                             type="primary", width="stretch"):
                    st.session_state.pop(_kb, None)
                    ok, msg = C.delete(r.get("ID"))
                    (flash.exito if ok else flash.error)(msg)
                    st.rerun()
                if b2.button(t("Keep it"), key=f"{key_prefix}_edelno", width="stretch"):
                    st.session_state.pop(_kb, None)
                    st.rerun()
                return
            b1, b2 = st.columns(2)
            if b1.button(t(":material/save: Save"), key=f"{key_prefix}_eupd"):
                ok, msg = C.update(r.get("ID"), {"Type": etipo, "Class": eclase, "Number": enum,
                                                 "IssueDate": eemi, "ExpiryDate": even,
                                                 "Note": enota, "UpdatedBy": admin_usr})
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
            if b2.button(t(":material/delete: Delete"), key=f"{key_prefix}_edel"):
                st.session_state[_kb] = _kid
                st.rerun()


def render_my_credentials():
    """Vista de solo lectura de las credenciales del usuario logueado.
    ⚠️ Sin título propio (v627): `_sub_header` ya pinta «Self-service · My credentials»."""
    a = st.session_state.get("auth", {})
    st.caption(t("Your tickets and credentials as recorded by your administrator. Show them on site if you are asked for them."))
    # ⚠️ v478 · Quien ve «vence en 8 días» no puede hacer NADA desde aquí —las carga el
    # administrador— y la pantalla no decía si alguien más lo sabía. Sí lo sabe:
    # `notify_expiring` avisa al admin Y al propio dueño (v104/v187). Decirlo evita que
    # esa persona tenga que ir a preguntar. Solo si hay algo que vence: con todo en
    # regla sería ruido en la pantalla de quien trabaja desde el móvil.
    try:
        from core import credentials as _C
        _pdte = [c for c in _C.list_for(a.get("usuario", ""))
                 if _C.status(c.get("ExpiryDate", "")) in ("por_vencer", "vencido")]
        if _pdte:
            st.info(t("{n} of them need renewing. Your administrator is warned "
                      "automatically (and so are you), so you do not have to chase it: "
                      "bring the new one and they will update it here.", n=len(_pdte)))
    except Exception:
        pass          # es DISPLAY opcional: si no se puede mirar, la pantalla sigue
    render_credenciales(a.get("usuario", ""), a.get("grupo", ""), editable=False, key_prefix="mycr")


# ⚠️ v622 · Una sesión restaurada desde una página VIEJA: el navegador conserva lo que tenía. Medido en
# producción con 31 min sin conexión: se tocó «To-do» y, ya restaurada, el menú marcaba «Progress» con
# el contenido de «To-do». v620 lo quiso curar borrando ese valor en el servidor y NO funcionó (la
# clave ni siquiera está en la sesión nueva hasta que se pinta el control, y el navegador lo reenvía:
# trampa 31); su guardián dio verde con un caso preparado a mano. Lo que limpia al navegador es
# recargar. Se decide en el NAVEGADOR, por la edad de la página: una recién abierta (lo normal, con la
# cookie) no se recarga, y `sessionStorage` impide un bucle si la app tardara más de eso en cargar.
_RECARGAR_SI_VIEJA = (
    "<script>try{var w=window.parent,k='cpx_recarga',n=Date.now(),"
    "a=Number(w.sessionStorage.getItem(k)||0);"
    "if(n-w.performance.timeOrigin>20000&&n-a>120000){w.sessionStorage.setItem(k,String(n));"
    "w.location.reload();}}catch(e){}</script>")


@ui.avisa_si_ocupada                    # v768 · D3: entrar con `Login` ocupada → el aviso (y sin sesión: False)
def render_login() -> bool:
    """True si hay sesión iniciada. Si no, muestra el login y devuelve False."""
    if st.session_state.get("auth"):
        return True

    # ── Login persistente: restaurar desde la cookie (sobrevive al refresco) ──
    # El componente de cookies (extra-streamlit-components) entrega las cookies en un
    # rerun POSTERIOR al montaje (un mensaje del navegador por WebSocket). El enfoque
    # previo (v174→v187) BLOQUEABA con `time.sleep` + reruns forzados y se rendía a los
    # 3 intentos; pero durante el sleep el hilo no procesa ese mensaje, así que el rerun
    # con la cookie llegaba SIEMPRE después de rendirse → refrescar deslogueaba. Ahora
    # (v188) solo renderizamos el componente (manager persistente en session_state) y
    # dejamos que él dispare su propio rerun: se ve el login un instante y, al llegar la
    # cookie, se restaura sola. Tras un logout explícito NO se auto-restaura.
    if not st.session_state.get("_no_cookie_restore"):
        _u = _t = None
        try:
            from core import session_cookie
            _u, _t = session_cookie.load()
        except Exception:
            pass
        if _u and _t:
            try:
                _a = auth.validate_session(_u, _t)
            except Exception:
                _a = None
            if _a:
                # v533 · La sesión se acaba de validar contra la hoja: un veredicto del
                # heartbeat guardado de antes es más viejo y no puede expulsarla.
                auth.heartbeat_olvidar(_a.get("usuario", ""), _a.get("token", ""))
                st.session_state["_restaurada"] = True         # v622: ver `_RECARGAR_SI_VIEJA`
                st.session_state["auth"] = _a
                st.session_state["_hb_last"] = time.time()
                st.session_state["_remember_session"] = True   # v222: había cookie → recordar
                st.rerun()
        # ⚠️ v667 · Mientras el componente de cookies NO ha contestado, no se sabe si hay una sesión
        # guardada: se dice «Restoring your session…» en vez de enseñar el formulario (ciclo 1, H19: a los
        # 9 s seguía el «Sign in» y se podía empezar a teclear la contraseña). Contestó = `respondio()`
        # (su clave en la sesión NO sirve: está desde la 1ª pasada, medido), o ya van 3 pasadas. Si no
        # contesta nunca, el botón deja entrar con contraseña.
        st.session_state["_ck_pasadas"] = int(st.session_state.get("_ck_pasadas", 0)) + 1
        try:
            from core import session_cookie as _sc
            _resp = _sc.respondio()
        except Exception:
            _resp = True
        _contesto = _resp or st.session_state["_ck_pasadas"] >= 3
        if not _contesto and not st.session_state.get("_ver_login"):
            _cr = st.columns([1, 2, 1])[1]
            _cr.info(t(":material/hourglass_top: Restoring your session…"))
            if _cr.button(t("Sign in with your password instead"), key="ck_ver_login"):
                st.session_state["_ver_login"] = True
                st.rerun()
            return False

    # ── v714 · El login con la MARCA de la app (diseño visual, parte 3, elegido por el usuario sobre una maqueta) ──
    # Era el icono de la app Android (`static/icon-512.png`, «COPEX ELEVATOR»): en el móvil, 368 px de alto, el 44 % de
    # la pantalla, con «Sign in» acabando en el píxel 747. Ahora: en el ordenador, la marca con lo que hace la app |
    # la tarjeta; en el móvil, la marca en una banda y el formulario justo debajo. Ver IDENTIDAD_VISUAL.md.
    st.html(_login_css())
    c_marca, c_form = st.columns([1.05, 1], gap="medium")
    with c_marca:
        st.html(_marca_login())
    mid = c_form.container(key="lg_card")
    with mid:
        # ⚠️ v365: los mensajes que sobrevivieron a un rerun también se pintan AQUÍ. El login ocurre ANTES de la shell,
        # así que sin esto el «propietario creado, ahora inicia sesión» del bootstrap se perdería.
        flash.mostrar()
        if st.session_state.pop("_borrar_cookie", None):      # v778 · ACC-10: aquí, que esta pasada termina
            from core import session_cookie
            session_cookie.clear()
        if not auth.is_configured():
            st.error(t(":material/lock: Sign-in is not connected to Google Sheets. Configure the Secrets (gcp_service_account + TIMECLOCK_SHEET_ID) in Streamlit Cloud."))
            return False
        try:
            first_run = not auth.has_any_user()
        except Exception:
            first_run = False
        if first_run:
            st.info(t(":material/shield_person: **Initial setup** — create the owner account."))
            u  = st.text_input(t("Username"), key="setup_u")
            nm = st.text_input(t("Name"), key="setup_n")
            p1 = st.text_input(t("Password"), type="password", key="setup_p1",
                               help=t("At least {n} characters.", n=auth.MIN_PW))   # v557
            p2 = st.text_input(t("Repeat password"), type="password", key="setup_p2")
            if st.button(t("Create owner"), type="primary", width="stretch", key="setup_crear"):
                if not u or not p1:
                    st.error(t("Fill in username and password."))
                elif p1 != p2:
                    st.error(t("The passwords do not match."))
                else:
                    # ⚠️ El rol va en su forma CANONICA (v469). Con "propietario" `add_user` devolvia «Invalid role.»
                    # y el bootstrap no podia crear el primer usuario: la app no arrancaba desde cero.
                    ok, msg = auth.add_user(u, p1, "owner", nm)
                    if ok:
                        flash.exito(msg + "  Now sign in.")
                        st.rerun()
                    else:
                        st.error(msg)
            return False

        st.html(f"<p class='lg-h'>{_esc_html(t('Sign in'))}</p>"
                f"<p class='lg-h2'>{_esc_html(t('With the username your office gave you.'))}</p>")

        def _do_login(force=False):
            res = auth.verify_login(st.session_state.get("login_u", ""), st.session_state.get("login_p", ""))
            if not res.get("ok"):
                st.error(res.get("error", "Authentication error."))
                return
            if force:
                auth.end_session(res["usuario"], None)   # cerrar la otra sesión
            ses_ok, tok = auth.start_session(res["usuario"])
            if not ses_ok:
                # Solo es "sesión ocupada" cuando hay OTRA sesión de verdad; si la hoja no respondió, ofrecer
                # "cerrar la otra sesión" mentiría (no hay ninguna que cerrar) y no arreglaría nada.
                if tok == auth.SESION_OCUPADA:
                    st.session_state["_blocked_user"] = res["usuario"]
                else:
                    st.session_state.pop("_blocked_user", None)
                # ⚠️ La traducción va AQUÍ, no en la constante: `SESION_OCUPADA` se evalúa al importar `auth` (sin
                # sesión) y quedaría congelada. `t()` devuelve el original si no lo conoce.
                st.error(f":material/lock: {t(tok)}")
                return
            st.session_state.pop("_blocked_user", None)
            st.session_state["auth"] = {
                "usuario": res["usuario"], "rol": res["rol"],
                "nombre": res["nombre"], "grupo": res.get("grupo", ""),
                "token": tok,
            }
            st.session_state["_hb_last"] = time.time()
            # v222: marcar si pidió recordar la sesión. La cookie NO se escribe aquí (el st.rerun de abajo descartaría
            # el componente); la escribe render_user_bar en el próximo run (un render que TERMINA). Sin tildar → sin
            # cookie → la sesión dura solo la pestaña.
            st.session_state["_remember_session"] = bool(
                st.session_state.get("login_remember", False))
            st.rerun()

        # ⚠️ v714 · En un FORMULARIO: Enter entra (antes había que tocar el botón). Y el `autocomplete`: la contraseña
        # iba como «new-password» (lo que Streamlit pone a una `password`), así que el gestor de contraseñas del móvil
        # la tomaba por un ALTA y ofrecía inventar una en vez de rellenar la guardada.
        _entrar = False
        with st.form("login_form", border=False, enter_to_submit=True):
            st.text_input(t("Username"), key="login_u", autocomplete="username", placeholder=t("e.g. jsmith"))
            st.text_input(t("Password"), type="password", key="login_p", autocomplete="current-password")
            # v221: la persistencia por cookie (v107/v188) es OPCIONAL; tildada se guarda la cookie de 7 días.
            # ⚠️ v619 · MARCADA por defecto (decisión del usuario): el campo trabaja con el móvil, y sin la cookie cada
            # pausa larga obligaba a escribir la contraseña. En un equipo compartido hay que desmarcarla.
            st.checkbox(t("Keep me signed in on this device"),
                        value=True, key="login_remember",
                        help=t("This device will remember your session for about 7 days, so you will not have to type your username and password again. Untick it on a shared or public computer."))
            if st.form_submit_button(t("Sign in"), type="primary", width="stretch", key="login_entrar"):
                _entrar = True
        if _entrar:
            _do_login(force=False)

        if st.session_state.get("_blocked_user"):
            st.caption(t("If this is **you** and you left the session open on another device, you can close it and sign in here."))
            if st.button(t(":material/lock_open: Close the other session and sign in here"),
                         width="stretch", key="login_forzar"):
                _do_login(force=True)
        # v714 · Quien olvida la contraseña: no hay cambio por correo, la pone la oficina en su ficha (🔑 Access)
        with st.expander(t("Forgot your password?"), key="exp_login_olvido"):
            st.caption(t("Your office sets a new one for you: **Planning → Workers →** your record **→ Access**. "
                         "There is no reset by email."))
        try:
            from core import home_ui as _hu
            _ver = _hu._version()
        except Exception:
            _ver = ""
        st.html(f"<div class='lg-help'>{_esc_html(t('No account yet? Ask your company’s administrator.'))}"
                f"<br>COPEX {_esc_html(_ver)}</div>")
    return False


def _marca_login() -> str:
    """v714 · La marca del login: la del menú lateral (degradado, COPEX, «Lift installation management») y, en el
    ordenador, lo que hace la app. En el móvil (< 640 px) solo la banda de arriba: el formulario va justo debajo."""
    from core import theme as T
    _props = [("folder_open", t("Projects"), t("Plan, progress, documents and handover")),
              ("engineering", t("Crew"), t("The board, timeclock, Pre-Start and daily logs")),
              ("payments", t("Costs"), t("Expenses, quotes, invoices and payroll")),
              ("straighten", t("Technical tools"), t("Survey, plumb lines, rails, buffers and belting"))]
    _ps = "".join(f"<div class='lg-p'>{T.icono(i, '#fff')}<div><b>{_esc_html(n)}</b>"
                  f"<span class='lg-t'>{_esc_html(d)}</span></div></div>" for i, n, d in _props)
    return (f"<div class='lg-brand'><div class='lg-logo'>COPEX</div>"
            f"<div class='lg-sub'>{_esc_html(t('Lift installation management'))}</div>"
            f"<div class='lg-props'>{_ps}</div>"
            f"<div class='lg-foot'>{_esc_html(t('One session per person · your company’s data stays in your company'))}"
            f"</div></div>")


def _login_css() -> str:
    """v714 · El estilo del login, SOLO en esta pantalla (al entrar, la pasada ya no lo pinta). Tamaños de la escala y
    colores del kit (`theme`); sin comentarios dentro del CSS ni clases con palabras españolas (trampa 61)."""
    from core import theme as T
    return f"""<style>
div.block-container{{padding-top:13vh!important;max-width:1000px!important}}
.lg-brand{{background:{T.DEGRADADO_MARCA};border-radius:14px;padding:34px 30px;color:#fff;min-height:430px;
  box-sizing:border-box;height:100%;display:flex;flex-direction:column}}
.lg-logo{{font-size:{T.FS_H1}px;font-weight:900;letter-spacing:.18em;line-height:1}}
.lg-sub{{font-size:{T.FS_BASE}px;color:{T.SOBRE_MARCA};margin-top:6px}}
.lg-props{{margin-top:34px;display:flex;flex-direction:column;gap:18px}}
.lg-p{{display:flex;gap:12px;align-items:flex-start}}
.lg-p b{{display:block;font-size:{T.FS_BASE}px}}
.lg-t{{font-size:{T.FS_MD}px;color:{T.SOBRE_MARCA}}}
.lg-foot{{margin-top:auto;font-size:{T.FS_SM}px;color:{T.SOBRE_MARCA};padding-top:24px}}
.st-key-lg_card{{border:1px solid {T.BORDE}!important;border-radius:14px!important;padding:26px 26px 18px!important;
  background:#fff;min-height:430px}}
.lg-h{{font-size:{T.FS_H3}px;font-weight:800;color:{T.TXT};margin:0}}
.lg-h2{{font-size:{T.FS_MD}px;color:{T.GRIS_TXT};margin:4px 0 1rem}}
.lg-help{{font-size:{T.FS_SM}px;color:{T.GRIS_TXT};text-align:center;margin-top:14px}}
@media (max-width:640px){{
  div.block-container{{padding-top:3.4rem!important}}
  .lg-brand{{min-height:0;padding:18px 20px;border-radius:12px}}
  .lg-logo{{font-size:{T.FS_H2}px}}
  .lg-props,.lg-foot{{display:none}}
  .st-key-lg_card{{min-height:0;padding:18px 18px 12px!important}}
}}
</style>"""


def render_user_bar():
    """Usuario logueado + grupo + botón salir (sidebar). v707 · las dos partes por separado: el menú lateral pone el
    usuario ARRIBA y «Sign out» AL PIE (`render_user_info` + `render_sign_out`)."""
    render_user_info()
    render_sign_out()


def _empresa(grupo) -> str:
    """El nombre de la empresa para enseñar (v707): su razón social si la tiene, si no, el grupo («cliente1»).
    `contable.identidad` ya cae al nombre del grupo cuando falta (la descripción, «pruebas», no es un nombre)."""
    try:
        from core import contable
        return str((contable.identidad(grupo) or {}).get("legal") or grupo)
    except Exception:
        return str(grupo)


def render_user_info():
    """Quién eres y de qué empresa (arriba del menú lateral, v707). Escribe la cookie de «Keep me signed in»."""
    a = st.session_state.get("auth", {})
    # v622 · Aquí y no al restaurar: el `st.rerun()` de allí descartaría el script (es un render
    # que TERMINA, como la cookie de abajo).
    if st.session_state.pop("_restaurada", False):
        from core import incrustar
        incrustar.script(_RECARGAR_SI_VIEJA)
    # v222: (re)escribir la cookie PERSISTENTE si el usuario pidió recordar la sesión.
    # Va AQUÍ (render que TERMINA, en el sidebar de cada página logueada), no en
    # _do_login (que hace st.rerun y descartaría el componente). Idempotente y rolling.
    if a and st.session_state.get("_remember_session"):
        try:
            from core import session_cookie
            session_cookie.save(a.get("usuario", ""), a.get("token", ""))
        except Exception:
            pass
    # El ICONO por rol; el NOMBRE lo pone `etiqueta()`, que es quien sabe traducir un
    # valor de negocio (v442). Antes el rol se pintaba en crudo («Administrador») en la
    # barra lateral, o sea en TODAS las pantallas y para todos los roles.
    _rol = str(a.get("rol") or "")
    _ico_rol = {"owner": ":material/shield_person:",
                "administrator": ":material/manage_accounts:",
                "field": ":material/engineering:"}.get(_rol, "")
    # v707 · con mayúscula («administrator» salía tal cual) y la razón social de la empresa si la tiene
    rol_lbl = f"{_ico_rol} {str(_etq(_rol))[:1].upper()}{str(_etq(_rol))[1:]}".strip() if _rol else ""
    grupo = (_empresa(a.get("grupo")) if a.get("grupo") else (t("all") if _rol == "owner" else "—"))
    st.markdown(f"**{a.get('nombre','')}**  \n{rol_lbl}  \n:material/business: {grupo}")


@ui.avisa_si_ocupada                    # v768 · D3: salir con `Login` ocupada → el aviso, no una traza
def render_sign_out():
    """«Sign out», al pie del menú lateral (v707)."""
    a = st.session_state.get("auth", {})
    if st.button(t(":material/logout: Sign out"), width="stretch", key="logout_btn"):
        # ⚠️ v778 · ACC-10: si la hoja no contesta, aquí se sale igual (con la cookie borrada DE VERDAD, abajo), se sigue intentando
        # cerrar en segundo plano y se dice. Salía la pantalla de entrada sin una palabra, con el token y la cookie vivos: quien
        # recargara la tableta compartida entraba con esa cuenta
        try:
            _cerrada = auth.end_session(a.get("usuario", ""), a.get("token"))   # libera la cuenta
        except Exception:
            logger.warning("auth_ui: no se pudo cerrar la sesión", exc_info=True)
            _cerrada = False
        if not _cerrada:
            auth.cerrar_en_fondo(a.get("usuario", ""), a.get("token"))
            flash.aviso(t("You are signed out on this device. The sheet did not answer, so for a few minutes the account may still "
                          "say that it is in use."))
        st.session_state["_borrar_cookie"] = True        # la borra la pantalla de entrada, en una pasada que termina
        if "auth" in st.session_state:
            del st.session_state["auth"]
        st.session_state["_no_cookie_restore"] = True   # no auto-restaurar tras salir (v188)
        st.session_state.pop("_remember_session", None)  # v222: dejar de escribir la cookie
        st.rerun()


# ════════════════════════════════════════════════════════════
# PANEL DEL PROPIETARIO — grupos + todos los usuarios
# ════════════════════════════════════════════════════════════
def _etq_fisc(col: str) -> str:
    """Cómo se dice cada campo de la identidad del grupo en el aviso de lo guardado (v672: lo que cambia, no «Saved.»)."""
    return {"LegalName": t("legal name"), "ABN": t("ABN"), "PaymentTermsDays": t("payment terms"),
            "Address": t("address"), "ContactEmail": t("email"), "ContactPhone": t("phone"),
            "BankAccountName": t("account name"), "BankBSB": t("BSB"),
            "BankAccountNumber": t("account number")}.get(col, col)


def _owner_grupos():
    grupos = auth.list_groups()
    if grupos:
        st.dataframe(pd.DataFrame([{c: g.get(c, "") for c in auth.GRUPO_A_LA_VISTA} for g in grupos]), hide_index=True,
                     width="stretch", column_config=tabla.cfg())
    else:
        st.info(t("No companies yet. Create the first one below."))
    # ⚠️ v560 · como el alta de usuarios (v557): `clear_on_submit=True` borraba lo escrito
    # también al dar un error. Conserva lo tecleado y se VACÍA solo al crear, con otra
    # generación de claves (un control no se vacía soltando su clave, trampa 31).
    _fg = st.session_state.get("_form_grupo_gen", 0)
    with st.form(f"form_grupo_{_fg}", clear_on_submit=False, enter_to_submit=False):
        gn = st.text_input(t("Company name (client company)"), key=f"fg_n_{_fg}")
        gd = st.text_input(t("Description (optional)"), key=f"fg_d_{_fg}")
        if st.form_submit_button(t(":material/add: Create company")):
            ok, msg = auth.add_group(gn, gd)
            if ok:
                flash.exito(msg)
                st.session_state["_form_grupo_gen"] = _fg + 1
                st.rerun()
            else:
                st.error(msg)

    # ── Libro de Google propio de cada cliente (v359) ──
    # Aislamiento de datos: cada empresa puede vivir en su propio fichero, en vez de
    # compartirlo separada solo por una columna `Grupo`.
    if grupos:
        with st.expander(t("Each client's data workbook"), icon=":material/menu_book:", key="exp_own_gsheet"):
            st.caption(t("Each client company can have its **own Google Sheets file**, so its data does not share a file with anyone else's. Empty = it uses the master workbook."))
            _gl = ui.elegir(t("Company"), [g["Group"] for g in grupos], key="gsheet_sel",
                            vacio=t("— choose a company —"))
            if _gl:
                _sid_now = auth.group_sheet_id(_gl)
                st.markdown(t(":material/info: Create a blank spreadsheet, **share it as editor** with the app's service account, and paste its link or its ID here."))
                _nuevo = st.text_input(t("Workbook link or ID"), value=_sid_now,
                                       # ⚠️ v771 · la EMPRESA, en la clave de cada control que nace de lo suyo: con la clave fija,
                                       # Streamlit conserva lo de la anterior al elegir otra. Aquí, «Save link» le ponía a la
                                       # segunda el libro de la primera (vería sus datos); en la identidad fiscal, su ABN y SU
                                       # cuenta del banco, impresos en las facturas de la otra.
                                       key=edicion.clave("gsheet_val", _gl),
                                       placeholder="https://docs.google.com/spreadsheets/d/…")
                _c1, _c2 = st.columns(2)
                if _c1.button(t(":material/link: Save link"), key="gsheet_save",
                              width="stretch"):
                    ok, msg = auth.set_group_sheet_id(_gl, _nuevo)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()
                if _sid_now and _c2.button(t(":material/link_off: Back to the master"),
                                           key="gsheet_del", width="stretch"):
                    ok, msg = auth.set_group_sheet_id(_gl, "")
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()
                if _sid_now:
                    st.success(":material/check_circle: **" + _gl + "** uses its own spreadsheet. `Login`, `Grupos` and `Rieles` stay in the master book: they are the app's own register, not that client's data.")
            # ⚠️ El límite se DICE. Un consolidado al que le faltan clientes sin avisar
            # es peor que no tenerlo (ver v359).
            _fuera = auth.grupos_con_libro_propio()
            if _fuera:
                st.warning(t(":material/warning: With clients in separate books, the **owner's "
                             "consolidated summaries** still only count the ones in the master book. "
                             "Left out of the consolidation: **{x}**. Each client does see all of "
                             "their own data.").replace("{x}", ", ".join(_fuera)))

    # ── Zona horaria por grupo (v173) ──
    # Define en qué hora LOCAL se graban los registros de cada grupo (cada empresa
    # puede estar en otro país). Sin fijar → clock.DEFAULT_TZ.
    if grupos:
        with st.expander(t("Each company's time zone"), icon=":material/schedule:", key="exp_own_tz"):
            st.caption(t("The local time in which that company's records are written "
                         "(time clock, pre-start, alerts…). Not set = ")
                       + f"{clock.DEFAULT_TZ}.")
            _gz = {g["Group"]: (g.get("TimeZone") or "") for g in grupos}
            gzsel = ui.elegir(t("Company"), list(_gz.keys()), key="tz_g_sel", vacio=t("— choose a company —"))
            if gzsel:
                _cur = _gz.get(gzsel) or clock.DEFAULT_TZ
                _opts = ["Australia/Sydney", "Australia/Brisbane", "Australia/Adelaide",
                         "Australia/Perth", "Australia/Darwin", "Pacific/Auckland",
                         "Europe/Madrid", "America/New_York", "America/Los_Angeles", "UTC"]
                if _cur not in _opts:
                    _opts = [_cur] + _opts
                znew = st.selectbox(t("Time zone (IANA)"), _opts, index=_opts.index(_cur),
                                    key=edicion.clave("tz_z_sel", gzsel))
                try:
                    from zoneinfo import ZoneInfo
                    from datetime import datetime as _dtn
                    st.caption(f"In **{znew}** it is now "
                               f"**{_dtn.now(ZoneInfo(znew)).strftime('%H:%M')}**.  "
                               f"(Company's current one: {_gz.get(gzsel) or 'not set'})")
                except Exception:
                    pass
                if st.button(t(":material/save: Save time zone"), key="tz_save"):
                    ok, msg = auth.set_group_timezone(gzsel, znew)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()

    # ── Margen de facturación por defecto por grupo (v257) ──
    if grupos:
        with st.expander(t("Starting margin for quote lines"), icon=":material/trending_up:", key="exp_own_margin"):
            # ⚠️ Ya NO es «el margen de las obras»: el % sobre el total se eliminó. La
            # ganancia va por RUBRO, y esto es solo el punto de partida de una línea.
            st.caption(t("Only the starting point when you add a catalogue item to a quote — the "
                         "profit is set line by line, on each item charged to the client. What a "
                         "project earns is set on the project itself: per hour, or a fixed amount."))
            gmsel = ui.elegir(t("Company"), [g["Group"] for g in grupos], key="mg_g_sel",
                              vacio=t("— choose a company —"))
            if gmsel:
                def _f_mg(v):
                    try:
                        return float(str(v).replace(",", ".") or 0)
                    except Exception:
                        return 0.0
                _curm = next((_f_mg(g.get("DefaultMargin")) for g in grupos if g["Group"] == gmsel), 0.0)
                # ⚠️ Ya NO es «el margen de las obras»: el modelo de % sobre la mano de
                # obra se retiró. Esto solo da el punto de PARTIDA de una línea nueva de
                # cotización, donde lo que se teclea es la ganancia en dinero (v355).
                mnew = st.number_input(
                    t("Starting margin for a new quote line (%)"),
                    min_value=0.0, max_value=500.0, step=1.0, value=_curm, key=edicion.clave("mg_val", gmsel),
                    help=t("Only the starting point when you add a catalogue item to a quote. "
                           "What a project earns is set on the project itself, per hour or as a fixed "
                           "amount."))
                if st.button(t(":material/save: Save margin"), key="mg_save"):
                    ok, msg = auth.set_group_margin_default(gmsel, mnew)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()

    # ── Impuesto de facturación por defecto (GST/IVA) por grupo (v258) ──
    if grupos:
        with st.expander(t("Default invoicing tax (GST/VAT)"), icon=":material/receipt_long:", key="exp_own_tax"):
            st.caption(t("Applied by default to new invoices; editable per invoice. Australia = 10 (GST)."))
            gtsel = ui.elegir(t("Company"), [g["Group"] for g in grupos], key="tx_g_sel",
                              vacio=t("— choose a company —"))
            if gtsel:
                def _f_tx(v):
                    try:
                        return float(str(v).replace(",", ".") or 0)
                    except Exception:
                        return 0.0
                _curt = next((_f_tx(g.get("DefaultTax")) for g in grupos if g["Group"] == gtsel), 0.0)
                tnew = st.number_input(t("Default tax (%)"), min_value=0.0, max_value=100.0,
                                       step=1.0, value=_curt, key=edicion.clave("tx_val", gtsel))
                if st.button(t(":material/save: Save tax"), key="tx_save"):
                    ok, msg = auth.set_group_tax_default(gtsel, tnew)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()

    # ── Nómina: super y retención por defecto por grupo (v260) ──
    if grupos:
        with st.expander(t("Payroll: default super and withholding"), icon=":material/payments:", key="exp_own_payroll"):
            st.caption(t("These are preloaded when payroll is generated; editable per payslip. Australia: super 12% since 1 July 2025. This is not a certified tax calculation."))
            gnsel = ui.elegir(t("Company"), [g["Group"] for g in grupos], key="nomcfg_g_sel",
                              vacio=t("— choose a company —"))
            if gnsel:
                def _f_n(v, dflt):
                    s = str(v).strip()
                    if s == "":
                        return dflt
                    try:
                        return float(s.replace(",", "."))
                    except Exception:
                        return dflt
                _g = next((g for g in grupos if g["Group"] == gnsel), {})
                from core.payroll import SUPER_DEFECTO as _SUPER          # v774 · GAS-12
                nc1, nc2 = st.columns(2)
                _sup = nc1.number_input(t("Superannuation % (employer contribution)"), min_value=0.0, max_value=100.0,
                                        step=0.5, value=_f_n(_g.get("DefaultSuper"), _SUPER), key=edicion.clave("nom_supdef", gnsel))
                _ret = nc2.number_input(t("Tax withholding % (deduction)"), min_value=0.0, max_value=100.0,
                                        step=1.0, value=_f_n(_g.get("DefaultWithholding"), 0.0), key=edicion.clave("nom_retdef", gnsel))
                if st.button(t(":material/save: Save payroll settings"), key="nomcfg_save"):
                    # v771 · ACC-06: solo lo que cambia, como la identidad fiscal
                    _camb = [(c, v) for c, v, a in (("DefaultSuper", _sup, _f_n(_g.get("DefaultSuper"), _SUPER)),
                                                    ("DefaultWithholding", _ret, _f_n(_g.get("DefaultWithholding"), 0.0)))
                             if abs(float(v) - a) > 1e-9]
                    _r = [auth.set_group_setting(gnsel, c, v) for c, v in _camb]
                    _mal = next((m for ok, m in _r if not ok), "")
                    if _mal:
                        st.error(_mal)
                    else:
                        flash.exito(t("Payroll settings updated.") if _camb else t("Nothing changed."))
                        st.rerun()

    # ── Identidad fiscal del cliente (v483) ──
    # ⚠️ Va DESPUÉS de lo que ya estaba, no en medio: no se le reordena la pantalla a
    # quien ya la usa (el principio de v297 aplicado aquí).
    if grupos:
        with st.expander(t("Tax identity and payment terms"),
                         icon=":material/receipt_long:", key="exp_own_fiscal"):
            # v575 · también salen en la COLILLA (v574) y en la COTIZACIÓN: el texto solo
            # hablaba de la factura. Y el marcador vacío iba en español y sin `t()`.
            st.caption(t("These appear on the invoice, quote and payslip PDFs. In Australia a "
                         "document titled «TAX INVOICE» for $82.50 or more must show the seller's "
                         "ABN, and a payslip must show the employer's name and ABN."))
            gfsel = ui.elegir(t("Company"), [g["Group"] for g in grupos], key="fisc_g_sel",
                              vacio=t("— choose a company —"))
            if gfsel:
                _gf = next((g for g in grupos if g["Group"] == gfsel), {})
                from core.contable import dias_plazo as _dias_plazo       # v773 · COB-12: el 0 es «al recibir», no 14
                _abn_now = str(_gf.get("ABN", "") or "").strip()
                if not _abn_now:
                    st.warning(t(":material/warning: This company has no ABN: the invoices "
                                 "it has already issued say «TAX INVOICE» without one."))
                fc1, fc2 = st.columns(2)
                _legal = fc1.text_input(t("Legal name (as it appears on the invoice)"),
                                        value=str(_gf.get("LegalName", "") or ""),
                                        key=edicion.clave("fisc_legal", gfsel),
                                        help=t("If empty, the company name is used."))
                _abn = fc2.text_input(t("ABN"), value=_abn_now, key=edicion.clave("fisc_abn", gfsel))
                _plazo = st.number_input(t("Payment terms (days)"), min_value=0, max_value=180,
                                         step=1,
                                         value=_dias_plazo(_gf.get("PaymentTermsDays")),
                                         key=edicion.clave("fisc_plazo", gfsel),
                                         help=t("The due date of a new invoice is the date "
                                                "of issue plus these days."))
                # ⚠️ v672 · contacto del emisor y datos de pago (H24 del ciclo 2: la factura no decía DÓNDE pagar, y el
                # emisor salía sin dirección, email ni teléfono). Van a los PDF de la factura, la certificación y la cotización.
                from core import contable as _CB
                st.markdown(t("**Contact shown on invoices, claims and quotes**"))
                _ca1, _ca2, _ca3 = st.columns([2, 1.3, 1])
                _dir = _ca1.text_input(t("Address"), value=str(_gf.get("Address", "") or ""), key=edicion.clave("fisc_dir", gfsel))
                _mail = _ca2.text_input(t("Email"), value=str(_gf.get("ContactEmail", "") or ""), key=edicion.clave("fisc_mail", gfsel))
                _tel = _ca3.text_input(t("Phone"), value=str(_gf.get("ContactPhone", "") or ""), key=edicion.clave("fisc_tel", gfsel))
                st.markdown(t("**Bank details (printed on invoices as «How to pay»)**"))
                if not _CB.tiene_datos_pago({"bsb": _gf.get("BankBSB"), "cuenta": _gf.get("BankAccountNumber")}):
                    st.warning(t(":material/warning: No bank details yet: the invoices don't say how to pay."))
                _cb1, _cb2, _cb3 = st.columns([2, 1, 1.3])
                _titb = _cb1.text_input(t("Account name"), value=str(_gf.get("BankAccountName", "") or ""),
                                        key=edicion.clave("fisc_titular", gfsel), help=t("If empty, the legal name is used."))
                _bsb = _cb2.text_input(t("BSB"), value=str(_gf.get("BankBSB", "") or ""), key=edicion.clave("fisc_bsb", gfsel),
                                       placeholder="062-000")
                _cta = _cb3.text_input(t("Account number"), value=str(_gf.get("BankAccountNumber", "") or ""),
                                       key=edicion.clave("fisc_cuenta", gfsel))
                if st.button(t(":material/save: Save tax identity"), key="fisc_save"):
                    _bsb_n = _CB.bsb_normal(_bsb) if _bsb.strip() else ""
                    _problema = ""
                    if _bsb.strip() and not _bsb_n:
                        _problema = t("The BSB has 6 digits (e.g. 062-000).")
                    elif _cta.strip() and not _CB.cuenta_ok(_cta):
                        _problema = t("The account number has 5 to 10 digits.")
                    elif bool(_bsb.strip()) != bool(_cta.strip()):
                        _problema = t("The bank details need both the BSB and the account number.")
                    elif not auth.revisar_email(_mail)["ok"]:
                        _problema = auth.revisar_email(_mail)["motivo"]
                    if _problema:
                        st.error(_problema)
                    else:
                        _nuevos = {"LegalName": _legal.strip(), "ABN": _abn.strip(), "PaymentTermsDays": str(int(_plazo)),
                                   "Address": _dir.strip(), "ContactEmail": _mail.strip(), "ContactPhone": _tel.strip(),
                                   "BankAccountName": _titb.strip(), "BankBSB": _bsb_n,
                                   "BankAccountNumber": _cta.replace(" ", "").replace("-", "").strip()}
                        # solo lo que cambia: cada campo es una escritura y dos lecturas (techo de 60/min)
                        _ahora = {c: str(_gf.get(c, "") or "").strip() for c in _nuevos}
                        _ahora["PaymentTermsDays"] = str(_dias_plazo(_gf.get("PaymentTermsDays")))   # el que se ve
                        _cambian = [c for c, v in _nuevos.items() if _ahora[c] != v]
                        _r = [auth.set_group_setting(gfsel, c, _nuevos[c]) for c in _cambian]
                        _malo = next((m for ok, m in _r if not ok), "")
                        if _malo:
                            st.error(_malo)
                        elif not _cambian:
                            flash.info(t("Nothing changed."))
                            st.rerun()
                        else:
                            flash.exito(t("Tax identity updated: {c}.", c=", ".join(_etq_fisc(c) for c in _cambian)))
                            st.rerun()

    if grupos:
        gsel = ui.elegir(t("Delete company"), [g["Group"] for g in grupos],
                         key="del_g_sel", vacio=t("— no company —"))
        if gsel:
            _ok_del = ui.confirmar_borrado("del_g_ok",
                                           f"I confirm I want to delete the company **{gsel}**")
            if st.button(t(":material/delete: Delete company"), key="del_g_btn", disabled=not _ok_del):
                ok, msg = auth.delete_group(gsel)
                (flash.exito if ok else st.error)(msg)
                if ok: st.rerun()


def _owner_usuarios():
    """Gestión de usuarios del propietario (v184): mismo estilo que el administrador
    — una tabla-resumen y luego la ficha 360° por persona (una sola selección),
    en vez de los 3 desplegables sueltos de antes."""
    users = auth.list_users()

    # ── Tabla-resumen de todos los usuarios (+ contacto ✅/⚠️) ──
    if users:
        from core import notify as _nt
        _rows = []
        for u in users:
            es_campo = str(u.get("Role", "")).lower() == "field"
            # v613 · la regla de la puerta (`notify.contacto_campo_ok`): el Telegram, solo si se exige
            _cont = ("—" if not es_campo
                     else (t("yes") if _nt.contacto_campo_ok(u) else t("missing")))
            _rows.append({"User": u.get("User", ""), "Name": u.get("Name", ""),
                          "Role": u.get("Role", ""), "Group": u.get("Group", "") or "—",
                          "Active": u.get("Active", "SI"),
                          "Email": u.get("Email", "") or "—", "Contacto": _cont})   # v557: salía «ContactName»
        st.dataframe(pd.DataFrame(_rows), hide_index=True, width="stretch", column_config=tabla.cfg())
        _faltan = [u["User"] for u in users
                   if str(u.get("Role", "")).lower() == "field"
                   and not _nt.contacto_campo_ok(u)]
        if _faltan:
            st.warning(":material/warning: Field users without full contact details (they cannot use the app): "
                       + ", ".join(_faltan))

    # ── Crear usuario (rol + grupo) ──
    grupo_opts = [""] + [g["Group"] for g in auth.list_groups()]
    with st.expander(t("Create user"), icon=":material/person_add:", key="exp_own_newuser"):
        # ⚠️ v557 · `clear_on_submit=True` borraba TODO al dar un error (el correo que
        # faltaba se llevaba también usuario, nombre y contraseña). Ahora se conserva y
        # solo se vacía al crear, con un formulario nuevo (`_fo_gen`).
        _g = st.session_state.get("_fo_gen", 0)
        with st.form(f"form_user_{_g}", clear_on_submit=False, enter_to_submit=False):
            u  = st.text_input(t("Username"), key=f"fo_u_{_g}")
            nm = st.text_input(t("Name"), key=f"fo_n_{_g}")
            rl = st.selectbox(t("Role"), auth.ROLES, key=f"fo_r_{_g}")
            gr = st.selectbox(t("Company"), grupo_opts, key=f"fo_g_{_g}",
                              help=t("An owner can have no company; admin and field users need one."))
            pw = st.text_input(t("Password"), type="password", key=f"fo_p_{_g}",
                               help=t("At least {n} characters.", n=auth.MIN_PW))
            em = st.text_input(t(":material/mail: Email (required for field users)"), key=f"fo_e_{_g}")
            em_ok = st.checkbox(t("The email is correct as written (skip the typo check)"),
                                key=f"fo_eok_{_g}")
            if st.form_submit_button(t("Create user")):
                _err = _error_email_alta(em, em_ok, obligatorio=(rl == "field"))
                if _err:
                    st.error(_err)
                else:
                    ok, msg = auth.add_user(u, pw, rl, nm, gr)
                    _okc, _mc = (auth.set_contact(u, email=em) if ok and em.strip() else (True, ""))
                    if ok:
                        st.session_state["_fo_gen"] = _g + 1
                        flash.exito(msg)
                        if not _okc:        # v742 · la cuenta existe; el email NO quedó (se decía nada)
                            flash.aviso(t("User created, but the email was not saved: {e}. Add it in the user's "
                                          "contact.", e=_mc))
                        st.rerun()
                    else:
                        st.error(msg)

    # ── Gestionar un usuario: ficha 360° (una sola selección) ──
    if users:
        st.markdown(t("#### :material/manage_accounts: Manage a user"))
        _gf = ui.elegir(t("Filter by company"), [g["Group"] for g in auth.list_groups()],
                        key="ow_ficha_gfil", vacio=t("— all companies —"))
        _cands = [u for u in users if (not _gf or str(u.get("Group", "")) == _gf)]
        _map = {f"{u['Name'] or u['User']} ({u['User']}) · {u.get('Group') or "no company"}": u
                for u in _cands}
        _elegido = ui.elegir(t("Username"), _map, key="ow_fichasel", vacio=t("— choose a user —"))
        if _elegido:
            st.markdown("---")
            # ⚠️ v379: la ficha muestra el TRABAJO de esa persona (horas, recibos,
            # proyectos, credenciales), que viven en el libro de SU grupo (v359). La
            # sesión del propietario no tiene grupo, así que sin declarar el ámbito
            # esos bloques salían vacíos. `Login` es global y se lee igual.
            from core import tenant as _tnt
            with _tnt.como_grupo(_elegido.get("Group", "")):
                _ficha_usuario(_elegido, _elegido.get("Group", ""),
                               owner=True, sel_key="ow_fichasel")


def render_owner_seccion(sec: str):
    """Despacho de UNA sub-sección de Administración (v298).

    Extraído de `render_owner_panel` para que la shell nueva (`home_ui`) lo use
    con su propio menú, sin duplicar el if/elif en dos sitios — dos mecanismos
    vivos para lo mismo es lo que v140 dejó como regla que no se repite.
    Los IDs conservan el emoji: son el identificador que usan los deep-links
    (p. ej. `survey_ui` escribe `owner_sec = "📁 Proyectos"`).
    """
    if sec == "🌐 Resumen":
        _owner_resumen()
    elif sec == "🏢 Grupos":
        _owner_grupos()
    elif sec == "👥 Usuarios":
        _owner_usuarios()
    elif sec == "📁 Proyectos":
        from core.projects_ui import render_owner_projects
        render_owner_projects()
    elif sec == "🚆 Rieles":
        _owner_rieles()
    elif sec == "📈 Cuota":
        _owner_cuota()
    else:
        _owner_manuales()


def _owner_cuota():
    """Consumo real de la API de Google, medido (v482).

    ⚠️ Responde la pregunta que decide la fase 5 de la ruta: ¿aprieta la cuota de
    verdad? Hasta ahora se habría contestado por intuición. El contador vive en
    memoria del proceso (`core/metrics.py`) y **no cuesta ni una llamada**.
    """
    from core import metrics, theme as _T
    st.markdown(t("### :material/speed: Google API quota"))
    st.caption(t("Measured in this process. The ceiling is **60 reads and 60 writes per minute** for the whole app, because there is a single service account. Restarting the app resets the counter."))

    r = metrics.resumen()
    if not r["total"]:
        st.info(t("No calls recorded yet in this process. Move around the app and come back."))
        return

    _pl, _pe = r["pico"]["lectura"], r["pico"]["escritura"]
    _al, _ae = r["ahora"]["lectura"], r["ahora"]["escritura"]

    def _color(n):
        return _T.ROJO if n >= 54 else (_T.AMBAR if n >= 36 else _T.VERDE)

    _T.kpi_row([
        (t("Reads · last minute"), str(_al), t("of 60"), _color(_al)),
        (t("Writes · last minute"), str(_ae), t("of 60"), _color(_ae)),
        (t("Peak reads in one minute"), str(_pl), t("worst minute seen"), _color(_pl)),
        (t("Peak writes in one minute"), str(_pe), t("worst minute seen"), _color(_pe)),
    ])

    _mins = r["minutos_vivo"]
    st.caption(f"{r['total']} {t('calls in')} {_mins:.0f} {t('min')} "
               f"({(r['total'] / _mins if _mins else 0):.1f} {t('per minute on average')})"
               + (f" · ⚠️ {t('history truncated: only the most recent calls are kept')}"
                  if r["truncado"] else ""))

    # ⚠️ El veredicto se dice en palabras, no solo en números: el pico es lo que
    # decide, no la media — la media siempre sale tranquilizadora.
    _peor = max(_pl, _pe)
    if _peor >= 54:
        st.error(t("The worst minute seen used {n} of the 60 available. The ceiling is real: more service accounts or a different data layer.").replace("{n}", str(_peor)))
    elif _peor >= 36:
        st.warning(t("The worst minute seen used {n} of 60. There is room, but a second active client could reach the ceiling.").replace("{n}", str(_peor)))
    else:
        st.success(t("The worst minute seen used {n} of 60. The ceiling is not the constraint today.").replace("{n}", str(_peor)))

    # Reparto por libro: dice si el consumo es de un cliente o de todos.
    if r["por_libro"]:
        _nom = {}
        try:
            for g in auth.list_groups():
                _sid = str(g.get("SheetID", "") or "").strip()
                if _sid:
                    _nom[_sid] = str(g.get("Group", ""))
        except Exception:
            pass
        _filas = [{
            t("Book"): _nom.get(k, t("master") if k not in _nom else k),
            t("Reads"): v["lectura"], t("Writes"): v["escritura"],
            t("Total"): v["lectura"] + v["escritura"],
        } for k, v in sorted(r["por_libro"].items(),
                             key=lambda kv: -(kv[1]["lectura"] + kv[1]["escritura"]))]
        st.markdown(t("**By book**"))
        st.dataframe(pd.DataFrame(_filas), hide_index=True, width="stretch",
                     column_config=tabla.cfg())

    if len(r["por_minuto"]) > 1:
        st.markdown(t("**Calls per minute**"))
        _df = pd.DataFrame([{t("Reads"): l, t("Writes"): e}
                            for _c, l, e in r["por_minuto"]])
        st.line_chart(_df, height=180)

    if st.button(t(":material/restart_alt: Reset the counter"), key="cuota_reset"):
        metrics.reiniciar()
        flash.exito(t("Counter reset."))
        st.rerun()


def _owner_resumen():
    """Resumen multi-grupo del propietario: estado de cada empresa cliente."""
    from core import admin_digest
    st.markdown(t("#### :material/public: Summary of all companies"))
    from core import projects as _P
    if not _P.is_configured():
        st.warning(t("This needs Google Sheets configured."))
        return
    with st.spinner("Gathering the status of each company…"):
        data = admin_digest.owner_digest()
    if not data:
        st.info(t("No companies with data yet."))
        return
    st.dataframe(pd.DataFrame([{
        "Grupo": d["grupo"], "Active": d["activos"], "Avance %": d["avance"],
        "Behind": d["retrasos"], "Alarms": d["alarmas"],
        "Overdue": d["vencidos"], "Credentials": d["cred_venc"],
        "Sobre pres.": d["sobre_presupuesto"],
    } for d in data]), hide_index=True, width="stretch", column_config=tabla.cfg())
    _urg = [d for d in data if d["pendientes"]]
    if _urg:
        st.warning("Companies with pending items: " + ", ".join(d["grupo"] for d in _urg))
    else:
        st.success(t("No company has anything urgent pending."))


def _owner_manuales():
    """Banco de manuales para el agente de IA: subir/quitar (self-service)."""
    from core import manuals
    st.markdown(t("#### :material/menu_book: The assistant's manual library"))
    st.caption(t("The AI assistant consults these manuals to answer technical installation questions and **cites the source** (manual · section · page)."))

    # Pre-cargados (repo, solo lectura)
    pre = manuals.repo_manual_names()
    if pre:
        st.markdown(t("**Preloaded** (shipped with the app):"))
        for nm in pre:
            st.markdown(f"- :material/menu_book: {nm}")

    if not manuals.storage_available():
        st.info(t("Uploading new manuals needs Google Drive + Sheets configured (the same secrets as documents and the time clock)."))
        return

    # Subidos por el propietario (Drive)
    st.markdown("---")
    st.markdown(t("**Uploaded by you:**"))
    ups = manuals.list_uploaded()
    if ups:
        st.dataframe(pd.DataFrame([{
            "Manual": r.get("Name"),
            "Fragmentos": r.get("NumChunks"),
            "Fecha": r.get("Date"),
            "By": r.get("UploadedBy"),
        } for r in ups]), hide_index=True, width="stretch", column_config=tabla.cfg())
        with st.expander(t("Remove a manual"), icon=":material/delete:", key="exp_own_delman"):
            opciones = {f"{r.get('Name')}  ·  {r.get('Date')}": r.get("ID") for r in ups}
            _mid = ui.elegir(t("Manual"), opciones, key="man_del_sel",
                             vacio=t("— no manual —"))
            if _mid:
                _ok_del = ui.confirmar_borrado("man_del_ok",
                                               t("I confirm I want to delete this manual"))
                if st.button(t(":material/delete: Delete"), key="man_del_btn", disabled=not _ok_del):
                    if manuals.delete_manual(_mid):
                        flash.exito(t("Manual deleted."))
                        st.rerun()
                    else:
                        st.error(t("It could not be deleted."))
    else:
        st.info(t("You have not uploaded any manuals yet. Add the first one below."))

    with st.expander(t("Upload manual"), icon=":material/upload_file:", expanded=not ups, key=f"exp_own_upman_{not ups}"):
        st.caption(t("It accepts a PDF with text (not scanned) or a ZIP with several PDFs. Avoid huge PDFs (>50 MB): they are processed in the browser."))
        up = st.file_uploader(t("File (PDF or ZIP)"), type=["pdf", "zip"], key="man_up_file")
        nombre = st.text_input(t("Manual name (e.g. 'KONE MonoSpace')"), key="man_up_name")
        if st.button(t(":material/upload: Process and save"), key="man_up_btn", disabled=up is None):
            if up is None:
                st.error(t("Choose a file."))
            else:
                nm = nombre.strip() or up.name.rsplit(".", 1)[0]
                with st.spinner(t("Extracting text and indexing…")):
                    n, err = manuals.add_manual(
                        up.getvalue(), up.name, nm,
                        subido_por=st.session_state.auth.get("usuario", ""))
                if err:
                    st.error(err)
                else:
                    flash.exito(f"Manual «{nm}» added: {n} fragments indexed.")
                    st.rerun()

    # ⚠️ Al final y SIEMPRE: es mantenimiento del mismo Drive del que habla esta
    # pantalla, y sin él los archivos de un proyecto borrado quedan inalcanzables
    # (su botón vivía en la ficha del proyecto, que ya no existe).
    _owner_drive_limpieza()


def _owner_drive_limpieza():
    """Mantenimiento del Drive de la app: ver qué hay y borrar lo huérfano (v456).

    ⚠️ Existe porque al vaciar la demo las FILAS se borran y los archivos se quedan en
    Drive — y el botón de borrar un documento vive en la ficha del proyecto, así que en
    cuanto el proyecto desaparece **ya no hay forma de alcanzarlos desde la app**.

    ⚠️ Solo para el PROPIETARIO y con confirmación tecleada: borra de verdad, no manda a
    la papelera. La salvaguarda de fondo es el SCOPE `drive.file`, que impide ver nada
    que la app no haya creado.
    """
    from core import drive_store as DS
    from core import projects as P

    st.markdown("---")
    with st.expander(t(":material/cleaning_services: Drive maintenance"), expanded=False, key="exp_own_drive"):
        st.caption(t("What this app has stored in Drive. Only what the app itself created "
                     "is visible here — your personal files are out of reach."))
        if not DS.is_available():
            st.info(t("Google Drive is not connected."))
            return
        # ⚠️ REGLA v110: un `st.button` solo COMPUTA y guarda en `session_state`; el
        # render vive FUERA. Con el inventario dentro del `if st.button(...)`, tocar el
        # radio o escribir DELETE disparaba un rerun, el botón valía False y la tabla
        # DESAPARECÍA — así que había que reescanear… y al tocar el radio otra vez se
        # perdía de nuevo: un bucle en el que nunca se podía llegar a borrar. Se vio
        # usándola, no leyéndola.
        if st.button(t(":material/refresh: Scan Drive"), key="dl_scan"):
            try:
                st.session_state["_dl_inv"] = DS.inventario()
            except Exception as e:
                st.session_state.pop("_dl_inv", None)
                st.error(f"{t('Could not read Drive')}: {e}")
        inv = st.session_state.get("_dl_inv")
        if not inv:
            return

        # ⚠️ Se compara contra los proyectos VIVOS de TODOS los grupos: una carpeta
        # PRJ-#### de otro cliente no es huérfana aunque este propietario no la liste.
        _vivos = {str(p.get("ID")) for p in P.list_projects(incluir_archivados=True,
                                                            incluir_internos=True)}

        # ⚠️ La raíz de Drive ES «COPEX Projects», así que las carpetas `PRJ-####`
        # cuelgan de ella DIRECTAMENTE. Mi primera versión las buscaba un nivel más
        # abajo (en `subcarpetas`) y daba **0 huérfanos con 32 archivos delante** — y la
        # prueba con un Drive simulado no lo cazó, porque el mock reproducía MI
        # suposición en vez de la estructura real (el OK en falso de v309).
        # Se recorren los DOS niveles: lo que cuelga de la raíz y lo que cuelga de una
        # carpeta que no es de proyecto (p. ej. «COPEX Recibos» con sus subcarpetas).
        def _clasificar(nombre, ident, archivos, ruta):
            """→ (fila, ids, es_huerfana). Una carpeta PRJ-#### que ya no corresponde a
            ningún proyecto vivo es huérfana CON todo su contenido."""
            _hu = nombre.startswith("PRJ-") and nombre not in _vivos
            _est = t("orphan") if _hu else (t("in use") if nombre.startswith("PRJ-")
                                            else t("storage"))
            return ({"Folder": ruta, "Files": len(archivos), "Status": _est},
                    [a["id"] for a in archivos] + [ident], _hu)

        filas, huerfanos, todo = [], [], []
        _huerf_pid = set()                    # v769 · las obras de esas carpetas, para comprobarlas al borrar
        for c in inv["carpetas"]:
            _fila, _ids, _hu = _clasificar(c["nombre"], c["id"], c.get("archivos", []),
                                           c["nombre"])
            if c.get("archivos") or c["nombre"].startswith("PRJ-"):
                filas.append(_fila)
                todo += _ids
                if _hu:
                    huerfanos += _ids
                    _huerf_pid.add(c["nombre"])
            for sub in c.get("subcarpetas", []):
                _f2, _i2, _h2 = _clasificar(sub["nombre"], sub["id"],
                                            sub.get("archivos", []),
                                            f"{c['nombre']} / {sub['nombre']}")
                filas.append(_f2)
                todo += _i2
                if _h2:
                    huerfanos += _i2
                    _huerf_pid.add(sub["nombre"])

        if not filas:
            st.success(t(":material/check_circle: Drive is already empty."))
            return
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                     column_config=tabla.cfg(None))
        # ⚠️ El recuento se DERIVA de la misma clasificación que decide qué se borra. Si
        # se contara aparte, el número y el botón podrían decir cosas distintas — que es
        # justo lo que pasó: el caption decía «0» mientras había 32 archivos.
        _n_hu = sum(f["Files"] for f in filas if f["Status"] == t("orphan"))
        st.caption(t("{n} file(s) in total, {h} of them in folders of projects or jobs that no longer "
                     "exist.").replace("{n}", str(inv["total"])).replace("{h}", str(_n_hu)))

        _que = st.radio(t("What do you want to delete?"),
                        ["huerfanos", "todo"], horizontal=True, key="dl_que",
                        format_func=lambda o: {
                            "huerfanos": t("Only folders of projects or jobs that no longer exist"),
                            "todo": t("Everything the app has in Drive")}.get(o, o))
        _ids = huerfanos if _que == "huerfanos" else todo
        st.warning(t(":material/warning: This deletes **{n} item(s) permanently** — it does "
                     "not go to the bin and cannot be undone.")
                   .replace("{n}", str(len(_ids))))
        _tec = st.text_input(t("Type DELETE to confirm"), key="dl_conf")
        if st.button(t(":material/delete_forever: Delete now"), key="dl_go", type="primary",
                     disabled=(_tec.strip().upper() != "DELETE" or not _ids)):
            # ⚠️ v769 · ACC-09: qué obras están VIVAS se lee otra vez, ahora y libro por libro. La lista de arriba sale de la
            # caché: con una lectura fallida, las carpetas de obras vivas salían como «de proyectos que ya no existen» y se
            # borraban para siempre. Si algo no se puede leer, o no hay ninguna obra viva y sí carpetas de obra, no se borra.
            if _que == "huerfanos":
                try:
                    _ahora = P.ids_vivos_frescos()
                except Exception as e:
                    logger.warning("auth_ui: Drive maintenance: las obras vivas no se pudieron leer: %s", e)
                    st.error(t("Nothing was deleted: the list of projects could not be read right now, so it is not sure "
                               "which folders are orphans. Try again in a minute."))
                    return
                if not _ahora:
                    st.error(t("Nothing was deleted: no live project was found in any company. If that is right, use "
                               "«Everything the app has in Drive»."))
                    return
                if _ahora & _huerf_pid:
                    st.session_state.pop("_dl_inv", None)
                    st.error(t("Nothing was deleted: {x} exist(s) now. Scan Drive again.",
                               x=", ".join(sorted(_ahora & _huerf_pid))))
                    return
            ok, errores = DS.borrar(_ids)
            if errores:
                st.error(t("{n} could not be deleted:").replace("{n}", str(len(errores)))
                         + " " + ", ".join(errores[:5]))
            flash.exito(t(":material/check_circle: {n} item(s) deleted from Drive.")
                        .replace("{n}", str(ok)))
            # ⚠️ El inventario guardado ya no es cierto: tirarlo obliga a reescanear y
            # evita enseñar una tabla de archivos que acaban de borrarse.
            st.session_state.pop("_dl_inv", None)
            st.rerun()


def _owner_rieles():
    """Catálogo de rieles: referencia → medidas (para autocompletar RAIL desde el plano)."""
    from core import rails
    st.markdown(t("#### :material/train: Rail catalogue"))
    st.caption(t("When a drawing is loaded, the reader detects the **CAR GUIDE RAIL** code and fills in **RAIL** with the *tooth height from the back* from this table."))
    if not rails.is_configured():
        st.warning(t("This needs Google Sheets configured."))
        return
    data = rails.list_rieles()
    # v754 · D6 del tracker: un riel que la oficina escribió a mano en una obra (el catálogo no lo tenía). Desde la
    # campana o desde esta lista, «Add rail» se abre con su código y su altura puestos (se ASIGNAN antes de pintar los
    # controles, con una generación nueva del formulario: trampa 31).
    _pedido = st.session_state.pop("_riel_pedido", None)
    if _pedido:
        _g = st.session_state.get("_form_riel_gen", 0) + 1
        st.session_state["_form_riel_gen"] = _g
        st.session_state[f"fr_ref_{_g}"] = str(_pedido[0] or "")
        try:
            st.session_state[f"fr_alt_{_g}"] = float(_pedido[1] or 0)
        except (TypeError, ValueError):
            pass
        st.session_state["_riel_abrir"] = _g
    try:
        from core import plan_data
        _a_mano = plan_data.rieles_a_mano()
    except Exception:
        _a_mano = []
    if _a_mano:
        from core.maps import literal_md
        with st.container(border=True, key="cpx_rieles_a_mano"):
            st.markdown(t(":material/notification_important: **Typed by hand on a project** · not in the catalogue yet"))
            for _r in _a_mano:
                _ob = ", ".join(f"{i} ({g})" if g else i for i, g in _r["obras"])
                c1, c2 = st.columns([3, 1], vertical_alignment="center")
                c1.markdown(t("**{r}** · RAIL {a} mm · on {p}", r=literal_md(_r["rail"]),
                              a=f"{float(_r['altura'] or 0):g}", p=literal_md(_ob)))
                if c2.button(t("Add to the catalogue"), key=edicion.clave("riel_amano", _r["rail"], _r["altura"]), width="stretch"):
                    st.session_state["_riel_pedido"] = (_r["rail"], _r["altura"])
                    st.rerun()
    if data:
        st.dataframe(pd.DataFrame([{
            "Referencia": r.get("Reference"),
            "Altura diente desde espalda (RAIL)": r.get("ToothHeight"),
            "Ancho diente": r.get("ToothWidth"),
        } for r in data]), hide_index=True, width="stretch", column_config=tabla.cfg())
    else:
        st.info(t("The catalogue is empty. Add the first rail below."))

    _abrir = st.session_state.get("_riel_abrir", 0)
    # v754 · la condición de `expanded` va en la clave (verif_v547), y la generación del pedido también: un 2º pedido con
    # el desplegable cerrado a mano lo vuelve a abrir
    _exp_add = (not data) or bool(_abrir)
    with st.expander(t("Add rail"), icon=":material/add_circle:", expanded=_exp_add,
                     key=f"exp_own_addrail_{_exp_add}_{_abrir}"):
        # ⚠️ v560 · conserva lo escrito al dar un error; se vacía al añadir (generación).
        _fr = st.session_state.get("_form_riel_gen", 0)
        with st.form(f"form_riel_{_fr}", clear_on_submit=False, enter_to_submit=False):
            ref = st.text_input(t("Reference (e.g. T75-3/B)"), key=f"fr_ref_{_fr}")
            rc1, rc2 = st.columns(2)
            alt = rc1.number_input(t("Tooth height from the back (RAIL) mm"),
                                   min_value=0.0, step=0.5, key=f"fr_alt_{_fr}")
            anc = rc2.number_input(t("Tooth width (mm)"), min_value=0.0, step=0.5,
                                   key=f"fr_anc_{_fr}")
            if st.form_submit_button(t("Add")):
                if not ref.strip():
                    st.error(t("The reference is required."))
                else:
                    ok, msg = rails.add_riel(ref.strip(), anc, alt)
                    if ok:
                        flash.exito(msg)
                        st.session_state["_form_riel_gen"] = _fr + 1
                        st.session_state.pop("_riel_abrir", None)      # v754 · se cierra; el aviso se va solo
                        st.rerun()
                    else:
                        st.error(msg)

    if data:
        with st.expander(t("Edit / delete rail"), icon=":material/edit:", key="exp_own_editrail"):
            refs = [r.get("Reference") for r in data]
            sel  = st.selectbox(t("Reference"), refs, key="riel_sel")
            _cur = rails.get_rail(sel) or {}
            ec1, ec2 = st.columns(2)
            el = ec1.number_input(t("Tooth height from back (RAIL)"), min_value=0.0, step=0.5,
                                  value=float(_cur.get("altura") or 0.0), key=edicion.clave("riel_el", sel))
            ea = ec2.number_input(t("Tooth width"), min_value=0.0, step=0.5,
                                  value=float(_cur.get("ancho") or 0.0), key=edicion.clave("riel_ea", sel))
            b1, b2 = st.columns(2)
            if b1.button(t(":material/save: Save"), key="riel_save"):
                ok, msg = rails.update_riel(sel, ea, el)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
            if b2.button(t(":material/delete: Delete"), key="riel_del"):
                ok, msg = rails.delete_riel(sel)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()


# ════════════════════════════════════════════════════════════
# PANEL DEL ADMINISTRADOR — su grupo (proyectos + usuarios de campo)
# ════════════════════════════════════════════════════════════
def _celdas_tocadas(estado) -> list:
    """Las filas tocadas de un `st.dataframe` desde su estado en la sesión (dict o atributos): la de la CELDA (v598)
    o la de la casilla."""
    def _de(x, campo):
        return (x.get(campo) if isinstance(x, dict) else getattr(x, campo, None)) if x is not None else None
    _sel = _de(estado, "selection")
    return [c[0] for c in (_de(_sel, "cells") or [])] or list(_de(_sel, "rows") or [])


def _gu_al_tocar(clave, usuarios):
    """v756 · El toque en la tabla de Users (callback de `on_select`): una fila → abre su ficha (y baja a ella si es
    otra persona); sin fila → la cierra (#10: desmarcar)."""
    try:
        _sr = _celdas_tocadas(st.session_state.get(clave))
    except Exception:
        return
    if _sr and 0 <= _sr[0] < len(usuarios):
        _u = usuarios[_sr[0]]
        if st.session_state.get("_gu_tocado") != _u:
            st.session_state["_gu_tocado"] = _u
            st.session_state["_bajar_cpx_gu_ficha"] = True
        st.session_state["_gu_open"] = _u
    else:
        st.session_state.pop("_gu_tocado", None)
        st.session_state.pop("_gu_open", None)


def _nombre_persona(u, grupo, k):
    """v756 · #22 del tracker: el administrador no podía cambiar el NOMBRE de una persona. Se cambia aquí; el usuario
    de entrada (login) no cambia, y todo —fichaje, tablero, partes, ausencias, credenciales— va por él (las filas
    guardan el nombre de entonces como texto, y se agrupan por el login). Un nombre puede repetirse (el ID es la
    identidad): se avisa, porque el proveedor de nóminas los casa por el nombre si no hay Payroll ID."""
    sel = str(u.get("User", ""))
    _actual = str(u.get("Name") or "").strip()
    _n1, _n2 = st.columns(2)
    with _n1:
        _nuevo = st.text_input(t(":material/person: Name"), value=_actual, key=f"{k}_nombre_{_actual}",
                               max_chars=80,
                               help=t("How the app shows this person. Their username stays {u}: everything is "
                                      "linked to it.", u=_lit(sel)))
    _limpio = " ".join(str(_nuevo or "").split())
    with _n2:
        st.caption("")
        _pulsado = st.button(t("Save name"), key=f"{k}_savenombre", width="stretch",
                             disabled=not _limpio or _limpio == _actual)
    try:
        _otros = [x for x in auth.list_users(grupo)
                  if str(x.get("User", "")) != sel and str(x.get("Name") or "").strip().lower() == _limpio.lower()]
    except Exception:
        _otros = []
    if _limpio and _otros:
        st.caption(t(":material/info: Someone else in this company is also called {n} ({u}). That is allowed (each "
                     "person is their username), but set a Payroll ID so the pay provider tells them apart.",
                     n=_lit(_limpio), u=", ".join(_lit(str(x.get("User", ""))) for x in _otros)))
    if _pulsado:
        ok, msg = auth.set_login_setting(sel, "Name", _limpio)
        if ok:
            flash.exito(t("Name saved: {n}. Their username is still {u}.", n=_lit(_limpio), u=_lit(sel)))
            st.rerun()
        else:
            st.error(msg)


def _oficio(u, sel, grupo, k):
    """v757 · D7 del tracker: el OFICIO de la persona, un servicio de mano de obra del Catálogo con su precio de VENTA
    por hora. Lo usan el precio que se propone al cerrar un trabajo sin precio y la ganancia por hora de una obra. La
    «Hourly rate» de al lado sigue siendo lo que CUESTA. Solo los servicios con precio de venta; el guardado se queda
    en la lista aunque ya no lo tenga (si no, el selector lo cambiaría solo)."""
    from core import catalogo as CAT
    from core import theme as T
    _t0 = str(u.get("Trade", "") or "").strip()
    try:
        _ofs = CAT.oficios(grupo, incluir=[_t0] if _t0 else ())
    except Exception:
        _ofs = []
    _por_id = {str(i.get("ID", "")): i for i in _ofs}
    if not _por_id and not _t0:
        st.caption(t(":material/engineering: **Trade**: no labour service has a sell price per hour yet. Set one in "
                     "Finance → Catalogue and choose it here."))
        return
    _etq_cat = CAT.etiqueta_items(_ofs)

    def _etq_of(cid):
        if not cid:
            return t("— no trade —")
        it = _por_id.get(cid)
        if not it:
            return t("{x} (not in the catalogue)", x=cid)
        _v = CAT.tarifa_venta(it)
        # (sin escapar el «$»: las opciones de un selector no son markdown, trampa 24)
        return (f"{_etq_cat.get(cid, cid)} · " + (t("{p}/h sell", p=T.dinero_justo(_v, html=True)) if _v > 0
                                                  else t("no sell price")))

    _ops = [""] + list(_por_id) + ([_t0] if _t0 and _t0 not in _por_id else [])
    ui.etiquetas_al_dia(f"{k}_oficio_{_t0}", _ops, _etq_of)       # v749: la etiqueta lleva el precio
    # (`_t0` va SIEMPRE en `_ops`: sin el «… if _t0 in _ops else 0» que vigila verif_v487)
    of = st.selectbox(t(":material/engineering: Trade"), _ops, index=_ops.index(_t0),
                      key=f"{k}_oficio_{_t0}", format_func=_etq_of,
                      help=t("What the client is charged for their hours: a labour service of Finance → Catalogue "
                             "with its sell price per hour. The hourly rate is what they cost you."))
    if st.button(t("Save trade"), key=f"{k}_saveoficio", width="stretch", disabled=of == _t0):
        ok, msg = auth.set_trade(sel, of)
        (flash.exito if ok else st.error)(msg)
        if ok:
            st.rerun()


def _ficha_usuario(u, grupo, owner=False, sel_key="gp_fichasel"):
    """Ficha 360° de UN usuario: identidad, acceso, contacto, credenciales y su
    trabajo (v153). Antes había que elegir a la persona en 3 desplegables distintos
    (contacto / modificar / credenciales); ahora se gestiona todo desde aquí.

    owner=True (v184): además de contraseña/tarifa/estado, la pestaña Acceso deja
    reasignar Rol y Grupo (lo que antes solo tenía el panel disperso del propietario).
    sel_key: clave del selector externo, para limpiarla al eliminar al usuario."""
    from core import projects as P
    from core import timeclock as T
    from core import expenses as E
    sel   = u["User"]
    es_campo = u["Role"].lower() == "field"
    k = f"fu_{sel}"

    # ── Estado de un vistazo ──
    from core import notify as _nt
    contacto_ok = _nt.contacto_campo_ok(u)        # v613 · la regla de la puerta
    activo = str(u.get("Active", "")).strip().upper() in ("SI", "TRUE", "1", "SÍ")
    try:
        _ses = T.open_sessions(u.get("Name") or sel, grupo, sel)
        fichando = bool(_ses.get(T.TIPO_GENERAL) or _ses.get(T.TIPO_PROYECTO))
    except Exception:
        fichando = False
    # v557 · el correo que NO es un correo (o parece una errata) se dice aquí también
    _ce = _estado_contacto(u)
    chips = [(":green[:material/check_circle:] " + t("Active") if activo
              else ":red[:material/cancel:] " + t("Inactive")),
             (":material/schedule: " + t("Clocked in now") if fichando else ""),
             ((":green[:material/contact_page:] " + t("Contact OK") if contacto_ok
               else ":orange[:material/warning:] " + t("No contact details"))
              if es_campo else ""),
             (":red[:material/error:] " + t("Invalid email") if _ce == "invalido" else
              ":orange[:material/help:] " + t("Check the email") if _ce == "errata" else "")]
    # v667 · y su USUARIO, que es la identidad (ciclo 1: solo «hjg,ujgjg»; el login era campo000). Como
    # código: se lee tal cual, sin que el markdown toque nada.
    _nom_f = str(u.get("Name") or sel)
    _login = f"  `{sel}`" if _nom_f.strip() != str(sel).strip() and "`" not in str(sel) else ""
    st.markdown(f"**{_nom_f}**{_login}  ·  _{_etq(str(u['Role']))}_  ·  "
                + "  ·  ".join(c for c in chips if c))

    # v237: format_func muestra iconos Material; las OPCIONES siguen siendo el ID (emoji)
    # → el match de abajo (if _sec == "🔑 Acceso"…) no cambia.
    _sec = st.radio(t("User section"),
                    ["🔑 Acceso", "📇 Contacto", "🎫 Credenciales", "📊 Su trabajo", "🗑"],
                    format_func=lambda o: {"🔑 Acceso": t(":material/key: Access"),
                                           "📇 Contacto": t(":material/contact_page: Contact"),
                                           "🎫 Credenciales": t(":material/badge: Credentials"),
                                           "📊 Su trabajo": t(":material/work: Their work"),
                                           "🗑": ":material/delete:"}.get(o, o),
                    # v557 · `cpxseg_`: el control segmentado de la app (salía con bolitas)
                    horizontal=True, key=f"cpxseg_{k}_sec", label_visibility="collapsed")

    if _sec == "🔑 Acceso":
        _nombre_persona(u, grupo, k)     # v756 · #22 del tracker: el nombre se cambia aquí; el usuario no
        _a1, _a2 = st.columns(2)      # v227: contraseña | tarifa lado a lado
        with _a1:
            # ⚠️ v557 · se REPITE (una errata dejaba a la persona sin poder entrar) y, al
            # guardar, los campos se vacían con una generación (`{k}_pwgen`): la nueva
            # contraseña se quedaba escrita en pantalla.
            _pg = st.session_state.get(f"{k}_pwgen", 0)
            np_ = st.text_input(t("New password"), type="password", key=f"{k}_np_{_pg}",
                                help=t("At least {n} characters.", n=auth.MIN_PW))
            np2 = st.text_input(t("Repeat the new password"), type="password",
                                key=f"{k}_np2_{_pg}")
            if st.button(t("Change password"), key=f"{k}_chp", width="stretch"):
                if not np_:
                    st.error(t("Type the new password."))
                elif np_ != np2:
                    st.error(t("The passwords do not match."))
                else:
                    ok, msg = auth.set_password(sel, np_)
                    if ok:
                        st.session_state[f"{k}_pwgen"] = _pg + 1
                        flash.exito(msg)
                        st.rerun()
                    else:
                        st.error(msg)
        with _a2:
            _tarifa_persona(u, sel, grupo, k)
            _oficio(u, sel, grupo, k)        # v757 · D7: lo que se COBRA por sus horas (la tarifa es lo que cuesta)
        # ⚠️ v433: la FECHA DE ALTA decide el año de vacaciones de esa persona (en AU
        # va por aniversario, no por año natural). Sin ella el saldo se estima por año
        # natural y la pantalla del campo lo dice, así que aquí se ve qué falta.
        _f1, _f2 = st.columns(2)
        with _f1:
            _fi = auth.fecha_ingreso(sel)
            # ⚠️ v600 · `fecha_opcional`: creada con la fecha, vaciarla no la quitaba (se enviaba la
            # de antes); y la clave lleva LO GUARDADO, para que la precarga siga al dato
            # v667 · sin el icono en la etiqueta: un campo de fecha lo pone en su aria-label y el lector
            # de pantalla leía «day, :material/event_available: Start date…» (ciclo 1, H3)
            _nf = ui.fecha_opcional(t("Start date at the company"),
                                    _fi, f"{k}_fing_{_fi or ''}", format="DD/MM/YYYY",   # v557
                                    min_value=date(1990, 1, 1), max_value=date(2100, 12, 31),
                                    help=t("Their leave year is counted from here."))
        with _f2:
            st.caption("")
            # ⚠️ v663 · con la fecha vacía (o la misma) decía «Start date updated.» sin guardar nada
            if st.button(t("Save start date"), key=f"{k}_savefing", width="stretch",
                         disabled=(_nf or None) == (_fi or None)):
                ok, msg = auth.set_fecha_ingreso(sel, _nf)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
        if not _fi:
            st.caption(t(":material/warning: With no start date their leave balance is counted by calendar year (1 Jan – 31 Dec), not from their anniversary."))
        # ⚠️ v484: el código con el que el PROVEEDOR DE NÓMINA casa a esta persona. Sin
        # esto la columna existiría y no habría dónde ponerla — el «pendiente que nadie
        # puede cerrar» de v325/v340, y el parte de horas avisaría de un homónimo
        # ambiguo sin ofrecer forma de resolverlo. Es OPCIONAL: con el nombre único, el
        # proveedor casa igual.
        _p1, _p2 = st.columns(2)
        with _p1:
            _pid = st.text_input(t(":material/badge: Payroll ID (optional)"),
                                  value=str(u.get("PayrollID", "") or ""),
                                  key=f"{k}_pid",
                                  help=t("The employee code in Xero Payroll, MYOB or "
                                         "whoever runs the pay. Only needed when two "
                                         "people share a name."))
        with _p2:
            st.caption("")
            if st.button(t("Save payroll ID"), key=f"{k}_savepid", width="stretch"):
                ok, msg = auth.set_login_setting(sel, "PayrollID", _pid)
                if ok:      # v672 · lo que quedó, no «Saved.»
                    flash.exito(t("Payroll ID saved: {p}.", p=_lit(_pid.strip())) if _pid.strip()
                                else t("Payroll ID removed."))
                    st.rerun()
                else:
                    st.error(msg)
        # v671 · el fondo de super, que va en su colilla (H25 del ciclo 2)
        _s1, _s2 = st.columns(2)
        with _s1:
            _sf = st.text_input(t(":material/savings: Super fund (optional)"),
                                value=str(u.get("SuperFund", "") or ""), key=f"{k}_sfund",
                                placeholder=t("e.g. AustralianSuper · member 123456"),
                                help=t("Printed on their payslips, next to the super contribution."))
        with _s2:
            st.caption("")
            if st.button(t("Save super fund"), key=f"{k}_savesf", width="stretch"):
                ok, msg = auth.set_login_setting(sel, "SuperFund", _sf)
                # v672 · lo que quedó, no «Saved.» (visto verificando v671)
                if ok:
                    flash.exito(t("Super fund saved: {f}.", f=_lit(_sf.strip())) if _sf.strip()
                                else t("Super fund removed."))
                    st.rerun()
                else:
                    st.error(msg)
        _condiciones(u, sel, grupo, k)
        if owner:   # el propietario también reasigna rol y grupo (v184)
            _gopts = [""] + [g["Group"] for g in auth.list_groups()]
            _rc, _gc = st.columns(2)
            # ⚠️ v487: el defecto era "campo" —español desde v469—, que no esta en
            # ROLES, asi que un usuario sin rol salia con OWNER preseleccionado y un
            # «Apply role» distraido lo convertia en propietario. Ahora el defecto es
            # el canonico y un rol desconocido se ENSEÑA tal cual (set_role lo rechaza).
            _rcur = str(u.get("Role", "") or "field")
            _rols, _ri = ui.opciones_con_actual(auth.ROLES, _rcur)
            _nrol = _rc.selectbox(t("Role"), _rols,
                                  index=_ri,
                                  key=f"{k}_rol")
            if _rc.button(t("Apply role"), key=f"{k}_chrol"):
                ok, msg = auth.set_role(sel, _nrol); (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
            _gcur = str(u.get("Group", "") or "")
            _gopts, _gi = ui.opciones_con_actual(_gopts, _gcur)    # v487: se conserva
            _ngrp = _gc.selectbox(t("Company"), _gopts,
                                  index=_gi,
                                  key=f"{k}_grp")
            if _gc.button(t("Apply company"), key=f"{k}_chgrp"):
                ok, msg = auth.set_group(sel, _ngrp); (flash.exito if ok else st.error)(msg)
                if ok:
                    _aviso_fichado(u, grupo)
                if ok:
                    st.rerun()
        if activo:
            if st.button(t(":material/block: Deactivate (they will not be able to sign in)"), key=f"{k}_de",
                         width="stretch"):
                ok, msg = auth.set_active(sel, False); (flash.exito if ok else st.error)(msg)
                if ok:
                    _aviso_fichado(u, grupo)
                if ok:
                    st.rerun()
        else:
            if st.button(t(":material/check_circle: Activate"), key=f"{k}_act", width="stretch"):
                ok, msg = auth.set_active(sel, True); (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()

    elif _sec == "📇 Contacto":
        if not es_campo:
            # v613 · lo que se exige sale de la MISMA regla que la puerta
            st.caption(t("Contact details (email + Telegram) are only required for field users. You can record them anyway.")
                       if _nt.exige_telegram_campo() else
                       t("Only the email is required, and only for field users (Telegram is optional for now). You can record them anyway."))
        elif not contacto_ok:
            st.warning(t(":material/warning: Without complete contact details they **cannot use the app** and receive no assignments or inductions."))
        _contacto_uno(sel, key_prefix=f"{k}_cc")

    elif _sec == "🎫 Credenciales":
        render_credenciales(sel, grupo, editable=True, key_prefix=f"{k}_cr")

    elif _sec == "📊 Su trabajo":
        c1, c2, c3 = st.columns(3)
        try:
            gh = next((d for d in T.group_hours(grupo, days=None)
                       if d["usuario"] == sel), None)
        except Exception:
            gh = None
        _h = (gh["general"] + gh["proyecto"]) if gh else 0.0
        _pp = (gh.get("por_proyecto") or {}) if gh else {}
        rec = E.by_user(grupo, sel) if E.is_configured() else {"n": 0, "total": 0.0}
        # v422: **con las internas**. Esto es «dónde trabaja esta persona», y para
        # alguien de oficina su asignación permanente ES la oficina: sin ellas, su
        # ficha diría «0 proyectos asignados» teniendo su sitio asignado.
        asg = ([p for p in P.list_projects(grupo=grupo, incluir_internos=True)
                if sel in [x.strip() for x in str(p.get("FieldAssigned", "")).split(";")]]
               if es_campo else [])
        c1.metric(t("Hours recorded"), f"{_h:.1f}")
        c2.metric(t("Receipts uploaded"), rec["n"])
        c3.metric(t("Projects assigned"), len(asg))

        # v227: proyectos asignados CLICKEABLES → abren el proyecto (elementos activos).
        if asg:
            st.markdown(t("**Assigned to** — tap to open:"))
            _ac = st.columns(2)
            for _i, _p in enumerate(asg):
                if _ac[_i % 2].button(f":material/apartment: {_p.get('Name', '')}", key=f"{k}_gp_{_i}",
                                      width="stretch"):
                    st.session_state["_prjsel_pending"] = str(_p.get("ID", ""))
                    st.session_state["_admin_nav_pending"] = ("proyectos", "📊 Proyectos")
                    st.rerun()
        elif es_campo:
            st.caption(t("No projects assigned."))

        # Horas por proyecto de esta persona (del fichaje): dónde ha puesto su tiempo.
        if _pp:
            st.markdown("**Hours per project:** "
                        + " · ".join(f"{_n} {_hh:.1f} h"
                                     for _n, _hh in sorted(_pp.items(), key=lambda x: -x[1])))
        if rec["n"]:
            st.caption(f"They have uploaded receipts totalling **${rec['total']:,.0f}** in all.")
        _saldo_ausencias(grupo, sel, k)        # v677 · H2 del ciclo 3
        st.caption(t("Hours and receipts are managed from :material/schedule: Time clock and each project's detail; this is a summary."))

    else:  # 🗑 eliminar
        st.warning(t("Deleting removes the user and their access. Their time entries, receipts and credentials already recorded **are not deleted** (they stay under their name)."))
        if ui.confirmar_borrado(f"{k}_delok", f"I confirm I want to delete «{sel}»"):
            if st.button(t("Delete permanently"), key=f"{k}_del"):
                ok, msg = auth.delete_user(sel); (flash.exito if ok else st.error)(msg)
                if ok:
                    _aviso_fichado(u, grupo)
                if ok:
                    st.session_state.pop(sel_key, None)
                    st.rerun()


def _tarifa_persona(u, sel, grupo, k):
    """La tarifa por hora y DESDE CUÁNDO vale (v774 · GAS-05, D3 del usuario). Lo trabajado antes conserva la suya: cambiarla
    reescribía el coste de las obras terminadas y volvía a facturar lo ya facturado."""
    from core import tarifas as _TF
    _tr = _TF.leer(u.get("RateHistory"), u.get("HourlyRate"))
    _hoy = clock.today(grupo)
    _tar0 = _TF.en(_tr, _hoy)
    tar = st.number_input(t(":material/payments: Hourly rate"), min_value=0.0, step=1.0,
                          value=float(_tar0), key=f"{k}_tar", help=t("Used to cost the labour."))
    _cambia = abs(float(tar) - _tar0) >= 0.005
    _desde = None
    if max(r for _d, r in _tr) > 0:
        _desde = st.date_input(t("Valid from"), value=_hoy, key=f"{k}_tardesde", format="DD/MM/YYYY",
                               help=t("The hours worked before that day keep the rate they had. To correct a rate that was "
                                      "wrong from the start, choose that earlier day."))
        if _cambia and _desde:
            st.caption(t(":material/history: Up to {d}, their hours stay at {a}; from {f}, {b}.",
                         d=(_desde - timedelta(days=1)).strftime("%d/%m/%Y"),
                         a=T_dinero(_TF.en(_tr, _desde - timedelta(days=1))), f=_desde.strftime("%d/%m/%Y"), b=T_dinero(tar)))
    else:
        st.caption(t("They had no rate: this one applies to all their hours."))
    # ⚠️ v663 · sin cambio no hay nada que guardar: con 0 decía «Rate … updated» (ciclo 1)
    if st.button(t("Save rate"), key=f"{k}_savetar", width="stretch", disabled=not _cambia):
        ok, msg = auth.set_rate(sel, tar, _desde)
        (flash.exito if ok else st.error)(msg)
        if ok:
            st.rerun()
    if len(_tr) > 1:
        st.caption(t("Rates so far: {l}", l=" · ".join(
            (T_dinero(r) if d is None else t("{r} from {d}", r=T_dinero(r), d=d.strftime("%d/%m/%Y"))) for d, r in _tr)))


def _condiciones(u, sel, grupo, k) -> None:
    """Sus días de vacaciones y de baja al año, y si es casual y DESDE CUÁNDO (v785 · D3 y D4 de Absences). Lo de antes de ese
    día no cambia: una colilla vieja con un festivo dentro sigue como se pagó."""
    from core import ausencias as _AU, condiciones as _CD
    _hoy = clock.today(grupo)
    _def = {x: float(_AU.TIPOS[x]["dias_anio"]) for x in (_AU.VACACIONES, _AU.ENFERMEDAD)}
    _v0, _e0 = (_CD.dias_al_anio(u, x, _def[x]) for x in (_AU.VACACIONES, _AU.ENFERMEDAD))
    _c0 = _CD.es_casual(u, _hoy)
    with st.container(border=True, key=f"{k}_cond"):
        st.markdown(t(":material/beach_access: **Leave and public holidays**"))
        c1, c2 = st.columns(2)
        # la clave lleva LO GUARDADO (v600): tras guardar, la caja sigue al dato
        _v = c1.number_input(t("Annual leave days per year"), min_value=0.0, max_value=366.0, step=1.0, value=_v0,
                             key=f"{k}_vac_{_v0:g}", format="%g", help=t("The company's normal is {n}.", n=f"{_def[_AU.VACACIONES]:g}"))
        _e = c2.number_input(t("Sick leave days per year"), min_value=0.0, max_value=366.0, step=1.0, value=_e0,
                             key=f"{k}_sick_{_e0:g}", format="%g", help=t("The company's normal is {n}.", n=f"{_def[_AU.ENFERMEDAD]:g}"))
        _c = st.checkbox(t("Casual"), value=_c0, key=f"{k}_cas_{_c0}",
                         help=t("A casual is not paid the public holidays they do not work, nor the days the company closes and pays."))
        _desde = _hoy
        if _c != _c0:
            _desde = st.date_input(t("Valid from"), value=_hoy, key=f"{k}_casdesde", format="DD/MM/YYYY",
                                   help=t("Payslips with public holidays before that day stay as they were."))
        # lo que coincide con lo normal de la empresa no se escribe: si un día cambia lo normal, le sigue
        _g = lambda n, x: None if abs(n - _def[x]) < 0.005 else float(n)      # noqa: E731
        if st.button(t("Save leave and holidays"), key=f"{k}_savecond", width="stretch",
                     disabled=(_v, _e, _c) == (_v0, _e0, _c0) or _desde is None):
            ok, msg = auth.set_condiciones(sel, _c, _desde, _g(_v, _AU.VACACIONES), _g(_e, _AU.ENFERMEDAD))
            (flash.exito if ok else st.error)(msg)
            if ok:
                st.rerun()


def T_dinero(v) -> str:
    from core import theme
    return theme.dinero_justo(v)


def _aviso_fichado(u, grupo) -> None:
    """v774 · HOR-07: quien se va (o cambia de empresa) con una entrada abierta sigue sumando horas a su obra. Se dice."""
    try:
        from core import timeclock
        _s = [x for x in timeclock.open_sessions(str(u.get("Name", "")), grupo, str(u.get("User", ""))).values() if x]
        if _s:
            flash.aviso(t(":material/warning: They still have a time entry open since {h}: it keeps adding hours. Close it in "
                          "Finance → Hours (from the day after).", h=timeclock._ts_legible(min(x["clock_in"] for x in _s))))
    except Exception as e:
        logger.warning("auth_ui._aviso_fichado: %s", e)


def _saldo_ausencias(grupo, sel, k):
    """El saldo de vacaciones, baja y días libres de la persona, en su ficha (v677, H2 del ciclo 3: «Their work» no lo
    decía y había que preguntárselo al asistente). Activo: «Register an absence» abre la bandeja con ella elegida."""
    from core import ausencias as _AU
    if not _AU.is_configured():
        return
    _p = []
    for _tp in _AU.TIPOS:
        try:
            s = _AU.saldo(grupo, sel, _tp)
        except Exception as e:
            logger.warning("auth_ui._saldo_ausencias: %s", e)
            return
        if s["ilimitado"]:
            _p.append(t("{x}: {n} used", x=_AU.nombre_tipo(_tp), n=f"{s['usados']:.0f}"))
        else:
            _p.append(t("{x}: **{n}** of {a} left", x=_AU.nombre_tipo(_tp), n=f"{max(s['disponibles'], 0):.0f}",
                        a=f"{s['asignados']:.0f}")
                      + (" " + t("({n} pending)", n=f"{s['pendientes']:.0f}") if s["pendientes"] else ""))
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.markdown(t(":material/beach_access: **Leave balance** · ") + " · ".join(_p))
    if c2.button(t(":material/person_add: Register an absence"), key=f"{k}_ausreg", width="stretch"):
        st.session_state["_aus_of_pers_pending"] = sel
        st.session_state["_admin_nav_pending"] = ("planificacion", "🌴 Ausencias")
        st.rerun()


def _error_email_alta(em, confirmado, obligatorio=True) -> str:
    """El error del correo al dar de ALTA, o '' (v557). Se mira ANTES de crear al
    usuario: con el correo después, una dirección rechazada dejaba la cuenta creada
    y sin correo."""
    if not str(em or "").strip():
        return t("Email is required for workers.") if obligatorio else ""
    _rv = auth.revisar_email(em)
    if not _rv["ok"]:
        return _rv["motivo"]
    if _rv["sugerencia"] and not confirmado:
        return t("Did you mean **{x}**? If the address is right, tick «The email is correct "
                 "as written» and press the button again.", x=_rv["sugerencia"])
    return ""


def _estado_contacto(u) -> str:
    """El CORREO de una persona (v557): 'invalido' (no es un correo: «driver 1»),
    'errata' (parece «hotmai.com»), 'falta' (vacío) u 'ok'. La regla de «contacto
    completo» (correo + Telegram) es otra y no cambia."""
    _e = str(u.get("Email", "") or "").strip()
    if not _e:
        return "falta"
    _rv = auth.revisar_email(_e)
    if not _rv["ok"]:
        return "invalido"
    return "errata" if _rv["sugerencia"] else "ok"


def _crear_usuario_form(grupo):
    """Alta de un usuario de campo (email obligatorio; el Telegram se vincula luego).

    ⚠️ v557 · `clear_on_submit=True` borraba TODO al dar un error (visto en producción:
    sin correo, se iban también usuario, nombre y contraseña). Ahora se conserva lo
    escrito y solo se vacía al crear, con un formulario nuevo (`_fc_gen`)."""
    _g = st.session_state.get("_fc_gen", 0)
    with st.form(f"form_campo_{_g}", clear_on_submit=False, enter_to_submit=False):
        u  = st.text_input(t("Username"), key=f"fc_u_{_g}")
        nm = st.text_input(t("Name"), key=f"fc_n_{_g}")
        pw = st.text_input(t("Password"), type="password", key=f"fc_p_{_g}",
                           help=t("At least {n} characters.", n=auth.MIN_PW))
        em = st.text_input(t(":material/mail: Email (REQUIRED)"), key=f"fc_e_{_g}")
        em_ok = st.checkbox(t("The email is correct as written (skip the typo check)"),
                            key=f"fc_eok_{_g}")
        st.caption(t("Telegram is linked from their record once created."))
        if st.form_submit_button(t("Create")):
            _err = _error_email_alta(em, em_ok)
            if _err:
                st.error(_err)
            else:
                # ⚠️ Canonico (v469): con "campo" salia «Invalid role.» y no se
                # podia dar de alta a NADIE de campo — el fallo que se reporto.
                ok, msg = auth.add_user(u, pw, "field", nm, grupo)
                if ok:
                    _okc, _mc = auth.set_contact(u, email=em)
                    st.session_state["_fc_gen"] = _g + 1
                    flash.exito(msg)
                    if not _okc:            # v742 · sin email el campo no recibe avisos: se dice
                        flash.aviso(t("User created, but the email was not saved: {e}. Add it in the user's "
                                      "contact.", e=_mc))
                    st.rerun()
                else:
                    st.error(msg)


def _soltar_tablas_usuarios():
    """Suelta la selección de la tabla de usuarios, en TODOS sus filtros (v557: hay una
    clave por filtro, `gu_tbl_<filtro>`). ⚠️ v755 · y otra GENERACIÓN en la clave: quitar la clave de la sesión no le
    llega al navegador (trampa 31), que devolvía la selección en el clic siguiente y volvía a abrir la ficha."""
    from core import home_ui
    home_ui.soltar_tabla("gu_tbl")


def _grupo_usuarios(grupo):
    """👷 Usuarios de campo (v226): panorama ACTIVO — fila de salud del equipo + tabla
    CLICKEABLE (al seleccionar una fila se abre la ficha 360° de esa persona, en vez del
    desplegable aparte que había). La ficha (`_ficha_usuario`) no cambia.
    El aviso de vencimientos ya NO se dispara aquí (desde v187 corre al login, app.py)."""
    from core import credentials as C
    users = auth.list_users(grupo=grupo)
    gente = [u for u in users if u["Role"].lower() == "field"]

    if not gente:
        st.info(t("You have no workers yet. Add the first one here."))
        with st.expander(t("Add a worker"), icon=":material/person_add:", expanded=True, key="exp_campo_nuevo_primero"):
            _crear_usuario_form(grupo)
        return

    # ── Ficha abierta (`_gu_open` = usuario) — fuente de verdad, para: (a) deep-links
    #    "Nombre (usuario)" desde la agenda de HOME (v200) y Finanzas·Horas (v215), que
    #    ya no encuentran el desplegable viejo; (b) que la ficha persista entre sus
    #    propios reruns; (c) cerrarla al eliminar al usuario. ──
    _deep = st.session_state.pop("gp_fichasel", None)
    if _deep:
        _du = (_deep.rsplit("(", 1)[-1].rstrip(")").strip()
               if "(" in str(_deep) else str(_deep).strip())
        st.session_state["_gu_open"] = _du
        st.session_state["_bajar_cpx_gu_ficha"] = True
        _soltar_tablas_usuarios()                  # descarta cualquier selección previa
        # ⚠️ v577 · aquí solo hay fichas del CAMPO: quien llegaba pidiendo a un
        # administrador (tocarlo en Horas, en el «No rate» del resumen, en el buscador…)
        # o a alguien de baja se quedaba en la lista sin abrir nada y sin saber por qué.
        if not any(u["User"] == _du for u in gente):
            _nom = (str(_deep).rsplit("(", 1)[0].strip() if "(" in str(_deep) else "") or _du
            _otro = next((u for u in users if u["User"] == _du), None)
            if _otro is not None:
                st.info(t(":material/info: **{n}** is not a worker ({r}): their record and "
                          "hourly rate are kept by the owner, in Administration → Users.",
                          n=_nom, r=_etq(str(_otro.get("Role", "")))))
            else:
                st.info(t(":material/person_off: **{n}** has no account in this company any "
                          "more: there is no record to open.", n=_nom))
    _op = st.session_state.get("_gu_open")
    if _op and not any(u["User"] == _op for u in gente):   # p.ej. tras eliminarlo
        st.session_state.pop("_gu_open", None)
        _soltar_tablas_usuarios()

    # ── Salud de credenciales por usuario (1 lectura CACHEADA) ──
    _peor = {}          # {usuario_lower: 'vencido'|'por_vencer'|'vigente'}
    if C.is_configured():
        _rank = {"vencido": 3, "por_vencer": 2, "vigente": 1}
        try:
            for r in C.list_group(grupo):
                _uu = str(r.get("User", "")).strip().lower()
                _s = C.status(r.get("ExpiryDate"))
                if _s and _rank.get(_s, 0) > _rank.get(_peor.get(_uu, ""), 0):
                    _peor[_uu] = _s
        except Exception:
            pass
    _ico = {e: _etq(e) for e in ("vencido", "por_vencer", "vigente")}

    def _activo(u):
        return str(u.get("Active", "")).strip().upper() in ("SI", "TRUE", "1", "SÍ")

    def _cont_ok(u):
        from core import notify as _nt
        return _nt.contacto_campo_ok(u)           # v613 · la regla de la puerta

    # ── Fila de SALUD del equipo: ACTIVA (v557) ──
    # ⚠️ Era una línea de texto: «9 with no contact details» no llevaba a nadie. Ahora
    # cada problema es un filtro y la tabla enseña SOLO esas personas.
    _nact = sum(1 for u in gente if _activo(u))
    _f = {
        "sin_contacto": (":material/warning:", t("with no contact details"),
                         [u for u in gente if not _cont_ok(u)]),
        "correo": (":material/unsubscribe:", t("invalid or suspicious email"),
                   [u for u in gente if _estado_contacto(u) in ("invalido", "errata")]),
        "por_vencer": (":material/schedule:", t("cred. expiring"),
                       [u for u in gente if _peor.get(u["User"].strip().lower()) == "por_vencer"]),
        "vencidas": (":material/cancel:", t("expired credential(s)"),
                     [u for u in gente if _peor.get(u["User"].strip().lower()) == "vencido"]),
        "inactivos": (":material/block:", t("inactive"), [u for u in gente if not _activo(u)]),
    }
    _ops = [k for k, v in _f.items() if v[2]]
    st.markdown(f":material/group: **{len(gente)}** {t('people')} · "
                f":green[:material/check_circle:] **{_nact}** {t('active')}")
    # ⚠️ Un filtro que ya no tiene a nadie (se arregló) no puede quedarse elegido: se
    # suelta ANTES de crear el control (regla v111).
    if st.session_state.get("gu_filtro") not in _ops:
        st.session_state["gu_filtro"] = None
    _filtro = (st.pills(t("Show only"), _ops, selection_mode="single", key="gu_filtro",
                        format_func=lambda k: f"{_f[k][0]} {len(_f[k][2])} {_f[k][1]}",
                        label_visibility="collapsed")
               if _ops else None)
    vista = _f[_filtro][2] if _filtro else gente

    # ⚠️ Quién RECIBE las alarmas del grupo y no tiene por dónde recibirlas. La
    # alarma se escribe igual, pero no sale de la app: solo la ve quien entre a
    # mirar — y desde v373 un control de seguridad en NO abre alarma. Va AQUÍ,
    # que es donde se carga el email, y no en el resumen del día (su rejilla es de
    # nueve indicadores fijos, v305). Estas cuentas no salen en la tabla de abajo:
    # son administradores y propietarios, no personal de campo.
    try:
        from core import admin_digest as _ad
        _sc = (_ad.group_digest(grupo) or {}).get("avisos_sin_canal") or []
    except Exception:
        _sc = []
    if _sc:
        st.warning(
            t(":material/notifications_off: **This company's alerts do not reach {n}** of their "
              "recipients: {x}. With no email and no Telegram, the alert stays inside the app. "
              "Fix it by adding an email on their profile.")
            .replace("{n}", str(len(_sc)))
            .replace("{x}", ", ".join(f"**{x['usuario']}** ({_etq(str(x['rol']))})" for x in _sc)))

    # ── Tabla CLICKEABLE → abre la ficha de esa persona ──
    def _contacto_txt(u):
        # v557 · «ContactName» salía en bruto (ahora «Contacto» → «Contact») y el
        # correo que no es un correo se señala en vez de pasar por «missing»
        _ce = _estado_contacto(u)
        if _ce == "invalido":
            return t("invalid email")
        if _ce == "errata":
            return t("check email")
        return t("yes") if _cont_ok(u) else t("missing")

    def _tarifa(v):
        # v557 · «55» → «$55»
        try:
            x = float(str(v).replace(",", "."))
        except (TypeError, ValueError):
            return "—"
        if not x:
            return "—"
        return f"${x:,.0f}" if x.is_integer() else f"${x:,.2f}"

    _tfs, _hoy_t = auth.tarifas(grupo), clock.today(grupo)
    _rows = [{
        "User": u["User"], "Name": u["Name"] or u["User"],
        "Active": t("yes") if _activo(u) else t("no"),
        "Contacto": _contacto_txt(u),
        "Credentials": _ico.get(_peor.get(u["User"].strip().lower()), "—"),
        "Rate/h": _tarifa(_tfs.en(u["User"], _hoy_t)),              # v774 · la de hoy (una con fecha futura aún no vale)
    } for u in vista]
    # ⚠️ La clave lleva el FILTRO: la selección es un número de fila, y la fila 3 de
    # «sin contacto» no es la fila 3 de todos — sin esto se abriría otra ficha.
    # ⚠️ v598 · `single-cell`, como Files en v592: con `single-row` un toque en la celda solo
    # la enmarcaba (la ficha se abría únicamente marcando la casilla).
    _gen_gu = int(st.session_state.get("_gen_gu_tbl", 0) or 0)     # v755 · `home_ui.soltar_tabla` la sube al soltarla
    # v771 · y QUIÉN sale: con el mismo filtro, dar de alta o de baja a alguien también mueve las filas
    _clave_gu = edicion.de_filas(f"gu_tbl_{_filtro or 'todos'}" + (f"_{_gen_gu}" if _gen_gu else ""),
                                 [u["User"] for u in vista])
    # ⚠️ v756 · el toque se atiende en un CALLBACK, que corre ANTES de la pasada: (#10 del tracker) desmarcar la fila
    # CIERRA la ficha —volver a Users no pasa por aquí (no cambia la selección) y la deja como estaba—, y la miga
    # «Planning › Workers › nombre», que se pinta arriba, ya lleva el nombre (iba una pasada por detrás, visto al
    # medir v755). Lo de abajo (la selección en la pasada) se queda: la ficha sigue abierta con la fila marcada.
    _ev = st.dataframe(pd.DataFrame(_rows), hide_index=True, width="stretch",
                       on_select=functools.partial(_gu_al_tocar, _clave_gu, tuple(u["User"] for u in vista)),
                       selection_mode="single-cell",
                       key=_clave_gu,
                       column_config=tabla.cfg())
    st.caption(t(":material/touch_app: Tap a row to open and manage that person's record.  Credentials: valid / expiring / expired / — not recorded."))
    try:
        _s = _ev.selection        # v598 · la fila de la CELDA tocada (o la de la casilla)
        _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    except Exception:
        _sr = []
    if _sr and _sr[0] < len(vista):
        # ⚠️ v634 · Contra la última fila TOCADA, no contra la ficha abierta: la ficha sigue abierta
        # al volver a Users, y tocar a esa persona no bajaba (medido: se quedó en y=833).
        if st.session_state.get("_gu_tocado") != vista[_sr[0]]["User"]:
            st.session_state["_gu_tocado"] = vista[_sr[0]]["User"]
            st.session_state["_bajar_cpx_gu_ficha"] = True
        st.session_state["_gu_open"] = vista[_sr[0]]["User"]
    else:
        st.session_state.pop("_gu_tocado", None)
    _op = st.session_state.get("_gu_open")
    _oi = next((i for i, u in enumerate(gente) if u["User"] == _op), None) if _op else None
    if _oi is not None:
        st.markdown("---")
        # sel_key por defecto (gp_fichasel, ya popeado aquí): al eliminar deja `_gu_open`
        # apuntando al usuario borrado → el bloque de arriba cierra la ficha en el rerun.
        # ⚠️ v633 · La ficha se abre debajo de la tabla y la vista subía: quedaba fuera de pantalla.
        from core import projects_ui as _PU
        with st.container(key="cpx_gu_ficha"):
            _PU._bajar_a("cpx_gu_ficha", "_bajar_cpx_gu_ficha", bloque="start")
            _ficha_usuario(gente[_oi], grupo)

    # ── Secundarios: matriz de credenciales + crear usuario ──
    if C.is_configured():
        try:
            tipos, filas = C.matrix(grupo)
            if tipos:
                with st.expander(t("Credentials matrix (users × tickets)"),
                                 icon=":material/table_chart:"):
                    st.caption(t("Credentials: valid / expiring (≤30 d) / expired / — not recorded"))
                    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch", column_config=tabla.cfg())
        except Exception:
            pass
    with st.expander(t("Add a worker"), icon=":material/person_add:", key="exp_campo_nuevo"):
        _crear_usuario_form(grupo)


