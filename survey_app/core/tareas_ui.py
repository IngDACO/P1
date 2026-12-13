# -*- coding: utf-8 -*-
"""La lista de pendientes de una obra, en pantalla (v615). Los datos, en `core/tareas.py`.

La misma pantalla para el campo («My projects» → «To-do») y para la oficina (detalle de la obra →
«To-do»); cambia solo quién puede borrar (`gestor`: admin o propietario borra cualquiera; el campo,
las que escribió). Marcar y desmarcar, cualquiera de la obra (decisión del usuario).

⚠️ ACCIÓN DIFERIDA (trampa 37): la caja, las casillas y «Delete» solo APUNTAN lo pedido; se hace
arriba, en `_atender`, antes de pintar la lista, y se relanza. Escribir en la hoja desde dentro de
una lista con claves y relanzar desde ahí es lo que deja bloques fantasma en Streamlit 1.64.
"""
import logging

import streamlit as st

from core import flash, tareas as T, theme
from core.i18n import t
from core.maps import literal_md

logger = logging.getLogger(__name__)

_PET = "_td_pet"           # lo que pidió la pantalla: alta / marcar / borrar
_GEN = "_td_gen"           # generación de la caja de alta: sube al guardar → nace vacía (v602)
_MAX_HECHAS = 30           # las hechas que se pintan (las más recientes); el resto, con «Show all (n)» (v743)
_CGEN = "_td_cgen"         # generación de la caja de cada comentario (como `_GEN`)
_CBORRA = "_td_cborra"     # el comentario que espera «Yes, delete it»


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


def _pedir_alta(kp, pid) -> None:
    st.session_state[_PET] = {"accion": "alta", "pid": str(pid), "kp": kp,
                              "texto": str(st.session_state.get(_clave_alta(kp, pid)) or "")}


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
            ok, r = T.crear(pid, grupo, pet.get("texto"), usuario)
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

    # ── Apuntar: Enter o el botón (un formulario: escribir y SOLTAR la caja no envía nada) ──
    with st.form(f"{kp}_td_form_{pid}", border=False):
        st.text_input(t("New task"), key=_clave_alta(kp, pid), max_chars=T.MAX_TEXTO,
                      placeholder=t("e.g. Pick up the landing door keys"),
                      label_visibility="collapsed")
        st.form_submit_button(t(":material/add: Add to the list"), key=f"{kp}_td_add_{pid}",
                              on_click=_pedir_alta, args=(kp, pid), type="primary")

    _p, _h = T.pendientes(pid), T.hechas(pid)
    if not _p and not _h:
        st.caption(t("Nothing on the list yet. Write the first task above."))
        return
    st.caption(t("{p} pending · {h} done", p=len(_p), h=len(_h)))
    _com = T.comentarios(pid)                     # v635 · una lectura para toda la lista
    if not _p:
        st.caption(t(":material/task_alt: Nothing pending."))
    for r in _p:
        _tid = str(r.get("ID", ""))
        _c = f"{kp}_tdp_{pid}_{_tid}"
        # ⚠️ El texto lo escribe una persona: escapado (un «*» o un «$» lo convertiría en cursiva
        # o en una fórmula — medido en v603).
        st.checkbox(literal_md(r.get("Text", "")), value=False, key=_c,
                    on_change=_pedir_marcar, args=(pid, _tid, _c))
        st.caption(t("Added by {q} · {d}", q=_nombre(r.get("CreatedBy")), d=_dmy(r.get("Created"))))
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
                st.caption(t("Done by {q} · {d}", q=_nombre(r.get("DoneBy")),
                             d=_dmy(_da) + (" " + _da[11:16] if len(_da) >= 16 else "")))
                _comentarios(kp, pid, _tid, _com.get(_tid, []), usuario, gestor)
            if len(_h) > len(_hv) and st.button(t("Show all ({n})", n=len(_h)), key=f"{kp}_td_hechas_todas_{pid}"):
                st.session_state[_tk] = True
                st.rerun()

    # ── Quitar una de la lista: elegirla Y pulsar (dos gestos a propósito: no es un toque suelto) ──
    _mias = [r for r in _p + _h if T.puede_borrar(r, usuario, gestor)]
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
