"""WhatsApp en COPEX, etapa 2 (v722): la página de la oficina (Projects → WhatsApp) y la pestaña WhatsApp de la obra.

Decisiones del usuario (01/12/2026): E1 la obra de cada chat se elige AQUÍ (y un chat de persona va a la obra de esa
persona ese día); E2 se proponen parte, To-do, plano, avisos del constructor y compromisos, y NADA se guarda sin Confirm;
E3 solo la oficina (el campo no ve esto); E5 el agente PARAMETRIZADO: sus ajustes, aquí («Assistant settings»).

⚠️ Las acciones de las tarjetas corren en el `on_click` (antes de pintar): así no queda un bloque fantasma (trampa 37) y
el aviso de `flash` sale en ESTA pasada (trampa 41).
"""
import logging

import streamlit as st

from core import flash
from core import theme as T
from core import whatsapp as W
from core.i18n import t
from core.maps import literal_md

logger = logging.getLogger(__name__)

_TIPO = {"log": (":material/rate_review:", "Daily log", T.AZUL), "todo": (":material/checklist:", "To-do", T.AMBAR),
         "doc": (":material/description:", "Drawing", "#8e44ad"),
         "issue": (":material/report:", "Builder issue", T.ROJO),
         "question": (":material/help:", "Question", "#16a085"),
         "commitment": (":material/event:", "Commitment", T.VERDE)}
_ESTADO = {W.PENDIENTE: "waiting", W.ABIERTA: "not answered yet", W.RESPONDIDA: "answered", W.INFO: "",
           W.CONFIRMADA: "confirmed", W.DESCARTADA: "dismissed", W.VISTA: "seen"}
_MODELOS = ["claude-sonnet-5-5"]          # el coste del tope se calcula a su precio (`parte_agente.coste_usd`)
_ESFUERZOS = ["low", "medium", "high"]


def _filas(ed) -> list:
    """Lo que devuelve un `data_editor` → lista de dicts (según la entrada puede volver como DataFrame)."""
    try:
        import pandas as pd
        if isinstance(ed, pd.DataFrame):
            return ed.to_dict("records")
    except Exception:
        pass
    return list(ed or [])


def _yo() -> str:
    return str((st.session_state.get("auth") or {}).get("usuario", "") or "office")


def _dmy(s) -> str:
    s = str(s or "")
    return "%s/%s %s" % (s[8:10], s[5:7], s[11:16]) if len(s) >= 16 else s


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
        p = W.personas(grupo).get(W.telefono_limpio(item.get("SenderPhone")), {})
        login = str(p.get("Login", "") or "")
    return login


def _hacer(accion, item, grupo, pid="") -> None:
    """Las acciones de la oficina sobre una propuesta (E2, E3). Un error se dice y no marca nada."""
    from datetime import date
    pid = pid or str(item.get("ProjectID", "") or "")
    try:
        if accion == "log":
            from core import daily_log as DL
            d = W.detalle(item)
            autor = _autor(item, grupo)
            if not (pid and autor):
                flash.aviso(t("Choose the job and say who the author is in COPEX first."))
                return
            try:
                dia = date.fromisoformat(str(d.get("day", ""))[:10])
            except Exception:
                dia = None
            ok, res = DL.crear(pid, grupo, d.get("text") or item.get("Summary", ""), autor, dia=dia,
                               origen=DL.WHATSAPP)
            if not ok:
                flash.error(res)
                return
            W.decidir(item, W.CONFIRMADA, _yo(), grupo, ProjectID=pid)
            flash.exito(t("Daily log {id} saved for {who}. Review it in the job's daily logs to credit the progress.",
                          id=res, who=autor))
        elif accion == "todo":
            from core import tareas as TA
            if not pid:
                flash.aviso(t("Choose the job first."))
                return
            ok, res = TA.crear(pid, grupo, W.detalle(item).get("text") or item.get("Summary", ""), _yo())
            if not ok:
                flash.error(res)
                return
            W.decidir(item, W.CONFIRMADA, _yo(), grupo, ProjectID=pid)
            flash.exito(t("Added to the job's To-do."))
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
        return [(t("Open Files"), "files", True), (t("Not for this job"), "dismiss", False)]
    if tp == "question" and es == W.ABIERTA:
        return [(t("Mark as answered"), "answered", True), (t("Not a question for us"), "dismiss", False)]
    if tp in ("issue", "commitment") and es == W.INFO:
        return [(t("Got it"), "seen", False), (t("Not useful"), "dismiss", False)]
    return []


def tarjeta(item, grupo, clave, pid_elegido="") -> None:
    icono, nombre, color = _TIPO.get(item.get("Type"), ("", item.get("Type", ""), T.AZUL))
    d = W.detalle(item)
    estado = _ESTADO.get(item.get("Status"), "")
    with st.container(border=True, key="wa_card_%s" % clave):
        _sub = " · ".join(x for x in (literal_md(item.get("Sender", "")), _dmy(item.get("MessageDate")),
                                       literal_md(item.get("Chat", ""))) if x)
        st.markdown(T.chip(t(nombre), color) + (" " + T.chip(t(estado), T.GRIS_TXT) if estado else "")
                    + " <span class='wa-sub'>%s</span>" % _sub, unsafe_allow_html=True)
        st.markdown(literal_md(item.get("Summary", "")))
        if item.get("Type") == "log" and d.get("text"):
            st.caption(literal_md(str(d["text"]).replace("\n", " · ")))
        if item.get("Type") == "question" and item.get("Status") == W.RESPONDIDA and item.get("AnsweredBy"):
            st.caption(t("Answered by {who} · {when}", who=literal_md(item.get("AnsweredBy", "")),
                         when=_dmy(item.get("AnsweredAt"))))
        if item.get("Type") == "commitment" and item.get("DueDate"):
            st.caption(t(":material/event: Due {d} — in «Next 7 days» on Home", d=_dmy(item["DueDate"] + " 00:00")[:5]))
        if item.get("Type") == "log" and item.get("Status") == W.PENDIENTE and not _autor(item, grupo):
            st.caption(t(":orange[:material/person_search:] Say who **{who}** is in COPEX (Projects → WhatsApp → "
                         "People) to save it as their daily log.", who=literal_md(item.get("Sender", ""))))
        bts = _botones(item)
        if bts:
            cs = st.columns(len(bts))
            for c, (etq, acc, prin) in zip(cs, bts):
                pid = pid_elegido or str(item.get("ProjectID", "") or "")
                apagado = (acc in ("log", "todo", "files") and not pid) or (acc == "log" and not _autor(item, grupo))
                c.button(etq, key="wa_%s_%s" % (acc, clave), type="primary" if prin else "secondary",
                         width="stretch", disabled=apagado, on_click=_hacer, args=(acc, item, grupo, pid))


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
    except Exception as e:
        logger.warning("whatsapp_ui: no se pudo leer la conversación: %s", e)
        return []
    vivos, borrados, editados = {}, set(), {}
    for r in filas:
        if str(r.get("ProjectID", "")) != str(pid):
            continue
        ev = r.get("Event")
        if ev == "message":
            vivos[r.get("MessageID")] = r
        elif ev == "delete":
            borrados.add(r.get("Target"))
        elif ev == "edit":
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
    T.kpi_row([(t("Waiting for you"), str(len(esperan)), t("nothing is saved until you confirm"), T.AMBAR),
               (t("Builder questions"), t("{n} open", n=len(abiertas)) if abiertas else t("{n} answered", n=len(resp)),
                t("over {h} h on site hours go to Home", h=W.ajustes(grupo).get("answer_hours", "2")),
                T.ROJO if abiertas else T.VERDE),
               (t("From WhatsApp"), str(len(props)), t("proposals for this job"), T.AZUL)])
    izq, der = st.columns([3, 2], gap="large")
    with izq:
        T.section(t("Waiting for you"), t("COPEX proposes, a person confirms"))
        if not esperan:
            st.caption(t("Nothing waiting. New daily logs, to-dos and drawings from WhatsApp show up here."))
        for i, p in enumerate(esperan):
            tarjeta(p, grupo, "o%d_%s" % (i, p.get("ItemID", "")))
    with der:
        T.section(t("On site"), t("what the builder and the crew said"))
        if not sitio:
            st.caption(t("No questions, issues or commitments yet."))
        for i, p in enumerate(sitio[:12]):
            tarjeta(p, grupo, "s%d_%s" % (i, p.get("ItemID", "")))
    msgs = _conversacion(pid, grupo)
    trabajo = {m for p in props for m in str(p.get("MessageIDs", "")).split(",") if m}
    with st.expander(t("The conversation — {n} messages (the ones about the job, in bold)", n=len(msgs)),
                     key="exp_wa_conv_%s" % pid):
        for m in msgs[-60:]:
            txt = literal_md((m.get("Text") or "").replace("\n", " · ")) or "[%s]" % str(m.get("Kind", "")).replace(
                "Message", "")
            linea = "%s · %s: %s" % (_dmy(m.get("Date")), literal_md(m.get("Sender", "")), txt)
            st.markdown("**%s**" % linea if m.get("MessageID") in trabajo else ":gray[%s]" % linea)
        if not msgs:
            st.caption(t("No messages for this job yet."))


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
    esperan = W.esperan(grupo)
    sin_obra = [p for p in W.propuestas(grupo) if not p.get("ProjectID") and p.get("Status") in (W.PENDIENTE, W.ABIERTA)]
    _capturados = str(e.get("Chats", "") or "")[:60]          # los nombres de los chats: DATO del PC
    T.kpi_row([(t("Capture"), t("OK") if e and not aviso else (t("Check it") if e else t("Not set up")),
                t("last signal {x}", x=_dmy(str(e.get("Updated", "")).replace("T", " "))) if e else "",
                T.VERDE if e and not aviso else T.AMBAR),
               (t("Chats"), str(len(W.chats(grupo))), _capturados, T.AZUL),
               (t("Waiting for the office"), str(len(esperan)), t("{n} with no job yet", n=len(sin_obra)), T.AMBAR)])
    if aviso:
        st.warning(aviso)
    if e.get("Note"):
        st.caption(literal_md(str(e["Note"])))
    vista = st.radio(t("WhatsApp section"), ["chats", "people", "settings", "nojob"], horizontal=True,
                     key="cpxseg_wa_sec", label_visibility="collapsed",
                     format_func=lambda o: {"chats": t(":material/forum: Chats"),
                                            "people": t(":material/group: People"),
                                            "settings": t(":material/tune: Assistant settings"),
                                            "nojob": t(":material/help: No job yet")}[o])
    if vista == "chats":
        _chats(grupo)
    elif vista == "people":
        _personas(grupo)
    elif vista == "settings":
        _ajustes_form(grupo)
    else:
        if not sin_obra:
            st.caption(t("Everything from WhatsApp has a job."))
        obras = _obras(grupo)
        for i, p in enumerate(sin_obra):
            pid = st.selectbox(t("Job for this one"), [""] + list(obras), key="wa_nj_pid_%s" % p.get("ItemID"),
                               format_func=lambda x: obras.get(x, t("— choose the job —")))
            tarjeta(p, grupo, "n%d_%s" % (i, p.get("ItemID", "")), pid_elegido=pid)


def _chats(grupo) -> None:
    T.section(t("Chats"), t("which job each chat belongs to (E1)"))
    obras, usuarios = _obras(grupo), _usuarios(grupo)
    filas = W.chats(grupo)
    if not filas:
        st.info(t("No chats yet: the office PC adds them the first time it sends their messages."))
        return
    _kind = {"group": t("Job group"), "person": t("A person"), "test": t("Test"), "ignore": t("Ignore")}
    datos = [{"Chat": c.get("Chat", ""), "Kind": c.get("Kind", "") or "group",
              "Job": str(c.get("ProjectID", "") or ""), "Person": str(c.get("Person", "") or ""),
              "Active": str(c.get("Active", "YES")).upper() == "YES"} for c in filas]
    ed = st.data_editor(datos, key="wa_chats_ed", hide_index=True, width="stretch", num_rows="fixed",
                        column_config={
                            "Chat": st.column_config.TextColumn(t("Chat"), disabled=True),
                            "Kind": st.column_config.SelectboxColumn(t("Kind"), options=list(_kind), required=True,
                                                                     help=t("A job group goes to its job; a person's "
                                                                            "chat goes to the job that person is on "
                                                                            "that day")),
                            "Job": st.column_config.SelectboxColumn(t("Job"), options=[""] + list(obras),
                                                                    help=t("For a job group or a test chat")),
                            "Person": st.column_config.SelectboxColumn(t("Person"), options=[""] + list(usuarios),
                                                                       help=t("For a person's chat: whose board says "
                                                                              "the job")),
                            "Active": st.column_config.CheckboxColumn(t("Assistant reads it"))})
    st.caption(t("Jobs: {x}", x=" · ".join("%s = %s" % (k, v) for k, v in list(obras.items())[:6])) if obras else "")
    if st.button(t(":material/save: Save chats"), key="wa_chats_save", type="primary"):
        try:
            W.guardar_chats(grupo, [{"Chat": r["Chat"], "Kind": r["Kind"], "ProjectID": r["Job"] or "",
                                     "Person": r["Person"] or "", "Active": "YES" if r["Active"] else "NO"}
                                    for r in _filas(ed)], _yo())
            flash.exito(t("Chats saved. The office PC uses them from its next pass (5 min)."))
        except Exception as ex:
            logger.warning("whatsapp_ui._chats: %s", ex)
            flash.error(t("That could not be saved. Try again in a minute."))
        st.rerun()


def _personas(grupo) -> None:
    T.section(t("People"), t("who is who in COPEX, by phone number"))
    usuarios = _usuarios(grupo)
    ps = list(W.personas(grupo).values())
    if not ps:
        st.info(t("Nobody yet: people show up here when they write in a captured chat."))
        return
    datos = [{"Name": p.get("Name", ""), "Phone": p.get("Phone", ""), "Role": p.get("Role", "") or "",
              "COPEX user": p.get("Login", "") or "", "Note": p.get("Note", "") or ""} for p in ps]
    ed = st.data_editor(datos, key="wa_people_ed", hide_index=True, width="stretch", num_rows="fixed",
                        column_config={
                            "Name": st.column_config.TextColumn(t("WhatsApp name"), disabled=True),
                            "Phone": st.column_config.TextColumn(t("Phone"), disabled=True),
                            "Role": st.column_config.SelectboxColumn(t("Role"), options=[""] + list(W.ROLES)),
                            "COPEX user": st.column_config.SelectboxColumn(t("COPEX user"),
                                                                           options=[""] + list(usuarios)),
                            "Note": st.column_config.TextColumn(t("Note"))})
    st.caption(t("Crew and office write the daily logs; builder and client raise issues and questions."))
    if st.button(t(":material/save: Save people"), key="wa_people_save", type="primary"):
        try:
            W.guardar_personas(grupo, [{"Phone": r["Phone"], "Name": r["Name"], "Role": r["Role"] or "",
                                        "Login": r["COPEX user"] or "", "Note": r["Note"] or ""} for r in _filas(ed)], _yo())
            flash.exito(t("People saved."))
        except Exception as ex:
            logger.warning("whatsapp_ui._personas: %s", ex)
            flash.error(t("That could not be saved. Try again in a minute."))
        st.rerun()


def _ajustes_form(grupo) -> None:
    T.section(t("Assistant settings"), t("everything the assistant decides, set here (E5)"))
    a = W.ajustes(grupo)
    with st.form("wa_ajustes", enter_to_submit=False, border=False):
        c1, c2 = st.columns(2)
        on = c1.toggle(t("The assistant reads the work chats"), value=str(a["enabled"]).upper() == "YES")
        tipos = c1.multiselect(t("What it proposes"), list(W.TIPOS), default=sorted(W.tipos_activos(a)),
                               format_func=_nombre_tipo)
        h = c1.number_input(t("A builder question goes to Home after (site hours)"), min_value=0.5, max_value=48.0,
                            step=0.5, value=W.num(a["answer_hours"], 2.0))
        w1, w2 = c1.columns(2)
        wf = w1.text_input(t("Site hours from"), value=a["work_from"])
        wt = w2.text_input(t("to"), value=a["work_to"])
        # ⚠️ v487: lo guardado SIEMPRE entre las opciones (si no, se mostraría la primera y «Save» la escribiría encima)
        _mods = list(dict.fromkeys(_MODELOS + [a["model"] or _MODELOS[0]]))
        _efs = list(dict.fromkeys(_ESFUERZOS + [a["effort"] or "low"]))
        mod = c2.selectbox(t("Model"), _mods, index=_mods.index(a["model"] or _MODELOS[0]))
        ef = c2.selectbox(t("Effort"), _efs, index=_efs.index(a["effort"] or "low"))
        tope = c2.number_input(t("Daily spending cap (USD)"), min_value=0.0, max_value=50.0, step=0.5,
                               value=W.num(a["daily_budget_usd"], 1.0),
                               help=t("When it reaches it, it stops reading until tomorrow and the bell says so"))
        fmt = st.text_area(t("Your daily log format (an example)"), value=a["log_format"], height=110)
        glo = st.text_area(t("Glossary (your words: one per line, «word = meaning»)"), value=a["glossary"], height=90)
        ins = st.text_area(t("Extra instructions for the assistant"), value=a["instructions"], height=90)
        if st.form_submit_button(t(":material/save: Save settings"), type="primary"):
            try:
                W.guardar_ajustes(grupo, {"enabled": "YES" if on else "NO", "types": ",".join(tipos),
                                          "answer_hours": h, "work_from": wf.strip() or "06:00",
                                          "work_to": wt.strip() or "18:00", "model": mod, "effort": ef,
                                          "daily_budget_usd": tope, "log_format": fmt, "glossary": glo,
                                          "instructions": ins}, _yo())
                flash.exito(t("Settings saved. The office PC uses them from its next pass (5 min)."))
            except Exception as ex:
                logger.warning("whatsapp_ui._ajustes_form: %s", ex)
                flash.error(t("That could not be saved. Try again in a minute."))
            st.rerun()
    st.caption(t("What it confirmed or dismissed before is remembered and sent with every reading."))
