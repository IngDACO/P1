# -*- coding: utf-8 -*-
"""La lista de pendientes de una obra, en pantalla (v615). Los datos, en `core/tareas.py`.

La misma pantalla para el campo («My projects» → «To-do») y para la oficina (detalle de la obra →
«To-do»); cambia solo quién puede borrar (`gestor`: admin o propietario borra cualquiera; el campo,
las que escribió). Marcar y desmarcar, cualquiera de la obra (decisión del usuario).

⚠️ ACCIÓN DIFERIDA (trampa 37): la caja, las casillas y «Delete» solo APUNTAN lo pedido; se hace
arriba, en `_atender`, antes de pintar la lista, y se relanza. Escribir en la hoja desde dentro de
una lista con claves y relanzar desde ahí es lo que deja bloques fantasma en Streamlit 1.64.

v747 · D1 (R02–R05 de Codex): al apuntar, «For» (Everyone / Office / una persona de la cuadrilla) y «By» (una fecha),
opcionales; cada tarea lo dice («For Office · by Fri 19/12», en rojo si ya pasó) y la lista se filtra «All / Mine».
"""
import logging

import streamlit as st

from core import clock, flash, tareas as T, theme
from core.i18n import t
from core.maps import literal_md

logger = logging.getLogger(__name__)

_PET = "_td_pet"           # lo que pidió la pantalla: alta / marcar / borrar
_GEN = "_td_gen"           # generación de la caja de alta: sube al guardar → nace vacía (v602)
_MAX_HECHAS = 30           # las hechas que se pintan (las más recientes); el resto, con «Show all (n)» (v743)
_CGEN = "_td_cgen"         # generación de la caja de cada comentario (como `_GEN`)
_CBORRA = "_td_cborra"     # el comentario que espera «Yes, delete it»
_DIAS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")   # v747 · como el Home


def _nombre(login) -> str:
    """El NOMBRE de una persona (v559: el login no se enseña). Sin nombre, el login."""
    _u = str(login or "")
    try:
        from core import auth
        return auth.etiqueta_usuarios(auth.list_users()).get(_u, _u)
    except Exception:
        return _u


def _dmy(iso) -> str:
    """«2026-10-28 09:15:02» → «28/10/2026» (las fechas, DD/MM/YYYY en toda la app, v584)."""
    s = str(iso or "")
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[:4]}"
    return s


def _clave_gen(kp, pid) -> str:
    return f"{_GEN}_{kp}_{pid}"


def _clave_alta(kp, pid) -> str:
    return f"{kp}_td_new_{pid}_{int(st.session_state.get(_clave_gen(kp, pid), 0))}"


def _clave_para(kp, pid) -> str:
    """v747 · «For», con la generación de la caja: tras apuntar, vuelve a «Everyone»."""
    return f"{kp}_td_for_{pid}_{int(st.session_state.get(_clave_gen(kp, pid), 0))}"


def _clave_vence(kp, pid) -> str:
    """v747 · «By», con la generación de la caja: tras apuntar, vuelve vacía."""
    return f"{kp}_td_by_{pid}_{int(st.session_state.get(_clave_gen(kp, pid), 0))}"


def clave_filtro(kp, pid) -> str:
    """v747 · «All / Mine» (`cpxseg_`: el segmentado del kit). La pone también el botón de «My projects»."""
    return f"cpxseg_{kp}_tdf_{pid}"


def _pedir_alta(kp, pid) -> None:
    _v = st.session_state.get(_clave_vence(kp, pid))
    st.session_state[_PET] = {"accion": "alta", "pid": str(pid), "kp": kp,
                              "texto": str(st.session_state.get(_clave_alta(kp, pid)) or ""),
                              "para": str(st.session_state.get(_clave_para(kp, pid)) or ""),
                              "vence": _v.isoformat() if _v else ""}


def _pedir_marcar(pid, tid, clave) -> None:
    st.session_state[_PET] = {"accion": "marcar", "pid": str(pid), "tid": str(tid),
                              "hecho": bool(st.session_state.get(clave))}


def _pedir_borrar(kp, pid) -> None:
    st.session_state[_PET] = {"accion": "borrar", "pid": str(pid),
                              "tid": st.session_state.get(f"{kp}_td_del_{pid}")}


def _clave_cgen(kp, pid, tid) -> str:
    return f"{_CGEN}_{kp}_{pid}_{tid}"


def _clave_com(kp, pid, tid) -> str:
    return f"{kp}_td_com_{pid}_{tid}_{int(st.session_state.get(_clave_cgen(kp, pid, tid), 0))}"


def _pedir_comentario(kp, pid, tid) -> None:
    st.session_state[_PET] = {"accion": "comentar", "pid": str(pid), "tid": str(tid), "kp": kp,
                              "texto": str(st.session_state.get(_clave_com(kp, pid, tid)) or "")}


def _confirmar_borrar_com(cid) -> None:
    st.session_state[_CBORRA] = str(cid)


def _no_borrar_com() -> None:
    st.session_state.pop(_CBORRA, None)


def _pedir_borrar_com(pid, cid) -> None:
    st.session_state.pop(_CBORRA, None)
    st.session_state[_PET] = {"accion": "borrar_com", "pid": str(pid), "cid": str(cid)}


def _atender(pid, grupo, usuario, gestor) -> None:
    """Lo pedido, ANTES de pintar (trampa 37). ⚠️ Una petición de OTRA obra (se cambió de obra
    con algo a medias) se tira: nunca se aplica a la obra que se está viendo."""
    pet = st.session_state.pop(_PET, None)
    if not pet or str(pet.get("pid")) != str(pid):
        return
    with st.spinner(t("Saving…")):
        if pet["accion"] == "alta":
            ok, r = T.crear(pid, grupo, pet.get("texto"), usuario, para=pet.get("para", ""),
                            vence=pet.get("vence", ""))
            if ok:
                _k = _clave_gen(pet.get("kp"), pid)
                st.session_state[_k] = int(st.session_state.get(_k, 0)) + 1   # la caja nace vacía
                flash.exito(t("Task added."))
            else:
                # ⚠️ Lo escrito SE QUEDA (misma generación): quien lo tecleó lo corrige, no lo
                # vuelve a escribir.
                flash.error(r)
        elif pet["accion"] == "marcar":
            # Marcar no avisa: la tarea cambia de sitio delante de quien la tocó, ese es el aviso.
            ok, r = T.marcar(pet.get("tid"), pid, pet.get("hecho"), usuario)
            if not ok:
                flash.error(r)
            elif r:
                flash.aviso(r)                    # v744 · reabierta, pero sin su nota en el hilo
        elif pet["accion"] == "comentar":
            ok, r = T.comentar(pet.get("tid"), pid, grupo, pet.get("texto"), usuario)
            if ok:
                _k = _clave_cgen(pet.get("kp"), pid, pet.get("tid"))
                st.session_state[_k] = int(st.session_state.get(_k, 0)) + 1   # la caja nace vacía
            else:
                flash.error(r)                    # lo escrito SE QUEDA, como en el alta
        elif pet["accion"] == "borrar_com":
            ok, r = T.borrar_comentario(pet.get("cid"), pid, usuario, gestor)
            (flash.exito if ok else flash.error)(r)
        elif not pet.get("tid"):
            flash.aviso(t("Choose the task to delete first."))
        else:
            ok, r = T.borrar(pet["tid"], pid, usuario, gestor)
            (flash.exito if ok else flash.error)(r)
    st.rerun()


def _dia(d, hoy) -> str:
    """«Fri 19/12» (el día y la fecha, como «Next 7 days» del Home); de otro año, la fecha entera."""
    if d.year != hoy.year:
        return d.strftime("%d/%m/%Y")
    return f"{t(_DIAS[d.weekday()])[:3]} {d.strftime('%d/%m')}"


def para_txt(login, usuario) -> str:
    """«Office», «you» o el nombre (para la línea de cada tarea y las opciones de «For»)."""
    if login == T.OFICINA:
        return t("Office")
    if login and login == str(usuario or ""):
        return t("you")
    return _nombre(login) if login else t("Everyone")


def linea_para_por(r, usuario, hoy) -> str:
    """v747 · D1 · «**For Office** · by Fri 19/12» (markdown, delante de «Added by …»); en ROJO si ya pasó, con los días;
    «due today» en naranja. '' si es de todos y sin fecha (la tarea se ve como antes)."""
    partes = []
    p = T.para_de(r)
    if p:
        partes.append("**" + t("For {q}", q=literal_md(para_txt(p, usuario))) + "**")
    d = T.vence_de(r)
    if d and not T.hecha(r):
        _tarde = (hoy - d).days
        if _tarde > 0:
            partes.append(":red[" + t("by {d} · {n} d late", d=_dia(d, hoy), n=_tarde) + "]")
        elif _tarde == 0:
            partes.append(":orange[" + t("due today") + "]")
        else:
            partes.append(t("by {d}", d=_dia(d, hoy)))
    return " · ".join(partes)


def boton_mias(pid, usuario, grupo, key, on_click, args=()) -> int:
    """v747 · D1 · En la obra de «My projects»: «2 tasks for you · 1 late ›», que abre To-do con «Mine». Nada si no
    tiene ninguna. Devuelve cuántas."""
    try:
        _m = T.para_persona(pid, usuario)
    except Exception as e:
        logger.warning("tareas_ui.boton_mias(%s): %s", pid, e)
        return 0
    if not _m:
        return 0
    _hoy = clock.today(grupo)
    _n, _tarde = len(_m), sum(1 for r in _m if T.dias_tarde(r, _hoy))
    _txt = t("1 task for you") if _n == 1 else t("{n} tasks for you", n=_n)
    if _tarde:
        _txt += " · :red[" + t("{n} late", n=_tarde) + "]"
    st.button(t(":material/checklist: **{x}**  ›", x=_txt), key=key, type="tertiary", on_click=on_click, args=args)
    return _n


def _comentarios(kp, pid, tid, lista, usuario, gestor) -> None:
    """Los comentarios de una tarea (v635), cerrados: la lista sigue siendo corta y el número se ve
    sin abrir nada. ⚠️ Con clave (trampa 35) y con «exp» en ella: el convenio de `verif_v547`."""
    _n = len(lista)
    with st.expander(t("Comments ({n})", n=_n) if _n else t("Add a comment"),
                     icon=":material/chat_bubble:", key=f"{kp}_td_exp_com_{pid}_{tid}"):
        for c in lista:
            _cid = str(c.get("ID", ""))
            # ⚠️ Lo escribe una persona: escapado, y sus saltos de línea se respetan.
            st.markdown(literal_md(c.get("Text", "")).replace("\n", "  \n"))
            _cu = str(c.get("Created", ""))
            st.caption(t("{q} · {d}", q=_nombre(c.get("CreatedBy")),
                         d=_dmy(_cu) + (" " + _cu[11:16] if len(_cu) >= 16 else "")))
            if not T.puede_borrar(c, usuario, gestor):
                continue
            if st.session_state.get(_CBORRA) != _cid:
                st.button(t(":material/delete: Delete"), key=f"{kp}_td_cdel_{pid}_{_cid}",
                          type="tertiary", on_click=_confirmar_borrar_com, args=(_cid,))
                continue
            st.warning(t("Delete this comment?"))
            b1, b2 = st.columns(2)
            b1.button(t(":material/delete: Yes, delete it"), key=f"{kp}_td_cdelok_{pid}_{_cid}",
                      type="primary", width="stretch", on_click=_pedir_borrar_com, args=(pid, _cid))
            b2.button(t("Keep it"), key=f"{kp}_td_cdelno_{pid}_{_cid}", width="stretch",
                      on_click=_no_borrar_com)
        # Varias líneas: Enter es un salto de línea y solo envía el botón (v617).
        _g = int(st.session_state.get(_clave_cgen(kp, pid, tid), 0))
        with st.form(f"{kp}_td_cform_{pid}_{tid}_{_g}", border=False, enter_to_submit=False):
            st.text_area(t("New comment"), key=_clave_com(kp, pid, tid), max_chars=T.MAX_COMENTARIO,
                         placeholder=t("Write a comment…"), label_visibility="collapsed", height=68)
            st.form_submit_button(t(":material/send: Comment"), key=f"{kp}_td_csend_{pid}_{tid}",
                                  on_click=_pedir_comentario, args=(kp, pid, tid))


def render(pid, grupo, usuario, gestor=False, key_prefix="fld") -> None:
    """La lista de pendientes de la obra `pid`. `gestor`: admin o propietario (borra cualquiera)."""
    _atender(pid, grupo, usuario, gestor)
    kp = key_prefix
    theme.section(t("To-do"), t("What is still pending on this project. Anyone on the project can tick it off."))
    if not T.is_configured():
        st.warning(t("The to-do list needs Google Sheets configured."))
        return

    # ── Apuntar: el botón (un formulario: escribir y SOLTAR la caja no envía nada) ──
    # ⚠️ v747 · con «For» y «By» son TRES campos: Enter ya no envía (v617), o la tarea se guardaba para todos antes de
    # elegir para quién.
    _hoy = clock.today(grupo)
    try:
        from core import projects as _P
        _crew = T.cuadrilla(_P.get_project(pid))
    except Exception as e:
        logger.warning("tareas_ui: la cuadrilla de %s: %s", pid, e)
        _crew = []
    _ops = ["", T.OFICINA] + _crew
    with st.form(f"{kp}_td_form_{pid}", border=False, enter_to_submit=False):
        st.text_input(t("New task"), key=_clave_alta(kp, pid), max_chars=T.MAX_TEXTO,
                      placeholder=t("e.g. Pick up the landing door keys"),
                      label_visibility="collapsed")
        a, b = st.columns(2)
        # Las opciones de un selectbox NO interpretan markdown (trampa 24): el nombre, tal cual.
        a.selectbox(t("For"), _ops, key=_clave_para(kp, pid),
                    format_func=lambda u: t("Me") if u and u == str(usuario or "") else para_txt(u, usuario))
        b.date_input(t("By (optional)"), value=None, min_value=_hoy, format="DD/MM/YYYY", key=_clave_vence(kp, pid))
        st.form_submit_button(t(":material/add: Add to the list"), key=f"{kp}_td_add_{pid}",
                              on_click=_pedir_alta, args=(kp, pid), type="primary")

    _p, _h = T.pendientes(pid), T.hechas(pid)
    if not _p and not _h:
        st.caption(t("Nothing on the list yet. Write the first task above."))
        return
    st.caption(t("{p} pending · {h} done", p=len(_p), h=len(_h)))
    # v747 · D1 · «All / Mine»: lo que es PARA mí (la oficina: también lo de «For Office»)
    _mp = [r for r in _p if T.es_mia(r, usuario, gestor)]
    _fk = clave_filtro(kp, pid)
    # las dos etiquetas, calculadas ANTES (un `format_func` que lee nombres de aquí revienta fuera de la pantalla:
    # check_v452_smoke los ejecuta sueltos)
    _etq_f = {"all": t("All ({n})", n=len(_p)), "mine": t("Mine ({n})", n=len(_mp))}
    _f = st.radio(t("Show"), ["all", "mine"], key=_fk, horizontal=True, label_visibility="collapsed",
                  format_func=_etq_f.__getitem__)
    _todas = _p + _h                              # «Delete a task» ofrece todas, se filtre o no
    if _f == "mine":
        _p, _h = _mp, [r for r in _h if T.es_mia(r, usuario, gestor)]
    _com = T.comentarios(pid)                     # v635 · una lectura para toda la lista
    if not _p:
        st.caption(t(":material/task_alt: Nothing pending.") if _f != "mine" else
                   (t(":material/task_alt: Nothing pending for you or the office.") if gestor else
                    t(":material/task_alt: Nothing pending for you.")))
    for r in _p:
        _tid = str(r.get("ID", ""))
        _c = f"{kp}_tdp_{pid}_{_tid}"
        # ⚠️ El texto lo escribe una persona: escapado (un «*» o un «$» lo convertiría en cursiva
        # o en una fórmula — medido en v603).
        st.checkbox(literal_md(r.get("Text", "")), value=False, key=_c,
                    on_change=_pedir_marcar, args=(pid, _tid, _c))
        _pp = linea_para_por(r, usuario, _hoy)          # v747 · D1
        st.caption((_pp + " · " if _pp else "")
                   + t("Added by {q} · {d}", q=_nombre(r.get("CreatedBy")), d=_dmy(r.get("Created"))))
        _comentarios(kp, pid, _tid, _com.get(_tid, []), usuario, gestor)

    if _h:
        # ⚠️ Con clave (trampa 35): con controles dentro, sin ella se cierra solo con cada aviso. Y
        # con «exp» en ella: el convenio de la app para las claves de desplegable (verif_v547).
        with st.expander(t("Done ({n})", n=len(_h)), icon=":material/task_alt:",
                         key=f"{kp}_td_exp_hechas_{pid}"):
            # v743 · A8 (RL02 de Codex): «…and 1 older ones.» y la 31ª no se podía abrir, ni sus comentarios
            _tk = f"_td_hechas_todas_{kp}_{pid}"
            _hv = _h if st.session_state.get(_tk) else _h[:_MAX_HECHAS]
            for r in _hv:
                _tid = str(r.get("ID", ""))
                _c = f"{kp}_tdd_{pid}_{_tid}"
                st.checkbox("~~" + literal_md(r.get("Text", "")) + "~~", value=True, key=_c,
                            on_change=_pedir_marcar, args=(pid, _tid, _c))
                _da = str(r.get("DoneAt", ""))
                _pp = linea_para_por(r, usuario, _hoy)      # v747 · D1 (hecha: solo para quién)
                st.caption((_pp + " · " if _pp else "")
                           + t("Done by {q} · {d}", q=_nombre(r.get("DoneBy")),
                               d=_dmy(_da) + (" " + _da[11:16] if len(_da) >= 16 else "")))
                _comentarios(kp, pid, _tid, _com.get(_tid, []), usuario, gestor)
            if len(_h) > len(_hv) and st.button(t("Show all ({n})", n=len(_h)), key=f"{kp}_td_hechas_todas_{pid}"):
                st.session_state[_tk] = True
                st.rerun()

    # ── Quitar una de la lista: elegirla Y pulsar (dos gestos a propósito: no es un toque suelto) ──
    _mias = [r for r in _todas if T.puede_borrar(r, usuario, gestor)]
    if _mias:
        with st.expander(t("Delete a task"), icon=":material/delete:", key=f"{kp}_td_exp_del_{pid}"):
            # Las opciones de un selectbox NO interpretan markdown (trampa 24): el texto, tal cual.
            _opc = {str(r.get("ID", "")): ("✓ " if T.hecha(r) else "") + str(r.get("Text", ""))
                    for r in _mias}
            st.selectbox(t("Task"), list(_opc), index=None, key=f"{kp}_td_del_{pid}",
                         format_func=lambda i: _opc.get(i, i),
                         placeholder=t("— choose the task —"))
            st.button(t(":material/delete: Delete"), key=f"{kp}_td_delb_{pid}",
                      on_click=_pedir_borrar, args=(kp, pid))
            st.caption(t("The office can delete any task.") if gestor else
                       t("You can delete the tasks you wrote. The office can delete any."))
