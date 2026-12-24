"""Ausencias: autogestión del equipo y bandeja del administrador (v430).

Dos pantallas sobre el mismo motor (`core.ausencias`):
  · **Mis ausencias** (campo): saldo, solicitar y ver/cancelar lo suyo.
  · **Ausencias** (Planificación, admin): lo pendiente, con el aviso de las obras que
    quedan sin esa persona y quién podría cubrirlas.

⚠️ Aprobar ESCRIBE en el planificador. Ese es el punto de toda la funcionalidad: si
la ausencia no llega al tablero, la ruta del día y «plan vs real» siguen contando con
alguien que no está.
"""
import logging

from core.i18n import t
from datetime import timedelta

import streamlit as st

from core import ausencias as AU
from core import clock, flash
from core.maps import literal_md
from core.num import dmy

logger = logging.getLogger(__name__)

_MAX_MIAS = 10             # las solicitudes que se ven de entrada; el resto, con un botón


def _chip_estado(e: str) -> str:
    """v677 · con mayúscula, como el resto de la app (H1 del ciclo 3: «🟢 approved» junto a «In progress»)."""
    from core.i18n import estado as _estado
    return {AU.PENDIENTE: "🟡 ", AU.APROBADA: "🟢 ", AU.RECHAZADA: "🔴 ", AU.CANCELADA: "⚪ "}.get(e, "") + _estado(e)


def _fdma(x) -> str:
    """dd/mm/aaaa (v555): la app enseña las fechas así (v544) con UN helper,
    `projects_ui._fmt_fecha`; el ISO es solo de la hoja."""
    from core.projects_ui import _fmt_fecha
    return _fmt_fecha(x.isoformat() if hasattr(x, "isoformat") else x)


def _rango(desde, hasta) -> str:
    """«13/10/2026 → 14/10/2026», o UN día si empieza y acaba el mismo (salía «22 → 22»)."""
    a, b = _fdma(desde), _fdma(hasta)
    return a if a == b else f"{a} → {b}"


def _dias(n) -> str:
    """«1 day» · «3 days» (v627: decía «1 day(s)»)."""
    n = int(float(n or 0))
    return t("1 day") if n == 1 else t("{n} days", n=n)


def _linea(r) -> str:
    return (f"**{AU.nombre_tipo(r.get('Type'))}** · {_rango(r.get('From'), r.get('To'))} · "
            f"{_dias(len(AU.dias_de(r)) or r.get('Days'))} · {_chip_estado(str(r.get('Status')))}"
            # v774 · HOR-14 (D10): la oficina puede aprobarse lo suyo, pero se dice
            + (" · " + t("approved by themselves") if AU.propia(r) else ""))


# ═══════════════════════════════════════════════════════════════════
# CAMPO — Mis ausencias
# ═══════════════════════════════════════════════════════════════════
def render_mis_ausencias():
    """⚠️ SIN título propio: desde v478 cuelga de Self-service y `_sub_header` ya pinta «Self-service
    · My absences» (v627: salía dos veces, con la raya en medio)."""
    a = st.session_state.get("auth", {}) or {}
    usuario = str(a.get("usuario", ""))
    nombre = str(a.get("nombre") or usuario)
    grupo = str(a.get("grupo", ""))
    if not AU.is_configured():
        st.warning(t(":material/warning: Absences need Google Sheets configured."))
        return
    _accion_mia(grupo, usuario, nombre)      # v627 · ACCIÓN DIFERIDA (v555)
    from core import ausencias_equipo_ui as AE
    from core import dias_empresa_ui as DU
    st.markdown(AE.CSS, unsafe_allow_html=True)
    _saldos(grupo, usuario)
    _pedir(grupo, usuario, nombre)
    DU.lista_campo(grupo, usuario)           # v785 · los días en que la empresa no trabaja
    _mis_solicitudes(grupo, usuario)


def _saldos(grupo, usuario):
    """El saldo. v627 · ACTIVO (era HTML): cada cifra filtra «My requests» por su tipo y baja
    hasta allí. La cifra es lo que aún se puede pedir: lo que espera decisión ya está contado."""
    from core import theme as T
    _per, _rojo, _items = None, "", []
    # ⚠️ `_tp`, no `t`: la variable del bucle taparía la función de idioma en el
    # ámbito ENTERO de la función (el fallo del glosario de v437).
    for _tp in AU.TIPOS:
        s = AU.saldo(grupo, usuario, _tp)
        _per = _per or s.get("periodo")
        if s["ilimitado"]:
            _v, _pie = f"{s['usados']:.0f}", t("days used in the period")
        else:
            # v634 · Con el exceso pagado saldría «-25» (10 de saldo, 35 días): no le queda nada.
            _v = f"{max(s['disponibles'], 0):.0f}"
            _pie = t("of {a} · used {b}", a=f"{s['asignados']:.0f}", b=f"{s['usados']:.0f}")
            if s["pendientes"]:
                _pie += " · " + t("{n} pending", n=f"{s['pendientes']:.0f}")
            if s["disponibles"] <= 0:
                _rojo += f".st-key-cpxkpi_mia_{_tp} button{{border-left-color:#c0392b!important}}"
        _items.append((_tp, AU.nombre_tipo(_tp), _v, _pie))
    st.markdown(T.por_fila("cpx_mia_kpis", 3)
                + (f"<style>{_rojo}</style>" if _rojo else ""), unsafe_allow_html=True)
    _f = st.session_state.get("_aus_mia_filtro", "")
    with st.container(key="cpx_mia_kpis"):
        for _col, (_tp, _l, _v, _pie) in zip(st.columns(len(_items)), _items):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_mia_{_tp}", width="stretch",
                           help=t("See my requests of this type")):
                st.session_state["_aus_mia_filtro"] = "" if _f == _tp else _tp
                st.session_state["_bajar_cpx_aus_lista"] = True
                st.rerun()
    # ⚠️ v433: DE QUÉ periodo habla el saldo. Sin esto, «te quedan 14» no dice hasta
    # cuándo, y con el año por aniversario cada persona tiene el suyo. Y si falta la
    # fecha de alta, se avisa de que es una estimación en vez de dar un número que
    # parece exacto.
    if _per and _per["origen"] == "aniversario":
        st.caption(t(":material/event_available: Your leave year runs from **{a}** to **{b}** "
                     "(since you started, on {c}).", a=_fdma(_per["desde"]), b=_fdma(_per["hasta"]),
                     c=_fdma(_per["ingreso"])))
    elif _per:
        st.caption(t(":material/help: We are counting by calendar year (**{a}** → **{b}**) because "
                     "your start date is not on record. Ask your manager to enter it and the "
                     "balance will count from your anniversary.", a=_fdma(_per["desde"]),
                     b=_fdma(_per["hasta"])))


def registrar(grupo, usuario, nombre, tipo, desde, hasta, motivo="", incluir_findes=False) -> tuple:
    """Guarda la ausencia y hace lo que va detrás: `(ok, id_o_error, aviso)`. v640 · Una sola
    definición: la usan esta pantalla y el asistente, y cada paso que faltara en uno sería un fallo
    (una baja que no sale en el tablero, o una oficina que no se entera)."""
    cfg = AU.TIPOS.get(tipo, {})
    _ex = AU.exceso(grupo, usuario, tipo, AU.dias_del_rango(desde, hasta, incluir_findes, grupo=grupo))
    ok, res = AU.solicitar(grupo, usuario, nombre, tipo, desde, hasta, motivo, incluir_findes=incluir_findes)
    if not ok:
        return False, res, ""
    _aviso = ""
    # La enfermedad nace aprobada → al tablero YA. Las demás, al aprobar.
    if not cfg["aprobacion"]:
        _ok2, _nd = AU.aplicar_al_roster(AU.get(res) or {})
        if not _ok2:
            logger.warning("ausencias_ui: roster: %s", _nd)
            _aviso = t("It is recorded, but the planner could not be updated: tell the office.")
    _avisar_admins(grupo, nombre, tipo, desde, hasta, cfg, _ex,
                   colilla="" if cfg["aprobacion"] else colillas_de(grupo, AU.get(res) or {}))
    return True, res, _aviso


def colillas_de(grupo, r) -> str:
    """Las colillas ya emitidas que cubren días de esa ausencia PAGADA, o "" (v774 · GAS-07/HOR-06). Registrar, aprobar o
    cancelar una después de su colilla no avisaba a nadie: el día no se pagaba, o se quedaba pagado de más."""
    if not AU.cfg_tipo(str((r or {}).get("Type", ""))).get("pagado"):
        return ""
    from core import correcciones as _C
    _l = [_C.nomina_que_cubre(grupo, str(r.get("User", "")), d)
          for d in AU.dias_del_rango(r.get("From"), r.get("To"), AU.incluye_findes(r), grupo=grupo)]
    return ", ".join(dict.fromkeys(x for x in _l if x))


def _aviso_colilla(grupo, r, cancelada=False) -> str:
    _n = colillas_de(grupo, r)
    if not _n:
        return ""
    return " ⚠️ " + (t("Payslip {n} already paid for those days: void it and generate that period again, or take the item off it.",
                       n=_n) if cancelada else
                     t("Payslip {n} was issued without it: void it and generate that period again so it is paid.", n=_n))


def _hasta_no_antes(clave_desde, clave_hasta):
    """⚠️ v687 · Al llevar «From» más allá de «To», «To» va con él (visto con la sesión de campo, 17/11: elegido el
    viernes en «From», «To» seguía en hoy y salía «The end date cannot be earlier than the start date.» con el botón
    parado; en el móvil, un calendario más que abrir). Se ASIGNA antes de pintar (callback): el navegador lo recibe
    (trampa 31). Llevar «To» hacia atrás sigue dando el aviso, que es lo que toca."""
    try:
        _d, _h = st.session_state.get(clave_desde), st.session_state.get(clave_hasta)
        if _d and _h and _h < _d:
            st.session_state[clave_hasta] = _d
    except Exception:
        pass


def _pedir(grupo, usuario, nombre):
    """Pedir o avisar. ⚠️ v627 · Sin `st.form`: dentro de un formulario nada reacciona hasta
    enviar, y lo primero que hace falta saber —cuántos días gasta esto— no se veía. Y los campos
    llevan generación: `pop` de una clave no le llega al navegador (trampa 31), así que el motivo
    y las fechas se quedaban y se colaban en la solicitud siguiente."""
    from core import theme as T
    with st.expander(t("Request a day off or annual leave, or report sick leave"),
                     icon=":material/add_circle:", expanded=True, key="exp_aus_pedir"):
        _tipos = list(AU.TIPOS)
        tipo = st.selectbox(
            t("What do you need?"), _tipos, key="aus_tipo",
            # ⚠️ EMOJI, no `:material/…:`: en las opciones de un selectbox el material
            # sale como texto literal (medido en el Cloud). En `st.radio` sí funciona.
            format_func=lambda _k: f"{AU.TIPOS[_k]['emoji']} {AU.nombre_tipo(_k)}")
        cfg = AU.TIPOS[tipo]
        _nom = AU.nombre_tipo(tipo).lower()
        _g = st.session_state.get("_aus_gen", 0)
        # v774 · HOR-05: el saldo del año en que CAEN los días pedidos (el de hoy hasta que se eligen)
        _s = AU.saldo(grupo, usuario, tipo, ref=st.session_state.get(f"aus_desde_{_g}"))
        _anio = AU.anio_txt(_s["periodo"], grupo)
        if not cfg["aprobacion"]:
            st.info(t(":material/info: Sick leave **is recorded straight away**: you do not have to wait for anyone to approve it. If you can, send the medical certificate to your manager."))
        elif not _s["ilimitado"] and _s["disponibles"] <= 0:
            st.error(t(":material/block: You have no days left of {x} this year (used {a} of {b}). "
                       "Talk to your manager.", x=_nom, a=f"{_s['usados']:.0f}",
                       b=f"{_s['asignados']:.0f}") + _anio)
        elif not _s["ilimitado"] and _s["disponibles"] <= 3:
            st.warning(t(":material/warning: You have only **{n}** left of {x} this year.",
                         n=_dias(_s["disponibles"]), x=_nom) + _anio)

        hoy = clock.today(grupo)
        st.markdown(T.por_fila("cpx_aus_fechas", 2), unsafe_allow_html=True)
        with st.container(key="cpx_aus_fechas"):
            c1, c2 = st.columns(2)
            desde = c1.date_input(t("From"), value=hoy, key=f"aus_desde_{_g}", format="DD/MM/YYYY",
                                  on_change=_hasta_no_antes, args=(f"aus_desde_{_g}", f"aus_hasta_{_g}"))
            hasta = c2.date_input(t("To"), value=hoy, key=f"aus_hasta_{_g}", format="DD/MM/YYYY")
        findes = st.checkbox(t("Include weekends"), key=f"aus_findes_{_g}",
                             help=t("Tick this only if those days are worked. Otherwise they are not taken off your balance."))
        motivo = st.text_input(t("Reason (optional)"), key=f"aus_motivo_{_g}",
                               placeholder=t("Family trip, medical appointment…"))

        _lab = AU.dias_del_rango(desde, hasta, findes, grupo=grupo)      # v785 · sin los festivos: no se gastan
        _n = len(_lab)
        _pp = AU.por_periodo(grupo, usuario, tipo, _lab)
        _ex = sum(x["exceso"] for x in _pp)
        _no = ""
        if hasta < desde:
            _no = t("The end date cannot be earlier than the start date.")
        elif not _n:
            _no = (t("That is a public holiday: you are off already.") if AU.dias_del_rango(desde, hasta, findes) else
                   t("That range only covers the weekend. If those days are worked, tick "
                     "«include weekends»."))
        elif AU.msg_solape(grupo, usuario, desde, hasta):
            # v677 · H12 del ciclo 3: la MISMA regla del motor, antes de enviar (decía «17 left after this»)
            _no = ":material/block: " + AU.msg_solape(grupo, usuario, desde, hasta)
        elif _ex and cfg["aprobacion"]:
            _m = next(x for x in _pp if x["exceso"])
            _no = t(":material/block: You are asking for **{a}** and you have **{b}** available.",
                    a=_dias(_m["dias"]), b=f"{max(_m['disponibles'], 0):.0f}") + AU.anio_txt(_m["periodo"], grupo)
        if _no:
            st.warning(_no)
        elif _ex:
            st.warning(t(":material/warning: This goes **{n}** over your sick leave balance. It is "
                         "recorded anyway: the office decides how those days are paid.", n=_dias(_ex)))
        else:
            _txt = t(":material/event: This takes **{n}**", n=_dias(_n))
            for x in _pp if not _s["ilimitado"] else []:
                _txt += " · " + t("{n} left after this", n=f"{x['disponibles'] - x['dias']:.0f}") + AU.anio_txt(x["periodo"], grupo)
            st.caption(_txt)
        from core import dias_empresa_ui as _DU
        if not _no and _DU.aviso_rango(grupo, usuario, desde, hasta):
            st.caption(_DU.aviso_rango(grupo, usuario, desde, hasta))

        if st.button(t(":material/send: Send request") if cfg["aprobacion"]
                     else t(":material/send: Record the sick leave"),
                     type="primary", width="stretch", key="aus_enviar", disabled=bool(_no)):
            ok, res, _aviso = registrar(grupo, usuario, nombre, tipo, desde, hasta, motivo, findes)
            if not ok:
                st.error(res)
            else:
                if _aviso:
                    flash.aviso(_aviso)
                st.session_state["_aus_gen"] = _g + 1
                st.session_state["_aus_recien"] = str(res)          # v744 · B2: la primera, con «Just sent»
                st.session_state.pop("_aus_mia_filtro", None)       # …y que se vea (un filtro de otro tipo la tapaba)
                # v782 · B1 (S04 de Codex) · y la página baja a ella: el aviso flota en la esquina y nombraba un ID que no se
                # veía (en el móvil la lista queda debajo del botón)
                st.session_state["_bajar_cpx_aus_lista"] = True
                flash.exito(t("{x} recorded ({i}).", x=AU.nombre_tipo(tipo), i=res)
                            if not cfg["aprobacion"] else
                            t("Request sent ({i}). We will let you know when it is resolved.", i=res))
                st.rerun()


def _accion_mia(grupo, usuario, nombre):
    """⚠️ v627 · ACCIÓN DIFERIDA, la de la bandeja (v555): el botón solo apunta y relanza, y aquí
    se ejecuta antes de pintar la lista. Solo lo suyo: una acción apuntada en la sesión no toca la
    ausencia de otra persona."""
    aid = st.session_state.pop("_aus_mia_accion", None)
    if not aid:
        return
    r = _de_grupo(grupo, aid)
    if str(r.get("User", "")) != str(usuario):
        flash.error(t("Request not found."))
        st.rerun()
    _estaba = str(r.get("Status")) == AU.APROBADA
    ok, msg = AU.cancelar(aid, usuario)
    if ok:
        flash.exito(msg)
        if _estaba:
            # si ya estaba en el tablero, hay que quitarla de ahí
            _okr, _mr = AU.aplicar_al_roster(r, quitar=True)
            if not _okr:            # ⚠️ v742 · cancelada y los días SIGUEN «off» en el tablero: se dice
                flash.aviso(t("Cancelled, but its days are still marked off on the board ({e}): tell the office.",
                              e=_mr))
            # ⚠️ v432: cancelar una APROBADA devuelve esos días al tablero, y quien la aprobó pudo
            # haber reorganizado la cuadrilla contando con la ausencia. Solo para las aprobadas:
            # retirar una pendiente no cambia nada que nadie hubiera planificado.
            _avisar_cancelacion(grupo, nombre, r)
    else:
        flash.error(msg)
    st.rerun()


def _recien() -> str:
    """v744 · B2 (S04 de Codex) · La solicitud recién enviada (su ID) mientras no se salga de esta pantalla. `_vista_ant`
    es la vista de la pasada ANTERIOR (la apunta la shell al final de cada una): si era otra, se viene de fuera y se
    olvida. El envío relanza antes de que la shell la apunte, así que la pasada siguiente aún la ve aquí."""
    _rec = str(st.session_state.get("_aus_recien") or "")
    if not _rec:
        return ""
    from core import home_ui as _H
    _ant = st.session_state.get("_vista_ant")
    if _ant is not None and _ant[0] != _H._donde(st.session_state.get("_admin_sec", "")):
        st.session_state.pop("_aus_recien", None)
        return ""
    return _rec


def _tarjeta_mia(r, usuario, recien=False):
    aid = str(r.get("ID"))
    with st.container(border=True):
        if recien:
            from core import theme as _T
            st.markdown(_T.chip(t("Just sent"), _T.AZUL), unsafe_allow_html=True)
        # v744 · B2 · con su ID: el aviso de envío lo dice («Request sent (AUS-0012)») y la tarjeta no
        st.markdown(f"`{aid}` · " + _linea(r))
        _pie = []
        if str(r.get("Reason", "")).strip():
            _pie.append(literal_md(r.get("Reason")))
        if str(r.get("AdminNote", "")).strip():
            _pie.append(t("Note: {x}", x=literal_md(r.get("AdminNote"))))
        _ex = AU.exceso_de(r)                     # v633
        if _ex["dias"]:
            _n = _dias(len(_ex["dias"]))
            _pie.append({AU.EXCESO_PAGA: t("{n} over your balance: paid", n=_n),
                         AU.EXCESO_NO: t("{n} over your balance: unpaid", n=_n)}.get(
                _ex["decision"], t("{n} over your balance: the office decides how they are paid", n=_n)))
        # v627 · Su nombre, no su login. Lo automático y lo que cancela uno mismo no tienen «quién».
        _por = str(r.get("ResolvedBy", "")).strip()
        if _por and _por != str(usuario) and not _por.startswith("("):
            from core.projects_ui import _etq_us
            _pie.append(t("resolved by {x}", x=literal_md(_etq_us([_por]).get(_por, _por))))
        if _pie:
            st.caption(" · ".join(_pie))
        if str(r.get("Status")) not in AU.VIGENTES:
            return
        if not AU.cancelable_por_el_campo(r):
            st.caption(t(":material/lock: It is a company day, the same for everyone: ask the office if you need to change it.")
                       if str(r.get("CompanyDay", "") or "").strip() else
                       t(":material/lock: It has already started: ask the office if it needs "
                         "changing."))
            return
        # ⚠️ v627 · Con confirmación, como la oficina (v555): unas vacaciones aprobadas se iban de
        # un toque, con correo a todos los administradores.
        if st.session_state.get("_aus_mia_cancelar") != aid:
            if st.button(t(":material/undo: Cancel"), key=f"auscan_{aid}"):
                st.session_state["_aus_mia_cancelar"] = aid
                st.rerun()
            return
        st.warning(t("Cancel this absence? Its days go back to your balance and the office is "
                     "told.") if str(r.get("Status")) == AU.APROBADA else
                   t("Withdraw this request?"))
        b1, b2 = st.columns(2)
        if b1.button(t(":material/undo: Yes, cancel it"), key=f"auscanok_{aid}", type="primary",
                     width="stretch"):
            st.session_state.pop("_aus_mia_cancelar", None)
            st.session_state["_aus_mia_accion"] = aid
            st.rerun()
        if b2.button(t("Keep it"), key=f"auscanno_{aid}", width="stretch"):
            st.session_state.pop("_aus_mia_cancelar", None)
            st.rerun()


def _mis_solicitudes(grupo, usuario):
    from core import projects_ui as _PU
    with st.container(key="cpx_aus_lista"):      # v627 · destino de las cifras
        _PU._bajar_a("cpx_aus_lista", "_bajar_cpx_aus_lista", bloque="start")
        st.markdown(t("#### :material/history: My requests"))
    mias = AU.list_group(grupo, usuario=usuario)
    if not mias:
        st.caption(t("You have not requested any absence yet."))
        return
    # ⚠️ v744 · B2 (S04 de Codex): se ordena por la fecha de INICIO, y la recién enviada (del 12/12) salía debajo de una
    # cancelada del 16/12. Ahora sale la PRIMERA, con «Just sent», mientras se siga en esta pantalla.
    _rec = _recien()
    if _rec:
        mias = sorted(mias, key=lambda r: str(r.get("ID")) != _rec)       # estable: el resto, como estaba
    _f = st.session_state.get("_aus_mia_filtro", "")
    _lista = [r for r in mias if not _f or str(r.get("Type")) == _f]
    if _f:
        st.caption(t("Showing only: {x}", x=AU.nombre_tipo(_f)))
        if st.button(t("Show all types"), key="aus_filtro_fuera", type="tertiary"):
            st.session_state.pop("_aus_mia_filtro", None)
            st.rerun()
        if not _lista:
            st.caption(t("None of this type."))
    # v627 · Se cortaba en 15 sin decirlo.
    _vis = _lista if st.session_state.get("_aus_mia_todas") else _lista[:_MAX_MIAS]
    for r in _vis:
        _tarjeta_mia(r, usuario, recien=bool(_rec) and str(r.get("ID")) == _rec)
    if len(_vis) < len(_lista) and st.button(t("Show all ({n})", n=len(_lista)), key="aus_ver_todas"):
        st.session_state["_aus_mia_todas"] = True
        st.rerun()


def _avisar_cancelacion(grupo, nombre, r):
    """Avisa de que una ausencia YA APROBADA se ha cancelado (v432).

    ⚠️ Best-effort, como los demás avisos: la cancelación ya está guardada y el
    tablero ya está limpio cuando se llega aquí.
    """
    try:
        from core import notify
        from core.alerts import _admins_and_owners
        cfg = AU.cfg_tipo(r.get("Type", ""))
        _subj = (f"CANCELLED — {cfg.get('nombre', r.get('Type'))}: {nombre} "
                 f"({_rango(r.get('From'), r.get('To'))})")
        _lines = [f"<b>{nombre}</b> has CANCELLED their "
                  f"<b>{cfg.get('nombre', r.get('Type'))}</b> "
                  f"from {_fdma(r.get('From'))} to {_fdma(r.get('To'))}.",
                  "Those days are free again in the planner: if you had reorganised "
                  "the crew, review it."]
        for d in _admins_and_owners(grupo):
            try:
                notify.notify_user(d, _subj, _lines)
            except Exception:
                pass
    except Exception as e:
        logger.warning("ausencias_ui._avisar_cancelacion: %s", e)


def _avisar_admins(grupo, nombre, tipo, desde, hasta, cfg, exceso=0, colilla=""):
    """Avisa a quien decide. ⚠️ Best-effort: que falle un correo no puede impedir
    registrar la ausencia — la solicitud ya está guardada cuando se llega aquí.

    v627 · `exceso` = días de baja que pasan del saldo: se registran igual y decide la oficina."""
    try:
        from core import notify
        from core.alerts import _admins_and_owners
        _subj = (f"{cfg['nombre']}: {nombre} ({_rango(desde, hasta)})")
        _lines = [f"<b>{nombre}</b> has recorded: <b>{cfg['nombre']}</b>",
                  f"From {_fdma(desde)} to {_fdma(hasta)}.",
                  ("It was recorded automatically (no approval needed)."
                   if not cfg["aprobacion"] else
                   "It is PENDING your approval → Planning · Absences.")]
        if exceso:
            _lines.append(f"<b>It goes {exceso} day(s) over the balance</b>: decide how those "
                          "days are paid → Planning · Absences.")
        if colilla:                       # v774 · GAS-07
            _lines.append(f"<b>Payslip {colilla} was already issued for those days</b>: void it and generate that "
                          "period again → Finance · Payroll.")
        for d in _admins_and_owners(grupo):
            try:
                notify.notify_user(d, _subj, _lines)
            except Exception:
                pass
    except Exception as e:
        logger.warning("ausencias_ui._avisar_admins: %s", e)


# ═══════════════════════════════════════════════════════════════════
# ADMIN — bandeja
# ═══════════════════════════════════════════════════════════════════
def registrar_varias(grupo, filas, quien) -> tuple:
    """La oficina registra ausencias EN NOMBRE de una o de varias personas (v677, H2 del ciclo 3; de varias y repetidas, v785).
    `(ok, mensaje)`. Las mismas reglas que la del campo (`problemas_varias` → `problema_solicitud`): lo que no se puede se deja
    fuera y se dice. Nacen aprobadas por quien las registra, van al tablero, y a cada persona UN aviso con todas sus fechas."""
    from core import cierres
    from core import roster as R
    malas = AU.problemas_varias(grupo, filas)
    _no = {id(f) for f, _w in malas}
    buenas = [f for f in filas if id(f) not in _no]
    if not buenas:
        return False, malas[0][1] if malas else t("There is nothing to add.")
    ok, x = AU.alta_varias(grupo, buenas, quien)
    if not ok:
        return False, x
    creadas = x["creadas"]
    malas += x["saltadas"]
    if not creadas:
        return False, malas[0][1]
    okt, n = R.poner_ausencias(grupo, creadas)
    cierres.avisar_dias(grupo, AU.cfg_tipo(creadas[0]["Type"]).get("nombre", creadas[0]["Type"]), creadas)
    if len(creadas) == 1:
        msg = t("{x} recorded and approved for {who} ({i}).", x=AU.nombre_tipo(creadas[0]["Type"]), who=literal_md(creadas[0]["Name"]),
                i=creadas[0]["ID"])
    else:
        _p = {r["User"] for r in creadas}
        msg = (t("{n} days off recorded and approved for {who}.", n=sum(int(r["Days"]) for r in creadas), who=literal_md(creadas[0]["Name"]))
               if len(_p) == 1 else
               t("{n} days off recorded and approved for {p} people.", n=sum(int(r["Days"]) for r in creadas), p=len(_p)))
    msg += (f" {n} {t('day(s) marked in the planner.')}" if okt else f" ⚠️ {t('Could not write to the planner')}: {n}")
    if malas:
        msg += " ⚠️ " + t("Left out: {l}.", l="; ".join(f"{literal_md(f.get('nombre') or f['usuario'])} "
                                                       f"{_rango(f['desde'], f['hasta'])}" for f, _w in malas[:4])
                          + ("…" if len(malas) > 4 else ""))
    _c = ", ".join(dict.fromkeys(y for r in creadas for y in colillas_de(grupo, r).split(", ") if y))
    return True, msg + (" ⚠️ " + t("Payslip {n} was issued without it: void it and generate that period again so it is paid.", n=_c)
                        if _c else "")


def render_bandeja(grupo: str):
    """⚠️ SIN título propio: `_sub_header` ya pinta «Planificación · Ausencias».

    v785 · Rehecha (parte 7 del repaso visual): las cifras y «Add time off» arriba, lo que espera decisión en una línea por
    solicitud, el calendario del equipo, los días de la empresa y los saldos. Lo que mira a toda la gente a la vez vive en
    `ausencias_equipo_ui`; los cierres y la ventana, en `dias_empresa_ui`."""
    if not AU.is_configured():
        st.warning(t(":material/warning: Absences need Google Sheets configured."))
        return
    quien = str((st.session_state.get("auth", {}) or {}).get("usuario", ""))
    _accion_pendiente(grupo, quien)          # v555 · ACCIÓN DIFERIDA (ver su docstring)
    from core import ausencias_equipo_ui as AE
    from core import dias_empresa_ui as DU
    from core import pasada
    _pre = st.session_state.pop("_aus_of_pers_pending", None)      # «Register an absence», desde la ficha de la persona
    if _pre:
        DU.abrir("persona", _pre)
    with pasada.una():
        _pantalla(grupo, AE, DU)
        DU.ventana(grupo)


def _pantalla(grupo, AE, DU):
    st.markdown(AE.CSS, unsafe_allow_html=True)
    todas = AU.list_group(grupo)
    # v555 · lo más PRÓXIMO primero: `list_group` ordena de la más lejana a la más
    # cercana, y la del 13/10 quedaba debajo de las del 19 y el 22.
    pend = sorted([r for r in todas if str(r.get("Status")) == AU.PENDIENTE],
                  key=lambda r: str(r.get("From", "")))
    hoy = clock.today(grupo)
    # v787 · «away today» cuenta lo APROBADO, como «crew available»: una solicitud sin decidir salía fuera en una cifra y dentro en la otra
    AE.cifras(grupo, pend, [r for r in AU.ausentes_en(grupo, hoy) if str(r.get("Status")) == AU.APROBADA], DU.abrir)
    _por_aprobar(grupo, pend, AE)
    _bajas_recientes(grupo, todas, hoy, AE)
    AE.calendario(grupo, _tocada)
    c1, c2 = st.columns(2)
    with c1:
        DU.tarjeta(grupo)
    with c2:
        AE.saldos(grupo)

    # ── Histórico ──────────────────────────────────────────────────
    # Lo de un cierre es una fila por persona: se ve (y se cambia) en «Company days», y aquí enterraba lo demás
    _hist = [r for r in todas if not str(r.get("CompanyDay", "") or "").strip()]
    # ⚠️ v555 · con clave: ya lleva controles dentro (trampa 35)
    with st.expander(t("History ({n})").replace("{n}", str(len(_hist))),
                     icon=":material/history:", key="exp_aus_hist"):
        if not _hist:
            st.caption(t("No absences recorded."))
        if len(_hist) > 40:
            st.caption(t("The latest 40 of {n}.").replace("{n}", str(len(_hist))))
        for r in _hist[:40]:
            _fila_con_cancelar(r, "hist")


def _por_aprobar(grupo, pend, AE):
    from core import projects_ui as _PU
    with st.container(border=True, key="cpx_aus_wait"):
        _PU._bajar_a("cpx_aus_wait", "_bajar_cpx_aus_wait", bloque="center")
        AE.titulo(t("Waiting for approval"), "" if not pend else t("1 request") if len(pend) == 1 else t("{n} requests", n=len(pend)))
        if not pend:
            st.caption(t(":material/check_circle: No pending requests."))
        for r in pend:
            _tarjeta_pendiente(grupo, r, AE)


def _bajas_recientes(grupo, todas, hoy, AE):
    """Bajas por enfermedad (v555).

    ⚠️ Nacen APROBADAS (nadie pide permiso para estar enfermo) y el docstring de `ausencias` dice que el admin «la ve y la confirma
    después»… pero esta bandeja solo enseñaba lo pendiente: una baja no le llegaba nunca. Aquí las de los últimos 14 días y las
    próximas, con «Cancel» si no procede.
    ⚠️ v633 · Y las que tienen días sobre el saldo sin decidir, por viejas que sean: esos días no se pagan hasta que se decida, y se
    saldrían de la lista sin que nadie lo hubiera hecho."""
    from core.num import parse_date as _pd
    _sin_decidir = {x["id"] for x in AU.excesos_por_decidir(grupo)}
    _bajas = [r for r in todas if str(r.get("Type")) == AU.ENFERMEDAD
              and str(r.get("Status")) == AU.APROBADA
              and ((_pd(r.get("To")) or hoy) >= hoy - timedelta(days=14)
                   or str(r.get("ID")) in _sin_decidir)]
    if not _bajas:
        return
    with st.container(border=True, key="cpx_aus_sick"):
        AE.titulo(t("Sick leave recorded"), t("without approval: cancel it if it is not right"))
        for r in _bajas:
            _fila_con_cancelar(r, "baja")


def _tocada(r):
    """La ausencia que se toca en el calendario: qué es, «Change dates» y «Cancel»."""
    from core import projects_ui as _PU
    with st.container(border=True, key="cpx_aus_calsel"):
        _PU._bajar_a("cpx_aus_calsel", "_bajar_cpx_aus_calsel")
        _fila_con_cancelar(r, "cal")
        if str(r.get("Status")) == AU.PENDIENTE:
            st.caption(t("It is waiting for approval: approve or reject it above."))
        _ver_en_tablero(r, "cal")


def _ver_en_tablero(r, donde):
    """v787 · De la ausencia a su semana del tablero. Solo la gente de campo tiene fila en él."""
    from core import auth, ausencias_equipo_ui as AE
    if str((auth.get_user(str(r.get("User", ""))) or {}).get("Role", "")).lower() != "field":
        return
    if st.button(t(":material/calendar_view_week: See that week on the board"), key=f"ausver_{donde}_{r.get('ID')}", type="tertiary"):
        AE.al_tablero(r)
        st.rerun()


def _accion_pendiente(grupo, quien):
    """⚠️ v555 · ACCIÓN DIFERIDA. Aprobar, rechazar y cancelar escriben en la hoja y
    avisan a la persona: 3-5 s. Hechos DENTRO de la tarjeta, con un `st.rerun()` al
    final, Streamlit 1.64 dejaba la tarjeta resuelta en pantalla —atenuada, con sus
    botones— aunque ya no se pintara (visto en producción al rechazar AUS-0002, y
    reproducido en una mini-app: el servidor tenía solo C y había cuatro «A»). Pasa con
    tarjetas y desplegables CON clave cuando la que ocupa su sitio tiene otra forma.
    Los botones solo APUNTAN la acción y relanzan al instante; aquí se ejecuta, ANTES de
    pintar la lista, y se relanza otra vez para que el aviso salga arriba."""
    _acc = st.session_state.pop("_aus_accion", None)
    if _acc:
        _ejecutar(_acc, quien, grupo)
        st.rerun()


def _de_grupo(grupo, aid) -> dict:
    """La ausencia `aid` SOLO si es de este grupo (v555). ⚠️ `AU.get` busca por ID en
    todas: una acción apuntada en la sesión no puede tocar la de otra empresa (v351)."""
    return next((r for r in AU.list_group(grupo) if str(r.get("ID")) == str(aid)), {})


def _decidir_exceso(r, donde):
    """v633 · Los días de baja que pasan del saldo: aquí decide la oficina. Los botones van en la
    sección de bajas (ACCIÓN DIFERIDA, v555); en el histórico, solo se dice cómo quedó."""
    ex = AU.exceso_de(r)
    if not ex["dias"]:
        return
    aid = str(r.get("ID"))
    _n, _rg = _dias(len(ex["dias"])), _rango(ex["dias"][0], ex["dias"][-1])
    if ex["decision"]:
        c1, c2 = st.columns([5, 1])
        c1.caption(t(":material/payments: {n} over the balance ({r}): paid", n=_n, r=_rg)
                   if ex["decision"] == AU.EXCESO_PAGA else
                   t(":material/money_off: {n} over the balance ({r}): unpaid", n=_n, r=_rg))
        if donde != "hist" and c2.button(t(":material/undo: Change"), key=f"ausexc_{donde}_{aid}",
                                         width="stretch"):
            st.session_state["_aus_accion"] = {"aid": aid, "exceso": ""}
            st.rerun()
        return
    st.warning(t(":material/rule: **{n} over the balance** ({r}): not paid until you decide.",
                 n=_n, r=_rg))
    if donde == "hist":
        return
    b1, b2 = st.columns(2)
    if b1.button(t(":material/payments: Pay them"), key=f"ausexp_{donde}_{aid}", width="stretch"):
        st.session_state["_aus_accion"] = {"aid": aid, "exceso": AU.EXCESO_PAGA}
        st.rerun()
    if b2.button(t(":material/money_off: Leave them unpaid"), key=f"ausexn_{donde}_{aid}",
                 width="stretch"):
        st.session_state["_aus_accion"] = {"aid": aid, "exceso": AU.EXCESO_NO}
        st.rerun()


def _fila_con_cancelar(r, donde):
    """Una ausencia en una línea y, si está APROBADA, «Cancel» con confirmación (v555).

    ⚠️ Antes el admin no podía deshacer nada aprobado: `resolver` dice «para deshacer
    una aprobada, cancélala», pero el botón solo existía en la pantalla del campo. Las
    pendientes no lo llevan: para ellas están «Approve» y «Reject».
    `donde` va en la clave: una baja reciente sale en su sección Y en el histórico (y tocada en el calendario).
    v785 · «Change dates», también en una pendiente. En el histórico no: es una lista de 40.
    """
    ss, aid = st.session_state, str(r.get("ID"))
    _viva, _aprobada = str(r.get("Status")) in AU.VIGENTES, str(r.get("Status")) == AU.APROBADA
    _cambia = donde != "hist" and _viva
    c1, c2, c3 = st.columns([5, 1.5, 1], vertical_alignment="center") if _cambia else (*st.columns([5, 1], vertical_alignment="center"), None)
    if donde == "hist":
        c1.markdown(f"`{aid}` · **{literal_md(r.get('Name'))}** — " + _linea(r))
        if str(r.get("AdminNote", "")).strip():
            c1.caption(literal_md(r.get("AdminNote")))
    else:
        from core import ausencias_equipo_ui as AE
        c1.markdown(AE.fila(r, [(" · ".join(x for x in (
            aid, "" if _aprobada else t("waiting for approval"), str(r.get("Reason", "")).strip(), str(r.get("AdminNote", "")).strip()) if x), "")]),
            unsafe_allow_html=True)
    _decidir_exceso(r, donde)
    _conf, _camb = ss.get("_aus_cancelar") == (donde, aid), ss.get("_aus_cambiar") == (donde, aid)
    if _cambia and not _conf and not _camb and c2.button(t(":material/edit_calendar: Change dates"), key=f"auschg_{donde}_{aid}",
                                                         width="stretch"):
        ss["_aus_cambiar"] = (donde, aid)
        st.rerun()
    if _camb:
        _cambiar_fechas(r, donde)
        return
    if not _aprobada:
        return
    if not _conf and (c3 or c2).button(t(":material/undo: Cancel"), key=f"auscx_{donde}_{aid}",
                                       width="stretch"):
        ss["_aus_cancelar"] = (donde, aid)
        st.rerun()
    if _conf:
        st.warning(t("Cancel this absence? Its days are freed on the board and {who} is "
                     "told.").replace("{who}", literal_md(r.get("Name"))) + _aviso_colilla(str(r.get("Group", "")), r, True))
        b1, b2 = st.columns(2)
        if b1.button(t(":material/undo: Yes, cancel it"), key=f"auscxok_{donde}_{aid}",
                     type="primary", width="stretch"):
            ss.pop("_aus_cancelar", None)
            ss["_aus_accion"] = {"aid": aid, "cancelar": True}
            st.rerun()
        if b2.button(t("Keep it"), key=f"auscxno_{donde}_{aid}", width="stretch"):
            ss.pop("_aus_cancelar", None)
            st.rerun()


def _cambiar_fechas(r, donde):
    """Las fechas nuevas de una ausencia, con las MISMAS reglas que al pedirla y sin contarse a sí misma (v785)."""
    from core.num import parse_date as _pd
    ss, aid = st.session_state, str(r.get("ID"))
    grupo, usuario, tipo = str(r.get("Group", "")), str(r.get("User", "")), str(r.get("Type", ""))
    k = f"{donde}_{aid}"
    c1, c2 = st.columns(2)
    d = c1.date_input(t("From"), value=_pd(r.get("From")), key=f"auschg_d_{k}", format="DD/MM/YYYY",
                      on_change=_hasta_no_antes, args=(f"auschg_d_{k}", f"auschg_h_{k}"))
    h = c2.date_input(t("To"), value=_pd(r.get("To")), key=f"auschg_h_{k}", format="DD/MM/YYYY")
    fd = st.checkbox(t("Include weekends"), value=AU.incluye_findes(r), key=f"auschg_f_{k}")
    _igual = (d, h, fd) == (_pd(r.get("From")), _pd(r.get("To")), AU.incluye_findes(r))
    _mal = "" if _igual else AU.problema_solicitud(grupo, usuario, AU.LIBRE if tipo == AU.EMPRESA else tipo, d, h, fd, excluir=aid)
    if _mal:
        st.warning(":material/block: " + _mal)
    else:
        st.caption(t(":material/event: It takes **{a}** (it was {b}). {who} is told.", a=_dias(len(AU.dias_del_rango(d, h, fd, grupo=grupo))),
                     b=_dias(len(AU.dias_de(r))), who=literal_md(r.get("Name"))))
    b1, b2 = st.columns(2)
    if b1.button(t(":material/save: Save the dates"), key=f"auschgok_{k}", type="primary", width="stretch", disabled=bool(_mal) or _igual):
        ss.pop("_aus_cambiar", None)
        ss["_aus_accion"] = {"aid": aid, "fechas": (d.isoformat(), h.isoformat(), bool(fd))}
        st.rerun()
    if b2.button(t("Back"), key=f"auschgno_{k}", width="stretch"):
        ss.pop("_aus_cambiar", None)
        st.rerun()


def _ejecutar(acc, quien, grupo):
    """La acción apuntada por un botón (v555): ver la ACCIÓN DIFERIDA en `render_bandeja`.
    Deja el resultado en `flash`, que se pinta arriba en la pasada siguiente."""
    if acc.get("empresa"):                   # v785 · lo que se apunta en «Add time off» y en «Company days»
        from core import dias_empresa_ui
        dias_empresa_ui.aplicar_apuntado(acc, quien, grupo)
        return
    aid = str(acc.get("aid", ""))
    r = _de_grupo(grupo, aid)
    if not r:
        flash.error(t("Request not found."))
        return
    usuario = str(r.get("User", ""))
    if acc.get("fechas"):
        _mover_fechas(grupo, r, acc["fechas"], quien)
        return
    if "exceso" in acc:
        _como = str(acc.get("exceso") or "")
        ok, msg = AU.decidir_exceso(aid, _como, quien)
        if not ok:
            flash.error(msg)
            return
        if _como:
            _avisar_exceso(usuario, r, _como)
        flash.exito(msg)
        if _como == AU.EXCESO_PAGA:
            flash.info(t("If a payslip for those dates is already issued, void it and generate it "
                         "again so they are included."))
        return
    if acc.get("cancelar"):
        _estaba = str(r.get("Status")) == AU.APROBADA
        ok, msg = AU.cancelar(aid, quien, gestor=True)
        if not ok:
            flash.error(msg)
            return
        _extra = ""
        if _estaba:
            _ok2, _n = AU.aplicar_al_roster(r, quitar=True)
            # v788 · decía «1 day(s) freed» también del día que conserva el trabajo que tenía puesto
            _extra = (" " + t("Its mark is off the board on {n} day(s).", n=_n) if _ok2 else
                      f" ⚠️ {t('Could not write to the planner')}: {_n}")
        st.session_state["_aus_cal_gen"] = st.session_state.get("_aus_cal_gen", 0) + 1      # la barra tocada ya no está
        _avisar_persona_cancelada(usuario, r)
        flash.exito(msg + _extra + (_aviso_colilla(grupo, r, True) if _estaba else ""))
        return
    aprobar = bool(acc.get("aprobar"))
    ok, msg = decidir(grupo, aid, aprobar, quien, str(acc.get("nota") or ""))
    (flash.error if not ok else flash.exito if aprobar else flash.aviso)(msg)


def _mover_fechas(grupo, r, fechas, quien):
    """Cambia las fechas y lo que va detrás: el tablero (fuera las de antes, dentro las de ahora), la persona y la colilla (v785)."""
    ok, msg, antes, ahora = AU.cambiar_fechas(str(r.get("ID")), *fechas, quien)
    if not ok:
        flash.error(msg)
        return
    st.session_state["_aus_cal_gen"] = st.session_state.get("_aus_cal_gen", 0) + 1
    if str(ahora.get("Status")) == AU.APROBADA:
        okt, n = AU.mover_en_roster(antes, ahora)                    # v787 · solo los días que salen y los que entran
        if not okt:
            msg += f" ⚠️ {t('Could not write to the planner')}: {n}"
        _c = ", ".join(dict.fromkeys(x for y in (antes, ahora) for x in colillas_de(grupo, y).split(", ") if x))
        if _c:
            msg += " ⚠️ " + t("Payslip {n} covers some of those days: void it and generate that period again.", n=_c)
    _avisar_fechas(str(r.get("User", "")), antes, ahora)
    flash.exito(f"{literal_md(r.get('Name'))} · {_rango(ahora.get('From'), ahora.get('To'))}: {msg}")


def _avisar_fechas(usuario, antes, ahora):
    """v785 · La persona se entera de que la oficina le ha cambiado las fechas. Best-effort, en inglés y sin `t()`."""
    try:
        from core import notify
        _n = AU.cfg_tipo(ahora.get("Type", "")).get("nombre", ahora.get("Type"))
        notify.notify_user(usuario, f"Absence dates changed: {_rango(ahora.get('From'), ahora.get('To'))}",
                           [f"The office changed the dates of your <b>{_n}</b>.",
                            f"Before: {_rango(antes.get('From'), antes.get('To'))}.",
                            f"Now: <b>{_rango(ahora.get('From'), ahora.get('To'))}</b> ({ahora.get('Days')} day(s))."])
    except Exception as e:
        logger.warning("ausencias_ui._avisar_fechas: %s", e)


def decidir(grupo, aid, aprobar, quien, nota="") -> tuple:
    """Aprobar o rechazar una solicitud con todo lo que implica: el tablero y el aviso a la persona.
    `(ok, mensaje)`. v644 · Aparte de `_ejecutar` para que el Management assistant haga exactamente
    lo mismo que esta bandeja. ⚠️ Solo una de ESTE grupo (`_de_grupo`)."""
    r = _de_grupo(grupo, aid)
    if not r:
        return False, t("Request not found.")
    usuario = str(r.get("User", ""))
    ok, msg = AU.resolver(aid, aprobar, quien, nota)
    if not ok:
        return False, msg
    if aprobar:
        # ⚠️ El orden importa: primero la decisión, luego el tablero. Si el roster
        # fallara, la ausencia queda aprobada y el tablero se puede reintentar; al
        # revés, el tablero diría que está fuera sin que nadie lo haya aprobado.
        _ok2, _n = AU.aplicar_al_roster(_de_grupo(grupo, aid) or r)
        _avisar_persona(usuario, r, True, nota)
        return True, msg + (f" {_n} {t('day(s) marked in the planner.')}" if _ok2 else
                            f" ⚠️ {t('Could not write to the planner')}: {_n}") + _aviso_colilla(grupo, r)
    _avisar_persona(usuario, r, False, nota)
    return True, msg


def _tarjeta_pendiente(grupo, r, AE):
    """Una solicitud en una línea: quién, qué, cuándo, cómo queda su saldo y quién más falta. Lo que se deshace en el tablero, a la
    vista; la nota y quién podría cubrirla, en el desplegable de la derecha."""
    ss, aid, usuario = st.session_state, str(r.get("ID")), str(r.get("User"))
    dias = AU.dias_de(r)
    pie = [(" · ".join(x for x in (aid, str(r.get("Reason", "")).strip()) if x), "")]
    # Saldo de esa persona: aprobar a ciegas es lo que esto viene a evitar.
    # ⚠️ v555 · con lo que QUEDA tras esta solicitud: el aviso de «se pasa del saldo»
    # miraba el saldo de ANTES, así que una de 5 días con 3 libres no avisaba.
    # v774 · HOR-05: en el año en que caen (cada uno, si toca dos)
    _s = []
    for s in AU.por_periodo(grupo, usuario, str(r.get("Type")), dias):
        if s["ilimitado"]:
            continue
        _tras = s["restantes"] - s["dias"]
        _s.append((t("{a} left → {b} after this", a=_dias(max(s["restantes"], 0)), b=f"{_tras:.0f}") + AU.anio_txt(s["periodo"], grupo)
                   + (" · " + t("this would go over the balance") if _tras < 0 else ""), "x" if _tras < 0 else ""))
    # Cobertura: no vaciar el equipo la misma semana
    _otros = sorted({str(x.get("Name")) for d in AU.dias_del_rango(r.get("From"), r.get("To"), True)
                     for x in AU.ausentes_en(grupo, d) if str(x.get("ID")) != aid and not str(x.get("CompanyDay", "") or "").strip()})
    _o = (t("also away: {l}", l=", ".join(_otros[:4]) + (" +" + str(len(_otros) - 4) if len(_otros) > 4 else "")) if _otros
          else t("nobody else away"))
    if _s and not _s[-1][1]:
        _s[-1] = (_s[-1][0] + " · " + _o, "")
    else:
        _s.append((_o, ""))
    pie += _s
    # ⚠️ Las obras que quedarían sin esa persona: lo que «todo lo que implica»
    # significa de verdad. Se enseña ANTES de decidir, no después.
    ch = AU.choques(grupo, usuario, r.get("From"), r.get("To"))
    if ch:
        pie.append((t("On the board those days: {l}. They are freed if you approve.",
                      l=", ".join(dict.fromkeys(str(c["etiqueta"]) for c in ch))), "w"))
    _rech, _abierta = ss.get("_aus_rechazar") == aid, ss.get("_aus_detalle") == aid
    with st.container(key=f"auspend_{aid}"):
        if ss.get("_bajar_auspend") == aid:                    # v787 · la vista baja hasta ella si se abrió desde el tablero
            from core import projects_ui as _PU
            _PU._bajar_a(f"auspend_{aid}", "_bajar_auspend")
        c1, c2, c3, c4 = st.columns([5, 1.25, 1.1, .5], vertical_alignment="center")
        c1.markdown(AE.fila(r, pie), unsafe_allow_html=True)
        # la nota solo existe con el detalle abierto o al rechazar: «Approve» manda la que se esté viendo
        nota = str(ss.get(f"ausnota_{aid}") or "") if _abierta or _rech else ""
        # v555 · los botones solo APUNTAN la acción (ver `_accion_pendiente`)
        if c2.button(t("Approve"), key=f"ausok_{aid}", type="primary", width="stretch"):
            ss.pop("_aus_rechazar", None)
            ss["_aus_accion"] = {"aid": aid, "aprobar": True, "nota": nota}
            st.rerun()
        # ⚠️ v744 · B7 (S05–S08 de Codex): «Reject» era un toque y la persona recibía el aviso al momento. Con el mismo
        # paso que «Cancel» (v555, v627): a quién, qué días y lo que va a leer.
        if c3.button(t("Reject"), key=f"ausno_{aid}", width="stretch", disabled=_rech):
            ss["_aus_rechazar"] = aid
            st.rerun()
        if c4.button(AE.flecha(_abierta), key=f"ausdet_{aid}", type="tertiary",
                     help=t("Add a note, and see who could cover it")):
            ss["_aus_detalle"] = "" if _abierta else aid
            st.rerun()
        if not _abierta and not _rech:
            return
        with st.container(border=True):
            if _abierta:
                st.caption(t("Requested on {f}.", f=dmy(r.get("Created", ""))))
                _ver_en_tablero(r, "pend")
                _quien_cubre(grupo, usuario, ch)
            nota = st.text_input(t("Note (optional)"), key=f"ausnota_{aid}", placeholder=t("This will be shown to the person"))
            if not _rech:
                return
            st.warning(pregunta_rechazo(r, nota))
            b1, b2 = st.columns(2)
            if b1.button(t(":material/cancel: Yes, reject"), key=f"ausnook_{aid}", type="primary", width="stretch"):
                ss.pop("_aus_rechazar", None)
                ss["_aus_accion"] = {"aid": aid, "aprobar": False, "nota": nota}
                st.rerun()
            if b2.button(t("Back"), key=f"ausnono_{aid}", width="stretch"):
                ss.pop("_aus_rechazar", None)
                st.rerun()


def _quien_cubre(grupo, usuario, ch):
    if not ch:
        st.caption(t(":material/check: They have no sites assigned on those days."))
        return
    # ⚠️ v666 · `ch` es una fila por (día, obra): 1 día con 2 obras decía «(2 day(s))» (ciclo 1)
    _nd = len({c["fecha"] for c in ch})
    st.markdown("**" + (t("Who could cover it ({n} day(s))").replace("{n}", str(_nd)) if _nd == len(ch)
                        else t("Who could cover it ({d} day(s) · {n} assignments)").replace("{d}", str(_nd))
                        .replace("{n}", str(len(ch)))) + "**")
    for c in ch:
        subs = AU.sustitutos(grupo, c["fecha"], c.get("proyecto_id"), excluir=usuario)
        _ok = [literal_md(x["nombre"]) for x in subs if x["cumple"]][:4]
        _no = [literal_md(x["nombre"]) for x in subs if not x["cumple"]][:3]
        st.caption(f"**{_fdma(c['fecha'])}** · {literal_md(c['etiqueta'])} — "
                   + (t(":material/check: free and holding the certificates") + ": " + ", ".join(_ok) if _ok
                      else t(":material/warning: free but WITHOUT the certificates the site requires") + ": " + ", ".join(_no) if _no
                      else t(":material/block: nobody free that day.")))


def pregunta_rechazo(r, nota) -> str:
    """v744 · B7 · La pregunta antes de rechazar, la MISMA en Absences y en el Home: a quién, qué días y lo que verá."""
    _q = t("Reject {who}'s request for {x}?", who=literal_md(r.get("Name") or r.get("User") or ""),
           x=_rango(r.get("From"), r.get("To")))
    _n = str(nota or "").strip()
    return _q + " " + (t("They will see your note: «{n}».", n=literal_md(_n)) if _n
                       else t("They will be told, with no note."))


def _avisar_exceso(usuario, r, como):
    """v633 · Le toca a su nómina: que no se entere por la colilla. Best-effort, como las demás."""
    try:
        from core import notify
        _rg = _rango(r.get("From"), r.get("To"))
        _s = "will be paid" if como == AU.EXCESO_PAGA else "stay unpaid"
        notify.notify_user(usuario, f"Sick leave: {_rg}",
                           [f"The days of your sick leave ({_rg}) that go over your balance "
                            f"<b>{_s}</b>."])
    except Exception as e:
        logger.warning("ausencias_ui._avisar_exceso: %s", e)


def _avisar_persona(usuario, r, aprobada, nota):
    """Best-effort: la decisión ya está guardada cuando se llega aquí.
    ⚠️ v555 · decía «has been aprobada» / «Absence rechazada» en un correo en inglés."""
    try:
        from core import notify
        cfg = AU.cfg_tipo(r.get("Type", ""))
        _s = "approved" if aprobada else "rejected"
        _l = [f"Your request for <b>{cfg.get('nombre')}</b> "
              f"({_rango(r.get('From'), r.get('To'))}) has been <b>{_s}</b>."]
        if str(nota or "").strip():
            _l.append(f"{t('Note')}: {nota}")
        notify.notify_user(usuario, f"Absence {_s}: {_rango(r.get('From'), r.get('To'))}", _l)
    except Exception as e:
        logger.warning("ausencias_ui._avisar_persona: %s", e)


def _avisar_persona_cancelada(usuario, r):
    """Avisa a la persona de que el ADMIN le ha cancelado una ausencia (v555).
    Best-effort: la cancelación ya está guardada y el tablero limpio."""
    try:
        from core import notify
        cfg = AU.cfg_tipo(r.get("Type", ""))
        _rg = _rango(r.get("From"), r.get("To"))
        notify.notify_user(usuario, f"Absence cancelled: {_rg}",
                           [f"Your <b>{cfg.get('nombre', r.get('Type'))}</b> ({_rg}) has been "
                            "<b>cancelled</b> by the administrator.",
                            "Those days are back in the planner."])
    except Exception as e:
        logger.warning("ausencias_ui._avisar_persona_cancelada: %s", e)
