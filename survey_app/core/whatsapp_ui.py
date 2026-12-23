"""WhatsApp en COPEX, etapa 2 (v722): la página de la oficina (Projects → WhatsApp) y la pestaña WhatsApp de la obra.

Decisiones del usuario (01/12/2026): E1 la obra de cada chat se elige AQUÍ (y un chat de persona va a la obra de esa
persona ese día); E2 se proponen parte, To-do, plano, avisos del constructor y compromisos, y NADA se guarda sin Confirm;
E3 solo la oficina (el campo no ve esto); E5 el agente PARAMETRIZADO: sus ajustes, aquí («Assistant settings»).

⚠️ Las acciones de las tarjetas corren en el `on_click` (antes de pintar): así no queda un bloque fantasma (trampa 37) y
el aviso de `flash` sale en ESTA pasada (trampa 41).
"""
import logging

import pandas as pd
import streamlit as st

from core import edicion
from core import flash
from core import theme as T
from core import whatsapp as W
from core.fallos import LecturaFallida
from core.i18n import t
from core.maps import literal_md

logger = logging.getLogger(__name__)

_TIPO = {"log": (":material/rate_review:", "Daily log", T.AZUL), "todo": (":material/checklist:", "To-do", T.AMBAR),
         "doc": (":material/description:", "Drawing", "#8e44ad"),
         "issue": (":material/report:", "Builder issue", T.ROJO),
         "question": (":material/help:", "Question", "#16a085"),
         "commitment": (":material/event:", "Commitment", T.VERDE),
         W.FOTO: (":material/photo_camera:", "Photos", T.AZUL)}
_ESTADO = {W.PENDIENTE: "waiting", W.ABIERTA: "not answered yet", W.RESPONDIDA: "answered", W.INFO: "",
           W.CONFIRMADA: "confirmed", W.DESCARTADA: "dismissed", W.VISTA: "seen"}
_MODELOS = ["claude-sonnet-5-5"]          # el coste del tope se calcula a su precio (`parte_agente.coste_usd`)
_ESFUERZOS = ["low", "medium", "high"]
_NOMBRE_MODELO = {"claude-sonnet-5-5": "Claude Sonnet 5.5"}


def _yo() -> str:
    return str((st.session_state.get("auth") or {}).get("usuario", "") or "office")


def _dmy(s) -> str:
    s = str(s or "")
    return "%s/%s %s" % (s[8:10], s[5:7], s[11:16]) if len(s) >= 16 else s


def _hora_local(iso, grupo) -> str:
    """v723 · una marca UTC de la hoja (`WhatsAppStatus.Updated`) a la hora de la empresa: «last signal» salía en UTC."""
    from datetime import datetime
    from core import clock
    try:
        d = datetime.fromisoformat(str(iso).strip().replace("Z", "+00:00"))
        return d.astimezone(clock._zone(grupo)).strftime("%d/%m %H:%M") if d.tzinfo else _dmy(str(iso).replace("T", " "))
    except Exception:
        return _dmy(str(iso or "").replace("T", " "))


def _nombre_tipo(tp) -> str:
    return t(_TIPO.get(tp, ("", tp, T.AZUL))[1])


# ═════════════════════════════════════════════════════════════════
# Lo que hace cada botón (en el on_click: antes de pintar)
# ═════════════════════════════════════════════════════════════════
def _autor(item, grupo) -> str:
    """Quién es en COPEX el autor del parte: lo que dijo el puente o, si la oficina lo dijo DESPUÉS, la lista de
    personas de ahora."""
    d = W.detalle(item)
    login = str(d.get("author_login", "") or "")
    if not login:
        ps = W.personas(grupo)
        p = ps.get(W.telefono_limpio(item.get("SenderPhone"))) or W.por_nombre(ps, item.get("Sender"))
        login = str((p or {}).get("Login", "") or "")
    return login


def _apuntado(item, grupo, pid, hecho) -> bool:
    """La propuesta, confirmada. ⚠️ v770 · Si ESTO falla, lo importante ya está guardado: se dice, no «could not be saved»."""
    try:
        W.decidir(item, W.CONFIRMADA, _yo(), grupo, ProjectID=pid)
        return True
    except Exception as e:
        logger.warning("whatsapp_ui._apuntado(%s): %s", item.get("ItemID"), e)
        flash.aviso(hecho + ". " + t("The proposal could not be marked as confirmed: press Confirm again (it is not saved twice)."))
        return False


def _hacer(accion, item, grupo, pid="", autor="") -> None:
    """Las acciones de la oficina sobre una propuesta (E2, E3). Un error se dice y no marca nada. `autor`: el que la
    oficina eligió en la tarjeta cuando no se sabe quién es en COPEX (v723)."""
    pid = pid or str(item.get("ProjectID", "") or "")
    try:
        # ⚠️ v770 · WHA-05: la tarjeta puede ser de hace minutos (otra persona la confirmó o la descartó, o la vez de antes se
        # guardó el parte y falló apuntarlo aquí): se mira la propuesta como está AHORA en la hoja.
        _ahora = W.vigente(item.get("ItemID"), grupo)
        if _ahora and str(_ahora.get("Status", "")) != str(item.get("Status", "")):
            W.invalidar()
            if W.detalle(_ahora).get("removed"):
                flash.info(t("Its author deleted that message in WhatsApp: it is off the list."))
            else:
                flash.info(t("That was already dealt with by {w}: nothing was done again.", w=_ahora.get("DecidedBy") or "—"))
            return
        # v780 · WHA-07/08: el puente le añadió otro mensaje, o su autor lo corrigió, mientras la tarjeta estaba en pantalla
        if _ahora and accion not in ("dismiss", "seen") and W.detalle(_ahora) != W.detalle(item):
            W.invalidar()
            flash.aviso(t("It changed in WhatsApp while you were looking at it: check the new text and confirm again."))
            return
        if accion == "log":
            from core import daily_log as DL
            d = W.detalle(item)
            autor = autor or _autor(item, grupo)
            if not (pid and autor):
                flash.aviso(t("Choose the project and say who the author is in COPEX first."))
                return
            from core.num import parse_date as _pdt
            dia = _pdt(d.get("day"))                # v767 · A15: día primero, como toda fecha
            _txt = d.get("text") or item.get("Summary", "")
            DL._invalidate()
            _ya = DL.igual(pid, autor, dia, _txt)   # v770 · el mismo parte ya está: se enlaza, no se guarda otro
            ok, res = (True, str(_ya.get("ID", ""))) if _ya else DL.crear(pid, grupo, _txt, autor, dia=dia, origen=DL.WHATSAPP)
            if not ok:
                flash.error(res)
                return
            if not _apuntado(item, grupo, pid, t("The daily log {id} is saved", id=res)):
                return
            flash.exito(t("Daily log {id} saved for {who}. Review it in the project's daily logs to credit the progress.",
                          id=res, who=autor))
        elif accion == "todo":
            from core import tareas as TA
            if not pid:
                flash.aviso(t("Choose the project first."))
                return
            ok, res = TA.crear(pid, grupo, W.detalle(item).get("text") or item.get("Summary", ""), _yo())
            # v770 · «ya está en la lista» = confirmada: solo quedaba «Not needed», que le enseñaba al asistente que no servía
            if not ok and res != t("That task is already on the list."):
                flash.error(res)
                return
            if not _apuntado(item, grupo, pid, t("The task is on the list")):
                return
            flash.exito(t("Added to the project's To-do."))
        elif accion == "photo":
            # v780 · D7 · de «Office only» a foto de la obra: desde aquí las ve la cuadrilla
            from core import projects as P
            n = P.cambiar_tipo_documentos(pid, W.detalle(item).get("files") or [], "foto")
            if not _apuntado(item, grupo, pid, t("The photos are in the project")):
                return
            flash.exito(t("{n} photos are now in the project's site photos: the crew sees them.", n=n) if n != 1 else
                        t("The photo is now in the project's site photos: the crew sees it."))
        elif accion == "files":
            W.decidir(item, W.VISTA, _yo(), grupo, ProjectID=pid)
            st.session_state["_prjsel_pending"] = pid
            st.session_state["_prj_sec_pending"] = "📎 Archivos"
        elif accion == "answered":
            W.decidir(item, W.RESPONDIDA, _yo(), grupo, ProjectID=pid, AnsweredBy=t("the office"))
            flash.exito(t("Marked as answered."))
        elif accion == "seen":
            W.decidir(item, W.VISTA, _yo(), grupo, ProjectID=pid)
        elif accion == "dismiss":
            W.decidir(item, W.DESCARTADA, _yo(), grupo, ProjectID=pid)
            flash.info(t("Dismissed. The assistant learns from it."))
    except Exception as e:
        logger.warning("whatsapp_ui._hacer(%s): %s", accion, e)
        flash.error(t("That could not be saved. Try again in a minute."))


# ═════════════════════════════════════════════════════════════════
# Una propuesta = una tarjeta
# ═════════════════════════════════════════════════════════════════
def _botones(item) -> list:
    """[(etiqueta, acción, principal)] según el tipo y el estado."""
    tp, es = item.get("Type"), item.get("Status")
    if tp == "log" and es == W.PENDIENTE:
        return [(t("Confirm as {who}'s daily log", who=item.get("Sender", "") or "?"), "log", True),
                (t("It isn't a log"), "dismiss", False)]
    if tp == "todo" and es == W.PENDIENTE:
        return [(t("Add to To-do"), "todo", True), (t("Not needed"), "dismiss", False)]
    if tp == "doc" and es == W.PENDIENTE:
        return [(t("Open Files"), "files", True), (t("Not for this project"), "dismiss", False)]
    if tp == W.FOTO and es == W.PENDIENTE:
        return [(t("Show them to the crew"), "photo", True), (t("Keep them for the office"), "seen", False)]
    if tp == "question" and es == W.ABIERTA:
        return [(t("Mark as answered"), "answered", True), (t("Not a question for us"), "dismiss", False)]
    if tp in ("issue", "commitment") and es == W.INFO:
        return [(t("Got it"), "seen", False), (t("Not useful"), "dismiss", False)]
    return []


def _lineas(texto) -> str:
    """El texto de un parte, una línea por renglón y sin los vacíos (v723: «· ·» al aplanarlo)."""
    return "  \n".join(literal_md(x.strip()) for x in str(texto or "").splitlines() if x.strip())


def tarjeta(item, grupo, clave, pid_elegido="", obras=None) -> None:
    """Una propuesta. `obras` ({ID: etiqueta}): la tarjeta lleva DENTRO el selector de obra («No job yet», v723)."""
    icono, nombre, color = _TIPO.get(item.get("Type"), ("", item.get("Type", ""), T.AZUL))
    d = W.detalle(item)
    estado = _ESTADO.get(item.get("Status"), "")
    with st.container(border=True, key="wa_card_%s" % clave):
        _obra = (obras or {}).get(str(item.get("ProjectID", "") or ""), "")     # v723 · en «To confirm», su obra
        _sub = " · ".join(x for x in (literal_md(item.get("Sender", "")), _dmy(item.get("MessageDate")),
                                       literal_md(item.get("Chat", "")), literal_md(_obra)) if x)
        st.markdown(T.chip(t(nombre), color) + (" " + T.chip(t(estado), T.GRIS_TXT) if estado else "")
                    + " <span class='wa-sub'>%s</span>" % _sub, unsafe_allow_html=True)
        if item.get("Type") == W.FOTO:
            _fotos(d.get("files") or [])
        else:
            st.markdown(literal_md(item.get("Summary", "")))
        if item.get("Type") == "log" and d.get("text"):
            st.caption(_lineas(d["text"]))
        if d.get("follows"):                 # v780 · WHA-07
            st.caption(t(":material/subdirectory_arrow_right: It continues one that was already dealt with: this is only the new part."))
        if d.get("now"):                     # v780 · WHA-08
            st.caption(t(":orange[:material/edit: Its author edited it in WhatsApp after it was read.]")
                       + ("" if item.get("Type") == "log" else " " + t("It says now: {x}", x=literal_md(d["now"][:300]))))
        if item.get("Type") == "question" and item.get("Status") == W.RESPONDIDA and item.get("AnsweredBy"):
            st.caption(t("Answered by {who} · {when}", who=literal_md(item.get("AnsweredBy", "")),
                         when=_dmy(item.get("AnsweredAt"))))
        if item.get("Type") == "commitment" and item.get("DueDate"):
            st.caption(t(":material/event: Due {d} — in «Next 7 days» on Home", d=_dmy(item["DueDate"] + " 00:00")[:5]))
        if obras is not None and not item.get("ProjectID"):
            pid_elegido = st.selectbox(t("Project for this one"), [""] + list(obras),
                                       key="wa_nj_pid_%s" % item.get("ItemID"),
                                       format_func=lambda x: obras.get(x, t("— choose the project —")))
        elegido = ""
        if item.get("Type") == "log" and item.get("Status") == W.PENDIENTE and not _autor(item, grupo):
            # v723 · sin teléfono (o sin decir quién es) la oficina elige aquí el autor; si no, solo se podía descartar
            usuarios = _usuarios(grupo)
            elegido = st.selectbox(t("Who wrote it, in COPEX?"), [""] + list(usuarios), key="wa_autor_%s" % clave,
                                   format_func=lambda u: usuarios.get(u, t("— choose the person —")))
            st.caption(t(":orange[:material/person_search:] Or say once who **{who}** is (Projects → WhatsApp → "
                         "People) and their next logs know it.", who=literal_md(item.get("Sender", ""))))
        bts = _botones(item)
        if bts:
            cs = st.columns(len(bts))
            for c, (etq, acc, prin) in zip(cs, bts):
                if acc == "log" and elegido:          # v724 · «Confirm as Yo's…» con el autor elegido decía otro
                    etq = t("Confirm as {who}'s daily log", who=_usuarios(grupo).get(elegido, elegido).split(" · ")[-1])
                pid = pid_elegido or str(item.get("ProjectID", "") or "")
                autor = elegido or _autor(item, grupo)
                apagado = (acc in ("log", "todo", "files") and not pid) or (acc == "log" and not autor)
                c.button(etq, key="wa_%s_%s" % (acc, clave), type="primary" if prin else "secondary",
                         width="stretch", disabled=apagado, on_click=_hacer, args=(acc, item, grupo, pid, elegido))


def _fotos(ids) -> None:
    """v780 · D7 · Las fotos que mandó en un chat de persona: solo las ve la oficina hasta que diga que son de la obra."""
    st.markdown(t("{n} photos. Only the office sees them.", n=len(ids)) if len(ids) != 1 else t("1 photo. Only the office sees it."))
    try:
        from core import drive_store as DS
        minis = DS.miniaturas(ids[:FOTOS_A_LA_VISTA]) if DS.is_available() else {}
    except Exception as e:
        logger.warning("whatsapp_ui._fotos: %s", type(e).__name__)
        minis = {}
    if minis:
        st.image([minis[i] for i in ids if i in minis], width=110)
    if len(ids) > len(minis):
        st.caption(t("They are in the project's Files, under «Others»."))


FOTOS_A_LA_VISTA = 6
_CSS = ("<style>.wa-sub{color:%s;font-size:13px;margin-left:.25rem}</style>" % T.GRIS_TXT)


# ═════════════════════════════════════════════════════════════════
# La pestaña WhatsApp de la obra (E2, E3: solo la oficina)
# ═════════════════════════════════════════════════════════════════
def tiene(pid, grupo) -> bool:
    """¿Sale la pestaña? Si algún chat va a esta obra o hay propuestas suyas."""
    try:
        return bool(W.de_obra(pid, grupo)) or any(str(c.get("ProjectID", "")) == str(pid) for c in W.chats(grupo))
    except Exception:
        return False


@st.cache_data(ttl=120, show_spinner=False)
def _mensajes_cached(libro: str, grupo: str) -> list:
    """La hoja `WhatsApp` entera: lectura SUELTA (no va en el lote, crece sin parar) y cacheada 2 min por libro."""
    from core import hojas
    return hojas.registros(W.SHEET, W.HEADERS, grupo=grupo) or []


def _conversacion(pid, grupo) -> list:
    """Los mensajes de la obra, con su texto editado y sin los borrados."""
    from core import timeclock
    try:
        filas = _mensajes_cached(timeclock.sheet_id_para(W.SHEET, grupo), str(grupo))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("whatsapp_ui: no se pudo leer la conversación: %s", e)
        return []
    vivos, borrados, editados = {}, set(), {}
    # v723 · lo que llegó de un chat de obra antes de que tuviera obra también es de ella (como en `W.propuestas`)
    del_chat = {c for c, p in W.obra_de_chats(grupo).items() if p == str(pid)}
    # v724 · y lo de un chat de PERSONA, los días en que esa persona estaba en ESTA obra (E1): en PRJ-0038, «0 messages»
    # con 4 propuestas de VDCO
    de_persona, dias = W.persona_de_chats(grupo), {}

    def _de_la_obra(r) -> bool:
        if str(r.get("ProjectID", "")) == str(pid):
            return True
        if r.get("ProjectID"):
            return False
        if r.get("Chat") in del_chat:
            return True
        from core.num import parse_date as _pdt
        _dd = _pdt(r.get("Date"))                   # v767 · A15: por `num.parse_date`
        login, dia = de_persona.get(str(r.get("Chat", ""))), (_dd.isoformat() if _dd else "")
        if not login or not dia:
            return False
        if (login, dia) not in dias:
            try:
                dias[(login, dia)] = W.obras_de_persona(login, grupo, _dd)
            except Exception:
                dias[(login, dia)] = []
        return str(pid) in dias[(login, dia)][:1]      # la PRIMERA, como el puente (un mensaje, una obra)

    for r in filas:
        if r.get("Event") == "message" and _de_la_obra(r):
            vivos[r.get("MessageID")] = r
    for r in filas:                          # una edición o un borrado va con SU mensaje, sea del día que sea
        if r.get("Target") in vivos and r.get("Event") == "delete":
            borrados.add(r.get("Target"))
        elif r.get("Target") in vivos and r.get("Event") == "edit":
            editados[r.get("Target")] = r.get("Text", "")
    out = []
    for mid, r in vivos.items():
        if mid in borrados:
            continue
        out.append(dict(r, Text=editados.get(mid, r.get("Text", ""))))
    return sorted(out, key=lambda r: str(r.get("Date", "")))


def render_obra(pid, grupo) -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    props = W.de_obra(pid, grupo)
    esperan = [p for p in props if p.get("Type") in W.ESPERAN_CONFIRM and p.get("Status") == W.PENDIENTE]
    sitio = [p for p in props if p.get("Type") in ("issue", "question", "commitment")
             and p.get("Status") not in (W.DESCARTADA,)]
    resp = [p for p in props if p.get("Type") == "question" and p.get("Status") == W.RESPONDIDA]
    abiertas = [p for p in props if p.get("Type") == "question" and p.get("Status") == W.ABIERTA]
    from core import projects_ui as PU
    # v723 · cada cifra BAJA a su lista; la de preguntas, la cifra sola (con «0 answered» partía en dos líneas)
    _kpis_pulsables("wao", [
        ("waiting", t("Waiting for you"), str(len(esperan)), t("nothing is saved until you confirm"),
         T.AMBAR if esperan else T.GRIS_TXT, "wa_job_waiting"),
        ("questions", t("Builder questions"), str(len(abiertas)),
         t("open · {r} answered", r=len(resp)),        # v724 · corto: con las horas, «…» a 1024 px
         T.ROJO if abiertas else T.VERDE, "wa_job_site"),
        ("all", t("From WhatsApp"), str(len(props)), t("proposals for this project"), T.AZUL,
         "wa_job_chat")], lambda dest: st.session_state.__setitem__("_bajar_" + dest, True))
    izq, der = st.columns([3, 2], gap="large")
    with izq, st.container(key="wa_job_waiting"):
        PU._bajar_a("wa_job_waiting", "_bajar_wa_job_waiting", bloque="start")
        T.section(t("Waiting for you"), t("COPEX proposes, a person confirms"))
        if not esperan:
            st.caption(t("Nothing waiting. New daily logs, to-dos and drawings from WhatsApp show up here."))
        for i, p in enumerate(esperan):
            tarjeta(p, grupo, "o%d_%s" % (i, p.get("ItemID", "")))
    with der, st.container(key="wa_job_site"):
        PU._bajar_a("wa_job_site", "_bajar_wa_job_site", bloque="start")
        T.section(t("On site"), t("what the builder and the crew said"))
        if not sitio:
            st.caption(t("No questions, issues or commitments yet."))
        # v780 · WHA-18: las preguntas sin contestar primero («1 open» bajaba aquí y no estaba entre las 12 más nuevas), y todas
        sitio = sorted(sitio, key=lambda p: not (p.get("Type") == "question" and p.get("Status") == W.ABIERTA))
        _tod = "_wa_sitio_todos_%s" % pid
        _vis = sitio if st.session_state.get(_tod) else sitio[:12]
        for i, p in enumerate(_vis):
            tarjeta(p, grupo, "s%d_%s" % (i, p.get("ItemID", "")))
        if len(_vis) < len(sitio) and st.button(t("Show all ({n})", n=len(sitio)), key="wa_sitio_todos_%s" % pid):
            st.session_state[_tod] = True
            st.rerun()
    msgs = _conversacion(pid, grupo)
    trabajo = {m for p in props for m in str(p.get("MessageIDs", "")).split(",") if m}
    with st.container(key="wa_job_chat"):
        PU._bajar_a("wa_job_chat", "_bajar_wa_job_chat", bloque="start")
        with st.expander(t("The conversation — {n} messages (the ones about the project, in bold)", n=len(msgs)),
                         key="exp_wa_conv_%s" % pid):
            _todos = "_wa_conv_todos_%s" % pid
            if len(msgs) > 60 and not st.session_state.get(_todos):
                st.caption(t("The last {n} of {m}.", n=60, m=len(msgs)))
                if st.button(t("Show all ({n})", n=len(msgs)), key="wa_conv_todos_%s" % pid):
                    st.session_state[_todos] = True
                    st.rerun()
                _vistos = msgs[-60:]
            else:
                _vistos = msgs
            for m in _vistos:
                txt = literal_md((m.get("Text") or "").replace("\n", " · ")) or "[%s]" % str(m.get("Kind", "")).replace(
                    "Message", "")
                linea = "%s · %s: %s" % (_dmy(m.get("Date")), literal_md(m.get("Sender", "")), txt)
                st.markdown("**%s**" % linea if m.get("MessageID") in trabajo else ":gray[%s]" % linea)
            if not msgs:
                st.caption(t("No messages for this project yet."))


# ═════════════════════════════════════════════════════════════════
# Projects → WhatsApp: chats, personas, ajustes del asistente y lo que no tiene obra
# ═════════════════════════════════════════════════════════════════
def _obras(grupo) -> dict:
    from core import projects as P
    ps = [p for p in P.list_projects(grupo=grupo) if not (P.es_completada(p) or P.es_cancelada(p))]
    return P.etiqueta_proyectos(ps)


def _usuarios(grupo) -> dict:
    from core import auth
    return {str(u.get("User", "")): "%s · %s" % (u.get("User", ""), u.get("Name", "") or "")
            for u in auth.list_users(grupo) if str(u.get("User", ""))}


def _estado_captura(grupo) -> tuple:
    e = W.estado(grupo) or {}
    aviso = W.aviso(grupo)
    return e, aviso


def render_ajustes(grupo) -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    e, aviso = _estado_captura(grupo)
    # v723 · «To confirm»: TODO lo que espera a la oficina, de todas las obras (antes, solo lo que no tenía obra, y
    # el Home caía en Chats); lo sin obra lleva el selector dentro de su tarjeta
    lista = W.bandeja(grupo)
    sin_obra = [p for p in lista if not p.get("ProjectID")]
    _capturados = str(e.get("Chats", "") or "")[:60]          # los nombres de los chats: DATO del PC
    _ok = bool(e) and not aviso
    _kp = [("capture", t("Capture"), t("OK") if _ok else (t("Check it") if e else t("Not set up")),
            t("last signal {x}", x=_hora_local(e.get("Updated", ""), grupo)) if e else t("the office PC"),
            T.VERDE if _ok else T.AMBAR, "chats"),
           ("chats", t("Chats"), str(len(W.chats(grupo))), _capturados or t("none yet"), T.AZUL, "chats"),
           ("waiting", t("Waiting for the office"), str(len(lista)), t("{n} with no project yet", n=len(sin_obra)),
            T.AMBAR if lista else T.GRIS_TXT, "inbox")]
    _kpis_pulsables("wa", _kp, lambda dest: st.session_state.__setitem__("cpxseg_wa_sec", dest))
    if aviso:
        st.warning(aviso)
    if e.get("Note"):
        st.caption(literal_md(str(e["Note"])))
    vista = st.radio(t("WhatsApp section"), ["inbox", "chats", "people", "settings"], horizontal=True,
                     key="cpxseg_wa_sec", label_visibility="collapsed",
                     format_func=lambda o: {"inbox": t(":material/inbox: To confirm"),
                                            "chats": t(":material/forum: Chats"),
                                            "people": t(":material/group: People"),
                                            "settings": t(":material/tune: Assistant settings")}[o])
    if vista == "chats":
        _chats(grupo)
    elif vista == "people":
        _personas(grupo)
    elif vista == "settings":
        _ajustes_form(grupo)
    else:
        T.section(t("To confirm"), t("from every project: COPEX proposes, a person confirms"))
        if not lista:
            st.caption(t("Nothing waiting. New proposals from WhatsApp show up here and in each project's WhatsApp tab."))
        obras = _obras(grupo)
        for p in lista:
            tarjeta(p, grupo, edicion.clave("n", p.get("ItemID", "")), obras=obras)      # v771 · por su ID, no por su puesto


def _kpis_pulsables(pre, kp, al_pulsar) -> None:
    """v723 · Las cifras de arriba se PULSAN (regla de la app: un indicador lleva a lo suyo), con el aspecto de
    `theme` para `cpxkpi_*`: borde del color y la cifra en su tono de texto (el ámbar se lee mal sobre blanco)."""
    _txt = {T.AMBAR: T.AMBAR_TXT}
    st.markdown("<style>" + "".join(
        ".st-key-cpxkpi_%s_%s button{border-left-color:%s!important;}"
        ".st-key-cpxkpi_%s_%s button p:nth-child(2){color:%s!important;}" % (pre, k, c, pre, k, _txt.get(c, c))
        for k, _l, _v, _p, c, _d in kp) + "</style>", unsafe_allow_html=True)
    for col, (k, lbl, val, pie, _c, dest) in zip(st.columns(len(kp)), kp):
        col.button("%s\n\n%s\n\n%s" % (lbl, val, pie), key="cpxkpi_%s_%s" % (pre, k), width="stretch",
                   on_click=al_pulsar, args=(dest,))


def _chats(grupo) -> None:
    T.section(t("Chats"), t("which project each chat belongs to"))
    obras, usuarios = _obras(grupo), _usuarios(grupo)
    filas = W.chats(grupo)
    if not filas:
        st.info(t("No chats yet: the office PC adds them the first time it sends their messages."))
        return
    _kind = {"group": t("Project group"), "person": t("A person"), "test": t("Test"), "ignore": t("Ignore")}
    datos = [{"Chat": c.get("Chat", ""), "Kind": c.get("Kind", "") or "group",
              "Job": str(c.get("ProjectID", "") or ""), "Person": str(c.get("Person", "") or ""),
              "Active": str(c.get("Active", "YES")).upper() == "YES"} for c in filas]
    # ⚠️ v771 · por el CHAT y no por la fila: el puente añade y ordena chats cada 5 min, y la obra elegida para uno caía en otro
    _tb = edicion.tabla(pd.DataFrame(datos), "wa_chats_ed", [f["Chat"] for f in datos], hide_index=True, width="stretch",
                        column_config={
                            "Chat": st.column_config.TextColumn(t("Chat"), disabled=True),
                            # ⚠️ v729 · anchos FIJOS (medido en producción en v728): sin ancho, Streamlit les daba a
                            # «Kind» y «Person» menos de lo que se ve —«Project gro…» a 800 px y «campo000 · hjg,uj…»
                            # a 1024—, y «Project» a 400 («large») dejaba sin sitio a los demás. Con 120 + 300 + 200
                            # caben a 1024; más estrecho, la tabla se desplaza de lado en vez de cortar.
                            "Kind": st.column_config.SelectboxColumn(t("Kind"), options=list(_kind), required=True,
                                                                     width=120,
                                                                     format_func=lambda k: _kind.get(k, k),
                                                                     help=t("A project group goes to its project; a person's "
                                                                            "chat goes to the project that person is on "
                                                                            "that day. Ignore: nothing from that chat is sent "
                                                                            "to COPEX any more.")),
                            "Job": st.column_config.SelectboxColumn(t("Project"), options=[""] + list(obras), width=300,
                                                                    format_func=lambda p: obras.get(p, p),
                                                                    help=t("For a project group or a test chat")),
                            "Person": st.column_config.SelectboxColumn(t("Person"), options=[""] + list(usuarios),
                                                                       width=200,
                                                                       format_func=lambda u: usuarios.get(u, u),
                                                                       help=t("For a person's chat: whose board says "
                                                                              "the project")),
                            "Active": st.column_config.CheckboxColumn(
                                t("Assistant reads it"), help=t("Off: its messages are still kept here, but the assistant proposes "
                                                                "nothing from them. To keep nothing, choose Ignore in Kind."))})
    if st.button(t(":material/save: Save chats"), key="wa_chats_save", type="primary"):
        try:
            _C = {"Kind": ("Kind", lambda v: v or "group"), "Job": ("ProjectID", lambda v: v or ""),
                  "Person": ("Person", lambda v: v or ""), "Active": ("Active", lambda v: "YES" if v else "NO")}
            W.guardar_chats(grupo, [dict({"Chat": k}, **{_C[c][0]: _C[c][1](v) for c, v in cam.items()})
                                    for k, cam in _tb.cambios().items()], _yo())
            _tb.soltar()
            flash.exito(t("Chats saved. The office PC uses them from its next pass (5 min)."))
        except Exception as ex:
            logger.warning("whatsapp_ui._chats: %s", ex)
            flash.error(t("That could not be saved. Try again in a minute."))
        st.rerun()


def _personas(grupo) -> None:
    T.section(t("People"), t("who is who in COPEX, by phone number"))
    usuarios = _usuarios(grupo)
    _roles = {"crew": t("Crew"), "office": t("Office"), "builder": t("Builder"), "client": t("Client"),
              "other": t("Other")}
    ps = list(W.personas(grupo).values())
    if not ps:
        st.info(t("Nobody yet: people show up here when they write in a captured chat."))
        return
    datos = [{"Name": p.get("Name", ""), "Phone": p.get("Phone", ""), "Role": p.get("Role", "") or "",
              "COPEX user": p.get("Login", "") or "", "Note": p.get("Note", "") or ""} for p in ps]
    _tb = edicion.tabla(pd.DataFrame(datos), "wa_people_ed", [f["Phone"] for f in datos], hide_index=True, width="stretch",
                        column_config={
                            "Name": st.column_config.TextColumn(t("WhatsApp name"), disabled=True),
                            "Phone": st.column_config.TextColumn(t("Phone"), disabled=True),
                            "Role": st.column_config.SelectboxColumn(t("Role"), options=[""] + list(W.ROLES),
                                                                     format_func=lambda r: _roles.get(r, r)),
                            "COPEX user": st.column_config.SelectboxColumn(t("COPEX user"),
                                                                           options=[""] + list(usuarios),
                                                                           format_func=lambda u: usuarios.get(u, u)),
                            "Note": st.column_config.TextColumn(t("Note"))})
    st.caption(t("Crew and office write the daily logs; builder and client raise issues and questions."))
    if st.button(t(":material/save: Save people"), key="wa_people_save", type="primary"):
        try:
            _C = {"Role": "Role", "COPEX user": "Login", "Note": "Note"}
            W.guardar_personas(grupo, [dict({"Phone": k, "Name": b["Name"]}, **{_C[c]: v or "" for c, v in cam.items()})
                                       for k, b, cam in _tb.por_fila() if cam], _yo())
            _tb.soltar()
            flash.exito(t("People saved."))
        except Exception as ex:
            logger.warning("whatsapp_ui._personas: %s", ex)
            flash.error(t("That could not be saved. Try again in a minute."))
        st.rerun()


def _ajustes_form(grupo) -> None:
    T.section(t("Assistant settings"), t("everything the assistant decides, set here"))
    a = W.ajustes(grupo)
    with st.form("wa_ajustes", enter_to_submit=False, border=False):
        # v723 · a todo el ancho: en la columna salía cortado («The assistant reads the work c…»)
        on = st.toggle(t("The assistant reads the work chats"), value=str(a["enabled"]).upper() == "YES")
        c1, c2 = st.columns(2)
        tipos = c1.multiselect(t("What it proposes"), list(W.TIPOS), default=sorted(W.tipos_activos(a)),
                               format_func=_nombre_tipo)
        h = c1.number_input(t("A builder question goes to Home after (site hours)"), min_value=0.5, max_value=48.0,
                            step=0.5, value=W.num(a["answer_hours"], 2.0))
        # v723 · una hora de verdad (era texto libre: «25:00» tumbaba las preguntas sin respuesta del Home)
        w1, w2 = c1.columns(2)
        wf = w1.time_input(t("Site hours from"), value=W.hora_hhmm(a["work_from"], 6), step=1800)
        wt = w2.time_input(t("to"), value=W.hora_hhmm(a["work_to"], 18), step=1800)
        # ⚠️ v487: lo guardado SIEMPRE entre las opciones (si no, se mostraría la primera y «Save» la escribiría encima)
        _mods = list(dict.fromkeys(_MODELOS + [a["model"] or _MODELOS[0]]))
        _efs = list(dict.fromkeys(_ESFUERZOS + [a["effort"] or "low"]))
        mod = c2.selectbox(t("Model"), _mods, index=_mods.index(a["model"] or _MODELOS[0]),
                           format_func=lambda m: _NOMBRE_MODELO.get(m, m))
        ef = c2.selectbox(t("Effort"), _efs, index=_efs.index(a["effort"] or "low"),
                          format_func=lambda e: {"low": t("Low (cheapest, enough for chats)"), "medium": t("Medium"),
                                                 "high": t("High (slower, costs more)")}.get(e, e))
        tope = c2.number_input(t("Daily spending cap (USD)"), min_value=0.0, max_value=50.0, step=0.5,
                               value=W.num(a["daily_budget_usd"], 1.0),
                               help=t("When it reaches it, it stops reading until tomorrow and the bell says so"))
        fmt = st.text_area(t("Your daily log format (an example)"), value=a["log_format"], height=110)
        glo = st.text_area(t("Glossary (your words: one per line, «word = meaning»)"), value=a["glossary"], height=90)
        ins = st.text_area(t("Extra instructions for the assistant"), value=a["instructions"], height=90)
        if st.form_submit_button(t(":material/save: Save settings"), type="primary"):
            try:
                W.guardar_ajustes(grupo, {"enabled": "YES" if on else "NO", "types": ",".join(tipos),
                                          "answer_hours": h, "work_from": wf.strftime("%H:%M"),
                                          "work_to": wt.strftime("%H:%M"), "model": mod, "effort": ef,
                                          "daily_budget_usd": tope, "log_format": fmt, "glossary": glo,
                                          "instructions": ins}, _yo())
                flash.exito(t("Settings saved. The office PC uses them from its next pass (5 min)."))
            except Exception as ex:
                logger.warning("whatsapp_ui._ajustes_form: %s", ex)
                flash.error(t("That could not be saved. Try again in a minute."))
            st.rerun()
    st.caption(t("What it confirmed or dismissed before is remembered and sent with every reading."))
