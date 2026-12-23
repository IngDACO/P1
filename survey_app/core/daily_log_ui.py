# -*- coding: utf-8 -*-
"""El parte diario en pantalla: escribirlo (campo) y leerlo (admin) — v516.

⚠️ Esto se escribe en un MÓVIL, de pie, al final de la jornada. Lo que decide si se usa
o no es cuántos toques hay entre abrir la obra y haber guardado. Así que: una caja de
texto y un botón. Sin fecha que elegir (es hoy), sin categoría, sin adjuntos.

⚠️ La fecha se puede cambiar, pero está ESCONDIDA detrás de un desplegable cerrado. El
caso normal —escribo hoy lo de hoy— no paga el precio de un widget más, y el caso raro
—ayer no hubo cobertura— sigue siendo posible. Poner el selector siempre visible habría
invitado a tocarlo, y un parte con fecha equivocada es peor que uno sin fecha.
"""
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

from core import clock, daily_log as DL, edicion, flash, theme
from core.i18n import t
from core.maps import literal_md

logger = logging.getLogger(__name__)


def _nombre(login) -> str:
    """El NOMBRE de una persona para mostrar (v559): salía el login («campo000»). El login
    sigue siendo la identidad para todo lo demás. Sin nombre, el login."""
    _u = str(login or "")
    try:
        from core import auth
        return auth.etiqueta_usuarios(auth.list_users()).get(_u, _u)
    except Exception:
        return _u


def _dmy(iso) -> str:
    """«2026-09-26» → «26/09/2026» (v559: los partes enseñaban la fecha en ISO)."""
    s = str(iso or "")
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[:4]}"
    return s


def _cuantos(n, d) -> str:
    """«1 log · 1 day covered» / «3 logs · 2 days covered» (v559: salía «1 logs»)."""
    _a = t("1 log") if n == 1 else t("{n} logs", n=n)
    _b = t("1 day covered") if d == 1 else t("{d} days covered", d=d)
    return f"{_a} · {_b}"


def _linea(r, puede_borrar, key_prefix, extra=None) -> None:
    """Un parte ya guardado: quién, cuándo y qué escribió. `extra` (v523) pinta debajo lo
    que la app leyó en él, antes del separador."""
    _autor = str(r.get("Author", "") or "—")
    _dia = str(r.get("Date", "") or "")
    _creado = str(r.get("Created", "") or "")
    # ⚠️ La hora solo se enseña si NO coincide con el día: «23/09 · 18:40» informa, pero
    # repetir la fecha dos veces en una línea de móvil solo gasta ancho.
    # ⚠️ Recortada a `hh:mm`: `Created` guarda SEGUNDOS para poder ordenar dos partes del
    # mismo minuto (ver `daily_log.partes`), pero a quien lee no le dicen nada.
    # ⚠️ v526 · Y cuando el parte es de OTRO día, la fecha de escritura va entera pero
    # sin segundos: salía «2026-09-29 16:35:28» (visto en producción).
    # ⚠️ v559 · las fechas en DD/MM/YYYY y el autor por su NOMBRE (salía
    # «2026-09-26 · campo000 · 2026-09-29 16:35»).
    _hora = (_creado[11:16] if _creado[:10] == _dia and len(_creado) >= 16
             else (f"{_dmy(_creado[:10])} {_creado[11:16]}".strip() if _creado else ""))
    st.markdown(
        theme.chip(f"{_dmy(_dia)} · {_nombre(_autor) if _autor != '—' else _autor}"
                   + (f" · {_hora}" if _hora else ""),
                   color=theme.GRIS_TXT),
        unsafe_allow_html=True)
    # ⚠️ v523 · Con sus saltos de línea: en Markdown un salto simple se come y el parte
    # salía en un solo párrafo, y la tarjeta de abajo cita LÍNEAS como prueba — quien
    # confirma tiene que poder encontrar «Installed header» en lo que escribió.
    # ⚠️ v779 · CAM-14: TAL CUAL lo escribió: «Paid $50 for bolts and $20 for clips» salía con un trozo en fórmula, y «# 3 buffers done»
    # como un título enorme. La cita de la tarjeta dejaba de coincidir con lo escrito, que es lo que sirve para confirmar
    st.markdown(literal_md(str(r.get("Text", ""))).replace("\n", "  \n"))
    if puede_borrar:
        # ⚠️ v772 · CAM-07: se pregunta. Un toque sin querer en el móvil borraba doscientas palabras sin vuelta atrás
        _kb = f"_dl_borrar_{key_prefix}"
        if st.session_state.get(_kb) != str(r.get("ID", "")):
            if st.button(t(":material/delete: Delete"), key=f"{key_prefix}_del_{r.get('ID')}", type="tertiary"):
                st.session_state[_kb] = str(r.get("ID", ""))
                st.rerun()
        else:
            with st.container(border=True, key=f"cpx_dl_del_{key_prefix}"):
                st.warning(t(":material/delete: Delete this daily log? It cannot be undone."))
                _b1, _b2 = st.columns(2)
                if _b1.button(t("Yes, delete it"), key=f"{key_prefix}_delsi_{r.get('ID')}", type="primary", width="stretch"):
                    st.session_state.pop(_kb, None)
                    ok, msg = DL.borrar(r.get("ID"), _autor)
                    (flash.exito if ok else flash.error)(msg)
                    st.rerun()
                if _b2.button(t("Keep it"), key=f"{key_prefix}_delno_{r.get('ID')}", width="stretch"):
                    st.session_state.pop(_kb, None)
                    st.rerun()
    if extra is not None:
        # ⚠️ Lo de la app NUNCA tumba el parte: si algo falla leyéndolo, el campo tiene que
        # poder seguir escribiendo y viendo los suyos. Se dice en una línea y se sigue.
        try:
            extra()
        except Exception as e:
            logger.warning("daily_log_ui: propuestas de %s: %s", r.get("ID"), e)
            st.caption(t("The suggestions for this log are unavailable right now ({e}).", e=e))
    st.divider()


# ═════════════════════════════════════════════════════════════════
# v523 · Lo que la app leyó en el parte, para que su AUTOR confirme
# ═════════════════════════════════════════════════════════════════
# ⚠️ La regla del usuario (28/09/2026): «la app no asume nada sin consultar». Por eso:
#   · todo empieza DESMARCADO — la app sugiere, quien escribió el parte decide;
#   · nada se acredita hasta que pulsa «Confirmar»; «Nada que acreditar» lo cierra sin
#     tocar el avance;
#   · con varios ascensores, cada trozo va a la obra que ÉL elija de las suyas; lo que no
#     asigne no se propone en ningún sitio;
#   · «L3» primero se pregunta: ¿ascensor o planta?
_AVISO = {
    "incompleto": ":material/warning: The log says this is not finished yet.",
    "otro_dia": ":material/event: The log says this was done on another day.",
    # v607 · el agente lo leyó como hecho, pero el parte lo lista bajo «Issues/Pending».
    "bajo_pendiente": ":material/pending: Your log lists this under «Issues/Pending». Tick it "
                      "only if it was finished.",
}
# v649 · En la tarjeta de la OFICINA el parte no es suyo: «this log» (visto en producción en v647).
_AVISO_OFICINA = {
    "bajo_pendiente": ":material/pending: This log lists this under «Issues/Pending». Tick it only if it was "
                      "finished.",
}
_OTRA = "__otra__"


def _asignables(usuario, grupo, pid) -> dict:
    """`{pid: etiqueta}` de las obras a las que puede ir un trozo del parte: las SUYAS.
    La del parte, primero. ⚠️ Etiqueta por ID (`etiqueta_proyectos`): dos ascensores de
    la misma torre se llaman igual y por nombre uno se volvería inalcanzable."""
    from core import projects as P
    try:
        proys = P.list_projects_for_field(usuario, grupo)
    except Exception as e:
        logger.warning("daily_log_ui._asignables: %s", e)
        proys = []
    _et = P.etiqueta_proyectos(proys)
    out = {str(pid): _et.get(str(pid), str(pid))}
    for p in proys:
        _i = str(p.get("ID", "") or "")
        if _i and _i not in out:
            out[_i] = _et.get(_i, _i)
    return out


def _version_app() -> str:
    """La versión del CÓDIGO que hizo las propuestas, para el registro de la revisión: el
    vocabulario cambia de una versión a otra, y un acierto medido sin saber con cuál no
    dice nada. Import perezoso (`home_ui` es la shell); si falla, vacío — nunca tumba."""
    try:
        from core import home_ui
        return home_ui._version()
    except Exception:
        return ""


def _prueba(item, oficina=False) -> None:
    """La línea del parte que respalda la propuesta, y sus avisos."""
    _txt = "  ·  ".join("“%s”" % p for p in (item.get("pruebas") or [])[:2])
    _extra = []
    if item.get("aviso") in _AVISO:
        _extra.append(t(((oficina and _AVISO_OFICINA.get(item["aviso"])) or _AVISO[item["aviso"]])))
    if item.get("cuenta") is False:
        _extra.append(t(":material/info: For the record only — it does not change the progress."))
    if _txt or _extra:
        st.caption("  \n".join([x for x in [_txt] + _extra if x]))


def _etq_plantas(x) -> str:
    """v695 · D2 del ciclo 6: lo que se acredita de una actividad por plantas, junto a su casilla."""
    from core import plantas as PL
    _pc = round(100.0 * len(x["todas"]) / x["ns"])
    return t("levels {l} → {a} of {n} levels ({p}%)", l=PL.texto(x["nuevas"]), a=len(x["todas"]), n=x["ns"],
             p=min(100, _pc))


def _plantas_de(p, plan, ns, cred) -> dict:
    """v695 · D2 del ciclo 6 (decisión del usuario): `{(orden, actividad): {"nuevas", "todas", "ns"}}` de las
    actividades que se hacen PLANTA A PLANTA (`stages.por_plantas`) y que el parte nombra con plantas concretas.
    «Installed the landing door panels on levels 5 and 6» (de 8) premarcaba «Install door panels» ENTERA. `todas`
    suma las que ya tenía acreditadas (`Levels`). Sin NS, o sin plantas en el texto, nada: entera, como siempre."""
    from core import plantas as PL
    from core import stages as S
    from core.num import num as _n
    if not ns or ns <= 0:
        return {}
    _por = {i for i, e in enumerate(plan or [], start=1) if S.por_plantas(e.get("pista"), e.get("numero"))}
    if not _por:
        return {}
    _ya = {(int(_n(r.get("StageOrder"))), str(r.get("Activity", ""))): PL.leer(r.get("Levels"))
           for r in cred or [] if 0 < _n(r.get("Pct")) < 100}
    out = {}

    def _mira(orden, act, txt):
        if int(orden) not in _por:
            return
        nv = PL.de_texto(txt, ns)
        if not nv or len(nv) >= ns:
            return
        out[(int(orden), str(act))] = {"nuevas": nv, "todas": sorted(set(nv) | _ya.get((int(orden), str(act)), set())),
                                      "ns": int(ns)}
    for f in p.get("actividades") or []:
        _mira(f["orden"], f["actividad"], " ".join([str(f.get("termino") or "")]
                                                   + [str(y) for y in f.get("pruebas") or []]))
    for q in p.get("preguntas") or []:
        for o in q.get("opciones") or []:
            _mira(o["orden"], o["actividad"], " ".join([str(q.get("termino") or "")]
                                                       + [str(y) for y in q.get("pruebas") or []]))
    return out


def _a_medias(creditos, plantas) -> list:
    """v695 · D2: el crédito de una actividad por plantas es la PARTE hecha (plantas / NS) y lleva sus plantas; con
    todas, entera."""
    out = []
    for c in creditos or []:
        x = (plantas or {}).get((int(c["etapa"]), str(c["actividad"])))
        if x:
            _pc = round(100.0 * len(x["todas"]) / x["ns"], 1)
            c = dict(c, niveles=list(x["todas"]), pct=100.0 if _pc >= 100 else _pc)
        out.append(c)
    return out


def _pintar(p, k, titulo=True, todo=None, oficina=False, plantas=None) -> dict:
    """Las propuestas de UN destino. Devuelve lo MARCADO y, desde v524, lo que se ENSEÑÓ:
    `{"marcadas": [(orden, actividad)], "ofrecidas": [[tipo, orden, actividad, termino]],
    "hechas": [(orden, actividad)]}` — el registro que mide el acierto.
    ⚠️ Se anota AL PINTAR cada casilla, no se deduce después de `p`: lo que se guarda tiene
    que ser exactamente lo que vio quien confirmó, y dos listas armadas por separado
    acabarían diciendo cosas distintas (regla v361).
    `titulo=False` cuando encima ya va «→ obra»: repetir el rótulo en cada trozo es ruido.
    v646 · `todo` = `(parte, obra)`: lo pendiente lleva «Add to To-do» en esa obra; y vuelve también `premarcadas`, lo
    que el agente dejó marcado de antes.
    v649 · `oficina`: la tarjeta de la oficina, que confirma un parte AJENO («this log»)."""
    tick, ofr, hechas, pre = [], [], [], []

    def _ya(o):
        st.markdown(":green[:material/check_circle:] %s · %s"
                    % (o["actividad"], t("already credited")))
        hechas.append((o["orden"], o["actividad"]))

    if p["actividades"]:
        if titulo:
            st.markdown(t("**Activities this log mentions**") if oficina else t("**Activities your log mentions**"))
        _acts = p["actividades"]
        for j, f in enumerate(_acts):
            _et = "#%d · %s" % (f["orden"], f["etapa"])
            if f["hecha"]:
                _ya(f)
            else:
                ofr.append(["a", f["orden"], f["actividad"], f.get("termino", "")])
                # ⚠️ v646 · Marcada de antes lo que el AGENTE leyó como hecho sin ningún aviso (decisión del
                # usuario): el autor la desmarca si no es así, y nada se acredita hasta que confirma. Las dudas y
                # lo de la lista de palabras, sin marcar.
                _seg = f.get("fuente") == "agente" and not f.get("aviso")
                if _seg:
                    pre.append((f["orden"], f["actividad"]))
                _pl = (plantas or {}).get((int(f["orden"]), str(f["actividad"])))     # v695 · D2
                if st.checkbox(f["actividad"] + (("  ·  " + _etq_plantas(_pl)) if _pl else ""), value=_seg,
                               key="%s_a_%d_%s" % (k, f["orden"], f["actividad"]), help=_et):
                    tick.append((f["orden"], f["actividad"]))
            # ⚠️ v608 · Dos casillas seguidas que salen del MISMO trozo («Finished with rails
            # cabin and cw» → rieles de cabina y de contrapeso) repetían la cita debajo de cada
            # una (visto en el ensayo de v607 con los partes reales). Se dice UNA vez, debajo de
            # la última — si el aviso o lo que cuenta cambian, cada una lleva la suya.
            _sig = _acts[j + 1] if j + 1 < len(_acts) else None
            if not (_sig and (_sig.get("pruebas") or []) == (f.get("pruebas") or [])
                    and _sig.get("aviso") == f.get("aviso") and _sig.get("cuenta") == f.get("cuenta")):
                _prueba(f, oficina)
    for _ie, e in enumerate(p["etapas"]):
        with st.expander(t(":material/checklist: This log names «{e}» — which of these were finished?", e=e["termino"])
                         if oficina else
                         t(":material/checklist: Your log names «{e}» — which of these did "
                           "you finish?", e=e["termino"]), expanded=True, key="%s_exp_%d" % (k, _ie)):
            _prueba(e, oficina)
            for o in e["opciones"]:
                if o["hecha"]:
                    _ya(o)
                    continue
                ofr.append(["e", o["orden"], o["actividad"], e["termino"]])
                if st.checkbox(o["actividad"],
                               key="%s_e_%d_%s" % (k, o["orden"], o["actividad"])):
                    tick.append((o["orden"], o["actividad"]))
    for q in p["preguntas"]:
        # v649 · UNA opción = el agente duda de que esté entera («the CW buffer» para «buffers (car + CW)»): no es
        # «puede ser varias cosas», es «¿está toda hecha?».
        st.markdown(t("**«{x}» — tick it only if all of it is done.**", x=q["termino"]) if len(q["opciones"]) == 1
                    else t("**«{x}» can mean several things — which one was it?**", x=q["termino"]))
        st.caption(q.get("regla", ""))
        _prueba(q, oficina)
        for o in q["opciones"]:
            if o["hecha"]:
                _ya(o)
                continue
            ofr.append(["q", o["orden"], o["actividad"], q["termino"]])
            _pl = (plantas or {}).get((int(o["orden"]), str(o["actividad"])))     # v695 · D2
            if st.checkbox("%s  ·  #%d %s" % (o["actividad"], o["orden"], o["etapa"])
                           + (("  ·  " + _etq_plantas(_pl)) if _pl else ""),
                           key="%s_q_%s_%d_%s" % (k, q["termino"], o["orden"], o["actividad"])):
                tick.append((o["orden"], o["actividad"]))
    if p["pendientes"]:
        # v646 · con clave: lleva «Add to To-do» dentro (trampa 35, verif_v547)
        with st.expander(t(":material/pending: Pending in this log — not credited ({n})", n=len(p["pendientes"]))
                         if oficina else t(":material/pending: Pending in your log — not credited ({n})",
                                           n=len(p["pendientes"])), key="%s_exp_pend" % k):
            for _ip, x in enumerate(p["pendientes"]):
                st.caption("  ·  ".join("“%s”" % literal_md(y) for y in x["pruebas"]) or literal_md(x["termino"]))
                if todo:
                    _boton_tarea(x, todo, "%s_td%d" % (k, _ip))         # v646
    for x in p["retiradas"]:
        st.caption(":material/help: %s  \n%s" % (t(x["motivo"]), "  ·  ".join(
            "“%s”" % literal_md(y) for y in x["pruebas"])))
    if p["fuera"]:
        st.caption(t(":material/block: Mentioned, but not in this project's plan: {x}",
                     x=", ".join(sorted({f["actividad"] for f in p["fuera"]}))))
    _resto_agente(p, todo=todo, k=k)                  # v695 · H12: lo empezado, también al To-do
    # ⚠️ Sin repetidos: la misma actividad puede salir en una etapa Y en una pregunta
    # («Lights»), y marcada en las dos el botón decía «3 marcadas» para 2 créditos.
    return {"marcadas": list(dict.fromkeys(tick)), "ofrecidas": ofr,
            "hechas": list(dict.fromkeys(hechas)), "premarcadas": list(dict.fromkeys(pre))}


# ═════════════════════════════════════════════════════════════════
# v646 · «Add to To-do»: lo PENDIENTE del parte, a la lista de la obra con un toque
# ═════════════════════════════════════════════════════════════════
_TAREA = "_dl_tarea"            # lo que pidió «Add to To-do», atendido arriba (trampa 37)
_COLETILLA = 34                 # lo que se añade detrás: « (from the log of 22/12/2026)», con holgura
_DEL_PARTE = re.compile(r"\s*\([^()]*\d{2}/\d{2}/\d{4}\)\s*$")      # la coletilla, en el idioma en que se guardara


def _tarea_de(x) -> str:
    """El texto de la tarea: las palabras del parte, sin la cabecera «Pending:» delante."""
    tx = str(((x.get("pruebas") or [""])[0]) or x.get("termino") or "").strip()
    tx = re.sub(r"^\s*(?:pendings?|issues?|to ?do)\s*[:\-–]\s*", "", tx, flags=re.I).strip()
    tx = tx[:1].upper() + tx[1:]            # v695 · H16: con mayúscula («we will re-gap…» salía tal cual)
    # ⚠️ v779 · CAM-12: con sitio para « (from the log of …)»: de 172 letras en adelante el tope de la lista la rechazaba SIEMPRE, y la
    # persona no puede acortarla (el botón no deja editar)
    from core import tareas as TA
    _cabe = TA.MAX_TEXTO - _COLETILLA
    return tx if len(tx) <= _cabe else tx[:_cabe - 1].rstrip() + "…"


def _boton_tarea(x, todo, kb) -> None:
    """El botón, o que ya está en la lista (pendiente, con el mismo texto): no se apunta dos veces."""
    lid, pid = todo
    tx = _tarea_de(x)
    if not tx:
        return
    from core import tareas as TA
    # v695 · H16: la tarea guardada lleva detrás la fecha del parte → se compara por el PRINCIPIO
    # v779 · CAM-12: quitada esa fecha, el texto ENTERO: «Bolts» ya constaba si la lista tenía «Bolts for the pit ladder»
    if any(TA.normaliza(_DEL_PARTE.sub("", str(r.get("Text", "")))) == TA.normaliza(tx) for r in TA.pendientes(pid)):
        st.caption(t(":material/check: In the project's To-do."))
        return
    st.button(t(":material/add_task: Add to To-do"), key=kb, type="tertiary", on_click=_pedir_tarea,
              args=(lid, pid, tx))


def _pedir_tarea(lid, pid, texto) -> None:
    st.session_state[_TAREA] = {"lid": str(lid), "pid": str(pid), "texto": str(texto)}


def _apuntar_tarea(grupo, usuario, mias) -> None:
    """Atiende «Add to To-do». ⚠️ Solo en una obra que puede tocar quien pulsa (`mias`), y con él de autor."""
    pet = st.session_state.pop(_TAREA, None)
    if not pet or pet.get("pid") not in mias:
        return
    from core import tareas as TA
    with st.spinner(t("Saving…")):
        # v695 · H16 del ciclo 6: con la fecha del parte detrás: «tomorrow» deja de significar algo al día siguiente
        _dl = next((x for x in DL.partes(pet["pid"]) if str(x.get("ID", "")) == pet.get("lid")), {})
        _tx = pet["texto"] + ((" " + t("(from the log of {d})", d=_dmy(_dl.get("Date")))) if _dl.get("Date") else "")
        ok, r = TA.crear(pet["pid"], grupo, _tx, usuario)
    (flash.exito if ok else flash.error)(t("Added to the project's To-do ({x}).", x=r) if ok else str(r))
    st.rerun()


def _pendientes_a_todo(p, todo, kp) -> None:
    """Lo pendiente de un parte SIN nada que acreditar, cada uno con su «Add to To-do» (con tarjeta va en `_pintar`)."""
    for i, x in enumerate(p.get("pendientes") or []):
        if _tarea_de(x):
            st.caption("“%s”" % literal_md(_tarea_de(x)))
            _boton_tarea(x, todo, "%s_tdn%d" % (kp, i))


def partes_para_la_oficina(grupo) -> list:
    """v646 · Los partes que ya esperan a la oficina y que se PUEDEN confirmar: los de obras con plan. En una sin plan, o
    interna, no hay nada que acreditar, y se quedarían en su bandeja para siempre."""
    _con_plan, out = {}, []
    for r in DL.esperan_a_la_oficina(grupo):
        pid = str(r.get("ProjectID", ""))
        if pid not in _con_plan:
            _con_plan[pid] = bool(_plan_de(pid))
        if _con_plan[pid]:
            out.append(r)
    return out


def _resto_agente(p, todo=None, k="") -> None:
    """v607 · Lo que solo el agente distingue, para que ningún trozo del parte quede sin
    decir qué pasó con él: lo EMPEZADO (no se acredita), los PROBLEMAS y lo que no es avance,
    con su motivo. En las propuestas del vocabulario estas claves no existen: no pinta nada."""
    _emp = p.get("empezadas") or []
    if _emp:
        st.caption(t(":material/pending: Started, not finished — not credited:") + "  \n"
                   + "  \n".join("“%s”" % literal_md(x["texto"]) for x in _emp))
        # v695 · H12 del ciclo 6: lo empezado también puede ir al To-do (lo pendiente sí podía y esto no)
        if todo:
            for _ie, x in enumerate(_emp):
                _boton_tarea({"pruebas": [x.get("texto", "")], "termino": x.get("texto", "")}, todo,
                             "%s_tde%d" % (k, _ie))
    # (Los PROBLEMAS no van aquí desde v608: van una vez por parte, con su «Tell the office»,
    # en `_problemas`.)
    _ap = p.get("aparte") or []
    if _ap:
        # ⚠️ Cerrado: en el corpus real (examen C) es la tercera clase más frecuente —cabeceras
        # del día, «Issues:», «No issues», viajes—, y abierto alargaba cada tarjeta en el móvil.
        # Sigue ahí, con su motivo: nada se ignora, pero no estorba.
        with st.expander(t(":material/info: Not progress on this project ({n})", n=len(_ap))):
            st.caption("  \n".join(
                "“%s”%s" % (literal_md(x["texto"]),
                            (" — %s" % literal_md(x["motivo"])) if x.get("motivo") else "")
                for x in _ap))


# ═════════════════════════════════════════════════════════════════
# v607 · El agente: lee el parte con el contexto de la obra (`parte_agente`)
# ═════════════════════════════════════════════════════════════════
# ⚠️ Regla de siempre: el agente PROPONE, el autor marca. Lo que cambia es QUIÉN lee el
# parte: un modelo con el plan sellado, lo acreditado y el documento del oficio, en vez de
# la lista de palabras. Si no puede (sin clave, error, tarda), la tarjeta sale como antes.
_LECT = "_ag_lecturas"          # {log_id: lectura} leídas en ESTA sesión
_FALLOS = "_ag_fallos"          # {log_id: (instante, motivo)}
_RELEER = "_ag_releer"          # la petición de «leer otra vez» que dejó el botón
# ⚠️ Un parte cuya lectura falló no se reintenta en cada recarga: cada intento puede tardar
# hasta ~40 s (tiempo máximo y un reintento) con la pantalla quieta.
_ESPERA_FALLO = 600

_MOTIVOS = {
    "timeout": "it took too long", "rate_limit": "too many requests right now",
    "connection": "no connection to the assistant", "auth": "the assistant's key was rejected",
    "refusal": "the assistant declined to read it", "json": "its answer could not be read",
    "max_tokens": "its answer was cut short", "max_rondas": "it already read this log {n} times",
}


def _motivo(m) -> str:
    from core import parte_agente as AG
    _m = str(m or "")
    if _m in _MOTIVOS:
        return t(_MOTIVOS[_m], n=AG.MAX_RONDAS)
    return t("an error from the assistant ({m})", m=_m or "?")


def _lectura(r, plan) -> dict:
    """La lectura del agente de este parte para este plan, si ya existe (de esta sesión o de
    la hoja), o `{}`. ⚠️ No llama al modelo: eso solo lo hacen `_leer_pendientes` y
    `_relectura`, arriba, antes de pintar."""
    from core import parte_agente as AG
    lid = str(r.get("ID", "") or "")
    texto = str(r.get("Text", "") or "")
    for reg in ((st.session_state.get(_LECT) or {}).get(lid), AG.de_json(r.get("Reading", ""))):
        if reg and AG.vigente(reg, texto, plan):
            return reg
    return {}


def _fallo(lid) -> str:
    """El motivo si la lectura de este parte falló hace poco, o ""."""
    _f = (st.session_state.get(_FALLOS) or {}).get(str(lid))
    return _f[1] if _f and time.time() - _f[0] < _ESPERA_FALLO else ""


def _apuntar(lecturas, fallos) -> None:
    """Lo leído, a la sesión y a la hoja (`Reading`); lo fallido, a la sesión. ⚠️ Si la hoja
    no lo guarda (cuota), la sesión sí: en esta sesión no se vuelve a pagar."""
    if lecturas:
        st.session_state.setdefault(_LECT, {}).update(lecturas)
        from core import parte_agente as AG
        ok, _n = DL.guardar_lecturas({k: AG.a_json(v) for k, v in lecturas.items()})
        if not ok:
            logger.warning("daily_log_ui: no se guardaron %d lecturas en la hoja", len(lecturas))
    if fallos:
        st.session_state.setdefault(_FALLOS, {}).update(
            {k: (time.time(), m) for k, m in fallos.items()})


def _plan_de(pid) -> list:
    """El plan contra el que se lee: el de la obra, si se puede acreditar contra él."""
    from core import projects as P
    from core import stage_progress as SP
    prj = P.get_project(pid) or {}
    if not SP.plan_de_obra(prj) or SP.version_desfasada(prj):
        return []
    return SP.plan_de_obra(prj)


def _leer_pendientes(pid, usuario, partes, oficina=False) -> None:
    """Lee con el agente los partes PROPIOS sin revisar que aún no tienen lectura.

    ⚠️ El primero SOLO y el resto en paralelo: llamadas simultáneas no comparten la caché del
    prompt (cada una la escribe y la paga, medido: US$0,05 por parte en paralelo frente a
    US$0,0065 leyendo de la caché), y el primero la deja escrita para los demás.
    """
    from core import parte_agente as AG
    from core import stage_progress as SP
    from core.i18n import idioma
    _k = AG.clave_api()
    if not AG.disponible(_k):
        return
    plan = _plan_de(pid)
    if not plan:
        return
    # v646 · `oficina`: los que ya esperan a la oficina. Su autor no abrió la pantalla, y sin lectura saldrían con la
    # lista de palabras.
    _hoy = clock.today()
    falta = [r for r in partes
             if (DL.para_la_oficina(r, _hoy) if oficina
                 else str(r.get("Author", "")) == str(usuario) and not DL.revisado(r))
             and str(r.get("Text", "")).strip() and not _lectura(r, plan)
             and not _fallo(r.get("ID"))]
    if not falta:
        return
    mapa, idi, _mem = SP.acreditado(pid), idioma(), _memoria(falta[0].get("Group"))

    def _uno(r):
        return str(r.get("ID", "")), AG.leer(str(r.get("Text", "")), plan, str(r.get("Date", "")),
                                            mapa, None, None, idi, _k, memoria=_mem)

    with st.spinner(t("The assistant is reading your log…") if len(falta) == 1
                    else t("The assistant is reading your {n} logs…", n=len(falta))):
        res = [_uno(falta[0])]
        if len(falta) > 1:
            with ThreadPoolExecutor(max_workers=4) as ex:
                res += list(ex.map(_uno, falta[1:]))
    _apuntar({lid: reg for lid, (reg, _m) in res if reg},
             {lid: m for lid, (reg, m) in res if not reg})


def _memoria(grupo) -> str:
    """v610 · El bloque CREW MEMORY para el agente (`agente_memoria.para_el_agente`), o "".
    ⚠️ Nunca tumba la lectura: sin memoria el agente lee igual, solo sabe menos."""
    try:
        from core import agente_memoria as MEM
        return MEM.para_el_agente(grupo)
    except Exception as e:
        logger.warning("daily_log_ui._memoria: %s", e)
        return ""


def _aprender(reg, por_destino, grupo, usuario, lid) -> None:
    """v610 · Lo que el autor MARCÓ y lo que dejó sin marcar al confirmar un parte que leyó el
    agente, a la memoria (`agente_memoria.observaciones`). ⚠️ Después de guardar y fuera de
    él: si la memoria falla, el avance del autor ya está hecho (la regla de la auditoría, v342)."""
    if not reg:
        return
    try:
        from core import agente_memoria as MEM
        ok, _n = MEM.aprender(MEM.observaciones(por_destino), grupo, usuario, lid)
        if not ok:
            logger.warning("daily_log_ui._aprender: la memoria no guardó lo de %s", lid)
    except Exception as e:
        logger.warning("daily_log_ui._aprender(%s): %s", lid, e)


def _pedir_relectura(lid, claves) -> None:
    """`on_click` de «Read it again»: solo APUNTA lo que el autor escribió. La lectura —unos
    segundos— se hace arriba, antes de pintar la lista (trampa 37: una acción lenta dentro de
    un bloque con clave deja fantasmas)."""
    resp = []
    for linea, texto, k in claves:
        v = str(st.session_state.get(k, "") or "").strip()
        if v:
            resp.append({"linea": linea, "texto": texto, "respuesta": v[:500]})
    st.session_state[_RELEER] = {"lid": str(lid), "respuestas": resp}


def _relectura(pid, usuario, partes) -> None:
    """Atiende la petición de «Read it again»: una lectura NUEVA con la anterior y TODAS las
    respuestas del autor como datos (`parte_agente.leer`)."""
    pet = st.session_state.pop(_RELEER, None)
    if not pet:
        return
    if not pet.get("respuestas"):
        flash.aviso(t("Write what you meant first, then ask the assistant to read it again."))
        st.rerun()
    from core import parte_agente as AG
    from core import stage_progress as SP
    from core.i18n import idioma
    r = next((x for x in partes if str(x.get("ID", "")) == pet["lid"]), None)
    plan = _plan_de(pid)
    # ⚠️ Solo el AUTOR y solo sin revisar: como confirmar (v523).
    if r is None or str(r.get("Author", "")) != str(usuario) or DL.revisado(r) or not plan:
        return
    previa = _lectura(r, plan)
    if not previa:
        return
    with st.spinner(t("The assistant is reading your log again…")):
        reg, mot = AG.leer(str(r.get("Text", "")), plan, str(r.get("Date", "")),
                           SP.acreditado(pid), previa,
                           list(previa.get("respuestas") or []) + pet["respuestas"], idioma(),
                           memoria=_memoria(r.get("Group")))
    if reg:
        # v608 · Lo ya enviado a la oficina sigue enviado en la lectura nueva.
        reg["avisos"] = list(previa.get("avisos") or [])
        _apuntar({pet["lid"]: reg}, {})
        flash.exito(t("The assistant read your log again with your answers."))
    else:
        # ⚠️ Lo escrito NO se pierde: las cajas llevan la ronda en la clave y la ronda no
        # avanzó, así que siguen con su texto para volver a intentarlo.
        flash.error(t("The assistant could not read it again ({m}). What you wrote is still "
                      "there: try again in a minute.", m=_motivo(mot)))
    st.rerun()


def _hablar(reg, lid, kp) -> None:
    """Lo que el agente no entendió, con una caja para contestar cada cosa, otra para decirle
    lo que se le escapó, y «Read it again». ⚠️ Es la parte de «preguntar» que pidió el
    usuario: antes, lo que la app no reconocía no se enseñaba y parecía ignorado."""
    from core import parte_agente as AG
    _ronda = int(reg.get("rondas", 1) or 1)
    claves = []
    _dudas = AG.sin_entender(reg)
    if _dudas:
        st.markdown(t("**Not understood — tell the assistant what you meant**"))
        for i, f in enumerate(_dudas):
            _k = "%s_ag%d_%d" % (kp, _ronda, i)
            st.text_input("“%s”" % literal_md(f.get("texto", "")), key=_k,
                          placeholder=f.get("pregunta") or t("What did you mean?"))
            claves.append((f.get("linea"), f.get("texto", ""), _k))
    _kg = "%s_ag%d_gen" % (kp, _ronda)
    with st.expander(t("Something missing or wrong? Tell the assistant"), icon=":material/chat:",
                     key="%s_ag_exp%d" % (kp, _ronda)):
        st.text_input(t("What it missed or got wrong"), key=_kg,
                      placeholder=t("e.g. «the motor» was the machine on the bedplate"))
    claves.append((0, "", _kg))
    if _ronda < AG.MAX_RONDAS:
        st.button(t(":material/refresh: Read it again with my answers"), key="%s_ag_releer" % kp,
                  on_click=_pedir_relectura, args=(lid, claves), width="stretch")
    else:
        st.caption(t(":material/info: The assistant has read this log {n} times. Tick what is "
                     "right here, and mark anything else in «Progress».", n=_ronda))


# ═════════════════════════════════════════════════════════════════
# v608 · «Tell the office»: un PROBLEMA del parte, convertido en alarma con un toque
# ═════════════════════════════════════════════════════════════════
# Decisión del usuario (27/10/2026). Lo que el agente marca como problema («Dropsaw was broken»,
# «Missing bolts and clips», «machine room is not ready») se veía en la tarjeta y nadie se
# enteraba. Ahora, junto a cada uno, un botón: el autor ve el texto, lo corrige y lo manda —
# `alerts.report_problem`, el MISMO aviso que «Report a problem» de Avisos (alarma abierta +
# Telegram/correo a los admins del grupo y a los propietarios). ⚠️ Nada es automático.
_AVISAR = "_ag_avisar"          # la petición que dejó «Send to the office»


def _texto_aviso(tx, r) -> str:
    """Lo que recibe la oficina, ANTES de que el autor lo corrija: sus palabras y de qué parte
    salen. Nada redactado por el modelo."""
    return "%s\n\n%s" % (tx, t("(From the daily log of {d}, {i}.)", d=_dmy(r.get("Date")),
                              i=r.get("ID", "")))


def _abrir_aviso(ko, i) -> None:
    st.session_state[ko] = i


def _cerrar_aviso(ko) -> None:
    st.session_state.pop(ko, None)


def _pedir_aviso(lid, texto, kt, ko, alerta="") -> None:
    """`on_click` de «Send to the office»: solo APUNTA. El envío —escribe la alarma y avisa por
    Telegram/correo, segundos— se hace arriba, antes de pintar la lista (trampa 37).
    v694 · `alerta`: añadirlo a ESA alarma abierta en vez de abrir otra (H15 del ciclo 6)."""
    st.session_state[_AVISAR] = {"lid": str(lid), "texto": str(texto), "alerta": str(alerta or ""),
                                 "mensaje": str(st.session_state.get(kt, "") or "").strip()}
    st.session_state.pop(ko, None)


def _avisar(pid, grupo, usuario, partes) -> None:
    """Atiende «Send to the office». Lo enviado queda en la lectura (`avisos`): el trozo deja de
    ofrecer el botón y no se avisa dos veces, tampoco en otra sesión."""
    pet = st.session_state.pop(_AVISAR, None)
    if not pet:
        return
    if not pet.get("mensaje"):
        flash.aviso(t("Write what the office should know first."))
        st.rerun()
    r = next((x for x in partes if str(x.get("ID", "")) == pet["lid"]), None)
    plan = _plan_de(pid)
    # ⚠️ Solo el AUTOR, desde su parte sin revisar (la tarjeta es suya, v523).
    if r is None or str(r.get("Author", "")) != str(usuario) or DL.revisado(r) or not plan:
        return
    reg = _lectura(r, plan)
    if not reg or pet["texto"] in {a.get("texto") for a in reg.get("avisos") or []}:
        return
    from core import alerts
    from core import projects as P
    _prj = P.get_project(pid) or {}
    with st.spinner(t("Sending to the office…")):
        if pet.get("alerta"):
            # v694 · H15: a la alarma de seguridad que la obra ya tenía abierta, con el nombre de quien lo dice
            _quien = str((st.session_state.get("auth") or {}).get("nombre") or usuario)
            ok, res = alerts.ampliar(pet["alerta"], pet["mensaje"][:1000], _quien,
                                     str(_prj.get("Name", "") or pid))
        else:
            ok, res = alerts.report_problem(pid, grupo, pet["mensaje"][:1000], usuario,
                                            str(_prj.get("Name", "") or pid))
    if ok:
        _apuntar({pet["lid"]: dict(reg, avisos=list(reg.get("avisos") or [])
                                   + [{"texto": pet["texto"], "alerta": str(res)}])}, {})
        if pet.get("alerta"):
            flash.exito(t("Added to the office's alert {a}. The administrators get it by Telegram and email.",
                          a=res))
        else:
            flash.exito(t("Sent to the office ({a}). The administrators get it by Telegram and email.",
                          a=res))
    else:
        flash.error(t("Could not send it ({m}). Try again in a minute.", m=res))
    st.rerun()


def _alarma_seguridad_del_dia(r) -> dict:
    """v694 · H15 del ciclo 6: la alarma de SEGURIDAD abierta más reciente de la obra de este parte, del mismo día
    que el parte (la X del false car, un near miss…), o {}."""
    try:
        from core import alerts
        from core.num import parse_date as _pd
        _dia = _pd(r.get("Date"))          # por fecha, no por texto (y nada de «Date[:10]», verif_v604)
        _x = [a for a in alerts.list_alerts(str(r.get("ProjectID", "")), "abierta")
              if alerts.es_seguridad(a) and _dia and _pd(str(a.get("Date", "")).split(" ")[0]) == _dia]
    except Exception as e:
        logger.warning("parte: no se pudieron mirar las alarmas del día: %s", e)
        return {}
    return sorted(_x, key=lambda a: str(a.get("Date", "")))[-1] if _x else {}


def _problemas(reg, r, kp) -> None:
    """Los trozos que el agente marcó como PROBLEMA, UNA vez por parte (no por destino), cada uno
    con «Tell the office»; lo ya enviado, con su alarma."""
    _fr = [f for f in reg.get("fragmentos") or [] if f.get("clase") == "problem"]
    if not _fr:
        return
    _ya = {a.get("texto"): a.get("alerta") for a in reg.get("avisos") or []}
    lid = str(r.get("ID", "") or "")
    _ko = "%s_pb_open" % kp
    st.markdown(t("**:material/report: Something the office should know**"))
    _van = []
    for f in _fr:
        tx = f.get("texto", "")
        # v771 · por lo que dice: releer el parte los cambia de puesto (el número, solo si se repite)
        i = edicion.huella(tx, _van.count(tx))
        _van.append(tx)
        st.caption("“%s”%s" % (literal_md(tx), (" — %s" % literal_md(f["motivo"]))
                                if f.get("motivo") else ""))
        if tx in _ya:
            st.caption(t(":material/check: Sent to the office ({a}).", a=_ya[tx]))
            continue
        if st.session_state.get(_ko) != i:
            st.button(t(":material/campaign: Tell the office"), key="%s_pb%s" % (kp, i),
                      type="tertiary", on_click=_abrir_aviso, args=(_ko, i))
            continue
        _kt = "%s_pb_txt%s" % (kp, i)
        # v694 · H15 del ciclo 6: si la obra ya tiene una alarma de seguridad abierta ese día, se dice, y lo del
        # parte puede ir a ESA alarma en vez de abrir otra por lo mismo (el balanceo del false car salió dos veces)
        _ya_al = _alarma_seguridad_del_dia(r)
        if _ya_al:
            st.info(t(":material/notifications_active: The office already has an open safety alert on this project "
                      "for that day ({a}): «{m}». If it is the same thing, add it there.",
                      a=_ya_al.get("ID", ""), m=literal_md(str(_ya_al.get("Message", "")).split("\n")[0][:160])))
        st.text_area(t("What the office will receive"), value=_texto_aviso(tx, r), key=_kt,
                     height=110)
        if _ya_al:
            st.button(t(":material/add_comment: Add it to {a}", a=_ya_al.get("ID", "")),
                      key="%s_pb_add%s" % (kp, i), type="primary", width="stretch", on_click=_pedir_aviso,
                      args=(lid, tx, _kt, _ko, str(_ya_al.get("ID", ""))))
        c1, c2 = st.columns(2)
        c1.button(t(":material/send: Send as a new alert") if _ya_al else t(":material/send: Send to the office"),
                  key="%s_pb_env%s" % (kp, i),
                  type="secondary" if _ya_al else "primary", width="stretch", on_click=_pedir_aviso,
                  args=(lid, tx, _kt, _ko))
        c2.button(t("Cancel"), key="%s_pb_no%s" % (kp, i), type="tertiary", width="stretch",
                  on_click=_cerrar_aviso, args=(_ko,))


def _sin_enviar(reg) -> list:
    """v695 · H12: los PROBLEMAS que vio el agente y que el autor aún no mandó a la oficina."""
    _ya = {a.get("texto") for a in (reg or {}).get("avisos") or []}
    return [f.get("texto", "") for f in (reg or {}).get("fragmentos") or []
            if f.get("clase") == "problem" and f.get("texto", "") and f.get("texto", "") not in _ya]


def _sin_agente(lid) -> None:
    """Cuando el agente está puesto pero NO pudo leer este parte: dicho, para que la lista de
    palabras no se tome por lo que leyó el agente. Sin agente (sin clave), nada que decir."""
    from core import parte_agente as AG
    _m = _fallo(lid)
    if _m and AG.disponible():
        st.caption(t(":material/info: The assistant could not read this log ({m}), so this comes "
                     "from the app's word list. It will try again in a few minutes.",
                     m=_motivo(_m)))


def _sin_plan(pid) -> str:
    """v586 · Por qué los partes de esta obra NO van a proponer avance: `"sin"`, la versión
    del plan si es de un catálogo anterior, o `""` si sí pueden.

    ⚠️ Hasta v585 la tarjeta se callaba (`return`) y el parte se guardaba sin más: el
    usuario escribió dos partes el 15/10 en obras sin plan y esperó a ver moverse la curva.
    Una localización interna no tiene avance: ahí no se dice nada.
    """
    from core import projects as P
    from core import stage_progress as SP
    prj = P.get_project(pid) or {}
    if P.es_interno(prj):
        return ""
    return SP.version_desfasada(prj) or ("" if SP.plan_de_obra(prj) else "sin")


def _nada_que_confirmar(p, oficina=False) -> None:
    """v586 · Un parte sin nada que CONFIRMAR lo dice: antes no salía nada debajo y no se
    sabía si la app lo había leído. `p` = `parte_propuestas.propuestas`."""
    if p["actividades"] or p["etapas"] or p["preguntas"]:
        st.caption(t(":material/task_alt: Everything this log mentions is already credited."))
        return
    if p["fuera"]:
        st.caption(t(":material/block: Mentioned, but not in this project's plan: {x}",
                     x=", ".join(sorted({f["actividad"] for f in p["fuera"]}))))
    if p["pendientes"]:
        st.caption(t(":material/pending: What this log lists as still to do is not credited ({n}).", n=len(p["pendientes"]))
                   if oficina else t(":material/pending: What your log lists as still to do is not credited ({n}).",
                                     n=len(p["pendientes"])))
    for x in p["retiradas"]:
        st.caption(":material/help: %s" % t(x["motivo"]))
    for x in p["no_avance"]:
        st.caption(":material/info: %s" % t(x["motivo"]))
    _resto_agente(p)
    if not (p["fuera"] or p["pendientes"] or p["retiradas"] or p["no_avance"]
            or p.get("empezadas") or p.get("problemas") or p.get("aparte")):
        st.caption(t(":material/search_off: The app did not recognise any activity of this project "
                     "in this log. If something advanced, mark it in «Progress»."))


def _propuestas(r, pid, grupo, usuario, key_prefix, oficina=False) -> None:
    """La tarjeta de UN parte propio y sin revisar. v646 · `oficina`: la de un parte que ya espera a la oficina, que
    lo confirma en nombre de su autor: con las obras del AUTOR, y `ReviewedBy` = quien confirma. Sin «Tell the
    office» ni «Read it again» (son del autor), y la memoria no aprende de ella."""
    _autor = str(r.get("Author", "") or "")
    _de = _autor if oficina else usuario
    from core import parte_agente as AG
    from core import parte_propuestas as PP
    from core import projects as P
    from core import stage_progress as SP
    from core import vocabulario as V
    lid = str(r.get("ID", "") or "")
    texto = str(r.get("Text", "") or "")
    kp = "%s_pp_%s" % (key_prefix, lid)
    prj = P.get_project(pid) or {}
    # ⚠️ Sin plan sellado (obra anterior a v512) o con el catálogo desfasado no hay contra
    # qué acreditar: no se propone nada que después `acreditar` rechazaría.
    # v586 · Lo DICE una vez, arriba del todo (`_sin_plan`), no debajo de cada parte.
    if not SP.plan_de_obra(prj) or SP.version_desfasada(prj):
        return

    plan0 = SP.plan_de_obra(prj)
    # v607 · Lo que leyó el agente, si lo leyó. Con lectura, TODO lo de abajo (ascensores,
    # reparto, destinos) sale de ella; sin lectura, del vocabulario, como hasta v606.
    reg = _lectura(r, plan0)

    def _props(txt, plan, mapa, lineas=None):
        if reg:
            return AG.propuestas(reg, plan, mapa, texto, lineas)
        return PP.propuestas(txt, plan, mapa)

    def _propone(lineas):
        if reg:
            return AG.propone_algo(reg, plan0, lineas, texto)
        return PP.propone_algo(lineas, plan0)

    asc = V.ascensores(texto)
    # ⚠️ Solo se pregunta por un «L2» si lo que colgaría de él PROPONE algo: preguntar
    # algo cuya respuesta no cambia nada es fricción, y enseña a contestar sin leer.
    dudosos = [d for d in asc["dudosos"] if _propone(PP.lineas_de(texto, d))]
    partir = asc["separar"] or bool(dudosos)
    tambien, asignacion = [], {"": str(pid)}
    ops = _asignables(_de, grupo, pid) if partir else None
    # Vista previa: ¿hay algo que confirmar? Si no, no se pinta tarjeta. ⚠️ Si la nota se
    # va a repartir, sin lo acreditado: lo hecho depende de la obra de DESTINO, y con lo
    # de esta, un ascensor ya terminado aquí escondería el trabajo de otro.
    _prev = _props(texto, plan0, {} if partir else SP.acreditado(pid))
    # ⚠️ v607 · Con algo SIN ENTENDER también hay tarjeta: es donde se le contesta al agente.
    if not _prev["hay_algo"] and not (reg and AG.sin_entender(reg)):
        _nada_que_confirmar(_prev, oficina)      # v586 · antes, nada debajo
        _pendientes_a_todo(_prev, (lid, str(pid)), kp)        # v646
        if oficina:
            # v646 · Sin nada que acreditar, la oficina lo cierra: si no, esperaría en su bandeja para siempre.
            if st.button(t("Nothing to credit"), key="%s_no" % kp, type="tertiary"):
                with st.spinner(t("Saving…")):
                    ok, msg = DL.marcar_revisado(lid, usuario, propuestas=PP.registro({}, nada=True, en_nombre_de=_autor),
                                                 oficina=grupo)
                (flash.exito if ok else flash.error)(msg)
                st.rerun()
        elif reg:
            _problemas(reg, r, kp)
            _hablar(reg, lid, kp)
        else:
            _sin_agente(lid)
        return

    with st.container(border=True):
        if oficina:
            # v646 · La oficina confirma por el autor: se dice de quién es el parte y cuánto lleva esperando.
            st.markdown(t("##### :material/rate_review: {who}'s log, {n} days without review", who=_nombre(_autor),
                          n=DL.dias_sin_revisar(r, clock.today(grupo))))
            st.caption(t("You can confirm it on their behalf: it is recorded with your name. Nothing is credited "
                         "until you confirm."))
        else:
            st.markdown(t("##### :material/auto_awesome: What the assistant read in your log") if reg
                        else t("##### :material/auto_awesome: What the app read in your log"))
        # v646 · Con el agente, lo que tiene claro ya viene marcado: se dice, para que se mire antes de confirmar.
        st.caption(t("The assistant ticked what it is sure of: untick anything that is not right. Nothing is "
                     "credited until you confirm.") if reg
                   else t("Tick only what is true. Nothing is credited until you confirm."))
        if not reg:
            _sin_agente(lid)
        destinos = {str(pid): texto}
        # v524 · Lo que contestó y eligió, para el registro de la revisión.
        respuestas, elegidas = {}, {}
        if ops is not None:
            sin_resp = []
            for d in dudosos:
                _r = st.radio(t("In your log, «{x}» is…", x=d), ["lift", "level"],
                              format_func=lambda o: t("a lift") if o == "lift" else t("a level/floor"),
                              index=None, horizontal=True, key="%s_dud_%s" % (kp, d))
                respuestas[d] = _r
                if _r == "lift":
                    tambien.append(d)
                elif _r is None:
                    sin_resp.append(d)
            if sin_resp:
                # ⚠️ Mientras no conteste, lo que nombra «L2» no se propone en NINGUNA obra:
                # dar por hecho que es un piso también sería decidir por él.
                st.caption(t(":material/help: Until you answer, the lines that mention {x} "
                             "are not proposed anywhere.",
                             x=", ".join("«%s»" % x for x in sin_resp)))
            asc2 = V.ascensores(texto, tambien=tambien)
            # ⚠️ Selector solo para el ascensor cuyas líneas proponen algo: «lift 2 was in
            # use by builders» no necesita obra. Lo que no tiene selector no se asigna, y lo
            # no asignado no se propone — con esas líneas, no había nada que proponer.
            _rel = [a for a in asc2["ascensores"]
                    if _propone(PP.lineas_de(texto, a, tambien))]
            # ⚠️ v525 · Y las líneas que NO nombran ascensor. Con la nota repartida, mandarlas
            # a la obra del parte era decidir por él (la 2B del usuario): «cleaned the pit»
            # puede ser de cualquiera de los dos. Selector propio, sin nada elegido, y solo
            # si PROPONEN algo — se miran juntas y en orden, para que una cabecera
            # «Pendings» siga mandando sobre lo que va debajo.
            _sin_rel, _sin_ev = False, []
            if asc2["separar"] or tambien:
                _l_sin = PP.lineas_de(texto, "", tambien)
                _p_sin = _props("\n".join(_l_sin), plan0, {}, _l_sin)
                _sin_rel = _p_sin["hay_algo"]
                for x in _p_sin["actividades"] + _p_sin["etapas"] + _p_sin["preguntas"]:
                    for l in x.get("pruebas") or []:
                        if l not in _sin_ev:
                            _sin_ev.append(l)
            if _rel or _sin_rel:
                if len(asc2["ascensores"]) > 1:
                    st.caption(t(":material/call_split: Your log talks about more than one "
                                 "lift. Choose the project for each one — what you leave "
                                 "unchosen is not proposed anywhere."))
                elif not _sin_rel:
                    st.caption(t(":material/call_split: Choose the project for {x} — until you "
                                 "do, it is not proposed anywhere.",
                                 x=", ".join("«%s»" % a for a in _rel)))
                else:
                    st.caption(t(":material/call_split: Choose the project for each part of "
                                 "your log — what you leave unchosen is not proposed "
                                 "anywhere."))
                # ⚠️ `index=None` + placeholder, no una opción `None` en la lista: con la
                # opción, Streamlit ponía la «×» de borrar sobre «— choose the job —», como
                # si ya hubiera algo elegido.
                _opts = list(ops) + [_OTRA]
                for a in _rel:
                    _lab = t("Lift {n}", n=a) if a.isdigit() else a
                    asignacion[a] = st.selectbox(
                        _lab, _opts, index=None, key="%s_dest_%s" % (kp, a),
                        placeholder=t("— choose the project —"),
                        format_func=lambda o: (t("Not one of my projects") if o == _OTRA
                                               else ops.get(o, o)))
                    elegidas[a] = asignacion[a]
                if _sin_rel:
                    asignacion[""] = st.selectbox(
                        t("Lines that don't name a lift"), _opts, index=None,
                        key="%s_dest__sin" % kp, placeholder=t("— choose the project —"),
                        format_func=lambda o: (t("Not one of my projects") if o == _OTRA
                                               else ops.get(o, o)))
                    if _sin_ev:
                        st.caption("  ·  ".join("“%s”" % l for l in _sin_ev[:3])
                                   + ("  …" if len(_sin_ev) > 3 else ""))
                    elegidas[""] = asignacion[""]
            if asc2["separar"] or tambien or sin_resp:
                destinos = PP.reparto(texto, {k: v for k, v in asignacion.items()
                                              if v and v != _OTRA},
                                      tambien=tambien, sin_responder=sin_resp)

        por_destino, prjs, _plantas_d = {}, {}, {}
        for d, txt in destinos.items():
            dprj = prj if d == str(pid) else (P.get_project(d) or {})
            prjs[d] = dprj
            plan = SP.plan_de_obra(dprj)
            if not plan or SP.version_desfasada(dprj):
                st.caption(t(":material/block: {x} has no stage plan to credit against.",
                             x=(ops or {}).get(d, d)))
                continue
            # v607 · Con la nota repartida, el agente solo enseña en cada destino los trozos
            # de SUS líneas (las que `reparto` le dio); sin repartir, la nota entera.
            _p = _props(txt, plan, SP.acreditado(d), None if txt == texto else txt.splitlines())
            # ⚠️ v525 · Un trozo sin NADA que enseñar no se pinta: «Install day 12» suelto,
            # repartido a la obra del parte, dejaba un «→ obra» sin nada debajo.
            if not any(_p.get(k) for k in ("actividades", "etapas", "preguntas", "pendientes",
                                           "retiradas", "fuera", "empezadas", "problemas",
                                           "aparte")):
                continue
            # ⚠️ El destino se nombra también cuando es UNO solo pero no es esta obra:
            # «Install headers» a secas, debajo del parte de Lift 1, se leería como de Lift 1.
            _cab = len(destinos) > 1 or d != str(pid)
            if _cab:
                st.markdown("**→ %s**" % (ops or {}).get(d, d))
            _plantas_d[d] = _plantas_de(_p, plan, int(P._num(dprj.get("NS"))), SP.creditos(d))      # v695 · D2
            por_destino[d] = _pintar(_p, "%s_%s" % (kp, d), titulo=not _cab, todo=(lid, str(d)), oficina=oficina,
                                     plantas=_plantas_d[d])

        n = sum(len(v["marcadas"]) for v in por_destino.values())
        if reg and not oficina:
            _problemas(reg, r, kp)
            _hablar(reg, lid, kp)

        def _registro(nada):
            # ⚠️ Lo que se ENSEÑÓ y lo que se marcó, en la misma escritura que la revisión:
            # sin esto solo quedaba lo aceptado, y el acierto no se puede medir (v524).
            # v607 · y QUIÉN lo leyó, para medir el agente aparte del vocabulario.
            return PP.registro(por_destino, respuestas, elegidas, app=_version_app(),
                               nada=nada, lector=("%s/p%s" % (reg.get("modelo", ""),
                                                              reg.get("prompt", "")))
                               if reg else "", en_nombre_de=_autor if oficina else "")

        # v695 · H12 del ciclo 6: un aviso que el agente vio y el autor NO mandó se perdía al confirmar
        _no_env = _sin_enviar(reg) if (reg and not oficina) else []
        if _no_env:
            st.warning(t(":material/report: Not sent to the office yet: {x}. Confirming does not send it: use «Tell "
                         "the office» above if they should know.",
                         # v698 · sin el punto final dentro de las comillas («…morning.».)
                         x="; ".join("«%s»" % literal_md(str(x).rstrip(" .")) for x in _no_env[:2])))
        c1, c2 = st.columns([3, 2])
        if c1.button(t(":material/done_all: Confirm the {n} ticked", n=n) if n
                     else t(":material/done_all: Confirm"), key="%s_ok" % kp,
                     type="primary", disabled=(n == 0), width="stretch"):
            _mias = _asignables(_de, grupo, pid)
            errores = []
            # v646 · La oficina, sobre lo que hay AHORA: su autor pudo revisarlo hace un momento.
            if oficina and not DL.sin_revisar_aun(lid):
                errores.append(t("This log was already reviewed."))
            # ⚠️ v528 · Se VE que está guardando (unos segundos con la pantalla quieta
            # hacían creer que el clic no había entrado).
            with st.spinner(t("Saving…")):
                for d, res in ({} if errores else por_destino).items():
                    ticks = res["marcadas"]
                    if not ticks:
                        continue
                    # ⚠️ Se vuelve a comprobar al escribir: solo a obras SUYAS.
                    if d not in _mias:
                        errores.append(t("{x} is not one of your projects.", x=d))
                        continue
                    # ⚠️ v525 · Con la fecha del PARTE: el trabajo se hizo el día que dice
                    # el parte, no el día en que se confirma (la 1A del usuario).
                    ok, msg = SP.acreditar(d, grupo, prjs[d], _a_medias(PP.creditos(ticks, lid), _plantas_d.get(d)),
                                           quien=usuario, origen=SP.PARTE,
                                           fecha=str(r.get("Date", "") or ""))
                    if not ok:
                        errores.append(msg)
                if not errores:
                    ok, msg = DL.marcar_revisado(lid, usuario, propuestas=_registro(False),
                                                 **({"oficina": grupo} if oficina else {}))
                    if ok and not oficina:
                        # v610 · y de ahí aprende la memoria (solo si lo leyó el agente). v646 · Y solo del AUTOR:
                        # lo que confirma la oficina no es lo que la cuadrilla quiso decir.
                        _aprender(reg, por_destino, grupo, usuario, lid)
            if errores:
                # ⚠️ No se marca revisado: si algo falló, la tarjeta tiene que seguir ahí.
                st.error(" · ".join(str(e) for e in errores))
            else:
                (flash.exito if ok else flash.error)(_acreditadas(n, _nombre(_autor) if oficina else "") if ok else msg)
                st.rerun()
        if c2.button(t("Nothing to credit"), key="%s_no" % kp, type="tertiary",
                     width="stretch"):
            with st.spinner(t("Saving…")):
                ok, msg = DL.marcar_revisado(lid, usuario, propuestas=_registro(True),
                                             **({"oficina": grupo} if oficina else {}))
            (flash.exito if ok else flash.error)(msg)
            st.rerun()


def _acreditadas(n, de="") -> str:
    """v649 · Lo que se dice al confirmar: «1 activity» en singular, y para la oficina, de QUIÉN era el parte."""
    if de:
        return (t("Credited 1 activity from {who}'s log, on their behalf.", who=de) if n == 1
                else t("Credited {n} activities from {who}'s log, on their behalf.", n=n, who=de))
    return t("Credited 1 activity from your log.") if n == 1 else t("Credited {n} activities from your log.", n=n)


def _estado_revision(r, pid) -> None:
    """Una línea: si su autor ya revisó las propuestas y cuántas acreditó desde ahí."""
    if not DL.revisado(r):
        # v695 · H22 del ciclo 6: la oficina veía un parte sin revisar como texto suelto
        if str(r.get("Text", "") or "").strip():
            from core.num import parse_date as _pd0
            import datetime as _dtm
            _c = _pd0(str(r.get("Created", "") or "").split(" ")[0]) or _pd0(r.get("Date"))   # sin «[:10]» (verif_v604)
            if _c:
                st.caption(t(":material/hourglass_top: Not reviewed by {a} yet · the office can review it from {d}.",
                             a=_nombre(r.get("Author")),
                             d=_dmy((_c + _dtm.timedelta(days=DL.DIAS_OFICINA)).isoformat())))
        return
    from core import stage_progress as SP
    try:
        n = len(SP.de_parte(pid, r.get("ID"), r.get("Proposals")))            # v772 · CAM-13
    except Exception:
        n = 0
    _q = str(r.get("ReviewedBy", "") or "")
    # v646 · Si lo confirmó la oficina, se dice que fue por su autor.
    _por = (" " + t("(on behalf of {a})", a=_nombre(r.get("Author")))
            if _q and _q != str(r.get("Author", "")) else "")
    _q2 = (_nombre(_q) if _q else "—") + _por
    st.caption(t(":material/task_alt: Proposals reviewed by {q} · 1 activity credited from this log", q=_q2) if n == 1
               else t(":material/task_alt: Proposals reviewed by {q} · {n} activities credited from this log", q=_q2, n=n))


def render_campo(pid, grupo, usuario, key_prefix="fld", ir_avance=None) -> None:
    """Lo que ve y usa quien está en la obra. `ir_avance` (v586): lo que hace el botón que
    lleva a «Progress» cuando la obra no tiene plan (sin él, no hay botón)."""
    theme.section(t("Daily log"),
                  t("Write what you did today, in your own words."))
    _sp = _sin_plan(pid)
    if _sp:
        st.caption(t(":material/info: This project has no stage plan, so the app cannot suggest "
                     "progress from your logs. They are kept; mark what advanced in «Progress».")
                   if _sp == "sin" else
                   t(":material/info: This project's stage plan is from an older catalogue ({v}), so "
                     "the app does not suggest progress from your logs. Mark it in «Progress».",
                     v=_sp))
        if ir_avance is not None:
            st.button(t(":material/trending_up: Go to Progress"), key=f"{key_prefix}_dl_ir_av_{pid}",
                      type="tertiary", on_click=ir_avance)

    _k = f"{key_prefix}_dl_txt_{pid}"
    _kv = f"{key_prefix}_dl_vaciar_{pid}"
    _hoy = clock.today(grupo)
    # ⚠️ v772 · CAM-03: la fecha es de ESTE parte. Se quedaba puesta: guardado el de ayer, el de hoy salía con la fecha de ayer (y ya no se
    # puede corregir); y con la pantalla abierta de un día para otro, el de hoy se guardaba con la de ayer sin haberla tocado.
    _kgf = f"_dl_dia_gen_{key_prefix}_{pid}"
    _kf = f"{key_prefix}_dl_dia_{pid}_{_hoy.isoformat()}_{st.session_state.get(_kgf, 0)}"

    # ⚠️ v529 · La caja se VACÍA asignando "" ANTES de pintarla, en la pasada que sigue a un
    # guardado que la hoja confirmó. Hasta v528 se hacía `pop` de su clave: el servidor
    # quedaba en "" pero el NAVEGADOR seguía enseñando el texto, porque Streamlit solo le
    # manda el valor nuevo (`set_value`) cuando el código lo ASIGNA. Visto en producción el
    # 29/09: el parte guardado y el texto todavía en la caja, invitando a guardarlo otra
    # vez. AppTest no lo veía porque lee el valor del SERVIDOR; `verif_v529` mira el
    # `set_value`, que es lo que recibe el navegador.
    if st.session_state.pop(_kv, False):
        st.session_state[_k] = ""

    txt = st.text_area(
        t("What did you do today?"), key=_k, height=140,
        placeholder=t("e.g. Finished the bedplates on levels 3 and 4. Started running "
                      "the shaft wiring. Waiting on the landing door frames."),
        label_visibility="collapsed")

    # ⚠️ El contador solo aparece cuando ya se acerca al tope: enseñarlo desde el
    # carácter uno es ruido y le dice a quien escribe que hay un examen de longitud.
    if len(txt or "") > DL.MAX_TEXTO * 0.8:
        st.caption(t("{n} of {max} characters.", n=len(txt), max=DL.MAX_TEXTO))

    # v782 · B12 (AC04 de Codex): plegado no se veía que el parte iba a otro día
    _dsel = st.session_state.get(_kf)
    with st.expander(t("It is not for today") + (f" — **{_dsel.strftime('%d/%m/%Y')}**" if _dsel and _dsel != _hoy else ""),
                     icon=":material/event:", key=f"{key_prefix}_exp_otrodia_{pid}"):
        dia = st.date_input(t("Day being reported"), value=_hoy, max_value=_hoy,
                            key=_kf, format="DD/MM/YYYY")
    # ⚠️ v767 · Codex AC10/ACL03: el MISMO parte de la misma persona, obra y día se pregunta antes de guardarlo otra vez
    # (reenviarlo creaba dos iguales sin decir nada). La pregunta es de ESE texto y ese día: si cambian, se va.
    _kdup = f"_dl_dup_{key_prefix}_{pid}"
    _firma = (" ".join(str(txt or "").split()).casefold(), str(dia))
    _dup = st.session_state.get(_kdup)
    if _dup and _dup.get("firma") != _firma:
        st.session_state.pop(_kdup, None)
        _dup = None
    _guardar = False
    if st.button(t(":material/save: Save the daily log"), key=f"{key_prefix}_dl_save_{pid}",
                 type="primary", width="stretch"):
        _igual = DL.igual(pid, usuario, dia, txt) if str(txt or "").strip() else {}
        if _igual:
            st.session_state[_kdup] = {"firma": _firma, "id": str(_igual.get("ID", ""))}
            st.rerun()
        _guardar = True
    if _dup:
        with st.container(border=True, key=f"cpx_dl_dup_{key_prefix}_{pid}"):
            st.warning(t(":material/content_copy: You already saved this same daily log for that day ({x}). "
                         "Save it again?", x=_dup.get("id", "")))
            _d1, _d2 = st.columns(2)
            if _d1.button(t(":material/save: Yes, save it again"), key=f"{key_prefix}_dl_dup_si_{pid}",
                          type="primary", width="stretch"):
                _guardar = True
            if _d2.button(t(":material/close: No, do not save it"), key=f"{key_prefix}_dl_dup_no_{pid}",
                          width="stretch"):
                st.session_state.pop(_kdup, None)
                st.session_state[_kv] = True                     # la caja, vacía en la pasada siguiente (v529)
                st.rerun()
    if _guardar:
        st.session_state.pop(_kdup, None)
        with st.spinner(t("Saving…")):
            ok, msg = DL.crear(pid, grupo, txt, usuario, dia=dia)
        if ok:
            # ⚠️ La caja SOLO se vacía cuando la hoja confirmó. Si falla, el texto sigue
            # ahí: quien acaba de escribir doscientas palabras en un sótano no las
            # vuelve a escribir, deja de usar la pantalla (ver la nota de `daily_log`).
            # v529 · Se vacía en la pasada siguiente, ANTES de pintarla (ver arriba):
            # asignar la clave de un widget ya pintado en esta pasada revienta.
            st.session_state[_kv] = True
            st.session_state[_kgf] = st.session_state.get(_kgf, 0) + 1            # v772 · la fecha vuelve a hoy
            flash.exito(t("Daily log saved.") if dia == _hoy else t("Daily log saved for {d}.", d=_dmy(dia.isoformat())))
            # v695 · H17 del ciclo 6: un parte de un día ANTERIOR al inicio de la obra se guarda, pero se dice
            try:
                from core import projects as _P17
                from core.num import parse_date as _pd17
                _ini = _pd17((_P17.get_project(pid) or {}).get("StartDate"))
                if _ini and dia and dia < _ini:
                    flash.aviso(t("This project starts on {d} and the log is for {x}. If the date is wrong, tell the office.",
                                  d=_dmy(_ini.isoformat()), x=_dmy(dia.isoformat())))
            except Exception as e:
                logger.warning("parte: no se pudo mirar el inicio de la obra: %s", e)
            st.rerun()
        else:
            st.error(msg)

    _mios = DL.partes(pid)
    if not _mios:
        st.caption(t("No daily logs yet for this project."))
        return
    st.markdown("")
    st.caption(_cuantos(len(_mios), DL.dias_cubiertos(pid)))
    # v607 · ANTES de pintar la lista: lo que pidió «Read it again» y los partes propios que
    # el agente todavía no leyó (solo los que se van a enseñar).
    # v743 · se cortaba en 10 con «…and N older ones.» y sin manera de abrirlos (la familia de A8): «Show all (n)».
    # ⚠️ Lo que se ENSEÑA es lo que procesan `_relectura` y `_avisar`: con la lista corta, el botón de un parte de
    # los de abajo no haría nada.
    _tk = f"_dl_todos_{key_prefix}_{pid}"
    _vis = _mios if st.session_state.get(_tk) else _mios[:10]
    _relectura(pid, usuario, _vis)
    _avisar(pid, grupo, usuario, _vis)
    _apuntar_tarea(grupo, usuario, set(_asignables(usuario, grupo, pid)))      # v646 · «Add to To-do»
    _leer_pendientes(pid, usuario, _vis)
    from core.num import parse_date as _pd_hoy
    for r in _vis:
        # Borrar solo lo PROPIO y solo lo de hoy — el módulo lo vuelve a comprobar;
        # aquí es para no ofrecer un botón que va a decir que no (v499).
        _puede = (str(r.get("Author", "")) == str(usuario)
                  and _pd_hoy(r.get("Date")) == _hoy)                 # v767 · A15: por fecha, no por texto
        # v523 · Lo que la app leyó: tarjeta para confirmar en los partes PROPIOS sin
        # revisar; en el resto, solo el estado de la revisión.
        _mio = str(r.get("Author", "")) == str(usuario)
        _linea(r, _puede, key_prefix,
               extra=(lambda r=r: _propuestas(r, pid, grupo, usuario, key_prefix))
               if (_mio and not DL.revisado(r)) else (lambda r=r: _estado_revision(r, pid)))
    if len(_mios) > len(_vis) and st.button(t("Show all ({n})", n=len(_mios)), key=f"{key_prefix}_dl_todos_{pid}"):
        st.session_state[_tk] = True
        st.rerun()


# ═════════════════════════════════════════════════════════════════
# v610 · Lo que aprendió el asistente (la memoria, `agente_memoria`)
# ═════════════════════════════════════════════════════════════════
# ⚠️ Lo ven el admin (las lecciones de SU grupo y las reglas del propietario) y el propietario
# (todas). Sirve para ver qué aprendió, borrar una lección equivocada —una mala no se queda
# para siempre— y enseñarle a mano («installed motor» → Install motor (machine)).
_MEM_PET = "_mem_pet"           # lo que pidió el panel (olvidar / regla), atendido arriba


def _es_propietario() -> bool:
    return str((st.session_state.get("auth") or {}).get("rol", "")) == "owner"


def _pedir_olvidar(kp) -> None:
    st.session_state[_MEM_PET] = {"accion": "olvidar",
                                  "ids": list(st.session_state.get("%s_mem_olv" % kp) or [])}


def _pedir_regla(kp) -> None:
    st.session_state[_MEM_PET] = {"accion": "regla", "kp": kp,
                                  "frase": str(st.session_state.get("%s_mem_frase" % kp) or ""),
                                  "actividad": st.session_state.get("%s_mem_act" % kp)}


def _pedir_restaurar(kp) -> None:
    st.session_state[_MEM_PET] = {"accion": "restaurar",
                                  "ids": list(st.session_state.get("%s_mem_rest" % kp) or [])}


def _atender_memoria(grupo) -> None:
    """Lo que pidió el panel, ANTES de pintar (trampa 37). ⚠️ Los permisos los vuelve a mirar
    `agente_memoria.olvidar`: un admin no quita lo de otro grupo aunque llegue la petición."""
    pet = st.session_state.pop(_MEM_PET, None)
    if not pet:
        return
    from core import agente_memoria as MEM
    _u = str((st.session_state.get("auth") or {}).get("usuario", ""))
    _dueno = _es_propietario()
    with st.spinner(t("Saving…")):
        if pet["accion"] == "olvidar":
            if not pet.get("ids"):
                flash.aviso(t("Choose what the assistant should forget first."))
                st.rerun()
            ok, n = MEM.olvidar(pet["ids"], grupo, _dueno)
            msg = (t("Forgotten: {n}. You can bring them back under «Show forgotten lessons».", n=n)
                   if ok else t("Nothing was forgotten (only your group's lessons can be removed)."))
        elif pet["accion"] == "restaurar":
            # v611 · deshacer un olvido (los permisos los vuelve a mirar `restaurar`)
            if not list(pet.get("ids") or []):
                flash.aviso(t("Choose what the assistant should remember again first."))
                st.rerun()
            ok, n, rep = MEM.restaurar(pet["ids"], grupo, _dueno)
            msg = (t("Restored: {n}.", n=n) if ok
                   else t("Nothing was restored (only your group's lessons can be restored)."))
            if ok and rep:
                # ⚠️ Se volvió a aprender —o a enseñar— después de olvidarla: ya está activa en otra
                # fila. v612 · el texto decía «learned again» también de una REGLA re-enseñada, y
                # «1 … left as they are»: ahora vale para las dos y para cualquier número.
                msg = (msg + " " if n else "") + t(
                    "Already back in the memory (learned or taught again after it was forgotten), "
                    "so left as is: {r}.", r=rep)
        else:
            ok, msg = MEM.poner_regla(pet.get("frase"), pet.get("actividad"),
                                      "" if _dueno else grupo, _u)
            if ok and pet.get("kp"):
                # v611 · el formulario, vacío tras guardar: con lo tecleado a la vista, un 2º clic
                # decía «That rule already exists.». Se ASIGNA (trampa 31) y aún no está pintado.
                st.session_state["%s_mem_frase" % pet["kp"]] = ""
                st.session_state["%s_mem_act" % pet["kp"]] = None
    (flash.exito if ok else flash.error)(msg)
    st.rerun()


def _veces(v) -> int:
    try:
        return int(float(str(v or 0)))
    except ValueError:
        return 0


def _etq_leccion(r, olvidada=False) -> str:
    """«frase» → actividad, con lo que la DISTINGUE de otra igual (v612): si es regla o aprendida
    (y cuántas veces), y al recuperar, CUÁNDO se olvidó. ⚠️ Visto en producción: dos olvidadas
    iguales salían en «Restore these» con el MISMO texto, y una lección y una regla iguales
    saldrían igual en «Forget these»: no había forma de saber cuál se elegía."""
    from core import agente_memoria as MEM
    if str(r.get("Kind", "")) == MEM.REGLA:
        tipo = t("rule")
    else:
        c, x = _veces(r.get("Confirmed")), _veces(r.get("Rejected"))
        tipo = (t("learned {c}× · rejected {x}×", c=c, x=x) if x else t("learned {c}×", c=c))
    out = "«%s» → %s · %s" % (r.get("Phrase", ""), r.get("Activity", ""), tipo)
    if olvidada:
        _u = str(r.get("Updated", ""))
        out += " · " + t("forgotten {d}", d=(_dmy(_u[:10]) + (" " + _u[11:16] if len(_u) >= 16 else ""))
                         if _u else "—")
    return out


def _panel_memoria(grupo, kp) -> None:
    from core import agente_memoria as MEM
    from core import stages as S
    _dueno = _es_propietario()
    with st.expander(t("What the assistant has learned"), icon=":material/psychology:",
                     key="%s_mem_exp" % kp):
        st.caption(t("Learned from what the crews tick in their daily logs, and from the rules "
                     "the office sets. It changes what the assistant proposes and asks; nothing "
                     "is credited without the author's tick."))
        _l = MEM.lecciones(None if _dueno else grupo)
        _olv = MEM.olvidadas(None if _dueno else grupo)
        if _l:
            st.dataframe(
                [{t("Phrase"): r["Phrase"], t("Activity"): r["Activity"],
                  t("Kind"): t("Rule") if r.get("Kind") == MEM.REGLA else t("Learned"),
                  t("Confirmed"): r["Confirmed"], t("Rejected"): r["Rejected"],
                  t("Updated"): _dmy(str(r.get("Updated", ""))[:10])} for r in _l],
                hide_index=True, width="stretch", key="%s_mem_tbl" % kp)
            _mias = {str(r["ID"]): _etq_leccion(r) for r in _l
                     if _dueno or str(r.get("Group", "")) == str(grupo)}
            if _mias:
                # ⚠️ v611 · sin «Select all»: con él, lo que una cuadrilla enseña en semanas se
                # olvidaba en dos clics.
                st.multiselect(t("Forget these"), list(_mias), key="%s_mem_olv" % kp,
                               format_func=lambda i: _mias.get(i, i),
                               placeholder=t("— choose lessons —"), select_all=False)
                st.button(t(":material/delete: Forget the selected"), key="%s_mem_olvidar" % kp,
                          type="tertiary", on_click=_pedir_olvidar, args=(kp,))
        elif _olv:
            st.caption(t("Nothing active: what it learned was forgotten (you can restore it below)."))
        else:
            st.caption(t("Nothing learned yet: it learns when the crew confirms a daily log."))
        # v611 · lo olvidado se recupera (antes, olvidar no tenía vuelta atrás en la pantalla)
        if _olv and st.checkbox(t("Show forgotten lessons ({n})", n=len(_olv)),
                                key="%s_mem_ver_olv" % kp):
            _rec = {str(r["ID"]): _etq_leccion(r, olvidada=True) for r in _olv}
            st.multiselect(t("Restore these"), list(_rec), key="%s_mem_rest" % kp,
                           format_func=lambda i: _rec.get(i, i),
                           placeholder=t("— choose lessons —"), select_all=False)
            st.button(t(":material/undo: Restore the selected"), key="%s_mem_restaurar" % kp,
                      type="tertiary", on_click=_pedir_restaurar, args=(kp,))
        st.markdown(t("**Teach it a rule**"))
        c1, c2 = st.columns(2)
        c1.text_input(t("When a log says…"), key="%s_mem_frase" % kp,
                      placeholder=t("e.g. installed motor"))
        _acts = sorted({a[0] for v in S.ACTIVIDADES.values() for a in v})
        c2.selectbox(t("…it means"), _acts, index=None, key="%s_mem_act" % kp,
                     placeholder=t("— choose the activity —"))
        st.button(t(":material/add: Add rule"), key="%s_mem_regla" % kp, on_click=_pedir_regla,
                  args=(kp,))


def render_admin(pid, grupo, key_prefix="adm") -> None:
    """Lo que ve quien lleva la obra desde la oficina. El parte es de quien lo escribió: la oficina no lo cambia,
    y un admin corrigiéndolo destruiría lo único que lo hace valer.
    v646 · Decisión del usuario: el que su autor no revisa en `DL.DIAS_OFICINA` días, la oficina lo puede CONFIRMAR
    en su nombre, con la tarjeta de siempre y lo que leyó el agente; queda apuntado quién."""
    _atender_memoria(grupo)
    _u = str((st.session_state.get("auth") or {}).get("usuario", ""))
    _p = DL.partes(pid)
    theme.section(t("Daily logs"),
                  t("What the crew reported, in their own words."))
    try:
        _panel_memoria(grupo, key_prefix)
    except Exception as e:
        # ⚠️ La memoria nunca tumba los partes (la hoja puede no existir todavía).
        logger.warning("daily_log_ui._panel_memoria: %s", e)
    _sp = _sin_plan(pid)
    if _sp:
        st.caption(t(":material/info: This project has no stage plan, so the crew's daily logs "
                     "cannot suggest progress: it is marked by hand in «Progress».")
                   if _sp == "sin" else
                   t(":material/info: This project's stage plan is from an older catalogue ({v}), so "
                     "the crew's daily logs do not suggest progress.", v=_sp))
    if not _p:
        st.caption(t("The crew has not written any daily log for this project yet."))
        return
    st.caption(_cuantos(len(_p), DL.dias_cubiertos(pid)))
    # v646 · ANTES de pintar: «Add to To-do», y la lectura de los que ya esperan a la oficina.
    from core import projects as P
    _apuntar_tarea(grupo, _u, {str(o.get("ID", "")) for o in P.list_projects(grupo=grupo, incluir_internos=True)})
    # v743 · se cortaba en 25 sin manera de abrir el resto (la familia de A8): «Show all (n)»
    _tk = f"_dl_todos_{key_prefix}_{pid}"
    _vis = _p if st.session_state.get(_tk) else _p[:25]
    _leer_pendientes(pid, _u, _vis, oficina=True)
    _hoy = clock.today(grupo)
    for r in _vis:
        # v523 · El admin ve si el autor revisó las propuestas y cuánto acreditó desde el parte. v646 · Y si lleva
        # `DL.DIAS_OFICINA` días sin revisar, su tarjeta, para confirmarlo por él (decisión del usuario).
        _linea(r, False, key_prefix,
               extra=(lambda r=r: _propuestas(r, pid, grupo, _u, key_prefix, oficina=True))
               if DL.para_la_oficina(r, _hoy) else (lambda r=r: _estado_revision(r, pid)))
    if len(_p) > len(_vis) and st.button(t("Show all ({n})", n=len(_p)), key=f"{key_prefix}_dl_todos_{pid}"):
        st.session_state[_tk] = True
        st.rerun()
