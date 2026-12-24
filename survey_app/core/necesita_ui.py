# -*- coding: utf-8 -*-
"""«Needs you today» que se RESUELVE en el Home (v733, decisión del usuario sobre la maqueta del 07/12/2026: «que cada
opción despliegue una forma rápida de resolver… algunas se pueden resolver sin abandonar el home»).

Cada fila de `operaciones_ui.necesita` (las de siempre: su cuenta, su frase y su detalle) se DESPLIEGA dentro del
cuadro, una cada vez: enseña cada caso con su acción, y abajo «Open … ›» lleva a la pantalla de siempre (lo que antes
hacía la fila). Hasta `MAX_CASOS` casos; el parte y lo de WhatsApp, de uno en uno («‹ 1 of 6 ›»).

Reglas:
- Cada acción llama a la MISMA función que su pantalla (o que el Management assistant, que ya las comparte), nunca a
  una copia: una regla nueva va allí, no aquí. La única función nueva es `orders.nueva_fecha` (en Projects no había
  dónde apuntar la fecha nueva de un proveedor).
- Toda acción que escribe va DIFERIDA (trampa 37): el botón apunta lo que pidió y relanza; se hace arriba, antes de
  pintar el cuadro, y el aviso sale por `flash` con un `st.rerun()` detrás (trampa 41). Y ahí se vuelve a mirar que
  lo pedido es de ESTA empresa (trampa 55): el ID viaja en la sesión entre dos pasadas.
- Lo que no se resuelve aquí se VE: lo que debía empezar (con «Plan it»), el near miss (con su PDF; sale de la lista
  cuando se resuelve su alarma, D1) y las preguntas del constructor (se contestan en WhatsApp).
"""
import html
import logging

import streamlit as st

from core import clock
from core import edicion
from core import flash
from core.fallos import LecturaFallida
from core import theme as T
from core.i18n import t
from core.num import dmy, num as _num
from core.num import pct as _pct

logger = logging.getLogger(__name__)

ABIERTA = "_opsn_abierta"       # el slug de la fila desplegada
ACCION = "_opsn_accion"         # la acción pedida (diferida)
MAX_CASOS = 5                   # casos por fila desplegada; el resto, en su pantalla
DE_UNO_EN_UNO = ("partes", "whatsapp", "preguntas")   # tarjetas grandes: una cada vez, con ‹ 1 of 6 ›


def _yo() -> str:
    return str((st.session_state.get("auth") or {}).get("usuario", ""))


def _rol() -> str:
    return str((st.session_state.get("auth") or {}).get("rol", ""))


def _ctx(grupo) -> dict:
    a = st.session_state.get("auth") or {}
    return {"usuario": a.get("usuario", ""), "nombre": a.get("nombre") or a.get("usuario", ""),
            "rol": a.get("rol", ""), "grupo": grupo}


def _pedir(**acc):
    st.session_state[ACCION] = acc
    st.rerun()


def casos_de(x) -> list:
    """Los casos de una fila: una lista, o una función que los lee (las alarmas: solo al desplegar)."""
    c = x.get("casos")
    if callable(c):
        try:
            return list(c() or [])
        except Exception as e:
            logger.warning("necesita_ui: los casos de %s: %r", x.get("slug"), e)
            return []
    return list(c or [])


# ─────────────────────────────────────────────────────────────────────────────
# Lo que hace cada botón (con la función de su pantalla)
# ─────────────────────────────────────────────────────────────────────────────
def es_del_grupo(acc, grupo) -> bool:
    """⚠️ La empresa, otra vez AQUÍ (trampa 55): ausencias, correcciones y asignar ya la miran en su función; el resto
    no, y el ID pasa por la sesión entre dos pasadas."""
    a, g = acc.get("a"), str(grupo)
    _id = str(acc.get("id") or acc.get("pid") or "")
    if a == "alarma":
        from core import alerts as AL
        return any(str(r.get("ID", "")) == _id and str(r.get("Group", "") or g) == g for r in AL._alarmas_visibles())
    if a in ("recibido", "pedido_fecha"):
        from core import orders as O
        return any(str(r.get("ID", "")) == _id for r in O.list_group(grupo))
    if a == "fin":
        from core import projects as P
        return any(str(p.get("ID", "")) == _id for p in P.list_projects(grupo))
    if a == "cobro":
        from core import invoices as I
        return any(str(f.get("ID", "")) == _id for f in I.list_facturas(grupo))
    if a in ("cerrar_job", "cerrar_facturar", "programar"):
        from core import jobs as J
        return any(str(j.get("ID", "")) == _id for j in J.list_jobs(grupo))
    if a == "renovar":
        from core import credentials as C
        return any(str(r.get("ID", "")) == _id for r in C.list_group(grupo))
    if a == "tarea":
        from core import tareas as TA
        return any(str(r.get("ID", "")) == _id and str(r.get("ProjectID", "")) == str(acc.get("pid", ""))
                   and str(r.get("Group", "")) == g for r in TA._records())
    return a in ("ausencia", "correccion", "asignar")


def _hacer(acc, grupo) -> tuple:
    a, yo = acc.get("a"), _yo()
    if not es_del_grupo(acc, grupo):
        return False, t("That is not from this company.")
    if a == "alarma":
        from core import alerts as AL
        return AL.resolve_alert(acc["id"], yo, gestor=True, nota=acc.get("nota", ""))
    if a == "recibido":
        from core import orders as O
        return O.marcar_recibida(acc["id"], acc.get("valor"), yo)
    if a == "pedido_fecha":
        from core import orders as O
        return O.nueva_fecha(acc["id"], acc["fecha"])
    if a == "fin":
        return _nuevo_fin(acc["pid"], acc["fecha"], grupo, yo)
    if a == "ausencia":
        from core import ausencias_ui as AUI
        return AUI.decidir(grupo, acc["id"], bool(acc["aprobar"]), yo, acc.get("nota", ""))
    if a == "correccion":
        from core import correcciones_ui as CUI
        return CUI.hacer({"cid": acc["id"], "accion": acc["accion"], "nota": acc.get("nota", "")}, grupo, yo)
    if a == "cobro":
        from core import invoices as I
        return I.registrar_cobro(acc["id"], acc["monto"], acc["fecha"], marca=acc.get("marca", ""))
    if a == "asignar":
        return _asignar(acc["pid"], acc["usuarios"], grupo)
    if a == "cerrar_job":
        from core import jobs as J
        ok, msg = J.cerrar(acc["id"], yo)
        return ok, (t("Job {j} closed.", j=acc["id"]) if ok else msg)
    if a == "cerrar_facturar":
        # lo que hace «Close and invoice» en su ficha (`jobs_ui`): cerrar y abrir la factura nueva para revisarla
        from core import jobs as J
        ok, msg = J.cerrar(acc["id"], yo)
        if not ok:
            return ok, msg
        from core.projects_ui import _ir_a_facturar
        try:
            _ir_a_facturar(acc["id"], grupo)
        except LecturaFallida as e:          # v769 · el trabajo YA está cerrado: no se dice que falló
            logger.warning("necesita_ui: la factura de %s: %s", acc["id"], e)
            return True, t("Job {j} closed. Its invoice could not be prepared just now: open the job to invoice it.", j=acc["id"])
        return True, t("Job {j} closed. Its invoice, ready to check:", j=acc["id"])
    if a == "programar":
        from core import jobs as J
        _av = []
        ok, msg = J.programar(acc["id"], yo, acc["desde"], acc.get("hasta", ""), acc.get("h1", ""), acc.get("h2", ""),
                              acc.get("crew") or [], avisos=_av)
        return ok, " ".join([str(msg)] + _av)                 # v777 · PLA-08
    if a == "renovar":
        return _renovar(acc, yo)
    if a == "tarea":
        # v747 · D1: lo que hace la casilla de To-do (`tareas.marcar`); no avisa a nadie, como allí
        from core import tareas as TA
        ok, msg = TA.marcar(acc["id"], acc["pid"], True, yo)
        return ok, (t("Task ticked off.") if ok else msg)
    return False, t("This action is not recognised.")


def _nuevo_fin(pid, fecha, grupo, yo) -> tuple:
    """La fecha de fin, como «Save changes» de la ficha: `update_project` (queda en el rastro de cambios) y el aviso a
    la cuadrilla asignada (la de la ficha dice «The project details were updated.»; aquí, qué cambió)."""
    from core import alerts as AL
    from core import projects as P
    from core.num import parse_date
    prj = P.get_project(pid) or {}
    _f = parse_date(fecha)
    if _f is None:
        return False, t("That date could not be read.")
    ok, msg = P.update_project(pid, {"EndDateEst": _f.isoformat()})
    if not ok:
        return ok, msg
    _us = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
    _n = 0
    if _us:
        try:
            # ⚠️ En inglés y SIN `t()`: es el mensaje para la cuadrilla (como `_guardar_datos_obra`)
            _ok, _r = AL.notify_change(pid, grupo, "The estimated end date of this project is now "
                                       + _f.strftime("%d/%m/%Y") + ".", yo, _us, str(prj.get("Name", "")))
            _n = len(_us) if _ok else 0
        except Exception as e:
            logger.warning("necesita_ui: aviso de la fecha de fin de %s: %r", pid, e)
    return True, (t("New end date: {d}.", d=_f.strftime("%d/%m/%Y"))
                  + (" " + t("{n} of the crew told.", n=_n) if _n else ""))


def _asignar(pid, usuarios, grupo) -> tuple:
    """La de Confirm del Management assistant (`chat_tools._confirmar_asignacion`): asignar, avisar y llenar su
    tablero desde hoy, como «Save changes» con alguien nuevo. Una persona cada vez."""
    from core import chat_tools as CT
    partes, ok_todo = [], True
    for u in usuarios:
        try:
            ok, msg = CT._confirmar_asignacion({"project_id": pid, "user": u}, _ctx(grupo))
        except CT._Negado as e:
            ok, msg = False, str(e)
        ok_todo = ok_todo and ok
        partes.append(str(msg))
    return ok_todo, " ".join(partes)


def _renovar(acc, yo) -> tuple:
    """La nueva caducidad (y, si la hay, la tarjeta nueva) con `credentials.update`, la de Users; la tarjeta sube por
    `upload_file`, la del alta. La anterior se queda en Drive: es el documento de la que venció."""
    from core import credentials as C
    campos = {"ExpiryDate": acc["fecha"], "UpdatedBy": yo}
    if acc.get("archivo"):
        nombre, datos, mime = acc["archivo"]
        did = C.upload_file(acc["usuario"], acc["tipo"], nombre, datos, mime)
        if not did:
            return False, t("The new card could not be uploaded: nothing was saved. Try again in a minute.")
        campos.update({"DriveID": did, "File": nombre})
    ok, msg = C.update(acc["id"], campos)
    return ok, (t("Credential renewed until {d}.", d=dmy(acc["fecha"])) if ok else msg)


def _hacer_pendiente(grupo) -> None:
    acc = st.session_state.pop(ACCION, None)
    if not acc:
        return
    try:
        with st.spinner(t("Saving…")):
            ok, msg = _hacer(acc, grupo)
    except Exception as e:
        logger.warning("necesita_ui %s: %r", acc.get("a"), e)
        ok, msg = False, t("That could not be saved. Try again in a minute.")
    if ok and acc.get("marca_k"):
        st.session_state.pop(acc["marca_k"], None)       # v768 · D3: la marca del cobro cambia solo si salió bien
    (flash.exito if ok else flash.error)(str(msg or "") or t("Done."))
    st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Los paneles: un caso por bloque, su texto y su acción
# ─────────────────────────────────────────────────────────────────────────────
def _txt(x) -> str:
    """Texto de la hoja, ESCAPADO (v653). `T.dinero` da «\\$» para el markdown; aquí va «$» como entidad: con dos
    importes en la misma línea, el markdown lo leería como fórmula (v309)."""
    return html.escape(str(x or "").replace("\\$", "$")).replace("$", "&#36;")


def _caso(titulo, sub="") -> None:
    """El caso: su título y una línea gris debajo, en UN bloque (con `st.caption` aparte, el hueco entre los dos era de
    24 px y el título salía más grande que la fila: medido en la maqueta)."""
    st.markdown(f"<div class='opsn-cab'><div class='opsn-caso'>{_txt(titulo)}</div>"
                + (f"<div class='opsn-sub'>{_txt(sub)}</div>" if sub else "") + "</div>", unsafe_allow_html=True)


def _obra_de(pid) -> str:
    from core import operaciones_ui as OU
    from core import projects as P
    return OU.corto(str((P.get_project(pid) or {}).get("Name") or pid))


def _p_alarmas(c, grupo, k, **_):
    from core import admin_digest as AD
    from core import alerts as AL
    _de = AD.nombres_usuarios().get(str(c.get("CreatedBy", "")), c.get("CreatedBy", ""))
    _caso(str(c.get("Message", "")), " · ".join(x for x in (_obra_de(c.get("ProjectID", "")), str(_de),
                                                             dmy(c.get("Date", ""))) if x))
    _seg = AL.es_seguridad(c)
    x, y = st.columns([2.3, 1], vertical_alignment="bottom")
    nota = x.text_input(t("What was done") + (" *" if _seg else ""), key=f"{k}_nota",
                        placeholder=t("e.g. door adjusted, checked by Vic"))
    # ⚠️ Sin `disabled` hasta que haya nota: el texto se guarda al salir de la caja, y el clic que la deja caía en un
    # botón todavía apagado (dos clics). Sin nota, `resolve_alert` lo dice (también lo mira para el asistente).
    if y.button(t("Resolve"), key=f"{k}_ok", width="stretch", type="primary",
                help=t("A safety alert needs a note: what was done and who checked it.") if _seg else None):
        _pedir(a="alarma", id=str(c.get("ID", "")), nota=nota)


def _p_pedidos(c, grupo, k, **_):
    from core import operaciones_ui as OU
    _caso(f"{c.get('Description', '') or '—'} — {c.get('Supplier', '')} · {T.dinero(_num(c.get('Amount')), 0)}",
          f"{OU.corto(str(c.get('_obra', '') or c.get('ProjectID', '')))} · "
          + t("due {d} · {n} d late", d=dmy(c.get("ExpectedDate")), n=c.get("dias", "")))
    x, y = st.columns([1.3, 1], vertical_alignment="bottom")
    v = x.number_input(t("Value received"), min_value=0.0, step=10.0, value=float(_num(c.get("Amount"))),
                       key=f"{k}_v")
    if y.button(t("Received"), key=f"{k}_rec", width="stretch", type="primary",
                help=t("The order is marked received and its expense is charged to the project")):
        _pedir(a="recibido", id=str(c.get("ID", "")), valor=v)
    x2, y2 = st.columns([1.3, 1], vertical_alignment="bottom")
    f = x2.date_input(t("Supplier's new date"), value=None, format="DD/MM/YYYY", key=f"{k}_f",
                      min_value=clock.today(grupo))
    if y2.button(t("New date"), key=f"{k}_nf", width="stretch", disabled=f is None):
        _pedir(a="pedido_fecha", id=str(c.get("ID", "")), fecha=f.isoformat())


def _p_paradas(c, grupo, k, eq=None, **_):
    from core import projects_ui as PU
    try:
        _todas = PU._diagnostico(c["ps"])["paradas"]
    except Exception:
        _todas = []
    _pa = (_todas or [{}])[0]
    _hoy = [p for o in (eq or {}).get("obras", []) if o.get("pid") == c["pid"] for p in o.get("gente", [])]
    _desde = _pa.get("desde")
    _quien = (t("On site today: {x}", x=", ".join(str(p) for p in _hoy[:4])) if _hoy
              else t("nobody on the board today"))
    _caso(str(c["sig"].get("actividad", "")),
          f"{c['nombre']} · " + (t("planned from {d}", d=_desde.strftime("%d/%m")) + " · "
                                 if hasattr(_desde, "strftime") else "") + _quien)
    if len(_todas) > 1:                             # v772 · INI-15
        st.caption(t("Also not started: {l}.", l=", ".join(_txt(x["nombre"]) for x in _todas[1:6])
                     + (f" +{len(_todas) - 6}" if len(_todas) > 6 else "")))
    if not _hoy and _rol() == "administrator":      # Planning es de la oficina (el propietario no lo tiene)
        st.button(t("Plan it"), key=f"{k}_plan", width="stretch", on_click=PU._planificar_obra, args=(c["pid"],),
                  help=t("Planning → Assign, with this project"))


def _p_vencidos(c, grupo, k, filas=None, **_):
    f = next((y for y in (filas or []) if y["pid"] == c["id"]), {})
    _prev = f.get("prev")
    _caso(c["nombre"], t("End date {d} · {n} d ago", d=dmy(c["fin"]), n=-int(c["dias"]))
          + (" · " + t("{p}% done", p=_pct(f.get("av_x"))) if f else "")
          + (" · " + t("projected {d}", d=_prev.strftime("%d/%m/%Y")) if hasattr(_prev, "strftime") else ""))
    a, b = st.columns([1.3, 1], vertical_alignment="bottom")
    _hoy = clock.today(grupo)
    _def = _prev if (hasattr(_prev, "strftime") and _prev > _hoy) else None
    nf = a.date_input(t("New end date"), value=_def, format="DD/MM/YYYY", key=f"{k}_f", min_value=_hoy)
    if b.button(t("Save"), key=f"{k}_ok", width="stretch", type="primary", disabled=nf is None,
                help=t("It stays in the change log, and the crew is told")):
        _pedir(a="fin", pid=c["id"], fecha=nf.isoformat())


def _p_near_miss(c, grupo, k, abiertas=(), **_):
    from core import admin_digest as AD
    from core import prestart_ui as PSU
    from core import operaciones_ui as OU
    _de = AD.nombres_usuarios().get(str(c.get("autor", "")), c.get("autor", ""))
    _caso(str(c.get("desc", "")) or t("(no description)"),
          " · ".join(x for x in (OU.corto(str(c.get("proyecto", ""))), str(_de), dmy(c.get("fecha", ""))) if x))
    _pdf = bool(str(c.get("drive_id") or "").strip())
    _al = bool(c.get("alarma")) and "alarmas" in abiertas
    cols = iter(st.columns(2) if (_pdf and _al) else [st.container()] if (_pdf or _al) else [])
    if _pdf:
        with next(cols):
            PSU._boton_pdf({"drive_id": c.get("drive_id"), "archivo": c.get("archivo"), "id": c.get("ps")},
                           f"{k}_pdf", t(":material/download: Pre-Start PDF"))
    # su alarma está en la fila de las alarmas: se abre ESA (D1: el near miss sale de aquí cuando se resuelve)
    if _al and next(cols).button(t("Resolve its alarm"), key=f"{k}_al", width="stretch", type="primary"):
        st.session_state[ABIERTA] = "alarmas"
        st.rerun()
    st.caption(t("It leaves this list when its alarm is resolved."))


def _p_credenciales(c, grupo, k, **_):
    _caso(f"{c['tipo']} — {c['nombre']}",
          (t("expired {n} d ago", n=-int(c["dias"])) if c["dias"] < 0 else t("expires in {n} d", n=c["dias"]))
          + f" ({dmy(c.get('vencimiento'))})")
    # ⚠️ v757 · D9 del tracker: la tarjeta nueva PRIMERO y FUERA del formulario: la IA lee su caducidad y la pone en
    # «New expiry» (asignada antes de pintarse, trampa 31); la oficina la comprueba y guarda
    arch = st.file_uploader(t("The new card (optional)"), type=["pdf", "png", "jpg", "jpeg"], key=f"{k}_a",
                            help=t("The assistant reads its expiry and puts it below. Check it and save."))
    _leer_renovada(arch, c, grupo, k)
    with st.form(f"{k}_form", enter_to_submit=False, border=False):
        nf = st.date_input(t("New expiry"), value=None, format="DD/MM/YYYY", key=f"{k}_f",
                           min_value=clock.today(grupo))
        if st.form_submit_button(t("Save the renewed one"), type="primary", key=f"{k}_ok"):
            if nf is None:
                flash.error(t("Set the new expiry date."))
                st.rerun()
            _pedir(a="renovar", id=str(c.get("id", "")), usuario=c["usuario"], tipo=c["tipo"], fecha=nf.isoformat(),
                   archivo=(arch.name, arch.getvalue(), arch.type or "application/octet-stream") if arch else None)


def _leer_renovada(arch, c, grupo, k) -> None:
    """v757 · D9: lo leído de la tarjeta nueva. Su caducidad va a «New expiry» UNA vez, si es posterior a hoy (una
    anterior no es una renovación: se dice); y se avisa si la tarjeta parece de OTRO tipo o de otra persona."""
    from core import auth_ui as AUI
    _l, _m, nueva = AUI.lectura_tarjeta(arch, f"_crlec_{k}", grupo)
    if arch is None:
        return
    if not _l:
        AUI.aviso_sin_lectura(_m)
        return
    _v = _l.get("vencimiento")
    _hoy = clock.today(grupo)
    if _v and _v > _hoy:
        if nueva:
            st.session_state[f"{k}_f"] = _v
        st.info(t(":material/auto_awesome: **Read from the card:** expires {d}. Check it and save.", d=dmy(_v.isoformat())))
    elif _v:
        st.warning(t(":material/event_busy: The card says it expires on {d}: that is not a renewal. Check the file.",
                     d=dmy(_v.isoformat())))
    else:
        st.caption(t(":material/edit: No expiry could be read on the card: set it by hand."))
    if _l.get("tipo") and str(c.get("tipo", "")) and _l["tipo"] != str(c.get("tipo", "")) \
            and not (_l["tipo"] == "Other" and _l.get("tipo_otro")):
        st.warning(t(":material/warning: This card looks like a **{x}**, not a {y}.", x=_l["tipo"], y=c.get("tipo", "")))
    AUI.aviso_titular(str(_l.get("titular") or ""), str(c.get("nombre", "")))


def _p_ausencias(c, grupo, k, **_):
    from core import ausencias as AU
    _caso(f"{c.get('Name') or c.get('User', '')} · {AU.nombre_tipo(c.get('Type', ''))}",
          f"{dmy(c.get('From'))} → {dmy(c.get('To'))} · " + t("{n} day(s)", n=len(AU.dias_de(c)))
          + (f" · {c.get('Reason')}" if str(c.get("Reason", "")).strip() else ""))
    nota = st.text_input(t("Note (optional)"), key=f"{k}_n", label_visibility="collapsed",
                         placeholder=t("Note for them (optional)"))
    _aid = str(c.get("ID", ""))
    # ⚠️ v744 · B7: rechazar, con la misma pregunta que en Absences (avisa a la persona al instante)
    if st.session_state.get("_nec_rechazar") != _aid:
        a, b = st.columns(2)
        if a.button(t("Approve"), key=f"{k}_si", width="stretch", type="primary"):
            _pedir(a="ausencia", id=_aid, aprobar=True, nota=nota)
        if b.button(t("Reject"), key=f"{k}_no", width="stretch"):
            st.session_state["_nec_rechazar"] = _aid
            st.rerun()
        return
    from core import ausencias_ui as AUI
    st.warning(AUI.pregunta_rechazo(c, nota))
    a, b = st.columns(2)
    if a.button(t("Yes, reject"), key=f"{k}_nook", width="stretch", type="primary"):
        st.session_state.pop("_nec_rechazar", None)
        _pedir(a="ausencia", id=_aid, aprobar=False, nota=nota)
    if b.button(t("Back"), key=f"{k}_noatras", width="stretch"):
        st.session_state.pop("_nec_rechazar", None)
        st.rerun()


def _p_correcciones(c, grupo, k, **_):
    from core import correcciones as CO
    from core import correcciones_ui as CUI
    _antes = CUI._hhmm(c.get("OldValue")) if str(c.get("OldValue", "")).strip() else t("(open)")
    _qd = (t("clock in") if str(c.get("Field", "")) == CO.CAMPO_IN else t("clock out"), CUI._dia(c),
           str(c.get("Project", "")).strip())
    _dif = CUI._dif_horas(c)
    _caso(f"{c.get('Name') or c.get('User', '')} · " + " · ".join(x for x in _qd if x),
          t("Was {a} → now {b}", a=_antes, b=CUI._hhmm(c.get("NewValue")))
          + (f" · {_dif}" if _dif and _dif != "—" else "")
          + (" · " + t("Reason: {x}", x=str(c.get("Reason", ""))) if str(c.get("Reason", "")).strip() else ""))
    _nom = CO.nomina_de(c, grupo)
    if _nom:
        st.caption(":orange[" + t("That day was already paid in {x}: check whether it needs regularising.", x=_nom) + "]")
    _todas = CO.list_group(grupo)
    # como la tarjeta de Time fixes: el botón que no vale ni se ofrece; su razón, en una línea
    _no_a, _no_r = CUI.no_se_puede(c, "aprobar", _todas), CUI.no_se_puede(c, "revertir", _todas)
    _bot = [(t("Approve"), "si", "aprobar", "primary", None)] if not _no_a else []
    if not _no_r:
        _bot.append((t("Revert"), "no", "revertir", "secondary",
                     t("The time goes back to {a} and they are told.", a=_antes)))
    for col, (lbl, kk, acc, tipo, ayuda) in zip(st.columns(2) if _bot else [], _bot):
        if col.button(lbl, key=f"{k}_{kk}", width="stretch", type=tipo, help=ayuda):
            _pedir(a="correccion", id=str(c.get("ID", "")), accion=acc)
    if _no_a:
        st.caption(_no_a)


def _p_partes(c, grupo, k, **_):
    from core import daily_log as DL
    from core import daily_log_ui as DLU
    r = next((p for p in DL.partes(c["id"]) if str(p.get("ID", "")) == str(c["log"])), None)
    _caso(str(c["nombre"]), t("{a} · day {d} · waiting {n} d", a=c["autor"], d=dmy(c.get("desde")), n=c["dias"]))
    if r is None:
        st.caption(t("It is no longer waiting."))
        return
    with st.container(key=f"{k}_log"):
        DLU._propuestas(r, c["id"], grupo, _yo(), k, oficina=True)


def _tarde(fecha, grupo) -> str:
    from core.num import parse_date
    _f = parse_date(fecha)
    _n = (clock.today(grupo) - _f).days if _f else 0
    return (" · " + t("{n} d overdue", n=_n)) if _n > 0 else ""


def _p_facturas(c, grupo, k, **_):
    _caso(t("No. {n} · {c}", n=c.get("Number", ""), c=c.get("ClientName", "")),
          t("{m} outstanding · due {d}", m=T.dinero(c["_debe"]), d=dmy(c.get("ExpiryDate", "")))
          + _tarde(c.get("ExpiryDate"), grupo))
    with st.form(f"{k}_form", enter_to_submit=False, border=False):
        a, b = st.columns(2)
        # v771 · la clave lleva la deuda: si otra persona cobra una parte, la caja nace con lo que queda
        m = a.number_input(t("Amount ($)"), min_value=0.0, max_value=float(round(c["_debe"], 2)),
                           value=float(round(c["_debe"], 2)), step=50.0, key=f"{k}_m{round(c['_debe'] * 100)}")
        fe = b.date_input(t("Payment date"), value=clock.today(grupo), format="DD/MM/YYYY", key=f"{k}_f")
        if st.form_submit_button(t(":material/check: Record payment"), type="primary", key=f"{k}_ok"):
            # v768 · D3 (Codex ABL03): la marca de ESTE cobro; un reintento tras un error lleva la misma
            from core import invoices as _I
            _mk = f"_cobro_marca_{k}"
            _pedir(a="cobro", id=str(c.get("ID", "")), monto=m, fecha=fe.isoformat(),
                   marca=st.session_state.setdefault(_mk, _I.marca_cobro()), marca_k=_mk)


def _p_sin_asignar(c, grupo, k, **_):
    from core import projects as P
    from core import projects_ui as PU
    prj = P.get_project(c["id"]) or {}
    _caso(c["nombre"], " · ".join(y for y in (dmy(prj.get("StartDate")), dmy(prj.get("EndDateEst"))) if y))
    staff = PU._field_users(grupo)
    _nom_us = PU._etq_us(staff)
    q1, q2 = st.columns([3, 1], vertical_alignment="bottom")
    sel = q1.multiselect(t("Who"), staff, format_func=lambda u: _nom_us.get(u, u), key=f"{k}_q",
                         placeholder=t("Choose field staff"), label_visibility="collapsed")
    if q2.button(t("Assign {n}", n=len(sel)) if sel else t("Assign"), key=f"{k}_ok", type="primary",
                 width="stretch", disabled=not sel, help=t("They are told, and their board is filled from today")):
        _pedir(a="asignar", pid=c["id"], usuarios=list(sel))
    if sel:
        # los MISMOS avisos que la ficha (ausencias, certificados, otras obras, contacto): informan, no bloquean
        _req = [y.strip() for y in str(prj.get("RequiredCerts", "")).split(";") if y.strip()]
        PU._avisar_asignados(sel, grupo, exclude_pid=c["id"], certs_req=_req,
                             fechas=(prj.get("StartDate"), prj.get("EndDateEst")))


def _p_jobs_hechos(c, grupo, k, **_):
    from core import finance as F
    from core import jobs as J
    from core import operaciones_ui as OU
    jid = str(c.get("ID", ""))
    _aisl = J.es_aislado(c)
    _pr = F.precio_trabajo(c) if _aisl else 0.0
    _caso(str(c.get("Name", "")), " · ".join(x for x in (jid, t("done, waiting for the office"),
                                                         T.dinero_justo(_pr) if _pr > 0 else "") if x))
    a, b = st.columns(2)
    if _aisl and _pr > 0:
        if a.button(t("Close and invoice {x}", x=T.dinero_justo(_pr)), key=f"{k}_cyf", width="stretch", type="primary",
                    help=t("Closes the job and opens the new invoice with its client, its line and its price.")):
            _pedir(a="cerrar_facturar", id=jid)
        if b.button(t("Close"), key=f"{k}_ok", width="stretch",
                    help=t("Without invoicing now: it stays in Finance → Summary as «done and not invoiced».")):
            _pedir(a="cerrar_job", id=jid)
        return
    if a.button(t("Close"), key=f"{k}_ok", width="stretch", type="primary"):
        _pedir(a="cerrar_job", id=jid)
    if b.button(t("Open"), key=f"{k}_ver", width="stretch"):
        OU._ir("proyectos", "🧰 Trabajos", _job_open=jid)
    if _aisl and not J.sin_cargo(c):
        st.caption(t("It has no price yet: set it in the job to invoice it."))


def _p_jobs_programar(c, grupo, k, **_):
    from core import jobs as J
    from core import projects_ui as PU
    jid = str(c.get("ID", ""))
    _caso(str(c.get("Name", "")), " · ".join(x for x in (jid, str(c.get("JobType", "") or c.get("Type", "")),
                                                         str(c.get("Client", ""))) if x))
    staff = PU._field_users(grupo)
    staff = staff + [u for u in J.cuadrilla(c) if u not in staff]
    _nom_us = PU._etq_us(staff)
    a, b = st.columns(2)
    d0 = a.date_input(t("Day"), value=None, format="DD/MM/YYYY", key=f"{k}_d", min_value=clock.today(grupo))
    crew = b.multiselect(t("Crew"), staff, default=[u for u in J.cuadrilla(c) if u in staff], key=f"{k}_c",
                         format_func=lambda u: _nom_us.get(u, u), placeholder=t("Who goes"))
    if crew and d0 is not None:
        _certs = [x for x in str(c.get("RequiredCerts", "")).split(";") if x.strip()]
        PU._avisar_asignados(crew, grupo, exclude_pid=jid, certs_req=_certs, fechas=(d0, d0))
    h1, h2 = J.franja(c)
    if st.button(t("Schedule"), key=f"{k}_ok", type="primary", disabled=d0 is None or not crew,
                 help=t("It goes on their board that day")):
        _pedir(a="programar", id=jid, desde=d0.isoformat(), hasta="", h1=h1, h2=h2, crew=list(crew))


def _p_whatsapp(c, grupo, k, **_):
    from core import whatsapp_ui as WAU
    # sin obra, la tarjeta lleva DENTRO el selector (como en «No job yet», v723): si no, solo se podría descartar
    WAU.tarjeta(c, grupo, k, obras=None if c.get("ProjectID") else WAU._obras(grupo))


def _p_preguntas(c, grupo, k, **_):
    from core import whatsapp_ui as WAU
    st.caption(t("{h} h with no answer from the crew. It is answered in WhatsApp, and it leaves this list on its own "
                 "when someone replies there.", h=c.get("horas", "")))
    WAU.tarjeta(c, grupo, k)


def _p_tareas(c, grupo, k, **_):
    """v747 · D1 · Una tarea «For Office»: su texto, la obra, para cuándo (y los días de retraso) y quién la apuntó."""
    from core import admin_digest
    from core import tareas as TA
    pid = str(c.get("ProjectID", ""))
    _sub = [_obra_de(pid)]
    d = TA.vence_de(c)
    if d:
        _n = TA.dias_tarde(c, clock.today(grupo))
        _sub.append(t("by {d}", d=dmy(d.isoformat())) + (" · " + t("{n} d late", n=_n) if _n else ""))
    _q = str(c.get("CreatedBy", ""))
    _sub.append(t("added by {q}", q=admin_digest.nombres_usuarios().get(_q, _q)))
    _caso(c.get("Text", ""), " · ".join(_sub))
    if st.button(t(":material/check: Done"), key=f"{k}_ok", type="primary",
                 help=t("Ticks it off in the project's To-do. Nobody is notified.")):
        _pedir(a="tarea", id=str(c.get("ID", "")), pid=pid)


PANELES = {"alarmas": _p_alarmas, "pedidos": _p_pedidos, "paradas": _p_paradas, "vencidos": _p_vencidos,
           "near_miss": _p_near_miss, "credenciales": _p_credenciales, "ausencias": _p_ausencias,
           "vencen_pronto": _p_credenciales,          # v756 · el nivel bajo, el mismo «Renew»
           "correcciones": _p_correcciones, "partes": _p_partes, "facturas": _p_facturas,
           "sin_asignar": _p_sin_asignar, "jobs_hechos": _p_jobs_hechos, "jobs_programar": _p_jobs_programar,
           "whatsapp": _p_whatsapp, "preguntas": _p_preguntas, "tareas": _p_tareas}

# v734 · Las filas con campos se APILAN cuando el panel es estrecho. El cuadro va dentro de las columnas del Home y
# Streamlit no apila columnas anidadas: medido en producción, el contenido del panel mide 292 px a 375 (móvil), 295 a
# 1024, 194 a 768 (tableta) y 395 a 1280, y en los tres primeros la fecha de «Renew» quedaba en 123 px («dd/mm/yyy»),
# la nota de la alarma cortada y, en la tableta, la fecha en 81 px. Por el ancho del PANEL (`@container`), no de la
# pantalla: a 1024 pasa lo mismo que en el móvil. Dos escalones, por la proporción de cada fila:
# - bajo `_APILA_PX`, las filas cuyo campo va en la parte estrecha (`_APILA_SLUGS`: la nota de 2,3:1, la fecha de
#   1:1,3 con la tarjeta al lado, el selector de 3:1 y el de 1:1 que lleva nombres);
# - bajo `_APILA_TODO_PX` (la tableta), toda fila con un campo. Facturas (1:1) y fecha + botón (1,3:1) caben a 292.
# Una fila de solo botones (paginador, Approve/Reject) sigue en línea. Las casillas no cuentan como campo.
_APILA_PX = 360
_APILA_TODO_PX = 270
_APILA_SLUGS = ("alarmas", "credenciales", "vencen_pronto", "sin_asignar", "jobs_programar")
_COL_ENTERA = "{flex:1 1 100%!important;width:100%!important;min-width:100%!important}"
_FILA = '.st-key-opsn_panel [data-testid="stHorizontalBlock"]'
_CON_CAMPO = ':has(input:not([type="checkbox"]):not([type="radio"]))'
# v735 · El verbo de cada fila cerrada (118 px con su icono) pasa a 86 px sin icono por el ancho del CUADRO, no de la
# pantalla (era `@media (max-width:640px)`): medido en producción, el contenido del cuadro mide 427 px a 1280, 327 a
# 1024, 323 a 375 y 227 a 768, y en la tableta el verbo (118) era más ancho que su texto (100 px): filas de 2-3 líneas.
# Bajo `_VERBO_ESTRECHO_PX`, el verbo estrecho: en el móvil, como antes; a 1024 y a 768, también.
_VERBO_ESTRECHO_PX = 360

# Sin comentarios DENTRO del CSS: las redes de idioma (verif_v448/v449) los leen como texto de pantalla.
_CSS = f"""<style>
.st-key-opsn_panel{{background:{T.FONDO_SUAVE};border-radius:10px;container:opsn/inline-size}}
@container opsn (max-width:{_APILA_PX}px){{
 {",".join(_FILA + ':has([class*="st-key-opsn_' + s + '_"])' for s in _APILA_SLUGS)}{{flex-wrap:wrap!important}}
 {",".join(_FILA + ':has([class*="st-key-opsn_' + s + '_"]) > [data-testid="stColumn"]' for s in _APILA_SLUGS)}{_COL_ENTERA}
}}
@container opsn (max-width:{_APILA_TODO_PX}px){{
 {_FILA}{_CON_CAMPO}{{flex-wrap:wrap!important}}
 {_FILA}{_CON_CAMPO} > [data-testid="stColumn"]{_COL_ENTERA}
}}
[class*="st-key-opsn_pg_"] button [role="img"]{{font-size:{T.FS_H3}px!important;line-height:1!important;vertical-align:middle!important}}
.opsn-cab{{padding-bottom:8px}}
.opsn-caso{{font-weight:700;font-size:{T.FS_BASE}px;line-height:1.3;color:{T.TXT}}}
.opsn-sub{{color:{T.GRIS_TXT};font-size:{T.FS_MD}px;line-height:1.35;margin-top:2px}}
.opsn-pag{{text-align:center;font-size:{T.FS_MD}px;color:{T.GRIS_TXT};padding-bottom:1rem}}
.st-key-opsn_panel hr{{margin:6px 0!important}}
[class*="st-key-opsn_fila_"] [data-testid="stHorizontalBlock"]{{border-bottom:1px solid {T.PISTA};padding:2px 0}}
[class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{{flex:0 0 118px!important}}
.st-key-ops_necesita{{container:opsbox/inline-size}}
@container opsbox (max-width:{_VERBO_ESTRECHO_PX}px){{
 [class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{{flex:0 0 86px!important}}
 [class*="st-key-opsn_v_"] button span:has(> [data-testid="stIconMaterial"]){{display:none!important}}
 [class*="st-key-opsn_v_"] button{{padding-left:6px!important;padding-right:6px!important}}
}}
</style>"""


def _paginador(s, n) -> int:
    """‹ i of n ›: el caso que se ve de una fila de uno en uno."""
    from core import operaciones_ui as OU
    _i = max(0, min(int(st.session_state.get(f"_opsn_pag_{s}", 0) or 0), n - 1))
    if n > 1:
        p1, p2, p3 = st.columns([1, 2, 1], vertical_alignment="center")
        # v734 · el icono, no «‹»/«›»: el carácter salía a 14 px en un botón de 68 (medido en producción a 375 px)
        if p1.button(":material/chevron_left:", key=f"opsn_pg_a_{s}", width="stretch", disabled=_i == 0,
                     help=t("Previous")):
            st.session_state[f"_opsn_pag_{s}"] = _i - 1
            st.rerun()
        p2.markdown(f"<div class='opsn-pag'>{OU._esc(t('{i} of {n}', i=_i + 1, n=n))}</div>", unsafe_allow_html=True)
        if p3.button(":material/chevron_right:", key=f"opsn_pg_b_{s}", width="stretch", disabled=_i >= n - 1,
                     help=t("Next")):
            st.session_state[f"_opsn_pag_{s}"] = _i + 1
            st.rerun()
    return _i


_ID_CASO = ("ID", "ItemID", "log", "ps", "id", "pid")        # de lo más suyo a lo más general: un parte antes que su obra


def claves_de(slug, casos) -> list:
    """La clave de cada caso, por SU ID (v771 · INI-01). ⚠️ Era su puesto en la lista: al resolver el primero, el segundo subía a
    su sitio con la nota ya escrita y otro toque lo resolvía también; y si otra persona cobraba la 0021 mientras tanto, «Record
    payment» se apuntaba en la 0022 de otro cliente."""
    out, veces = [], {}
    for c in casos:
        _id = next((str(c.get(x)) for x in _ID_CASO if str(c.get(x) or "").strip()), "") or edicion.huella(sorted(
            (str(a), str(b)) for a, b in c.items() if isinstance(b, (str, int, float))))
        k = edicion.clave("opsn", slug, _id)
        veces[k] = veces.get(k, 0) + 1
        out.append(k if veces[k] == 1 else f"{k}_{veces[k]}")
    return out


def _panel(x, grupo, filas, eq, abiertas) -> None:
    """La fila desplegada: sus casos con su acción y, abajo, «Open … ›» a su pantalla."""
    s = x["slug"]
    casos = casos_de(x)
    with st.container(border=True, key="opsn_panel"):
        if not casos:
            st.caption(t("Nothing left here: it is being updated."))
        _i = _paginador(s, len(casos)) if (s in DE_UNO_EN_UNO and casos) else 0
        _cl = claves_de(s, casos)
        _ver = [(_cl[_i], casos[_i])] if (s in DE_UNO_EN_UNO and casos) else list(zip(_cl, casos[:MAX_CASOS]))
        for j, (k, c) in enumerate(_ver):
            if j:
                st.divider()
            try:
                PANELES[s](c, grupo, k, eq=eq, filas=filas, abiertas=abiertas)
            except Exception as e:
                logger.warning("necesita_ui: el panel %s: %r", s, e)
                st.caption(t("This one can only be sorted out on its screen."))
        # el enlace: de uno en uno, el del caso que se ve; con uno, el suyo; con varios, el de todos (el de antes)
        _uno, _varios = x["abrir"]
        _irs = x.get("irs") or []
        if s in DE_UNO_EN_UNO and _i < len(_irs):
            _txt_ir, _ir = _uno, _irs[_i]
        elif len(_irs) == 1:
            _txt_ir, _ir = _uno, _irs[0]
        else:
            _txt_ir, _ir = _varios, x["ir"]
        _mas = 0 if s in DE_UNO_EN_UNO else len(casos) - MAX_CASOS
        if st.button((t("{n} more — {x}", n=_mas, x=_txt_ir) if _mas > 0 else _txt_ir) + " ›", key=f"opsn_ir_{s}",
                     type="tertiary"):
            _ir()


def render(grupo, filas, d, eq=None) -> None:
    from core import operaciones_ui as OU
    _hacer_pendiente(grupo)
    items, limpio, sin_ver = OU.revisar(grupo, filas, d)
    slugs = [x["slug"] for x in items]
    abierta = st.session_state.get(ABIERTA)
    if abierta not in slugs:
        abierta = None
    todas = st.session_state.get("_ops_todas", False)
    vis = items if todas else items[:OU.FILAS_ACCIONES]
    if abierta and abierta not in {x["slug"] for x in vis}:
        vis = items                        # la abierta siempre se ve
    with st.container(key="ops_necesita"):
        # el estilo DENTRO de la caja: fuera, su contenedor de markdown la bajaba 10 px respecto de Projects
        st.markdown(_CSS + "<style>" + "".join(
            f".st-key-opsn_v_{x['slug']} button{{background:{OU._TONOS[x['tono']][0]}!important;"
            f"color:{OU._TONOS[x['tono']][1]}!important;border-color:{OU._TONOS[x['tono']][0]}!important}}"
            for x in vis) + "</style>", unsafe_allow_html=True)
        _r = sum(1 for x in items if x["tono"] == "rojo")
        OU._titulo(t("Needs you today"), t("{r} urgent · {n} in all", r=_r, n=len(items)) if items else "")
        if sin_ver:                    # v769 · INI-07: lo que no se pudo mirar se dice; no cuenta como «todo bien»
            st.caption(t(":material/sync_problem: Could not check: {l}. Try again in a minute.", l=" · ".join(sin_ver)))
        if not items:
            if not sin_ver:
                st.success(t(":material/check_circle: Nothing needs you right now."))
            elif limpio:
                st.markdown(f"<div class='ops-ok'>✓ {OU._esc(t('All clear'))}: {OU._esc(' · '.join(limpio))}</div>",
                            unsafe_allow_html=True)
            return
        for x in vis:
            s = x["slug"]
            es = (s == abierta)
            with st.container(key=f"opsn_fila_{s}"):
                a, b = st.columns([4.2, 1], vertical_alignment="center")
            if a.button(f"{x['icono']} **{x['frase']}**\n\n{x['detalle']}", key=f"opsn_t_{s}", type="tertiary",
                        width="stretch", help=t("Hide") if es else t("Sort it out here")):
                st.session_state[ABIERTA] = None if es else s
                st.rerun()
            if b.button(t("Hide") if es else x["verbo"], key=f"opsn_v_{s}", width="stretch",
                        icon=":material/expand_less:" if es else ":material/expand_more:"):
                st.session_state[ABIERTA] = None if es else s
                st.rerun()
            if es:
                _panel(x, grupo, filas, eq, slugs)
        if len(items) > OU.FILAS_ACCIONES:
            if st.button(t("Show fewer") if todas else t("Show all {n}", n=len(items)), key="ops_todas_btn",
                         type="tertiary"):
                st.session_state["_ops_todas"] = not todas
                st.rerun()
        if limpio:
            st.markdown(f"<div class='ops-ok'>✓ {OU._esc(t('All clear'))}: {OU._esc(' · '.join(limpio))}</div>",
                        unsafe_allow_html=True)
