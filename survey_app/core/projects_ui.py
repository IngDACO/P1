"""
UI del panel de administración de proyectos (rol administrador).
Navegación con st.radio (NO st.tabs) para evitar mezcla de contenido.
"""
import logging

from core.i18n import t, etiqueta as _etq
from html import escape as _esc_html     # v653 · lo de la hoja, escapado en el HTML
from datetime import timedelta

import pandas as pd
import streamlit as st

from core import edicion
from core import flash
from core import busqueda

from core import tenant
from core import projects as P
from core import auth
from core import drive_store
from core import notify
from core import alerts
from core import maps
from core.schedule import schedule_svg, schedule_svg_alto
from core import toolruns
from core import tool_save_ui
from core import credentials
from core import plan_data
from core import plan_store          # v761 · A2: la identidad de un plano subido (su contenido)
from core.num import pct as _pct        # v730 · B2: el avance nunca redondea a 0 ni a 100
from core.num import pct_tabla as _pct_tabla   # v731 · lo mismo en una columna de tabla («1» y «99»)
from core import timeclock

# Opción neutra de los selectores de proyecto: sin ella, `st.selectbox`
# devuelve el primer elemento y se abre un proyecto que nadie eligió.
_VACIO = "— choose a project —"
from core import ui_common as ui
from core import clock
from core import tabla
from core import baseline as _BL          # v501: la línea base (módulo HOJA)
from core import incrustar
from core import csv_seguro          # v654 · el CSV, sin fórmulas
from core import dias_empresa        # v785 · festivos y cierres: el plan de una obra no los cuenta

logger = logging.getLogger(__name__)


def _usuarios_de(grupo: str) -> list:
    """LOGIN de TODOS los usuarios del grupo — para el responsable de una localización.

    ⚠️ Aquí no se filtra por «campo»: una oficina o un almacén los suele llevar alguien
    de administración, así que limitarlo al campo dejaría fuera al responsable real.
    """
    try:
        return [str(u["User"]) for u in auth.list_users(grupo)]
    except Exception as e:
        logger.warning("_usuarios_de: no se pudo leer la lista de usuarios: %s", e)
        return []


def _clave_cond(key) -> str:
    """Dónde vive la respuesta de tracción/hidráulico en esta pantalla de alta."""
    return f"np_demol_{key}"


def _clave_fc(key) -> str:
    """Dónde vive la respuesta de «False car?» en esta pantalla de alta (v636)."""
    return f"np_fc_{key}"


def _pregunta_etapas(tipo, key):
    """Pinta lo que hay que DECIDIR antes de armar el plan de una obra (v512).

    Hoy es una sola pregunta —tracción o hidráulico— y solo aparece si el tipo lleva
    desmontaje. ⚠️ Sin responderla, la demolición (el 25% o el 15% del R3) se queda
    fuera del plan y la obra mediría su avance sobre un denominador al que le falta el
    trabajo más grande del desmontaje. Por eso se pregunta al crear y no después.

    ⚠️ Nace SIN preselección (regla v139): elegir «tracción» por defecto porque es lo
    común escondería un dato que falta dentro de un número que parece calculado — el
    «1 inventado» que v509 prohibió.
    """
    from core import stages as _S
    # ⚠️ v587 · TODAS las preguntas del tipo, contestadas o no. Hasta v586 solo se pintaban
    # las PENDIENTES: al contestar, la pregunta dejaba de pintarse, Streamlit borra el valor
    # de un control que no se pinta, y en la pasada siguiente volvía vacía — «Create
    # project» decía «Answer this first» SIEMPRE. No se podía crear ninguna obra con
    # desmontaje (visto el 19/10 poblando la app; reproducido en AppTest).
    # `falta_por_decidir` sin nada elegido = todas las del tipo.
    for g in _S.falta_por_decidir(tipo, ()):
        _etiq = {o: o.replace("Rip out mechanical components - ", "").title()
                 for o in g["opciones"]}
        st.radio(t(g["pregunta"]), g["opciones"], index=None, horizontal=True,
                 format_func=lambda o: _etiq.get(o, o), key=_clave_cond(key))
    _pend = _S.falta_por_decidir(tipo, _cond_elegidas(key))
    # ⚠️ v636 · Obligatoria y sin preselección (regla v139): de ella depende un documento de
    # seguridad diario, y un «No» por defecto lo apagaría sin que nadie lo haya decidido.
    if _S.admite_false_car(tipo):
        st.radio(t(_S.PREGUNTA_FC), [True, False], index=None, horizontal=True,
                 format_func=lambda v: t("Yes") if v else t("No"), key=_clave_fc(key))
        if st.session_state.get(_clave_fc(key)) is None:
            _pend.append({"clave": "false_car", "pregunta": _S.PREGUNTA_FC,
                          "opciones": [True, False], "elegidas": []})
    return _pend


def _cond_elegidas(key) -> tuple:
    """Las condicionales que la pantalla de alta tiene elegidas ahora mismo."""
    from core import stages as _S
    v = st.session_state.get(_clave_cond(key))
    return ((v,) if v else ()) + (_S.FALSE_CAR if st.session_state.get(_clave_fc(key)) else ())


def _filas_etapas(tipo, ns, key) -> list:
    """Las filas de cronograma de esta obra, desde el catálogo de etapas (v512)."""
    # ⚠️ `num` se importa AQUÍ: este módulo no lo tiene a nivel de fichero, y usarlo sin
    # más dejaba un `NameError` que solo habría saltado al abrir el alta de una obra.
    # Lo cazó `check_nombres_libres` antes de desplegar — es la familia exacta de v502,
    # que sí llegó a producción.
    from core.num import num as _n
    from core.schedule import filas_de_etapas
    return filas_de_etapas(tipo, int(_n(ns) or 1), _cond_elegidas(key))


def _etq_us(logins) -> dict:
    """`{login: etiqueta}` para pintar una persona en un selector.

    ⚠️ El desempate de homónimos se hace sobre TODO el grupo, no sobre la lista visible:
    si no, la misma persona sería «Mei Chen» en una pantalla y «Mei Chen (mchen)» en
    otra, y una identidad que cambia de nombre según la pantalla no es una identidad
    (la lección de v413).
    """
    try:
        _us = auth.list_users()
        _e = auth.etiqueta_usuarios(_us)
        return {u: _e.get(u, u) for u in logins}
    except Exception:
        return {u: u for u in logins}


def _bloqueos_de(pid, grupo=None) -> dict:
    """`{nº de Orden: [órdenes que bloquean esa actividad]}` (v505), o `{}`.

    ⚠️ Envuelve a `orders.bloqueos` porque las órdenes de compra son OPCIONALES: un
    grupo sin Sheets de órdenes, o la hoja aún sin crear, no puede tumbar la pantalla
    de estado — que es la que se mira cuando algo va mal.
    """
    try:
        from core import orders as _Ord
        if not _Ord.is_configured():
            return {}
        return _Ord.bloqueos(pid, grupo)
    except Exception:
        return {}


_ALR_PET = "_alr_pet"      # v616 · «Mark as resolved», atendido ARRIBA (trampa 37)


def _es_gestor() -> bool:
    """Oficina (admin o propietario) — la que resuelve cualquier alarma (v616)."""
    return str((st.session_state.get("auth") or {}).get("rol", "")) in ("administrator", "owner")


def _pedir_resolver(pid, aid, clave_nota=None) -> None:
    # v665 · con la NOTA de lo que se hizo (la caja de una alarma de seguridad)
    st.session_state[_ALR_PET] = {"pid": str(pid), "id": str(aid),
                                  "nota": str(st.session_state.get(clave_nota, "") or "") if clave_nota else ""}


_ALR_NOTA = "_alr_nota_abierta"     # v665 · la alarma de seguridad cuya caja de nota está abierta


def _abrir_nota(aid) -> None:
    st.session_state[_ALR_NOTA] = None if st.session_state.get(_ALR_NOTA) == str(aid) else str(aid)


def _fecha_hora(iso) -> str:
    """«2026-10-28 08:05» → «28/10/2026 08:05» (v616: las alarmas la enseñaban en ISO)."""
    s = str(iso or "")
    return _fmt_fecha(s) + (" " + s[11:16] if len(s) >= 16 else "")


def _alerts_section(pid, grupo, project_name="", allow_report=False):
    """Alarmas abiertas del proyecto + resolver; si allow_report, el campo puede reportar."""
    if not alerts.is_configured():
        return
    usuario = st.session_state.get("auth", {}).get("usuario", "")
    gestor = _es_gestor()
    # ⚠️ v616 · ACCIÓN DIFERIDA (trampa 37): «resolver» se ejecutaba DENTRO de la lista y
    # relanzaba desde ahí — el patrón del bloque fantasma. El botón apunta; se hace aquí, antes
    # de pintar. Una petición de OTRA obra se tira.
    _pet = st.session_state.pop(_ALR_PET, None)
    if _pet and _pet.get("pid") == str(pid):
        with st.spinner(t("Saving…")):
            ok, msg = alerts.resolve_alert(_pet.get("id"), usuario, gestor=gestor, nota=_pet.get("nota", ""))
        (flash.exito if ok else flash.error)(msg)
        if ok:
            st.session_state.pop(_ALR_NOTA, None)
        st.rerun()
    abiertas = alerts.list_alerts(pid, "abierta")
    # ⚠️ v711 · para la OFICINA, alarma = lo que le pide algo (`alerts.es_alarma`: lo del campo y lo de seguridad).
    # Los avisos que ella misma manda al campo («cambio») van aparte, sin contar (decisión del usuario, 29/11: en
    # cliente1 las 11 «alarmas» abiertas eran avisos de la oficina). El campo lo sigue viendo todo junto.
    _avisos = [a for a in abiertas if not alerts.es_alarma(a)] if gestor else []
    if gestor:
        abiertas = [a for a in abiertas if alerts.es_alarma(a)]
    st.markdown(f"**{':red[:material/notifications:] ' + str(len(abiertas)) if abiertas else ':material/notifications:'} Alerts**")

    def _pinta(al):
        emo = ":red[:material/error:]" if str(al.get("Type")) == "problema" else ":blue[:material/info:]"
        c = st.columns([6, 1])
        # v616 · la fecha DD/MM/YYYY HH:MM, la persona por su NOMBRE (v559) y su texto tal
        # cual (un «*» o un «$» lo hacían cursiva o fórmula, v603)
        _quien = _nombres_de([al.get("CreatedBy")], grupo)[0]
        c[0].markdown(f"{emo} _{_fecha_hora(al.get('Date'))}_ · **{maps.literal_md(_quien)}**: "
                      f"{maps.literal_md(al.get('Message'))}")
        _aid = str(al.get("ID"))
        _seg = alerts.es_seguridad(al)
        # v616 · el campo, solo lo suyo (decisión del usuario): `alerts.puede_resolver`
        if alerts.puede_resolver(al, usuario, gestor):
            # ⚠️ v665 · una de SEGURIDAD no se cierra con un clic: abre la caja de la nota
            # (ciclo 1: un near miss quedó «resuelto» sin decir qué se hizo ni quién lo comprobó)
            if _seg:
                c[1].button(":material/check_circle:", key=f"resolv_{_aid}",
                            help=t("Resolve — say what was done"), on_click=_abrir_nota, args=(_aid,))
            else:
                c[1].button(":material/check_circle:", key=f"resolv_{_aid}",
                            help=t("Mark as resolved"), on_click=_pedir_resolver,
                            args=(pid, _aid))
            if _seg and st.session_state.get(_ALR_NOTA) == _aid:
                with st.container(border=True):
                    st.text_area(t("What was done, and who checked it? (required for a safety alert)"),
                                 key=f"alr_nota_{_aid}", max_chars=1000)
                    st.button(t(":material/check_circle: Resolve with this note"), key=f"alr_ok_{_aid}",
                              type="primary", on_click=_pedir_resolver, args=(pid, _aid, f"alr_nota_{_aid}"))

    if abiertas:
        for al in abiertas:
            _pinta(al)
    else:
        st.caption(t("No open alerts."))
    if _avisos:
        with st.expander(t(":material/outgoing_mail: Notices sent to the field, not read yet ({n})", n=len(_avisos)),
                         key=f"exp_avisos_{pid}"):
            st.caption(t("What the office told the crew (a change, a pause…). They are not alarms: the crew closes "
                         "them when read, or you can from here."))
            for al in _avisos:
                _pinta(al)
    # ⚠️ v665 · las de SEGURIDAD resueltas, con lo que se hizo: el rastro que pedía el ciclo 1
    _res = [a for a in alerts.list_alerts(pid, "resuelta") if alerts.es_seguridad(a)]
    if _res:
        with st.expander(t(":material/history: Resolved safety alerts ({n})", n=len(_res)), key=f"exp_alr_res_{pid}"):
            for a in sorted(_res, key=lambda x: str(x.get("ResolvedDate", "")), reverse=True)[:20]:
                _por = _nombres_de([a.get("ResolvedBy")], grupo)[0]
                _nota = str(a.get("Resolution", "") or "").strip()
                st.markdown(f"_{_fecha_hora(a.get('ResolvedDate'))}_ · **{maps.literal_md(_por)}**: "
                            + (maps.literal_md(_nota) if _nota else t("_(no note: closed before notes were asked for)_")))
                st.caption(maps.literal_md(a.get("Message")))
    if allow_report:
        with st.expander(t(":material/report: Report a problem to the administrator"), key=f"exp_rep_{pid}"):
            # ⚠️ v616 · GENERACIÓN: tras enviar, la caja conservaba el texto y un 2º toque mandaba
            # OTRA alarma igual a la oficina (como el recibo en v560). Nace vacía tras enviar.
            _rg = st.session_state.get(f"_rep_gen_{pid}", 0)
            msg = st.text_area(t("Describe the problem or issue on site"),
                               key=f"rep_{pid}" + (f"_{_rg}" if _rg else ""))
            if st.button(t("Send alert"), key=f"repb_{pid}"):
                if not msg.strip():
                    st.error(t("Describe the problem."))
                else:
                    with st.spinner(t("Sending alert…")):
                        ok, res = alerts.report_problem(pid, grupo, msg.strip(), usuario, project_name)
                    (flash.exito if ok else st.error)(t("Alert sent to the administrator.") if ok else res)
                    if ok:
                        st.session_state[f"_rep_gen_{pid}"] = _rg + 1
                        st.rerun()


# Colores de estado para las píldoras/barras (bg suave, texto oscuro de la misma familia)
_ESTADO_COLOR = {
    "In progress": ("#e6f1fb", "#185fa5", "#2e6da4"),
    "Planned": ("#f1f0ec", "#5f5e5a", "#888780"),
    "Completed":  ("#eaf3de", "#3b6d11", "#639922"),
    "On hold":    ("#faeeda", "#854f0b", "#ba7517"),
    "Cancelled":   ("#fcebeb", "#a32d2d", "#e24b4a"),
    "Archived":   ("#eef1f5", "#6b7280", "#9aa7b8"),
}


def _estado_colors(est):
    return _ESTADO_COLOR.get(est, ("#f1f0ec", "#5f5e5a", "#888780"))


# ══════════════════════════════════════════════════════════════════════
# CENTRO DE CONTROL DEL GRUPO — cabecera con marca + KPIs
# ══════════════════════════════════════════════════════════════════════
def _delays(proys) -> dict:
    """{pid: días de retraso} (proyección SPI). Delega en core.projects.delays_for."""
    return P.delays_for(proys)


def _aheads(proys) -> dict:
    """{pid: días de adelanto} (proyección SPI)."""
    return P.aheads_for(proys)


def _kpis(grupo=None) -> dict:
    """Métricas de salud del grupo (1 lectura de cada hoja, todo cacheado)."""
    proys   = P.list_projects(grupo=grupo)
    horas   = P.project_hours_bulk(grupo)
    alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    ids     = {str(p.get("ID", "")) for p in proys}
    activos = [p for p in proys if P.es_activa(p)]           # v667 · la misma definición que la lista de Home
    avances = [P._num(p.get("Progress")) for p in proys]
    return {
        "total":   len(proys),
        "activos": len(activos),
        "avg":     round(sum(avances) / len(avances)) if avances else 0,
        # v731 · el promedio SIN redondear, para pintarlo con `_pct` (todas empezando, 0,4 de media salía «0%»)
        "avg_x":   (sum(avances) / len(avances)) if avances else 0.0,
        # v697 · H18 del ciclo 6: solo las ACTIVAS. Contaba una obra que no lo es (Newtown) y decía «all 12 behind»
        # con una de las 12 adelantada
        "riesgo":  len({str(p.get("ID", "")) for p in activos} & set(P.delays_of_group(grupo))),
        "alarmas": sum(v for k, v in alarmas.items() if k in ids),
        "horas":   round(sum(horas.get(str(p.get("ID", "")), 0.0) for p in proys)),
    }


def _fmt_fecha(iso: str) -> str:
    """«2026-09-25» → «25/09/2026». Una fecha ilegible se muestra tal cual, no vacía:
    perder el dato es peor que enseñarlo con un formato raro."""
    try:
        y, m, d = str(iso)[:10].split("-")
        return f"{int(d):02d}/{int(m):02d}/{y}"
    except Exception:
        return str(iso or "")


def _nombres_de(usuarios, grupo) -> list:
    """Logins → nombres, para MOSTRAR (v544). Las listas del radar guardan el login porque
    es la identidad; en pantalla se leía «appretince» donde la ficha dice «apprentice 1».
    `list_users` ya está cacheado: 0 lecturas nuevas. Sin nombre, se queda el login."""
    try:
        _m = {str(u.get("User", "")): str(u.get("Name") or u.get("User", ""))
              for u in auth.list_users(grupo)}
    except Exception:
        _m = {}
    return [_m.get(str(x), str(x)) for x in usuarios]


def _kpi_card(label, value, color=None, pie=None, var=None, exacto=None):
    """Tarjeta KPI — delega en el SISTEMA DE DISEÑO (`core/theme.py`, v283) para que
    las ~20 tarjetas repartidas por la app hablen el mismo idioma visual.

    `color` tiñe el valor y el borde de acento. `pie` es una línea de contexto
    (v303). `var` (v341) es la variación contra el periodo anterior:
    `{dif, pct, mejor}` de `finance.variacion` — se pinta como ▲/▼ con su %.
    Las tres firmas viejas siguen valiendo: los parámetros nuevos son opcionales.
    """
    from core import theme
    _acc = color or theme.AZUL                    # borde: el color vivo, no es texto
    # ⚠️ v328: el VALOR sí es texto, así que pasa por `texto_seguro`. Con AMBAR el
    # importe salía a 2.85:1 sobre blanco.
    _seg = theme.texto_seguro(color)
    _val = f"color:{_seg};" if color else ""
    # ⚠️ v559 · Una cifra LARGA a 26 px no cabe en la tarjeta y el navegador la parte por
    # dentro: «09/11/202» / «6» en «Projected finish» (visto en producción a 1024 px con el
    # menú abierto: 126 px para la cifra). Más pequeña cuanto más larga.
    # ⚠️ Tamaños de la ESCALA del tema (verif_v333: 11·12·13·14·16·18·21·26·34).
    _lv = len(str(value))
    if _lv >= 11:
        _val += "font-size:18px;"
    elif _lv >= 7:
        _val += "font-size:21px;"
    _sub = ""
    if var and (var.get("pct") is not None or var.get("en_dinero")):
        # ⚠️ El color lo decide `mejor`, que NO siempre es "subió": en un costo,
        # subir es peor. Quien llama pasa el sentido correcto.
        _c = theme.VERDE if var.get("mejor") else theme.ROJO
        _f = "▲" if var["dif"] > 0 else ("▼" if var["dif"] < 0 else "=")
        _sub = (f'<div class="sub" style="color:{theme.texto_seguro(_c)}">'
                # v566 · en inglés (decía «vs. periodo anterior»)
                # v701 · H12: con la base pequeña o el signo cambiado, la diferencia en dinero
                + (theme._esc(t("{f} {d} vs previous").replace("{f}", _f).replace("{d}", theme.dinero_html(abs(var["dif"]), 0)))
                   if var.get("en_dinero") else
                   t("{f} {p}% vs previous").replace("{f}", _f).replace("{p}", f'{abs(var["pct"]):.0f}'))
                + '</div>')
    elif pie:
        _sub = f'<div class="sub">{theme._esc(pie)}</div>'
    # v710 · `exacto`: la cifra sin redondear, al pasar por la tarjeta (reportes de uso, COST-01)
    _tit = f' title="{theme._esc(exacto)}"' if exacto else ""
    return (
        f'<div class="cpx-kpi"{_tit} style="--cpx-accent:{_acc};min-width:104px;">'
        f'<div class="lbl">{theme._esc(label)}</div>'
        f'<div class="val" style="{_val}">{theme._esc(value)}</div>'
        f'{_sub}</div>'
    )


def _MI(name, color="", size="1.05em"):
    """Icono Material DENTRO de HTML (st.markdown unsafe_allow_html / tarjetas).
    El directivo `:material/x:` NO renderiza dentro de un <div>, pero la fuente que
    Streamlit ya carga sí, vía font-family inline. color='' → hereda del contenedor."""
    _c = f"color:{color};" if color else ""
    return (f"<span style=\"font-family:'Material Symbols Rounded';font-size:{size};"
            f"vertical-align:-2px;{_c}\">{name}</span>")


# v697 · H23 del ciclo 6: por debajo de este avance (%) no se proyecta el coste al terminar
AVANCE_MIN_PROYECCION = 10


def _ir_a(seccion, sub_label=None):
    """Salta a una sección (y sub-pestaña) del admin. Lo lee home_ui._aplicar_nav_pending
    en el siguiente run (antes de instanciar los radios). Usado por los elementos ACTIVOS."""
    st.session_state["_admin_nav_pending"] = (seccion, sub_label)
    st.rerun()


def lectura_ia(grupo: str):
    """v647 · El resumen del día (`resumen_dia`): el de hoy si ya está, o lo prepara (una vez al día por empresa). Cada
    punto, con su botón a donde se resuelve (elementos activos). Sin el asistente, los hechos de siempre, dicho."""
    from core import resumen_dia as RD
    from core.i18n import idioma
    _u = str((st.session_state.get("auth") or {}).get("usuario", ""))
    _id = idioma()
    res = RD.guardado(grupo, _id)
    mot = ""
    if res is None:
        with st.spinner(t("The assistant is preparing today's read…")):
            res, mot = RD.del_dia(grupo, _u, _id)
    if res is None:
        from core import admin_digest
        st.caption(t(":material/info: The assistant could not prepare today's read ({m}). These are the facts:", m=mot or "?"))
        try:
            st.markdown(maps.literal_md(admin_digest.digest_text(admin_digest.group_digest(grupo))).replace("\n", "  \n"))
        except Exception as e:
            logger.warning("projects_ui.lectura_ia: %s", e)
        return
    _ir = {"project": t("Open the project"), "absences": t("Go to Absences"), "time_fixes": t("Go to Time fixes"),
           "panel": t("Go to Panel"), "users": t("Go to Workers"), "invoices": t("Go to Invoices"),
           "expenses": t("Go to Expenses"), "prestart": t("Go to Pre-Start"),
           "whatsapp": t("Go to WhatsApp")}                       # v780 · IAS-13: era el único destino sin botón
    if res.get("titular"):
        st.markdown("**%s**" % maps.literal_md(res["titular"]))
    for i, p in enumerate(res.get("puntos") or []):
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.markdown((":red[:material/priority_high:] " if p["urgente"] else ":material/arrow_right: ")
                    + maps.literal_md(p["texto"]))
        if p["ir"] in _ir and c2.button(_ir[p["ir"]], key="ria_%d" % i, width="stretch"):
            if p["ir"] == "project":
                st.session_state["_admin_open_proj"] = p["obra"]
            else:
                st.session_state.pop("_admin_open_proj", None)
            _ir_a(*RD.DESTINOS[p["ir"]])
    st.caption(t("Prepared at {h} with the app's data, once a day for the whole office.", h=res.get("hora", "")))
    b1, b2 = st.columns(2)
    # ⚠️ v560 · «Refresh» GENERA otro con los datos de ahora (no solo borra el que había).
    if b1.button(t(":material/refresh: Refresh"), key=f"brief_ref_{grupo}"):
        with st.spinner(t("Preparing…")):
            from core import admin_digest
            try:
                admin_digest.group_digest.clear()     # los hechos, de ahora
            except Exception:
                pass
            _nuevo, _mot = RD.del_dia(grupo, _u, _id, rehacer=True)
        if _nuevo is None:                                       # v780 · IAS-13: salía otra vez el de antes, sin decir nada
            flash.aviso(t("It could not be prepared again ({m}): this is still the one from {h}.", m=_mot or "?", h=res.get("hora", "")))
        st.rerun()
    if b2.button(t(":material/send: Send it to me"), key=f"brief_send_{grupo}"):
        from core import notify
        try:
            rr = notify.notify_user(_u, f"🔔 Today's summary — {grupo}", RD.como_texto(res))
            if rr.get("email") or rr.get("telegram"):
                st.success(t(":material/send: Summary sent."))
            else:
                st.warning(t("Your user has no email/Telegram configured."))
        except Exception as e:
            st.error(f"It could not be sent: {e}")
    _cada_manana(grupo, _u, _id)


def _cada_manana(grupo, usuario, idioma):
    """v648 · «Every morning too»: cada persona lo pide PARA SÍ (`resumen_envio`); lo manda el PC de la oficina y, de
    respaldo, GitHub Actions, de 7 a 11 hora de la empresa. ⚠️ El cambio va en `on_change`, que corre ANTES del guion: el aviso de `flash` sale en esta misma
    pasada, y si no se pudo guardar, el interruptor vuelve a como estaba (en un callback sí se puede asignar)."""
    from core import resumen_envio as RE
    _k = f"brief_cada_dia_{grupo}"

    def _cambiar():
        _si = bool(st.session_state.get(_k))
        ok, msg = RE.suscribir(grupo, usuario, idioma, _si)
        if ok:
            flash.exito(msg)
        else:
            st.session_state[_k] = not _si
            flash.error(msg)

    _on = st.toggle(t(":material/schedule_send: Every morning too, by email or Telegram"), value=RE.suscrito(grupo, usuario),
                    key=_k, on_change=_cambiar,
                    help=t("Around {h}:00 your company's time, once a day, in the language the app is in when you tick it.",
                           h=RE.HORA_DESDE))
    if _on:
        _r = auth.get_user(usuario)
        if not (str(_r.get("Email", "")).strip() or str(_r.get("TelegramChatID", "")).strip()):
            st.caption(t(":material/warning: Your account has no email or Telegram, so nothing can reach you: ask the "
                         "office to add one in your record."))


# Documentos: tipos y permisos por rol
# ⚠️ Esta lista es SOLO para el desplegable de subida manual.
# NO se usa para filtrar lo que se ve: el admin ve TODOS los tipos.
# Hasta v134 la vista filtraba por aqui, asi que los documentos generados por
# la app con un tipo ausente de la lista desaparecian EN SILENCIO: los
# Pre-Start (tipo "prestart", v97) llevaban 36 versiones invisibles y los
# calculos (tipo "calculo", v129) nacieron invisibles.
# ⚠️ "plano" NO va aquí: subirlo por el uploader genérico solo lo guardaba en
# Drive sin extraer a PlanoJSON, así que las herramientas no lo veían (v156). El
# plano se carga SOLO desde 📐 Datos del plano (_cargar_plano), que sí extrae.
_DOC_SUBIR  = ["informe_cliente", "informe_admin", "matriz_survey",
               "foto", "certificado", "otro"]
_DOC_TIPOS  = _DOC_SUBIR + ["plano"]           # para VER (el plano se sigue mostrando)
# El campo consulta lo que usa en obra: incluye el Pre-Start que firma y los
# calculos (plomada, cortes) que ejecuta.
_CAMPO_VER  = {"plano", "informe_cliente", "matriz_survey", "foto",
               "prestart", "falsecar", "calculo"}
_CAMPO_SUBE = ["foto"]                                                # campo solo sube fotos


def _quien_ve(tipo) -> str:
    """v744 · B6 · Quién ve un archivo de Files: el campo, los tipos de `_CAMPO_VER`; la oficina, todos. No se decía en
    ningún sitio (ni al subir ni en la lista)."""
    return t("Visible to field") if str(tipo) in _CAMPO_VER else t("Office only")


def _quien_ve_antes(tipo) -> str:
    """v749 · Una revisión ANTERIOR no la ve el campo (D2a: solo la vigente); la de un tipo que el campo ve, la verá si
    vuelve a ser la vigente. Decía «Visible to field» (visto al medir v748)."""
    return t("Field sees it only if made current") if str(tipo) in _CAMPO_VER else t("Office only")
# v616 · lo que el campo puede subir: imágenes (HEIC/HEIF, las del iPhone; WEBP, las de Android)
_FOTO_EXT = ["jpg", "jpeg", "png", "webp", "heic", "heif"]
# Etiquetas legibles para el filtro de tipo del buscador (v165).
# v559 · «Informe admin» y «Matriz survey» seguían en español (visto en producción).
_TIPO_LABEL = {"plano": "Drawing", "informe_cliente": "Client report",
               "informe_admin": "Admin report", "matriz_survey": "Survey matrix",
               "foto": "Photos", "certificado": "Certificates",
               "prestart": "Pre-Start", "falsecar": "False car", "calculo": "Calculations",
               "otro": "Others"}
_TIPO_ORDER = ["plano", "informe_cliente", "informe_admin", "matriz_survey",
               "calculo", "prestart", "falsecar", "foto", "certificado", "otro"]
# Reabrir un cálculo en su herramienta (v148): solo estas 4 guardan entradas.
# v299: IDs de las SUB-pestañas de 🛠 Herramientas en la shell (`home_ui._SUBSECCIONES`),
# no las etiquetas de la nav vieja — esa nav se borró.
_CALC_NAV   = {"plomada": "🔩 Plomada", "rieles": "✂️ Rieles",
               "buffers": "🛡 Buffers", "belting": "🎗 Belting"}


def _a_fecha(v):
    """Texto de la hoja -> date, o None. Acepta lo que haya guardado de antes.

    ⚠️ Hasta v149 estas fechas eran `text_input` LIBRE y `project_schedule` hacia
    `.split("-")` con un `except` que caia a **hoy sin avisar**: escribir
    "16/07/2026" desplazaba el cronograma entero al dia 0 y falseaba curva S,
    retraso, proyeccion y radar del admin, en silencio.
    """
    from core.num import parse_date               # v767 · A15: UNA manera de leer una fecha
    return parse_date(v)


def _iso(d) -> str:
    """date -> 'YYYY-MM-DD' (el unico formato que `project_schedule` sabe leer)."""
    try:
        return d.isoformat()
    except Exception:
        return ""


def _fecha_corta(v) -> str:
    """'2026-07-16 07:44:29' -> '16/07 07:44'. Devuelve '' si no se puede."""
    s = str(v or "").strip()
    if len(s) >= 16 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]} {s[11:16]}"
    return s[:16]


def _cargar_plano(pid: str):
    """Sube el PDF del plano Y extrae sus datos a PlanoJSON (v156).

    ⚠️ El bug: subir el plano por el uploader genérico de 📎 Documentos solo lo
    guardaba en Drive; NO extraía a PlanoJSON, que es lo ÚNICO que leen las
    herramientas. Así que el plano quedaba invisible para ellas. Aquí se hace lo
    mismo que al crear el proyecto: subir + extraer + guardar.
    """
    with st.expander(t(":material/upload: Upload / update the project drawing"), key=f"exp_planoup_{pid}"):
        st.caption(t("Upload the PDF and its data is extracted so the tools can use it without asking for the drawing again. It takes about 1 min."))
        _gp = int(st.session_state.get(f"_planoup_gen_{pid}", 0))        # v779 · PRA-07: tras un fallo, la caja nace vacía
        _pdf = st.file_uploader(t("Drawing PDF"), type=["pdf"], key=f"planoup_{pid}" + (f"_{_gp}" if _gp else ""))
        _idk = f"planoup_id_{pid}"
        if _pdf is not None and st.session_state.get(_idk) != plan_store.huella(_pdf):     # v761 · A2
            _barra = st.progress(0.0, text=t("Reading the drawing…"))
            try:
                res = plan_data.extraer_todo(
                    _pdf, progreso=lambda fr, txt: _barra.progress(
                        min(1.0, fr), text=f"Reading the drawing… {txt}"))
                # ⚠️ v710 · cuánto se leyó (`plan_data.calidad`): un PDF del que no se lee NADA no pisa los datos que
                # la obra ya tenía (antes los sustituía por vacío y decía «it feeds your 5 technical tools»)
                # v754 · D6: la altura del riel escrita a mano se queda si el plano nuevo trae el mismo riel (antes de
                # medir cuánto se leyó: con ella, el plano queda entero; sin riel en el plano no cambia nada)
                res = plan_data.conservar_altura_riel(res, plan_data.del_proyecto(pid))
                _cal = plan_data.calidad(res)
                _sin_drive = False
                if _cal != "nada":
                    # 1) Datos → PlanoJSON (lo que leen las herramientas)
                    # ⚠️ v779 · PRA-07: mirando si se guardó. Salía «it feeds your 5 technical tools» y las herramientas seguían
                    # pidiendo el PDF; y como ya constaba como leído, subirlo otra vez no hacía nada
                    _okd, _msgd = plan_data.guardar(pid, res)
                    if not _okd:
                        flash.error(t("The drawing was read, but its data could NOT be saved: {e} Upload it again.", e=_msgd))
                        st.session_state.pop(_idk, None)
                        st.session_state[f"_planoup_gen_{pid}"] = int(st.session_state.get(f"_planoup_gen_{pid}", 0)) + 1
                        st.rerun()
                    # 2) El PDF a Drive + registro como documento (best-effort)
                    try:
                        if drive_store.is_configured():
                            _fid = drive_store.upload(pid, _pdf.name, _pdf.getvalue(),
                                                      "application/pdf")
                            # v742 · LANZA si la fila no se escribe: es el mismo «no se archivó» de abajo
                            P.registrar_documento(pid, _pdf.name, "plano", _fid,
                                                  st.session_state.get("auth", {}).get("usuario", ""))
                    except Exception as e:
                        # Los DATOS del plano (PlanoJSON) ya se guardaron arriba, que es
                        # lo que leen las herramientas; archivar el PDF es accesorio y no
                        # debe tumbar la carga. Pero mudo no: el usuario subió un PDF y
                        # luego no lo encuentra en 📎 Archivos sin saber por qué.
                        logger.warning("projects_ui: el PDF del plano no se archivó: %s", e)
                        _sin_drive = True
                _barra.empty()
                st.session_state[_idk] = plan_store.huella(_pdf)   # guarda v112; v761 · por el contenido
                # ⚠️ v710 · todo por `flash`: lo pintado con `st.info` justo antes del `st.rerun()` no se veía nunca
                if _cal == "nada":
                    flash.error(t(":material/error: Nothing could be read from this drawing (0 of {t} dimensions): "
                                  "it may be a scan or not a lift drawing. Nothing was changed on this project.",
                                  t=int(res.get("n_total") or 17)))
                elif _cal == "parcial":
                    flash.aviso(t(":material/warning: Drawing uploaded, **partly read** ({n} of {t} dimensions): the "
                                  "tools will ask for what is missing.", n=int(res.get("n_params") or 0),
                                  t=int(res.get("n_total") or 17)))
                else:
                    flash.exito(t(":material/check_circle: Drawing uploaded — it feeds your 5 technical tools."))
                # v730 · B1 (A08 de Codex): el plano dice otras paradas que la obra — se dice al subirlo (y la ficha lo
                # sigue diciendo arriba, con el botón a Data, mientras no coincidan)
                if _cal != "nada":
                    try:
                        _dif_ns = plan_data.ns_distinto(P.get_project(pid) or {}, res)
                    except Exception:
                        _dif_ns = None
                    if _dif_ns:
                        flash.aviso(t(":material/warning: The drawing says **{a} stops** and this project has **{b}**. "
                                      "If the drawing is right, change it in Data.", a=_dif_ns[0], b=_dif_ns[1]))
                if _sin_drive:
                    flash.aviso(t(":material/info: The drawing data was saved, but **the PDF could not be filed** "
                                  "in the project Files."))
                st.rerun()
            except Exception as e:
                _barra.empty()
                st.error(f"The drawing could not be read: {e}")


def _nota_opcional(h: dict, label: str) -> str:
    """v753 · El chip gris de un dato opcional: `nota_opcional` puede ser una por herramienta o una por dato (Belting:
    los del caso II y los ascensores dicen cosas distintas)."""
    nota = h.get("nota_opcional")
    if isinstance(nota, dict):
        nota = nota.get(label)
    return nota or t("not read · case II only")


def _plano_herramientas_html(datos) -> str:
    """Tabla: qué le da el plano a CADA una de las 5 herramientas técnicas (v175).

    El plano alimenta las cinco por igual; se muestran juntas para que no parezca
    que solo cuentan los 17 parámetros del survey.
    """
    filas = []
    for h in plan_data.por_herramienta(datos):
        chips = []
        for label, val in h["items"]:
            if val not in (None, ""):
                chips.append(
                    '<span style="display:inline-block;background:#e8f5e9;color:#1b5e20;'
                    'border-radius:6px;padding:2px 8px;margin:2px 3px;font-size:12px;">'
                    f'{label}: <b>{_esc_html(str(val))}</b></span>')   # v753 · los nombres de ascensor son texto del PDF
            elif label in (h.get("opcionales") or ()):     # v739 · no es una falta: gris y sin ⚠
                chips.append(
                    '<span style="display:inline-block;background:#f1f3f5;color:#6b7280;'
                    'border-radius:6px;padding:2px 8px;margin:2px 3px;font-size:12px;">'
                    f'{label}: {_nota_opcional(h, label)}</span>')
            else:
                chips.append(
                    '<span style="display:inline-block;background:#fdecea;color:#b71c1c;'
                    'border-radius:6px;padding:2px 8px;margin:2px 3px;font-size:12px;">'
                    f'{label}: {_MI('warning','#e0a021')} {t("missing")}</span>')
        filas.append(
            '<tr><td style="padding:6px 10px;white-space:nowrap;font-weight:600;'
            'vertical-align:top;border-bottom:1px solid #eef1f5;">'
            f'{h["tool"]}</td><td style="padding:5px 6px;border-bottom:1px solid #eef1f5;">'
            f'{"".join(chips)}</td></tr>')
    return ('<table style="border-collapse:collapse;width:100%;margin:4px 0 8px;">'
            + "".join(filas) + "</table>")


def _cual_ascensor_obra(datos: dict, clave: str):
    """v775 · SUR-13: un plano con dos ascensores distintos (las cabinas en espejo): cuál es el de ESTA obra. Devuelve los datos con
    sus cotas al pulsar «Use this lift», o None. Lo dice la oficina una vez y las herramientas no preguntan."""
    cs = (datos or {}).get("cabinas") or []
    if not cs:
        return None
    _ya = datos.get("cabina")
    with st.container(border=True, key=f"cpx_cabina_{clave}"):
        st.markdown(t(":material/swap_horiz: **This drawing has {n} different lifts side by side**", n=len(cs)))
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        i = c1.radio(t("Which one is this project?"), list(range(len(cs))), index=_ya if isinstance(_ya, int) else None,
                     format_func=lambda j: plan_data.nombre_cabina(cs[j], j, len(cs)),
                     key=edicion.clave(f"cabina_{clave}", str(cs)))
        if c2.button(t("Use this lift"), key=f"cabina_ok_{clave}", type="primary", width="stretch",
                     disabled=i is None or i == _ya):
            return plan_data.elegir_cabina(datos, i)
    return None


def _altura_riel_a_mano(datos: dict, clave: str):
    """v754 · #9/D6 del tracker: el riel del plano no está en el catálogo de rieles, y el catálogo solo lo edita el
    propietario. La oficina escribe la altura del diente de ESE riel para ESTA obra: al pulsar «Use for this project»
    devuelve los datos del plano con ella (`plan_data.poner_altura_riel`); si no, None. Sin riel fuera del catálogo, no
    pinta nada."""
    r = plan_data.riel_sin_catalogo(datos)
    if not r:
        return None
    from core import glosario
    from core.maps import literal_md
    from core.num import medida
    with st.container(border=True, key=f"cpx_rail_mano_{clave}"):
        st.markdown(t(":material/straighten: **RAIL for {r}** · not in the rail catalogue", r=literal_md(r)))
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        v = c1.number_input(t("Tooth height from the back (mm)"), min_value=0.0, step=0.5, key=f"rail_mano_{clave}",
                            help=glosario.ayuda("RAIL"))
        _ok = c2.button(t("Use for this project"), key=f"rail_mano_ok_{clave}", type="primary", width="stretch")
        st.caption(t("It stays with this project. The owner is told, to add {r} to the catalogue.", r=literal_md(r)))
        if _ok:
            if medida(v) <= 0:
                st.warning(t("Type the tooth height first."))
                return None
            return plan_data.poner_altura_riel(datos, v, st.session_state.get("auth", {}).get("usuario", ""))
    return None


def _plano_section(pid: str, prj: dict):
    """Qué se leyó del plano de este proyecto (columna PlanoJSON, v137) + cargarlo.

    ⚠️ El dato existía desde v137 y solo se poblaba **al crear el proyecto**. Un
    proyecto creado sin plano no tenía forma de recibirlo (subirlo en Documentos
    NO extraía), así que las herramientas no lo veían nunca. Ahora se carga aquí.
    """
    datos = plan_data.del_proyecto(pid)
    st.markdown(t("**:material/description: Drawing data**"))
    if not datos:
        st.caption(t("This project has no saved drawing data, so the tools will ask whoever uses them for the PDF. Upload it here once and they will stop asking."))
        _cargar_plano(pid)
        return

    st.caption(t("A single drawing feeds **your 5 technical tools** — all of them equally:"))
    st.markdown(_plano_herramientas_html(datos), unsafe_allow_html=True)
    from core import plan_ui
    plan_ui.avisar_dudas(datos)                          # v775 · SUR-02/SUR-13
    _nuevo = _cual_ascensor_obra(datos, pid)
    if _nuevo is not None:
        ok, msg = plan_data.guardar(pid, _nuevo)
        if ok:
            flash.exito(t(":material/check_circle: Saved: the tools use the dimensions of that lift."))
            st.rerun()
        st.error(msg)
    if not (datos.get("faltan") or []):
        st.caption(t(":material/check_circle: The drawing gave everything the tools need."))
    # v754 · D6: el riel que el catálogo no tiene, su altura para ESTA obra
    _nuevo = _altura_riel_a_mano(datos, pid)
    if _nuevo is not None:
        ok, msg = plan_data.guardar(pid, _nuevo)
        if ok:
            flash.exito(t(":material/check_circle: RAIL {a} mm for {r}: saved with this project. The tools use it.",
                          a=f"{_nuevo['rail_altura']:g}", r=str(_nuevo.get("rail") or "")))
            st.rerun()
        st.error(msg)

    par = datos.get("params") or {}
    if par:
        # v754 · visto de paso: el título iba sin `t()` (las cabeceras las pone en inglés `tabla.cfg`, v450)
        with st.expander(t("See the {n} drawing parameters", n=len(par))):
            st.dataframe(pd.DataFrame([{"Parameter": k, "Valor": v}
                                       for k, v in sorted(par.items())]),
                         hide_index=True, width="stretch", column_config=tabla.cfg())
    _cargar_plano(pid)


def _galeria_fotos(fotos, pid, por_pagina=6, puede_borrar=False):
    """Miniaturas de las fotos de obra.

    El campo **solo puede subir fotos**: son la unica ventana del admin a la obra
    y hasta ahora salian como una fila de texto (`📷 foto.jpg · foto`).
    Paginada a proposito: cada miniatura es una descarga de Drive, asi que
    mostrarlas todas de golpe es justo el problema que evita el resto de la
    seccion (ver `_archivos_section`).
    """
    kver = f"_fotos_n_{pid}"
    n_ver = int(st.session_state.get(kver, por_pagina))
    st.markdown(f"**:material/photo_camera: Site photos** — {len(fotos)}")
    visibles = fotos[:n_ver]
    for fila in range(0, len(visibles), 3):
        cols = st.columns(3)
        for c, d in zip(cols, visibles[fila:fila + 3]):
            did = str(d.get("DriveID", ""))
            with c:
                _b = None
                try:
                    _b = drive_store.download(did)     # cacheado 5 min
                    st.image(_b, width="stretch")
                except Exception:
                    st.caption(t(":material/broken_image: not available"))
                pie = str(d.get("Name", ""))
                # v559 · quién la subió por su NOMBRE: salía el login.
                _por = str(d.get("UploadedBy") or "")
                st.caption(f"{pie[:26]}\n\n{_fecha_corta(d.get('Date'))}"
                           + (f" · {_etq_us([_por]).get(_por, _por)}" if _por else ""))
                # Reutiliza los bytes ya bajados para la miniatura: descarga directa
                # de la foto sin una segunda llamada a Drive.
                if _b is not None:
                    st.download_button(":material/download:", data=_b, file_name=pie or f"{did}.jpg",
                                       key=f"fdl_{pid}_{did}", width="stretch")
                # v779 · PRB-14: la oficina la borra (con pregunta, como un documento). Una foto repetida, de otra obra o con algo que no
                # debía salir se quedaba para siempre a la vista de toda la cuadrilla
                if puede_borrar and did:
                    _kc = f"_arch_conf_{pid}"
                    if st.session_state.get(_kc) != did:
                        if st.button(t(":material/delete: Delete"), key=f"fdel_{pid}_{did}", width="stretch", type="tertiary"):
                            st.session_state[_kc] = did
                            st.rerun()
                    else:
                        st.caption(t("Delete this photo? It cannot be undone."))
                        if st.button(t("Yes, delete it"), key=f"fdel_si_{pid}_{did}", width="stretch", type="primary"):
                            st.session_state[f"_arch_borrar_{pid}"] = {"did": did, "nombre": pie, "rev": str(d.get("Rev", "") or "").strip()}
                            st.session_state.pop(_kc, None)
                            st.rerun()
                        if st.button(t("Cancel"), key=f"fdel_no_{pid}_{did}", width="stretch"):
                            st.session_state.pop(_kc, None)
                            st.rerun()
    if len(fotos) > n_ver:
        if st.button(f"See {min(por_pagina, len(fotos) - n_ver)} more "
                     f"({len(fotos) - n_ver} left)", key=f"masfotos_{pid}"):
            st.session_state[kver] = n_ver + por_pagina
            st.rerun()


def _archivos_section(pid: str):
    """:material/attach_file: Archivos: UNA lista buscable de todo lo del proyecto (v165).

    Antes eran DOS sub-secciones (Documentos y Cálculos) con tres selectores
    distintos y listas planas: con muchos archivos, encontrar uno era el problema.
    Ahora hay una sola lista con búsqueda por nombre, filtro por tipo (con
    contadores) y orden, que reduce a la vez la tabla, la galería y el descargador.

    `list_documents` ya es la UNIÓN de todo (informes, matriz, fotos, pre-starts y
    los PDF de cálculos, que `toolruns.registrar` archiva como documento tipo
    "calculo" con el MISMO DriveID que su fila). Se casa cada cálculo con su
    toolrun por DriveID para ofrecer «reabrir en la herramienta» sin duplicarlo.
    """
    from collections import Counter
    st.markdown(t("**:material/folder: Files**"))
    if not drive_store.is_configured():
        st.caption(t(":material/lock: Drive storage is not configured (the `[gdrive]` secrets are missing)."))
        return
    # ⚠️ v559 · El borrado CONFIRMADO se ejecuta aquí, ANTES de pintar la lista (acción
    # diferida, trampa 37): el botón solo apunta y relanza. Y la tabla nace con otra
    # clave: la selección es un NÚMERO de fila y, con un archivo menos, apuntaría al de
    # al lado (trampa 31: soltar la clave no le llega al navegador).
    _kb = f"_arch_borrar_{pid}"
    _pend = st.session_state.pop(_kb, None)
    if _pend:
        # v782 · B32 (BG15 de Codex): Drive tarda (13 s medidos) y no se veía nada. Un `toast` se ve estés donde estés de la página
        st.toast(t("Deleting «{x}»…", x=_pend.get("nombre") or t("file")), icon=":material/delete:", duration="long")
        try:
            _did = _pend.get("did")
            # ⚠️ v748 · D2b · «Make current» copia una revisión con el MISMO archivo: si otra fila lo usa, el archivo
            # se queda en Drive y solo se quita esta revisión
            _otras = bool(_did) and sum(1 for r in P.list_documents(pid)
                                        if str(r.get("DriveID", "")).strip() == str(_did)) > 1
            # ⚠️ v742 · si Drive NO lo borra, la fila se queda: se borraba igual y el archivo seguía en Drive sin que
            # Files lo enseñara (OL04 de Codex). `delete` da True también si ya no existía (404): el reintento sirve.
            if _did and not _otras and not drive_store.delete(_did):
                _ok, _msg = False, t("Drive did not delete «{x}»: it is still in Files. Try again.",
                                     x=_pend.get("nombre") or t("file"))
            else:
                # v748 · D2c · SOLO esta revisión (su letra tal cual está en la hoja): la anterior vuelve a ser la vigente
                _ok, _msg = P.delete_document_record(pid, _did, rev=_pend.get("rev"))
            if _ok:
                # v749 · con revisiones, CUÁL se borró: «Make current» copia el archivo y el nombre puede ser el de
                # la que se queda (decía ««x» deleted.» con la A, del mismo nombre, aún en la lista)
                if _pend.get("antes"):
                    flash.exito(t("Rev {r} of «{x}» deleted. Rev {p} is the current one again.",
                                  r=_pend.get("letra") or _pend.get("rev") or "?",
                                  x=_pend.get("nombre") or t("file"), p=_pend["antes"]))
                else:
                    flash.exito(t("«{x}» deleted.", x=_pend.get("nombre") or t("file")))
                if _did and not _otras:
                    toolruns.decidir_por_drive(_did, st.session_state.get("auth", {}).get("usuario", ""))
            else:
                flash.error(_msg)
        except Exception as ex:
            flash.error(t("It could not be deleted: {e}", e=ex))
        st.session_state[f"_arch_gen_{pid}"] = st.session_state.get(f"_arch_gen_{pid}", 0) + 1
        st.rerun()
    a = st.session_state.get("auth", {})
    rol, usuario = a.get("rol", ""), a.get("usuario", "")
    _oficina = rol in ("administrator", "owner")
    # v748 · D2a · «Save as Rev X», diferido como el borrado (trampa 37): el botón guarda el archivo y relanza; aquí,
    # antes de pintar la lista, se sube y se registra
    _rn = st.session_state.pop(f"_arch_revnueva_{pid}", None)
    if _rn and _oficina:
        fid = None
        try:
            fid = drive_store.upload(pid, _rn["nombre"], _rn["bytes"], _rn["mime"])
        except Exception as ex:
            flash.error(t("It could not be uploaded: {e}", e=ex))
        if fid:
            ok, res = P.add_revision(pid, _rn["doc"], _rn["nombre"], _rn["tipo"], fid, usuario)
            st.session_state[f"_arch_revgen_{pid}"] = st.session_state.get(f"_arch_revgen_{pid}", 0) + 1
            if ok:
                flash.exito(t("«{x}» is now Rev {r}, the current one. The earlier ones are under «Earlier "
                              "revisions».", x=_rn["nombre"], r=res))
                st.session_state[f"_arch_gen_{pid}"] = st.session_state.get(f"_arch_gen_{pid}", 0) + 1
            else:
                # el archivo ya está en Drive: se reintenta SOLO el registro (v742), arriba de la lista
                st.session_state[f"_arch_revsinreg_{pid}"] = {
                    "fid": fid, "nombre": _rn["nombre"], "tipo": _rn["tipo"], "doc": _rn["doc"], "de": _rn["de"],
                    "error": res}
        st.rerun()
    # v748 · D2b · «Make current», diferido como el borrado (trampa 37): el botón solo apunta y relanza
    _hz = st.session_state.pop(f"_arch_hacer_{pid}", None)
    if _hz and _oficina:
        _ok, _res = P.make_current(pid, _hz.get("doc"), _hz.get("rev"), usuario)
        if _ok:
            flash.exito(t("Rev {r} («{x}») is the current one again, as Rev {n}. Nothing was deleted.",
                          r=_hz.get("rev"), x=_hz.get("nombre") or t("file"), n=_res))
        else:
            flash.error(_res)
        st.session_state[f"_arch_gen_{pid}"] = st.session_state.get(f"_arch_gen_{pid}", 0) + 1
        st.rerun()
    _revision_sin_registro(pid, usuario)
    es_campo     = rol == "field"
    # Admin/propietario: ver_tipos = None -> SIN filtro (un tipo nuevo generado por
    # la app no vuelve a desaparecer de la vista, v134). El campo ve lo suyo.
    ver_tipos    = _CAMPO_VER if es_campo else None
    sube_tipos   = _CAMPO_SUBE if es_campo else _DOC_SUBIR
    puede_borrar = rol in ("administrator", "owner")

    # ── Unir documentos + cálculos reabribles sin PDF (casados por DriveID) ──
    # v748 · D2 · UNA fila por documento, con su revisión VIGENTE (`P.documentos`). El campo ve un documento solo si su
    # vigente es de lo suyo, y nunca las anteriores (D2a): una vieja «Visible to field» no se cuela por debajo de una
    # vigente «Office only».
    grupos = [g for g in P.documentos(pid)
              if ver_tipos is None or str(g["actual"].get("Type", "")) in ver_tipos]
    runs = toolruns.list_for(pid) if toolruns.is_configured() else []
    runs_by_drive = {str(r.get("DriveID", "")).strip(): r
                     for r in runs if str(r.get("DriveID", "")).strip()}
    entries, casados = [], set()
    for g in grupos:
        d    = g["actual"]
        tipo = str(d.get("Type", ""))
        did  = str(d.get("DriveID", "")).strip()
        run  = runs_by_drive.get(did) if tipo == "calculo" else None
        if run:
            casados.add(did)
        entries.append({
            "tipo": tipo, "label": _TIPO_LABEL.get(tipo, tipo or t("other")),
            "nombre": str(d.get("Name", "")), "fecha": str(d.get("Date", "")),
            "por": str(d.get("UploadedBy", "")), "did": did,
            "resumen": str(run.get("Summary", "")) if run else "",
            "doc": d, "run": run,
            # v748 · las anteriores solo viajan para la oficina (el campo no las ve ni las busca)
            "grupo": g if not es_campo else {**g, "anteriores": []},
            "rev": P.rev_de(d), "n_revs": len(g["revs"]),
            "antes_nombres": [] if es_campo else [str(r.get("Name", "")) for r in g["anteriores"]]})
    # Cálculos con entradas guardadas pero SIN PDF archivado (Drive estaba caído):
    # no son un "archivo" descargable, pero sí se pueden reabrir. No se pierden.
    if ver_tipos is None or "calculo" in ver_tipos:
        for r in runs:
            did = str(r.get("DriveID", "")).strip()
            if did and did in casados:
                continue
            if not toolruns.entradas_de(r):
                continue
            h = str(r.get("Tool", ""))
            entries.append({
                "tipo": "calculo", "label": _TIPO_LABEL["calculo"],
                "nombre": (f"{toolruns.HERRAMIENTAS.get(h, '')} "
                           f"{str(r.get('Summary', ''))[:40]}").strip(),
                "fecha": str(r.get("Date", "")), "por": str(r.get("User", "")),
                "did": did, "resumen": str(r.get("Summary", "")),
                "doc": None, "run": r})
    # v559 · quién lo subió, por su NOMBRE (el login se queda para buscar por él). v748 · también el de cada revisión
    # anterior, para su línea del historial.
    _nom_por = _etq_us(sorted({e["por"] for e in entries if e["por"]}
                              | {str(r.get("UploadedBy", "")) for e in entries
                                 for r in (e.get("grupo") or {}).get("anteriores", []) if r.get("UploadedBy")}))
    for e in entries:
        e["por_n"] = _nom_por.get(e["por"], e["por"])
        e["noms"] = _nom_por

    if not entries:
        st.caption(t("No files yet."))
        _subir_documento(pid, es_campo, sube_tipos, usuario)
        return

    # v626 · La campana trae aquí: que la lista diga cuál es, no solo que hay algo
    # ⚠️ v633 · Marcados EN la tabla: el nombre lleva el minuto, y dos del mismo minuto no se
    # distinguían (medido). Y la campana baja hasta este aviso (`_bajar_cpx_arch_espera`).
    def _espera(e):
        return (puede_borrar and bool(e.get("run")) and bool(e.get("did"))
                and bool(toolruns.datos_de(e["run"]).get("por_decidir")))

    _esperan = sum(1 for e in entries if _espera(e))
    if _esperan:
        with st.container(key="cpx_arch_espera"):
            _bajar_a("cpx_arch_espera", "_bajar_cpx_arch_espera", bloque="start")
            st.info(t(":material/rule: A survey from the field is waiting for your decision: tap the "
                      "row marked ⏳.") if _esperan == 1 else
                    t(":material/rule: {n} surveys from the field are waiting for your decision: tap "
                      "the rows marked ⏳.", n=_esperan))

    # ── Barra para acotar: buscar + tipo (con contadores) + orden ──
    cuenta = Counter(e["tipo"] for e in entries)
    tipos = ["Todos"] + [t for t in _TIPO_ORDER if t in cuenta] \
            + [t for t in cuenta if t not in _TIPO_ORDER]

    def _tlabel(_tp):
        return (f"{t('All')} ({len(entries)})" if _tp == "Todos"
                else f"{_TIPO_LABEL.get(_tp, _tp)} ({cuenta[_tp]})")

    # ⚠️ El VALOR de cada opción se queda en español porque se compara abajo
    # (`orden == "Más reciente"`). Traducir la opción y no la comparación deja la
    # rama MUERTA sin dar ningún error — el fallo real de v442. Se traduce el
    # display con `format_func`, que es lo único que se ve.
    _ORD = {"Más reciente": "Newest", "Más antiguo": "Oldest",
            "Name A–Z": "Name A–Z", "Type": "Type"}

    c1, c2, c3 = st.columns([2, 1.5, 1.5])
    # v782 · B6 (V15 de Codex) · los tres, recordados al volver a la obra: abrir un cálculo desde aquí y volver los vaciaba
    q = c1.text_input(t(":material/search: Search"), key=f"arch_q_{pid}",
                      placeholder=t("name, type…"), persist_state="session").strip()
    # v749 · el recuento cambia al subir o borrar: sin esto la caja decía «All (18)» con 19 y el clic siguiente quitaba
    # el filtro elegido (visto al medir v748)
    ui.etiquetas_al_dia(f"arch_t_{pid}", tipos, _tlabel)
    tsel = c2.selectbox(t("Type"), tipos, format_func=_tlabel, key=f"arch_t_{pid}", persist_state="session")
    orden = c3.selectbox(t("Order"), list(_ORD), format_func=lambda o: t(_ORD[o]),
                         key=f"arch_o_{pid}", persist_state="session")

    vis = entries
    if tsel != "Todos":
        vis = [e for e in vis if e["tipo"] == tsel]
    if q:
        # v743 · sin acentos ni mayúsculas (A7), la regla de `busqueda`
        vis = [e for e in vis
               if busqueda.contiene(q, e['nombre'], e['label'], e['resumen'], e['por'], e['por_n'],
                                    *e.get("antes_nombres", []))]   # v748 · el nombre de una revisión anterior
    if orden == "Más reciente":
        vis = sorted(vis, key=lambda e: e["fecha"], reverse=True)
    elif orden == "Más antiguo":
        vis = sorted(vis, key=lambda e: e["fecha"])
    elif orden == "Name A–Z":
        vis = sorted(vis, key=lambda e: e["nombre"].lower())
    else:
        vis = sorted(vis, key=lambda e: (e["label"], e["fecha"]))

    if len(vis) != len(entries):
        st.caption(f"Showing **{len(vis)}** of {len(entries)} files.")

    # ── Galería de fotos (solo las que pasan el filtro; sigue siendo lazy) ──
    fotos = [e["doc"] for e in vis if e["tipo"] == "foto"]
    if fotos:
        _galeria_fotos(fotos, pid, puede_borrar=_oficina)
        st.markdown("")

    # ── Tabla del resto: CLICABLE — tocar una fila muestra su descarga ──
    # La descarga sigue siendo lazy: `st.download_button(data=…)` evalúa `data` al
    # renderizar, así que un botón por fila bajaría TODO Drive en cada pasada (el
    # problema de v147). Con selección de fila, solo se descarga la elegida.
    resto = [e for e in vis if e["tipo"] != "foto"]
    # v748 · D2 · la columna «Rev» solo si algún documento tiene más de una: «B · 2 revs» (al campo, solo la letra)
    _con_rev = any(e.get("n_revs", 1) > 1 for e in resto)

    def _rev_txt(e):
        if e.get("n_revs", 1) <= 1:
            return ""
        return e["rev"] if es_campo else t("{r} · {n} revs", r=e["rev"], n=e["n_revs"])

    if resto:
        _ev = st.dataframe(pd.DataFrame([{
            "Archivo": ("⏳ " if _espera(e) else "") + e["nombre"],
            **({"Rev": _rev_txt(e)} if _con_rev else {}),
            "Tipo": e["label"],
            # v744 · B6: quién lo ve (al campo no le dice nada: solo ve lo suyo)
            **({} if es_campo else {"Who sees it": _quien_ve(e["tipo"])}),
            "Uploaded by": e["por_n"], "Fecha": _fecha_corta(e["fecha"]),
        } for e in resto]), hide_index=True, width="stretch",
            # ⚠️ v592 · `single-cell`: con `single-row` tocar el nombre solo ENMARCABA la celda
            # y no salía nada (visto en producción); había que dar con la casilla de la izquierda.
            on_select="rerun", selection_mode="single-cell",
            # v771 · PRA-17: con las filas que se ven (y su revisión); al filtrar, la 2 pasaba a ser otra
            key=edicion.de_filas(f"arch_tbl_{pid}_{st.session_state.get(f'_arch_gen_{pid}', 0)}",
                                 [f"{e.get('did')}|{e.get('nombre')}|{e.get('rev', '')}" for e in resto]),
            column_config=tabla.cfg())
        st.caption(t(":material/touch_app: Tap a row to download or reopen that file."))
        try:
            _s = _ev.selection
            _rows = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
        except Exception:
            _rows = []
        # Clamp: si cambiaste el filtro con una fila elegida, el índice podría
        # apuntar fuera de la lista actual — no abrir un archivo equivocado.
        if _rows and _rows[0] < len(resto):
            _e = resto[_rows[0]]
            # ⚠️ v633 · Las acciones salen debajo y la vista no bajaba: una vez por fila elegida.
            _sel = f"{pid}|{_e.get('did')}|{_e.get('nombre')}|{_e.get('fecha')}"
            if st.session_state.get("_arch_sel") != _sel:
                st.session_state["_arch_sel"] = _sel
                st.session_state["_bajar_cpx_arch_acc"] = True
            with st.container(key="cpx_arch_acc"):
                _bajar_a("cpx_arch_acc", "_bajar_cpx_arch_acc")
                _acciones_archivo(pid, _e, puede_borrar)
        else:
            st.session_state.pop("_arch_sel", None)        # v634 · como `_gu_tocado`

    if not vis:
        st.info(t("No file matches the filter."))

    _subir_documento(pid, es_campo, sube_tipos, usuario)


def _cargar_en_survey(pid, prj, grupo, params, matriz):
    """Deja parámetros y matriz en el Survey, listos para calcular (lo guardado en la obra, o
    el survey de campo que la oficina va a revisar, v625)."""
    # v534 · Se carga A PROPÓSITO: el Survey no lo olvida al pintarse aunque
    # la última vez estuviera con otra obra. v539 · Y es de ESTE proyecto:
    # elegirlo luego en el selector no deja que el plano pise lo cargado.
    from core import estado_vivo as _ev
    # ⚠️ v776 · HER-08 (como las otras cuatro): lo que hubiera en el Survey, fuera antes: era de otra obra, y lo que este no trae se
    # quedaba. Y nada de esto lo puso el plano (HER-03): uno nuevo no lo pisa, y el rótulo dice si no coincide.
    from core import plan_ui as _PUI
    _ev.olvidar("sv")
    _PUI.olvidar_puesto("sv")
    _ev.respetar("sv", pid)
    for k, v in params.items():
        try:
            st.session_state[f"inp_{k}"] = float(v)
        except Exception:
            pass
    if params.get("NS"):
        try:
            st.session_state["ns"] = int(float(params["NS"]))
        except Exception:
            pass
    if matriz:
        try:
            st.session_state["survey_df"] = pd.DataFrame(matriz)
            # v542 · Matriz nueva para el navegador: si no, las celdas
            # tecleadas en el survey anterior quedaban ENCIMA de la de la obra.
            _ev.tabla_nueva("sv")
        except Exception:
            pass
    st.session_state["proyecto"]  = str(prj.get("Name", ""))
    st.session_state["ingeniero"] = P.head_installers_label(prj, grupo)
    st.session_state["_rebuilt_from"] = str(prj.get("Name", ""))
    st.session_state.pop("_rebuilt_campo", None)        # v688 · lo de la obra; el del campo lo pone `_decidir_survey`
    # ⚠️ v681 · H13 del ciclo 4: también la CONFIGURACIÓN (muro limitante, su parada y lado, omega, lado del
    # desplazamiento, controlador). Sin ella el muro volvía a «N» y recalcular daba otro caso y otra solución. La aplica
    # el Survey antes de crear sus controles (`_cfg_pendiente_sv`), con la misma equivalencia que el Excel.
    from core.survey_calc import cfg_de_params
    st.session_state["_cfg_pendiente_sv"] = cfg_de_params(params)
    # v775 · SUR-10: y la solución que se eligió (con un empate, al recalcular salía la recomendada, que puede ir al otro lado)
    st.session_state["_sv_sol_guardada"] = ((params.get("SOL_RL"), params.get("SOL_FB"))
                                            if params.get("SOL_RL") not in (None, "") else None)
    # v681 · H12: y la obra elegida en el Survey, para que lo regenerado lleve su identidad (antes quedaba «— no project —»)
    st.session_state["pl_prj_sv"] = f"{prj.get('Name')} ({pid})"
    # v751 · D1: lo cargado trae SU lado Omega: el del plano no lo pisa (se aplica una vez por obra)
    st.session_state["_sv_omega_obra"] = str(pid)


def _decidir_survey(pid, did, run):
    """v625 · El survey del campo en una obra que ya tenía uno: aquí decide la oficina. Cargarlo
    NO sustituye nada: lo sustituye guardarlo desde el Survey, después de verlo calculado."""
    pendiente = bool(toolruns.datos_de(run).get("por_decidir"))
    _usr = st.session_state.get("auth", {}).get("usuario", "")
    if pendiente:
        st.info(t(":material/rule: Saved from the field on a project that already had a survey, "
                  "so it did not replace it. Load it to review it: the project's survey only "
                  "changes if you then save this one from the Survey."))
    _c1, _c2 = st.columns(2)
    if _c1.button(t(":material/sync: Load it into the Survey"), key=f"arch_svcarga_{pid}",
                  width="stretch"):
        import json as _json
        try:
            _d = _json.loads(drive_store.download(did))
            _params, _matriz = _d.get("params") or {}, _d.get("matriz") or []
        except Exception as ex:
            st.error(t("It could not be read: {e}", e=ex))
            return
        _prj = P.get_project(pid) or {}
        # La obra ya elegida (al guardar desde el Survey va aquí sin buscarla): desde v681 lo hace `_cargar_en_survey`,
        # para los dos caminos (aquí estaba duplicado).
        _cargar_en_survey(pid, _prj, str(_prj.get("Group", "")), _params, _matriz)
        # ⚠️ v688 · el Survey dice que lo cargado es el del CAMPO, de quién y de cuándo (decía «You loaded project C4 —…»,
        # como al cargar el de la obra). El login se muestra con su nombre (`_nombres_de`, v544).
        from core.num import dmy as _dmy
        _fh = str(run.get("Date", "") or "")
        st.session_state["_rebuilt_campo"] = {
            "quien": (_nombres_de([str(run.get("User", ""))], str(_prj.get("Group", ""))) or [""])[0],
            "cuando": _dmy(_fh) + (" " + _fh[11:16] if len(_fh) >= 16 else "")}
        if pendiente:
            toolruns.decidir_survey(run, "loaded", _usr)
        st.session_state["_admin_nav_pending"] = ("herramientas", "📐 Survey")
        st.rerun()
    if pendiente and _c2.button(t(":material/check: Keep the project's survey"),
                                key=f"arch_svquedar_{pid}", width="stretch"):
        if toolruns.decidir_survey(run, "kept", _usr):
            flash.info(t("The project keeps its survey. This one stays in Files."))
        else:
            flash.error(t("It could not be saved. Try again."))
        st.rerun()


def _acciones_archivo(pid, e, puede_borrar):
    """Descargar / reabrir / borrar el archivo elegido. Solo aquí se descarga."""
    did = e["did"]
    run = e.get("run")
    h = str((run or {}).get("Tool", ""))
    reabrible = bool(run) and h in _CALC_NAV and bool(toolruns.entradas_de(run))
    es_doc = e.get("doc") is not None

    g = e.get("grupo") or {}
    if did:
        try:
            # v540 · Salía «Descargar …» en español en una pantalla en inglés (visto en
            # producción con el admin): un literal concatenado, la forma que las redes de
            # i18n no ven (trampa nº30).
            st.download_button(t(":material/download: Download {x}", x=e["nombre"] or t("file")),
                               data=drive_store.download(did),
                               file_name=e["nombre"] or f"{did}.pdf",
                               key=f"arch_dl_{pid}_{did}", width="stretch")
        except Exception as ex:
            st.error(f"It could not be downloaded: {ex}")
    # v748 · D2 · de qué revisión es lo que se descarga, si hay más de una
    if es_doc and e.get("n_revs", 1) > 1:
        _igual = next((P.rev_de(r) for r in g.get("anteriores", [])
                       if did and str(r.get("DriveID", "")).strip() == did), "")
        st.caption(t("Rev {r}, the current one · since {f} · {p}", r=e["rev"], f=_fmt_fecha(e["fecha"]),
                     p=e.get("por_n") or e.get("por") or "—")
                   + (" · " + t("the same file as Rev {x}", x=_igual) if _igual else ""))
    if puede_borrar and es_doc and did and g.get("id") and e["tipo"] in P.REVISABLES:
        _nueva_revision(pid, e, g)
        if g.get("anteriores"):
            _revisiones_anteriores(pid, e, g)
    if puede_borrar and did and bool(run) and toolruns.es_survey_a_decidir(run):
        _decidir_survey(pid, did, run)
    if reabrible:
        if st.button(t(":material/replay: Reopen in the tool"), key=f"arch_reab_{pid}",
                     width="stretch"):
            if tool_save_ui.pedir_reapertura(run, h, _CALC_NAV[h]):
                st.rerun()
            else:
                st.warning(t("This calculation did not save its inputs (it predates v148)."))
    if puede_borrar and es_doc:
        # ⚠️ v559 · Borraba el archivo de DRIVE con un solo clic, sin preguntar ni decir
        # nada después, al lado de «Download» (visto en producción). Ahora pregunta, y el
        # borrado se hace arriba, antes de pintar la lista (`_archivos_section`).
        # v748 · la clave lleva la letra: dos revisiones pueden compartir archivo (D2b)
        _rev_hoja = str(e["doc"].get("Rev", "") or "").strip()
        _id = (did or e["nombre"]) + (f"_{_rev_hoja}" if _rev_hoja else "")
        _kc = f"_arch_conf_{pid}"
        _antes = g.get("anteriores") or []
        if st.session_state.get(_kc) != _id:
            if st.button(t(":material/delete: Delete"), key=f"arch_del_{pid}_{_id}",
                         width="stretch"):
                st.session_state[_kc] = _id
                st.rerun()
        else:
            if _antes:
                # v748 · D2c · solo la vigente: la anterior vuelve a serlo, y el historial se queda
                _comp = any(str(r.get("DriveID", "")).strip() == did for r in _antes)
                st.warning(t("Delete Rev {r} of «{x}»? Rev {p} becomes the current one again.",
                             r=e["rev"], x=e["nombre"] or t("this file"), p=P.rev_de(_antes[0])) + " "
                           + (t("The file itself stays: an earlier revision uses it.") if _comp else
                              t("It is removed from Drive too and cannot be recovered.")))
            else:
                st.warning(t("Delete «{x}»? It is removed from Drive too and cannot be "
                             "recovered.", x=e["nombre"] or t("this file")))
            _ca, _cb = st.columns(2)
            if _ca.button(t(":material/delete: Yes, delete it"), key=f"arch_delok_{pid}_{_id}",
                          type="primary", width="stretch"):
                st.session_state.pop(_kc, None)
                st.session_state[f"_arch_borrar_{pid}"] = {
                    "did": did, "nombre": e["nombre"], "rev": _rev_hoja, "letra": e.get("rev", ""),
                    "antes": P.rev_de(_antes[0]) if _antes else ""}
                st.rerun()
            if _cb.button(t("Keep it"), key=f"arch_delno_{pid}_{_id}", width="stretch"):
                st.session_state.pop(_kc, None)
                st.rerun()
    if not did and not reabrible:
        st.caption(t("This calculation has no filed PDF and no inputs to reopen."))


def _tipos_revision(actual):
    """v748 · Los tipos que puede tener una revisión: los de subir a mano menos las fotos, en su orden. ⚠️ El del
    documento SIEMPRE está en la lista (v487: con `L.index(v) if v in L else 0` se preseleccionaría otro en silencio)."""
    ops = [x for x in _DOC_SUBIR if x in P.REVISABLES]
    return ops if actual in ops else ops + [actual]


def _audiencia_revision(nuevo, actual, letra, antes) -> str:
    """v748 · Lo que verá el campo con la revisión nueva, dicho ANTES de guardarla (O04/O09 de Codex)."""
    _ve_nuevo, _ve_antes = nuevo in _CAMPO_VER, actual in _CAMPO_VER
    if _ve_nuevo and _ve_antes:
        return ":material/visibility: " + t("Visible to field — the field will see Rev {r} instead of Rev {p}",
                                            r=letra, p=antes)
    if _ve_nuevo:
        return ":material/visibility: " + t("Visible to field — from Rev {r} the field will see this document", r=letra)
    if _ve_antes:
        return ":material/lock: " + t("Office only — the field will no longer see this document")
    return ":material/lock: " + t("Office only")


def _nueva_revision(pid, e, g):
    """v748 · D2a · «Add revision»: el archivo nuevo pasa a ser la revisión VIGENTE de ESTE documento; las anteriores se
    quedan. El tipo empieza en el del documento y la línea de debajo dice quién lo verá antes de guardar."""
    _letra = P.rev_siguiente(e["rev"])
    _gen = st.session_state.get(f"_arch_revgen_{pid}", 0)
    _k = f"{pid}_{g['id']}"            # por DOCUMENTO: lo elegido para uno no pasa a otro
    with st.expander(t("Add revision · it will be Rev {r}", r=_letra), icon=":material/add:",
                     key=f"exp_arch_rev_{_k}"):
        up = st.file_uploader(t("New file"), key=f"arch_revup_{_k}_{_gen}")
        _ops = _tipos_revision(e["tipo"])
        tipo = st.selectbox(t("Type"), _ops, index=_ops.index(e["tipo"]),
                            key=f"arch_revtipo_{_k}_{_gen}", format_func=lambda x: _TIPO_LABEL.get(x, x))
        st.caption(_audiencia_revision(tipo, e["tipo"], _letra, e["rev"]))
        if st.button(t(":material/save: Save as Rev {r}", r=_letra), key=f"arch_revok_{_k}", type="primary"):
            if up is None:
                st.error(t("Choose a file first."))
                return
            if drive_store.no_es_lo_que_dice(up.name, up.getvalue()):          # v782 · B3
                st.error(t("«{x}» is not a readable PDF: open it on your computer and export it again.", x=up.name))
                return
            # ⚠️ trampa 37 · subir y escribir es LENTO y esta caja tiene clave: solo se apunta y se relanza
            st.session_state[f"_arch_revnueva_{pid}"] = {
                "bytes": up.getvalue(), "nombre": up.name, "mime": up.type or "application/octet-stream",
                "tipo": tipo, "doc": g["id"], "de": e["nombre"]}
            st.rerun()


def _revisiones_anteriores(pid, e, g):
    """v748 · D2a/D2b · Las revisiones anteriores, plegadas y SOLO para la oficina: quién, cuándo y cuándo se reemplazó,
    «Download» (perezoso: baja solo al pulsar) y «Make current» (vuelve como revisión NUEVA, diferido arriba)."""
    revs = g["revs"]
    _noms = e.get("noms") or {}
    _actual_did = str(e.get("did") or "")
    _k = f"{pid}_{g['id']}"
    with st.expander(t("Earlier revisions ({n})", n=len(g["anteriores"])), icon=":material/history:",
                     key=f"exp_arch_revs_{_k}"):
        for i in range(len(revs) - 2, -1, -1):
            r, sig = revs[i], revs[i + 1]
            _l, _did = P.rev_de(r), str(r.get("DriveID", "")).strip()
            _nom = str(r.get("Name", "")) or t("file")
            _tp = str(r.get("Type", ""))
            _por = _noms.get(str(r.get("UploadedBy", "")), str(r.get("UploadedBy", ""))) or "—"
            with st.container(key=f"cpx_arch_rev_{_k}_{_l}"):
                st.markdown(t("**Rev {r}** · {x}", r=_l, x=maps.literal_md(_nom)))
                st.caption(" · ".join([_TIPO_LABEL.get(_tp, _tp or t("other")), _quien_ve_antes(_tp), _por,
                                       _fmt_fecha(r.get("Date", "")),
                                       t("replaced by Rev {s} on {f}", s=P.rev_de(sig),
                                         f=_fmt_fecha(sig.get("Date", "")))]))
                c1, c2 = st.columns(2)
                if _did:
                    c1.download_button(t(":material/download: Download"),
                                       data=(lambda _d=_did: drive_store.download(_d)), file_name=_nom,
                                       key=f"arch_revdl_{_k}_{_l}", width="stretch", on_click="ignore")
                if _did and _did == _actual_did:
                    c2.caption(t("The same file as the current one."))
                elif _did and c2.button(t(":material/restore: Make current"), key=f"arch_revact_{_k}_{_l}",
                                        width="stretch"):
                    st.session_state[f"_arch_hacer_{pid}"] = {"doc": g["id"], "rev": _l, "nombre": _nom}
                    st.rerun()


def _revision_sin_registro(pid, usuario):
    """v748 · Una revisión ya en Drive cuya fila no se escribió: se reintenta SOLO el registro, con el MISMO archivo, o
    se descarta (la regla de v742 para «Upload»). Arriba de la lista: la caja de la revisión puede no estar a la vista."""
    _k = f"_arch_revsinreg_{pid}"
    _rs = st.session_state.get(_k)
    if not _rs:
        return
    st.warning(t("«{x}» is in Drive, but it is not in Files yet as the new revision of «{d}»: {e}",
                 x=_rs["nombre"], d=_rs["de"], e=_rs["error"]))
    _r1, _r2 = st.columns(2)
    if _r1.button(t(":material/refresh: Retry registering"), key=f"arch_revreg_{pid}", type="primary"):
        ok, res = P.add_revision(pid, _rs["doc"], _rs["nombre"], _rs["tipo"], _rs["fid"], usuario)
        if ok:
            st.session_state.pop(_k, None)
            flash.exito(t("«{x}» is now Rev {r}, the current one. The earlier ones are under «Earlier revisions».",
                          x=_rs["nombre"], r=res))
            st.session_state[f"_arch_gen_{pid}"] = st.session_state.get(f"_arch_gen_{pid}", 0) + 1
            st.rerun()
        _rs["error"] = res
        st.error(res)
    if _r2.button(t(":material/delete: Discard it"), key=f"arch_revdesc_{pid}"):
        if drive_store.delete(_rs["fid"]):
            st.session_state.pop(_k, None)
            flash.info(t("«{x}» was removed from Drive.", x=_rs["nombre"]))
            st.rerun()
        st.error(t("Drive did not delete it. Try again."))


def _subir_documento(pid, es_campo, sube_tipos, usuario):
    """Subir un documento (el campo solo puede subir fotos)."""
    with st.expander(t("Upload document"), icon=":material/upload_file:", key=f"exp_updoc_{pid}"):
        if es_campo:
            st.caption(t("From the field you can only upload **photos**."))
        # ⚠️ v559 · generación: tras subirlo, el selector conservaba el archivo y otro clic
        # en «Upload» lo subía DOS veces. Un `file_uploader` no se vacía asignando: se
        # vacía con otra clave. Con la generación 0 la clave es la de siempre.
        _ug = st.session_state.get(f"_updoc_gen_{pid}", 0)
        # ⚠️ v616 · El campo: SOLO imágenes (decía «solo fotos» y aceptaba cualquier archivo) y
        # sin el selector de tipo, que le ofrecía UNA opción y en español («foto»).
        # v748 · los pasos numerados y «Save to the project» en azul: «Browse files» y «Upload» parecían lo mismo (Codex)
        up   = st.file_uploader(t("1 · Choose the photo") if es_campo else t("1 · Choose the file"),
                                key=f"updoc_{pid}" + (f"_{_ug}" if _ug else ""),
                                type=_FOTO_EXT if es_campo else None)
        if es_campo:
            tipo = "foto"
        else:
            # v616 · por su etiqueta (salían los valores internos: «informe_cliente», «foto»…)
            # v782 · B16 (AI07 de Codex): en una sede el documento nace interno; «Client report», que ve el campo, venía puesto
            _tp0 = (sube_tipos.index("informe_admin") if "informe_admin" in sube_tipos
                    and P.es_interno(P.get_project(pid) or {}) else 0)
            tipo = st.selectbox(t("2 · Type"), sube_tipos, key=f"uptipo_{pid}", index=_tp0,
                                format_func=lambda x: _TIPO_LABEL.get(x, x))
            # v744 · B6: lo que decide quién lo ve, dicho donde se elige
            st.caption((":material/visibility: " if tipo in _CAMPO_VER else ":material/lock: ") + _quien_ve(tipo))
        # ⚠️ v742 · el archivo ya en Drive y SIN su fila (OL02 de Codex): se queda en la sesión y se reintenta SOLO el
        # registro, con el MISMO archivo (subirlo otra vez dejaba dos en Drive). O se descarta, y se borra de Drive.
        _kreg = f"_updoc_sinreg_{pid}"
        _sinreg = st.session_state.get(_kreg)
        if _sinreg:
            st.warning(t("«{x}» is in Drive, but it is not in Files yet: {e}", x=_sinreg["nombre"], e=_sinreg["error"]))
            _r1, _r2 = st.columns(2)
            if _r1.button(t(":material/refresh: Retry registering"), key=f"upreg_{pid}", type="primary"):
                ok, msg = P.add_document(pid, _sinreg["nombre"], _sinreg["tipo"], _sinreg["fid"], usuario)
                if ok:
                    st.session_state.pop(_kreg, None)
                    flash.exito(t("Document uploaded."))
                    st.session_state[f"_arch_gen_{pid}"] = st.session_state.get(f"_arch_gen_{pid}", 0) + 1
                    st.rerun()
                _sinreg["error"] = msg
                st.error(msg)
            if _r2.button(t(":material/delete: Discard it"), key=f"updesc_{pid}"):
                if drive_store.delete(_sinreg["fid"]):
                    st.session_state.pop(_kreg, None)
                    flash.info(t("«{x}» was removed from Drive.", x=_sinreg["nombre"]))
                    st.rerun()
                st.error(t("Drive did not delete it. Try again."))
        if not es_campo:
            st.caption(t("A new version of a file in the list? Tap it and use «Add revision»."))
        # v782 · B16 (AI09 de Codex): sin archivo, el botón espera («Choose a file first.» se quedaba después de elegirlo)
        if st.button(t(":material/save: {n} · Save to the project", n=2 if es_campo else 3), key=f"upbtn_{pid}",
                     type="primary", disabled=up is None, help=t("Choose the file first.") if up is None else None):
            if up is None:
                st.error(t("Choose a file first."))
            elif drive_store.no_es_lo_que_dice(up.name, up.getvalue()):        # v782 · B3
                st.error(t("«{x}» is not a readable PDF: open it on your computer and export it again.", x=up.name))
            else:
                fid = None
                try:
                    fid = drive_store.upload(pid, up.name, up.getvalue(),
                                             up.type or "application/octet-stream")
                except Exception as ex:
                    st.error(t("It could not be uploaded: {e}", e=ex))          # v616 · traducible
                if fid:
                    ok, msg = P.add_document(pid, up.name, tipo, fid, usuario)
                    st.session_state[f"_updoc_gen_{pid}"] = _ug + 1
                    if ok:
                        flash.exito(t("Document uploaded."))
                        # v748 · la lista cambió: la fila elegida (por su número, trampa 31) señalaría a otro archivo
                        st.session_state[f"_arch_gen_{pid}"] = st.session_state.get(f"_arch_gen_{pid}", 0) + 1
                    else:
                        st.session_state[_kreg] = {"fid": fid, "nombre": up.name, "tipo": tipo, "error": msg}
                    st.rerun()


def _nuevo_proyecto_form(grupo: str, key: str = "nuevo"):
    """Crear un proyecto desde cero, sin pasar por el Survey (v135).

    Antes el proyecto SOLO nacía del survey ("Guardar como proyecto"), así que
    no se podía dar de alta una obra hasta tener el survey hecho. Ahora el
    proyecto es la entidad principal y el survey una herramienta que lo
    alimenta, igual que Plomadas o los cortes.

    El cronograma se genera de las actividades estándar a partir del NS, que es
    lo único que necesita `build_schedule` — no hace falta el survey.
    """
    import zlib
    from core.schedule import build_schedule

    # ⚠️ v558 · GENERACIÓN: al crear, el alta entera vuelve a nacer vacía (formulario,
    # plano, mapa, cliente…) porque TODAS sus claves cambian. Antes se quedaba con todo
    # lo escrito. Con la generación 0 las claves son las de siempre.
    _base = key
    _kgen = f"_np_gen_{_base}"
    _gen = st.session_state.get(_kgen, 0)
    if _gen:
        key = f"{_base}{_gen}"

    with st.expander(t("New project"), icon=":material/add_circle:", key=f"exp_np_{_base}"):
        campos = _field_users(grupo)

        # ── Plano del elevador (fuera del form, para poder prellenar) ──
        # De aqui salen NS y los parametros que usan las 5 herramientas. Se lee
        # UNA vez: despues nadie vuelve a subir el PDF (antes se subia en cada
        # herramienta y cada una lo reparseaba, 30-70 s por vez).
        st.markdown(t("**:material/description: Lift drawing** — optional, but recommended"))
        st.caption(t("The drawing is read once and its data stays with the project: the field team will no longer have to upload the PDF in any tool."))
        _pdf = st.file_uploader(t("Drawing PDF"), type=["pdf"], key=f"np_pdf_{key}")
        _kd = f"np_plano_{key}"
        # ⚠️ v754 · #8 del tracker: quitar el PDF (la ✕ del selector) no soltaba lo leído: «Drawing read» seguía y la
        # obra se habría creado con los datos de un plano que ya no está. Ahora se suelta; lo que el plano PUSO en las
        # paradas y el modelo vuelve a su valor, y lo que tú cambiaste después, se queda (trampa 31: se ASIGNA).
        if _pdf is None and st.session_state.get(f"{_kd}_id"):
            _puso = st.session_state.get(f"{_kd}_puso") or {}
            for _k in (_kd, f"{_kd}_bytes", f"{_kd}_id", f"{_kd}_puso"):
                st.session_state.pop(_k, None)
            if "ns" in _puso and st.session_state.get(f"np_ns_{key}") == _puso["ns"]:
                st.session_state[f"np_ns_{key}"] = 2
            if "mod" in _puso and st.session_state.get(f"np_mod_{key}") == _puso["mod"]:
                st.session_state[f"np_mod_{key}"] = ""
            flash.info(t(":material/info: Drawing removed: the project will not use what was read from it. What you "
                         "typed stays."))
            st.rerun()
        _hnp = plan_store.huella(_pdf)          # v761 · A2: por el CONTENIDO (era nombre:tamaño; Codex X12/X13/XL02/XL05)
        if _pdf is not None and st.session_state.get(f"{_kd}_id") != _hnp:
            # ⚠️ v761 · A3 (Codex X07/X08/XL04): al cargar el plano B, `_puso` se sobrescribía solo con lo de B, así que
            # el modelo y las paradas que puso A dejaban de reconocerse «del plano» y se quedaban. Antes de aplicar B,
            # lo que puso A y nadie tocó vuelve a su valor (lo mismo que al quitar el PDF, v754).
            _puso_a = st.session_state.get(f"{_kd}_puso") or {}
            if "ns" in _puso_a and st.session_state.get(f"np_ns_{key}") == _puso_a["ns"]:
                st.session_state[f"np_ns_{key}"] = 2       # v761 · lo que puso el plano A
            if "mod" in _puso_a and st.session_state.get(f"np_mod_{key}") == _puso_a["mod"]:
                st.session_state[f"np_mod_{key}"] = ""     # v761 · lo que puso el plano A
            _barra = st.progress(0.0, text=t("Reading the drawing…"))
            def _prog(fr, txt):
                _barra.progress(min(1.0, fr), text=f"Reading the drawing… {txt}")
            try:
                st.session_state[_kd] = plan_data.extraer_todo(_pdf, progreso=_prog)
                st.session_state[f"{_kd}_bytes"] = _pdf.getvalue()
            except Exception as e:
                st.session_state[_kd] = None
                # v558 · por flash: un `st.error` justo antes del `st.rerun()` no se veía.
                flash.error(f"The drawing could not be read: {e}")
            # v272: prellenar NS desde el plano AQUÍ (session_state), no con `value=` en el
            # form. El widget NS ya se instanció antes de subir el plano y Streamlit ignora
            # `value=` si la key ya existe → el prellenado no tomaba (NS se quedaba en 2).
            _pl = st.session_state.get(_kd) or {}
            _puso = {}                 # v754 · #8: lo que puso el plano, para soltarlo si se quita el PDF
            # ⚠️ v710 · solo si el plano TRAE las paradas: con `ns or 2` un plano sin ellas ponía 2 (y pisaba las que
            # el usuario hubiera escrito) sin decir que no venían del plano (reportes de uso, P-06)
            if _pl.get("ns") not in (None, ""):
                try:
                    st.session_state[f"np_ns_{key}"] = _puso["ns"] = max(2, min(50, int(float(_pl.get("ns")))))
                except Exception:
                    pass
            _mdl = str(_pl.get("modelo") or "").strip()   # v273: PRODUCT LINE del plano
            if _mdl:
                st.session_state[f"np_mod_{key}"] = _puso["mod"] = _mdl
            st.session_state[f"{_kd}_puso"] = _puso
            # Guarda de identidad: sin esto se reextraería en CADA rerun (v112); v761 · por el contenido
            st.session_state[f"{_kd}_id"] = _hnp
            _barra.empty()
            st.rerun()

        _plano = st.session_state.get(_kd)
        if _plano:
            # v710 · el encabezado dice CUÁNTO se leyó (P-06: «Drawing read» con 0 de 17)
            _niv, _txt = plan_data.aviso_lectura(_plano)
            {"exito": st.success, "aviso": st.warning, "error": st.error}[_niv](_txt)
            if _niv != "error":
                st.markdown(_plano_herramientas_html(_plano), unsafe_allow_html=True)
                _nuevo = _cual_ascensor_obra(_plano, f"np_{key}")          # v775 · SUR-13
                if _nuevo is not None:
                    st.session_state[_kd] = _nuevo
                    st.rerun()
                # v754 · D6: el riel que el catálogo no tiene, su altura para la obra que se va a crear
                _nuevo = _altura_riel_a_mano(_plano, f"np_{key}")
                if _nuevo is not None:
                    st.session_state[_kd] = _nuevo
                    flash.exito(t(":material/check_circle: RAIL {a} mm for {r}: the project will be created with it.",
                                  a=f"{_nuevo['rail_altura']:g}", r=str(_nuevo.get("rail") or "")))
                    st.rerun()

        # v564 · por su NOMBRE (salían los logins) y sin «Select all»: un clic asignaba a
        # todo el campo y le mandaba el aviso a cada uno (barrido de selectores de personas).
        asg = st.multiselect(t(":material/engineering: Crew"), campos,
                             format_func=lambda u: _etq_us(campos).get(u, u),
                             key=f"np_asg_{key}", select_all=False)
        _certs = st.multiselect(t(":material/badge: Certificates the project requires"), credentials.CATALOGO,
                                key=f"np_certs_{key}",
                                help=t("When staff are assigned, anyone who does not meet them is flagged."))
        if asg:
            _avisar_asignados(asg, grupo, certs_req=_certs)

        # ── Ubicación en el mapa (fuera del form: el mapa necesita reruns) — v194 ──
        # v210: inline (sin expander propio) — este bloque ya vive dentro del expander
        # "➕ Nuevo proyecto", y Streamlit no permite expanders anidados.
        from core import location_ui
        st.markdown(t("**:material/map: Location on the map** — optional, drops the project pin"))
        _nplat, _nplng = location_ui.location_picker(f"nploc_{key}")

        # ── Cliente: elegir uno existente o escribir uno nuevo (fuera del form) ──
        from core import clientes as _C
        _cli_fichas = _C.list_clientes(grupo)
        _cli_names = [str(c.get("Name", "")) for c in _cli_fichas]
        _CLI_OTRO = t("➕ Other (type a new one)")
        _cli_sel = st.selectbox(t(":material/contacts: Client"),
                                ["— no client —"] + _cli_names + [_CLI_OTRO],
                                key=f"np_clisel_{key}",
                                help=t("Choose a client from Contacts or type a new one."))
        _cli_new = ""
        if _cli_sel == _CLI_OTRO:
            _cli_new = st.text_input(t("New client's name"), key=f"np_clinew_{key}")

        # ── Tipo de proyecto (v306) ──────────────────────────────
        # ⚠️ FUERA del `st.form` a propósito: dentro, los widgets no escriben hasta el
        # submit, así que el formulario no podría reaccionar al tipo — y aquí TIENE que
        # hacerlo, porque solo la instalación pide NS y calcula la fecha de fin sola.
        # (Misma razón por la que v127 sacó del form el selector de campo y v189 el tipo
        # de credencial.)
        _tipo = st.selectbox(t(":material/category: Project type"), P.TIPOS,
                             key=f"np_tipo_{key}",
                             help=t("«Installation», «Ripout» and the combined type generate the project schedule from the stage catalogue; the combined one runs both tracks as a single 100%."))
        # ⚠️ Por el helper, NUNCA comparando el tipo aquí: los tres caminos que
        # generan cronograma tienen que decidir con la MISMA regla (v470).
        # (v781 · PRA-18: la fecha de fin a mano y la actividad única «Execution» se quitaron: desde v726 aquí solo se crean obras, y todas
        # llevan cronograma; una entrega es un trabajo.)
        # v512 · lo que hay que decidir ANTES de armar el plan. Va aquí, fuera del form,
        # por la misma razón que el tipo: dentro no escribiría hasta el submit y la
        # fecha de fin estimada de abajo se calcularía sobre un plan incompleto.
        _pendientes = _pregunta_etapas(_tipo, key)

        # ── Fechas y paradas: FUERA del form (v558) ──
        # ⚠️ Dentro, la «Estimated finish» no se movía al cambiar el NS o el inicio (el
        # form no relanza hasta el envío): visto en producción, NS 2 → 4 y seguía
        # «31/10/2026 (21 days)»; solo al pulsar Create pasó a «04/11/2026 (25 days)». Se
        # enseñaba una fecha que NO era la que se iba a guardar.
        # NS lo controla session_state (prellenado del plano arriba).
        st.session_state.setdefault(f"np_ns_{key}", 2)
        f1, f2 = st.columns(2)
        f_ini = f1.date_input(t("Start date"), value=clock.today(), key=f"np_ini_{key}",
                              format="DD/MM/YYYY")
        ns = f2.number_input(t("Number of stops (NS) *"), min_value=2, max_value=50,
                             step=1, key=f"np_ns_{key}",
                             help=(t("Read from the drawing.") if (_plano or {}).get("ns")
                                   else t("It sets how long the activities take.")))
        # La fecha de FIN no se teclea: sale del NS + las actividades estándar de
        # instalación (`build_schedule`), cuyas duraciones escalan con el NS. Preview:
        try:
            _sch_prev = build_schedule(int(ns), f_ini, {}, custom_rows=_filas_etapas(_tipo, ns, key),
                                       cal=dias_empresa.calendario(grupo, f_ini))
            # v698 · D1: días de trabajo, de lunes a viernes; v785: sin festivos ni cierres de la empresa
            st.caption(t(":material/event_available: Estimated finish: **{f}** ({n} working days: Monday to Friday, without public holidays or company closures) — from the NS and the standard activities.",
                         f=_sch_prev["fecha_fin"].strftime("%d/%m/%Y"),
                         n=_sch_prev["total_dias"]))
        except Exception as e:
            logger.warning("projects_ui: la fecha de fin del alta: %s", e)

        # La Ubicación se toma de la dirección que buscaste en el mapa → ya no se pide
        # dos veces (v272).
        _ubi_auto = (st.session_state.get(f"nploc_{key}_addr")
                     or st.session_state.get(f"nploc_{key}_q") or "").strip()
        if _ubi_auto:
            st.caption(f":material/place: Location that will be saved: **{_ubi_auto}**")

        # ⚠️ v558 · el nombre repetido. La casilla vivía FUERA del form y solo en la pasada
        # del envío: al marcarla la pantalla relanzaba, la casilla dejaba de pintarse y
        # Streamlit borraba su valor → el siguiente «Create» volvía a avisar. Una obra
        # homónima NO se podía crear nunca (visto en producción y en AppTest), y el
        # nombre PUEDE repetirse: la identidad es el ID. Ahora el aviso y la casilla van
        # DENTRO del form mientras el nombre avisado sea el mismo, y la clave de la
        # casilla lleva el nombre: marcarla para uno no vale para otro.
        def _nnorm(s):
            return " ".join(str(s or "").lower().split())

        def _k_dup(n):
            return f"np_dup_{key}_{zlib.crc32(n.encode('utf-8'))}"

        _dupde = st.session_state.get(f"_np_dupde_{key}") or {}

        with st.form(f"np_form_{key}", enter_to_submit=False):
            nom = st.text_input(t("Project name *"), key=f"np_nom_{key}")
            if _dupde:
                st.warning(t(":material/warning: A project with that name already exists: {x}. "
                             "If it is a different lift, tick the box and create it again.")
                           .replace("{x}", str(_dupde.get("dups", ""))))
                st.checkbox(t("Create even though the name is repeated"),
                            key=_k_dup(_dupde.get("nombre", "")))
            c1, c2 = st.columns(2)
            # ⚠️ De LISTA, no texto libre (decisión del usuario): el head installer es
            # una persona del equipo, y escribir su nombre a mano permitía erratas que
            # no casan con nadie. Se guardan los LOGIN; el nombre se resuelve al mostrar.
            # v697 · H2 del ciclo 6: la CUADRILLA elegida arriba primero, y los demás marcados
            _hi = [u for u in campos if u in (asg or [])] + [u for u in campos if u not in (asg or [])]
            ing = c1.multiselect(
                t("Head installer/s"), _hi,
                format_func=lambda u: _etq_us(campos).get(u, u) + ("" if (not asg or u in asg)
                                                                   else "  · " + t("not in the crew")),
                key=f"np_ing_{key}", select_all=False,
                help=(t("Workers of this company.") if campos else
                      t("No workers yet: add them in Planning → Workers.")))
            # v718 · con false car, el encargado es quien hace su checklist (regla del usuario). Sin él se puede crear
            # (decisión del usuario), pero se dice qué pasa: la pregunta del false car va FUERA del form, así que se sabe
            if st.session_state.get(_clave_fc(key)):
                c1.caption(t(":material/engineering: With a false car, the head installer does its daily check. "
                             "Without one, everyone on site has to sign it, and the office keeps an alert until one "
                             "is chosen."))
            pres = c2.number_input(t(":material/payments: Budget ($) — 0 = no budget"), min_value=0.0,
                                   step=100.0, key=f"np_pres_{key}")
            mod = st.text_input(t("Lift model"), key=f"np_mod_{key}",
                                placeholder=t("optional"),
                                help=t("Prefilled from the drawing (PRODUCT LINE), if it was read. Editable."))
            instr = st.text_area(t(":material/push_pin: Specific instructions"), key=f"np_ins_{key}",
                                 placeholder=t("Specific instructions for the team…"))
            inds = st.text_area(t(":material/description: Inductions (one link per line)"), key=f"np_ind_{key}",
                                placeholder="https://...",
                                help=t("They are sent by Telegram/email to those assigned."))
            enviar = st.form_submit_button(t(":material/add_circle: Create project"),
                                           width="stretch")

        if enviar:
            if not nom.strip():
                st.error(t("The project name is required."))
                return
            # Ubicación = la dirección que se buscó en el mapa (ya no hay campo aparte).
            ubi = (st.session_state.get(f"nploc_{key}_addr")
                   or st.session_state.get(f"nploc_{key}_q") or "").strip()
            # Incluye archivados: crear un homonimo de uno archivado tambien confunde.
            # v422: y las internas — llamar a una obra igual que el almacén confunde igual.
            _nn = _nnorm(nom)
            dups = [f"{p.get('ID')} · {p.get('Name')}"
                    for p in P.list_projects(grupo, incluir_archivados=True,
                                             incluir_internos=True)
                    if _nnorm(p.get("Name")) == _nn]
            if dups and not st.session_state.get(_k_dup(_nn)):
                _ya = _dupde.get("nombre") == _nn
                st.session_state[f"_np_dupde_{key}"] = {"nombre": _nn, "dups": ", ".join(dups)}
                if not _ya:
                    st.rerun()          # para que el aviso y la casilla salgan DENTRO del form
                st.warning(t("Tick «Create even though the name is repeated» to create it anyway."))
                return

            # Cliente elegido/escrito → texto + ClienteID (v255)
            if _cli_sel in _cli_names:
                cli = _cli_sel
                _cli_id = next((str(c.get("ID", "")) for c in _cli_fichas
                                if str(c.get("Name", "")) == _cli_sel), "")
            elif _cli_sel == _CLI_OTRO:
                cli, _cli_id = _cli_new.strip(), ""
            else:
                cli, _cli_id = "", ""

            # ⚠️ v512: sin responder qué clase de desmontaje es, la demolición se
            # queda FUERA del plan y la obra nacería midiendo su avance sobre un
            # denominador al que le falta el trabajo más grande del rip-out. Se
            # para aquí en vez de elegir una opción por su cuenta.
            if _pendientes:
                st.error(t("Answer this first: {q}",
                           q=" · ".join(p["pregunta"] for p in _pendientes)))
                # v558 · `return`, no `st.stop()`: este corta solo el alta, aquél
                # cortaba también todo lo que la pantalla pinta después.
                return
            sched = build_schedule(int(ns), f_ini, {}, custom_rows=_filas_etapas(_tipo, ns, key),
                                   cal=dias_empresa.calendario(grupo, f_ini))      # v785 · como se enseñó arriba
            _fin_d = sched.get("fecha_fin")
            _acts = sched.get("activities", [])
            _fin = _fin_d.strftime("%Y-%m-%d") if _fin_d else ""
            ok, res = P.create_project(
                grupo=grupo, nombre=nom.strip(), cliente=cli, cliente_id=_cli_id, ubicacion=ubi,
                modelo=mod, ns=int(ns), ingeniero=";".join(ing), campo_asignados=asg, tipo=_tipo,
                fecha_inicio=f_ini.strftime("%Y-%m-%d"),
                fecha_fin_est=_fin,
                activities=_acts,
                creado_por=st.session_state.get("auth", {}).get("usuario", ""),
                instrucciones=instr, induccion_links=inds, presupuesto=pres,
                lat=("" if _nplat is None else _nplat),
                lng=("" if _nplng is None else _nplng),
                certs_req=";".join(_certs),
                # v512: el plan de etapas se SELLA con la obra (versión de pesos +
                # condicionales), para que recalibrar el catálogo mañana no mueva el
                # avance de las obras que ya están reclamando.
                stage_plan=P.plan_nuevo(_tipo, _cond_elegidas(key)))
            if not ok:
                st.error(f"It could not be created: {res}")
                return

            # ⚠️ v558 · de aquí en adelante TODO va por flash: al final se abre la obra
            # nueva con un `st.rerun()`, y lo pintado ahora no llegaría a verse.
            # Datos del plano + PDF, para que ninguna herramienta vuelva a pedirlo
            if _plano:
                try:
                    # v710 · un plano del que no se leyó nada no deja «datos del plano» vacíos en la obra (el PDF
                    # sí se archiva: es suyo)
                    if plan_data.calidad(_plano) != "nada":
                        _okd, _msgd = plan_data.guardar(res, _plano)
                        if not _okd:                                    # v779 · PRA-07
                            _plano = None                               # («…and the drawing data loaded» no es verdad)
                            raise RuntimeError(_msgd)
                except Exception as e:
                    flash.aviso(t("The project was created, but the drawing data was "
                                  "not saved: {e}", e=e))
                _pb = st.session_state.get(f"{_kd}_bytes")
                if _pb and drive_store.is_configured() and drive_store.is_available():
                    try:
                        # v590 · «drawing.pdf» (el tipo «plano» es la CLAVE y no cambia)
                        fid = drive_store.upload(res, "drawing.pdf", _pb, "application/pdf")
                        P.registrar_documento(res, "drawing.pdf", "plano", fid,      # v742 · lanza si no queda
                                              st.session_state.get("auth", {}).get("usuario", ""))
                    except Exception:
                        flash.info(t(":material/attach_file: The drawing could not be filed in the project Files."))
                for _k in (_kd, f"{_kd}_bytes", f"{_kd}_id", f"{_kd}_puso"):
                    st.session_state.pop(_k, None)

            # v559 · «created with 1 activities» (visto en producción con un Delivery).
            _n_act = (t("1 activity") if len(_acts) == 1
                      else t("{n} activities", n=len(_acts)))
            flash.exito((t(":material/check_circle: Project **{p}** created with {n} "
                           "and the drawing data loaded.") if _plano else
                         t(":material/check_circle: Project **{p}** created with {n}."))
                        .replace("{p}", str(res))
                        .replace("{n}", _n_act)
                        + " " + t("The survey and the other tools can now feed it."))
            # v718 · creada con false car y sin encargado: no se bloquea (decisión del usuario), pero se avisa
            if st.session_state.get(_clave_fc(key)) and not ing:
                flash.aviso(t(":material/engineering: It has no head installer: until it has one, everyone on site "
                              "has to sign the daily false car check, and the bell keeps reminding the office."))
            if asg:
                _notificar_asignados(asg, {
                    "Name": nom.strip(), "Client": cli, "Location": ubi,
                    "StartDate": f_ini.strftime("%Y-%m-%d"),
                    "EndDateEst": _fin,
                    "InductionLinks": inds}, al_flash=True)
                # v219: auto-poblar el planificador con el proyecto entre sus fechas.
                _autoagenda(grupo, res, asg, [], f_ini, _fin_d or None, al_flash=True)

            # v558 · el alta vuelve a nacer vacía (otra generación) y se ABRE lo creado.
            # Lo que no es un control (el mapa, el aviso del nombre) se suelta a mano.
            for _k in [k for k in list(st.session_state.keys())
                       if str(k).startswith(f"nploc_{key}_")] + [f"_np_dupde_{key}"]:
                st.session_state.pop(_k, None)
            st.session_state[_kgen] = _gen + 1
            if _base == "adm":
                st.session_state["_admin_open_proj"] = str(res)
            elif _base == "own":
                # El panel del propietario abre por su selector, que se pinta DESPUÉS del
                # alta: se puede asignar sin que reviente (aún no está instanciado).
                st.session_state["ownerproj_sel"] = f"{grupo} · {res} · {nom.strip()}"
            st.rerun()


def _autoagenda(grupo, pid, nuevos, quitados, fecha_ini, fecha_fin, al_flash=False):
    """Sincroniza el planificador con la asignación del proyecto (v219): pone a los
    NUEVOS asignados en el proyecto entre sus fechas (Lun–Vie, solo celdas vacías) y
    quita del planificador a los DESASIGNADOS. Best-effort; informa el resultado."""
    from core import roster as R
    msgs = []
    try:
        if nuevos and fecha_ini and fecha_fin:
            r = R.autopoblar_proyecto(grupo, pid, nuevos, fecha_ini, fecha_fin)
            if r.get("error"):              # ⚠️ v777 · PRA-09: con un 429 no se llenaba y no salía nada
                raise R.SinTablero()
            if r["llenadas"]:
                _oc = (f" · {r['ocupadas']} day(s) already taken were left alone"
                       if r["ocupadas"] else "")
                msgs.append(f":material/calendar_month: Planner: {r['llenadas']} day(s) assigned to "
                            f"{len(nuevos)} person(s) in {r['semanas']} week(s){_oc}.")
            elif r["ocupadas"]:
                # v666 · y lo que eso deja: la obra sin nadie (ciclo 1, PRJ-0040), con dónde arreglarlo
                msgs.append(t(":material/calendar_month: Planner: the days in the range were already taken; nothing was "
                              "overwritten, so **nobody is planned on this project yet**. Use «Plan it» in its Status tab "
                              "(or Planning → Panel → Radar)."))
            elif r.get("pasado"):           # v644 · el tablero solo se llena desde hoy
                msgs.append(t(":material/calendar_month: The project's end date has already passed, so nothing was "
                              "auto-planned. Plan by hand in :material/calendar_month: Planning if needed."))
        elif nuevos and not fecha_fin:
            msgs.append(":material/calendar_month: The project has no **end date**, so nothing was auto-planned. Set one in :material/edit: Data, or plan by hand in :material/calendar_month: Planning.")
    except Exception as e:
        logger.warning("_autoagenda %s: %s", pid, e)
        flash.error(t("The board could not be written, so **nobody was planned** on this project: use «Plan it» in its Status tab, "
                      "or plan by hand in Planning."))
    try:
        if quitados:
            # ⚠️ v777 · PRA-08: desde HOY, como los demás. Sin fecha borraba también los días que esa persona YA trabajó en la obra
            n = R.limpiar_proyecto(grupo, pid, quitados, desde=clock.today(grupo))
            if n is None:
                raise R.SinTablero()
            if n:
                msgs.append(f":material/cleaning_services: Planner: {n} day(s) cleared from today for those unassigned.")
    except Exception as e:
        logger.warning("_autoagenda %s: %s", pid, e)
        flash.error(t("The board could not be changed: {l} is still planned on this project. Take them off in Planning → Panel.",
                      l=", ".join(_nombres_de(quitados, grupo))))
    # v558 · `al_flash`: cuando lo que sigue es un `st.rerun()` (el alta abre la obra
    # nueva), un `st.caption` no llegaría a verse.
    for m in msgs:
        (flash.info if al_flash else st.caption)(m)


def avisos_asignacion(usuarios, grupo=None, exclude_pid=None, certs_req=None,
                      fechas=None) -> dict:
    """Avisos ANTES de asignar (v219): contacto, credenciales, si YA está en otro
    proyecto (y hasta cuándo), cumplimiento de los certificados que EXIGE el proyecto,
    y (v432) si esa persona tiene una AUSENCIA aprobada o pedida en esas fechas.
    Todo informativo — no bloquea (una asignación con solapes o pendientes puede ser
    deliberada). `exclude_pid` = el proyecto actual (no se cuenta a sí mismo).
    `fechas` = (inicio, fin) del proyecto: si llega, solo se avisa de las ausencias
    que CRUZAN ese rango; si no, de las que aún no han terminado.
    v644 · Solo los REÚNE: los pinta `_avisar_asignados`, y la tarjeta del Management assistant
    enseña los mismos. Dos copias de estas reglas acabarían diciendo cosas distintas."""
    sin_contacto, cred_mal = [], []
    no_cumplen, cert_pv = [], []          # feature 3: certificados requeridos

    # feature 1: otros proyectos activos donde ya está cada usuario asignado.
    otros = {}
    if grupo:
        try:
            from core.num import parse_date as _pd_v673
            _hoy_v673 = clock.today(grupo)
            for p in P.list_projects(grupo):
                if str(p.get("ID", "")) == str(exclude_pid or ""):
                    continue
                # ⚠️ v673 · solo las asignaciones VIGENTES (H17 del ciclo 2: avisaba de una obra que acabó el 29/10):
                # activa (planificada o en curso) y sin un fin estimado ya pasado
                if not P.es_activa(p):
                    continue
                _fe = _pd_v673(p.get("EndDateEst"))
                if _fe and _fe < _hoy_v673:
                    continue
                for u in [x.strip() for x in str(p.get("FieldAssigned", "")).split(";")
                          if x.strip()]:
                    otros.setdefault(u, []).append(p)
        except Exception:
            pass

    ocupados = []
    # v559 · las personas por su NOMBRE en todos los avisos (salía «campo000»); el login
    # sigue siendo la identidad con la que se busca todo lo de abajo.
    _nm = _etq_us(list(usuarios))
    for u in usuarios:
        try:
            info = auth.get_user(u) or {}
            # v613 · la regla de la puerta (`notify.contacto_campo_ok`): el Telegram, solo si se
            # exige. Con la regla copiada aquí, avisaba «no recibirán la asignación» de quien
            # la recibe por correo (lo cazó el barrido de verif_v613).
            if not notify.contacto_campo_ok(info):
                sin_contacto.append(_nm.get(u, u))
        except Exception:
            pass
        try:
            for c in credentials.list_for(u):
                # los tipos REQUERIDOS por el proyecto los cubre el chequeo de abajo
                if certs_req and str(c.get("Type", "")).strip() in certs_req:
                    continue
                if credentials.status(c.get("ExpiryDate")) in ("vencido", "por_vencer"):
                    cred_mal.append(f"{_nm.get(u, u)} — {c.get('Type', 'credencial')}: "
                                    f"{credentials.status_label(c.get('ExpiryDate'))}")
        except Exception:
            pass
        for p in otros.get(u, []):
            _fin = str(p.get("EndDateEst", "")).strip()
            ocupados.append(f"**{_nm.get(u, u)}** → :material/apartment: {p.get('Name', '')}"
                            + (f" ({t('until')} {_fmt_fecha(_fin)})" if _fin else ""))
        if certs_req:
            try:
                comp = credentials.compliance(u, certs_req)
                # ⚠️ La variable NO se llama `t`: aunque una comprensión tiene ámbito propio,
                # `t` es la función de traducción y usar su nombre es pedir el accidente de
                # v447 (y el de v498, que guardó la función como tipo de credencial).
                faltan = [_c for _c in certs_req
                          if comp["por_tipo"].get(_c) in ("falta", "vencido")]
                pv = [_c for _c in certs_req if comp["por_tipo"].get(_c) == "por_vencer"]
                if faltan:
                    # ⚠️ El valor es el DATO en español; se traduce al PINTAR (v442).
                    no_cumplen.append(f"**{_nm.get(u, u)}**: " + ", ".join(
                        f"{_c} ({_etq(comp['por_tipo'][_c])})" for _c in faltan))
                if pv:
                    cert_pv.append(f"**{_nm.get(u, u)}**: " + ", ".join(f"{t}" for t in pv))
            except Exception:
                pass

    # ⚠️ v432: ausencias. Se podía asignar a alguien a una obra justo en su semana de
    # vacaciones y nada lo decía — el tablero sí las respeta (auto-poblar solo llena
    # celdas VACÍAS), pero quien asigna no se enteraba hasta el lunes.
    fuera = []
    if grupo:
        try:
            from core import ausencias as _AU
            from core import clock as _clk
            from core.num import parse_date as _pd
            _ini = _pd(fechas[0]) if fechas and fechas[0] else None
            _fin = _pd(fechas[1]) if fechas and fechas[1] else None
            _hoy = _clk.today(grupo)
            for u in usuarios:
                for a in _AU.list_group(grupo, usuario=u):
                    if str(a.get("Status", "")) not in _AU.VIGENTES:
                        continue
                    _d0, _d1 = _pd(a.get("From")), _pd(a.get("To"))
                    if not _d0 or not _d1:
                        continue
                    if _ini and _fin:
                        if not _AU._solapan(_d0, _d1, _ini, _fin):
                            continue          # no cruza las fechas de la obra
                    elif _d1 < _hoy:
                        continue              # sin fechas de obra: solo lo que no pasó
                    _t = _AU.cfg_tipo(a.get("Type", ""))
                    fuera.append(f"**{_nm.get(u, u)}**: {_t.get('nombre', a.get('Type'))} "
                                 f"from {_fmt_fecha(a.get('From'))} to {_fmt_fecha(a.get('To'))}"
                                 + ("" if str(a.get("Status")) == _AU.APROBADA
                                    else " (not approved yet)"))
        except Exception as e:
            logger.warning("_avisar_asignados: ausencias: %s", e)
    return {"fuera": fuera, "ocupados": ocupados, "no_cumplen": no_cumplen, "cert_pv": cert_pv,
            "cred_mal": cred_mal, "sin_contacto": sin_contacto}


def _avisar_asignados(usuarios, grupo=None, exclude_pid=None, certs_req=None,
                      fechas=None):
    """Los avisos de `avisos_asignacion`, en pantalla. Todo informativo: no bloquea."""
    _a = avisos_asignacion(usuarios, grupo, exclude_pid, certs_req, fechas)
    fuera, ocupados, no_cumplen = _a["fuera"], _a["ocupados"], _a["no_cumplen"]
    cert_pv, cred_mal, sin_contacto = _a["cert_pv"], _a["cred_mal"], _a["sin_contacto"]
    if fuera:
        st.warning(":material/event_busy: **They will not be available on those days:**\n\n"
                   + "\n".join(f"- {x}" for x in fuera))
    if ocupados:
        st.info(":material/push_pin: **Already assigned to another project:**\n\n"
                + "\n".join(f"- {x}" for x in ocupados))
    if no_cumplen:
        st.error(":material/cancel: **They do not meet the certificates this project requires:**\n\n"
                 + "\n".join(f"- {x}" for x in no_cumplen))
    if cert_pv:
        st.warning(":material/schedule: **Required certificates EXPIRING SOON (renew):**\n\n"
                   + "\n".join(f"- {x}" for x in cert_pv))
    if cred_mal:
        st.warning(":material/badge: **Other credentials to check before sending them to site:**\n\n"
                   + "\n".join(f"- {x}" for x in cred_mal))
    if sin_contacto:
        # v613 · lo que falta, según la regla vigente (por ahora, solo el email)
        st.warning((t(":material/warning: **Without full contact details (email + Telegram):** "
                      "{x}. They will not receive the assignment or the inductions.")
                    if notify.exige_telegram_campo() else
                    t(":material/warning: **Without a valid email:** {x}. They will not receive the "
                      "assignment or the inductions."))
                   .replace("{x}", ", ".join(sin_contacto)))


def _cumplimiento_equipo(pid, grupo, prj):
    """Tabla VIVA de cumplimiento de certificados del equipo asignado (v219): asignados
    × certificados requeridos, ✅/🟡/🔴/—. Solo si el proyecto define requeridos."""
    req = [x.strip() for x in str(prj.get("RequiredCerts", "")).split(";") if x.strip()]
    if not req:
        return
    st.markdown(t("**:material/verified_user: Team certificate compliance**"))
    asign = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
    if not asign:
        st.caption(t("No crew assigned yet."))
        return
    # ⚠️ El estado se muestra con `etiqueta()` (v442), NO con un mapa propio. El que
    # había aquí traducía «vigente»→«vigente», así que las celdas salían en español
    # mientras la leyenda de abajo —ya traducida— describía iconos que la tabla no
    # pinta: dos textos contándose cosas distintas a dos centímetros. `i18n.VALORES`
    # ya sabe que vigente/por_vencer/vencido/falta son valid/expiring/expired/missing.
    filas = []
    _nm_c = _etq_us(asign)                 # v697 · H20 del ciclo 6: por NOMBRE (las horas, al lado, ya lo iban)
    for u in asign:
        comp = credentials.compliance(u, req)
        fila = {"User": _nm_c.get(u, u), "Compliant": t("Yes") if comp["cumple"] else t("No")}
        for _c in req:
            _est = comp["por_tipo"].get(_c, "falta")
            fila[_c] = "—" if _est == "falta" else _etq(_est)
        filas.append(fila)
    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch", column_config=tabla.cfg())
    st.caption(t("**Compliant** = no required certificate is expired or missing. "
                 "«—» means the person does not hold that certificate."))


def _notificar_asignados(usuarios, info_prj, al_flash=False):
    """Envía la asignación e informa SIEMPRE del resultado (no falla en silencio).

    v558 · `al_flash`: el resultado por flash, para cuando lo que sigue es un rerun."""
    _info = flash.info if al_flash else st.caption
    _aviso = flash.aviso if al_flash else st.warning
    if not notify.any_channel_configured():
        _info(t(":material/mail: No notification channels configured (Gmail / Telegram)."))
        return
    n = 0
    for u in usuarios:
        try:
            rr = notify.notify_assignment(u, info_prj)
            if rr.get("email") or rr.get("telegram"):
                n += 1
        except Exception:
            pass
    if n == len(usuarios):
        _info(t(":material/mail: {n} of the crew notified.", n=n))
    elif n:
        _aviso(f":material/mail: Notified {n} of {len(usuarios)}. The rest have no contact details.")
    else:
        _aviso(t(":material/warning: Nobody could be notified: check email and Telegram in Planning → Workers."))


def _field_users(grupo):
    """LOGIN de los usuarios de campo del grupo.

    Los usa quien se ASIGNA a una obra y, desde v459, quién puede ser **head
    installer** — ⚠️ solo campo (decisión del usuario): es quien va a obra, así que
    ofrecer administradores alargaría la lista con gente que no aplica.
    ⚠️ Definición ÚNICA a propósito: había tres copias de este filtro repartidas por
    el módulo, y dos definiciones de lo mismo no fallan hoy, divergen mañana (v323).
    ⚠️ v777 · PLA-11: solo las cuentas ACTIVAS. Quien ya está en la obra se conserva donde se edita (`sorted(set(...) | set(actuales))`).
    """
    try:
        return [u["User"] for u in auth.list_users(grupo)
                if str(u.get("Role", "")) == "field" and auth.activo(u)]
    except Exception:
        return []


# ── Panel de proyectos ───────────────────────────────────────────
def _cartera_clickeable(proys, alarmas, delays, aheads, costos,
                        pendientes=None, grupo="", puede_facturar=False):
    """Cartera de proyectos como TARJETAS con toda la info ANTES de abrir (v223, opción A
    elegida por el usuario): nombre, estado + % avance (barra real), cliente, fechas,
    % de presupuesto ejecutado, nº de usuarios asignados y alertas. Se abre con «Abrir».
    Borde izq = salud (rojo=retraso, verde=adelanto, azul=en curso). Rejilla de 2 col,
    ordenada por urgencia. El contenedor keyed permite colorear el borde (verificado)."""
    import html as _htmlmod

    def esc(s):
        return _htmlmod.escape(str(s or ""))

    def _ddmm(s):
        from core.num import parse_date as _pdt     # v767 · A15
        _d = _pdt(s)
        return _d.strftime("%d/%m") if _d else "—"

    _pill = {"In progress": ("#e8eef6", "#1e4e79"), "Planned": ("#f0efe8", "#5f5e5a"),
             "Completed": ("#e8f5ee", "#1e6e4e"), "On hold": ("#faeeda", "#8a5a0b"),
             "Cancelled": ("#fbeaea", "#a12d2d"), "Archived": ("#eceff3", "#5f5e5a")}

    from core import theme

    def _salud(pid):
        # v283: colores del sistema de diseño (rojo=retraso, verde=adelanto, azul=en curso)
        return (theme.ROJO if delays.get(pid)
                else (theme.VERDE if aheads.get(pid) else theme.AZUL))

    pendientes = pendientes or {}
    proys = sorted(proys, key=lambda p: (-delays.get(str(p.get("ID", "")), 0),
                                         -alarmas.get(str(p.get("ID", "")), 0)))

    # Borde izquierdo por salud en cada tarjeta (contenedor keyed = .st-key-cart_<i>, v223).
    _css = ["<style>"]
    for _i, p in enumerate(proys):
        _css.append(f".st-key-cart_{_i}{{border-left:4px solid "
                    f"{_salud(str(p.get('ID', '')))}!important;}}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)

    for _r in range(0, len(proys), 2):
        _cols = st.columns(2)
        for _j in range(2):
            _idx = _r + _j
            if _idx >= len(proys):
                break
            p = proys[_idx]
            _pid = str(p.get("ID", ""))
            _av = max(0, min(100, int(P._num(p.get("Progress")))))
            _dl, _ah, _al = delays.get(_pid, 0), aheads.get(_pid, 0), alarmas.get(_pid, 0)
            _col = _salud(_pid)
            _est = str(p.get("Status", "") or "—")
            _pbg, _pfg = _pill.get(_est, ("#eceff3", "#5f5e5a"))
            _users = len([x for x in str(p.get("FieldAssigned", "")).split(";") if x.strip()])
            _c = costos.get(_pid) or {}
            # v558 · «ppto» / «s/ppto» eran español en una tarjeta inglesa (visto en producción).
            if P._num(_c.get("presupuesto")) > 0:
                _ppto = (t("{n}% of budget", n=int(round(P._num(_c.get("pct")))))
                         + (" " + _MI("warning", "#e0a021") if _c.get("over") else ""))
            else:
                _ppto = t("no budget")
            _chips = f"{_MI('payments')} {_ppto} · {_MI('engineering')} {_users}"
            # v558 · días ENTEROS: salía «33.0d» (el retraso llega en float), como el
            # «18.0 d» que v544 quitó del Home.
            if _dl:
                _chips += f" · {_MI('cancel','#d64541')} {int(round(_dl))} d"
            elif _ah:
                _chips += f" · {_MI('check_circle','#1e9e57')} {int(round(_ah))} d"
            if _al:
                _chips += f" · {_MI('notifications')} {_al}"
            # v397: dinero hecho y aún no pedido. Va en la tarjeta porque hoy hay
            # $36.552 repartidos en 9 obras y no se veía en ninguna parte hasta
            # entrar obra por obra. `pend` llega ya calculado en UN mapa (regla v142).
            _pf = pendientes.get(_pid, 0.0)
            # ⚠️ v558 · `dinero_html`, no `dinero`: esto va DENTRO de un bloque HTML, donde el
            # markdown no procesa escapes y el `\$` salía con la barra («🧾 \$133»).
            if _pf > 0:
                _chips += (f" · <b style='color:#8a5a0b;'>{_MI('receipt', '#8a5a0b')} "
                           f"{theme.dinero_html(_pf, 0)}</b>")
            _html = (
                "<div style='display:flex;justify-content:space-between;align-items:center;"
                "gap:8px;margin-bottom:6px;'>"
                "<div style='display:flex;align-items:center;gap:7px;min-width:0;'>"
                f"<span style='width:9px;height:9px;border-radius:50%;background:{_col};"
                "flex:none;'></span>"
                "<span style='font-weight:700;font-size:14px;overflow:hidden;"
                f"text-overflow:ellipsis;white-space:nowrap;'>{esc(p.get('Name', ''))}</span></div>"
                f"<span style='background:{_pbg};color:{_pfg};font-size:11px;padding:2px 8px;"
                f"border-radius:6px;white-space:nowrap;'>{esc(_est)}</span></div>"
                "<div style='display:flex;align-items:center;gap:8px;margin-bottom:6px;'>"
                "<div style='flex:1;height:7px;background:#eef1f5;border-radius:20px;"
                "overflow:hidden;'>"
                f"<div style='height:100%;width:{_av}%;background:#2e6da4;"
                "border-radius:20px;'></div></div>"
                # v731 · el número, por `_pct` (con `int()` 0,5 salía «0%»); la barra sigue con `_av`
                f"<span style='font-size:12px;font-weight:600;color:#374151;'>{_pct(p.get('Progress'))}%</span></div>"
                # v306: ID + tipo. El ID en monoespaciada porque es un identificador que
                # se dicta y se busca, no una etiqueta; el tipo solo si está marcado.
                "<div style='font-size:11px;color:#667080;margin-bottom:4px;"
                "font-family:monospace;'>"
                f"{esc(_pid)}"
                + (f"<span style='font-family:inherit;color:#6b7280;'> · "
                   f"{esc(str(p.get('Type', '')).strip())}</span>"
                   if str(p.get('Type', '')).strip() else "")
                + "</div>"
                f"<div style='font-size:12px;color:#6b7280;margin-bottom:5px;'>{_MI('person')} "
                f"{esc(p.get('Client', '') or '—')} · {_MI('calendar_month')} {_ddmm(p.get('StartDate'))} → "
                f"{_ddmm(p.get('EndDateEst'))}</div>"
                f"<div style='font-size:12px;color:#374151;'>{_chips}</div>")
            with _cols[_j].container(border=True, key=f"cart_{_idx}"):
                st.markdown(_html, unsafe_allow_html=True)
                # ⚠️ El botón de facturar SOLO sale si esa obra tiene algo pendiente:
                # en las demás sería un botón que lleva a una factura vacía. Y solo
                # para gestión — el campo ve la cartera pero no factura (v357).
                if _pf > 0 and puede_facturar:
                    _ba, _bf = st.columns(2)
                    if _ba.button(t("Open →"), key=f"cartbtn_{_idx}",
                                  width="stretch"):
                        st.session_state["_admin_open_proj"] = _pid
                        st.rerun()
                    if _bf.button(t(":material/receipt_long: Invoice"), key=f"cartfac_{_idx}",
                                  width="stretch", type="primary",
                                  help=f"New invoice with this project and its client already "
                                       f"chosen · outstanding {theme.dinero(_pf, 0)}"):
                        _ir_a_facturar(_pid, grupo)
                        st.rerun()
                elif st.button(t("Open →"), key=f"cartbtn_{_idx}", width="stretch"):
                    st.session_state["_admin_open_proj"] = _pid
                    st.rerun()


def _pct_facturado(facturado, pendiente):
    """El % facturado de una obra para la columna «Invoiced» de la cartera (v758, #58): facturado / (facturado + lo que
    falta por facturar), con la regla de `pct_tabla` (nunca «0» con algo facturado ni «100» sin todo). `None` si no
    hay ni lo uno ni lo otro: la celda va vacía."""
    f, p = max(0.0, P._num(facturado)), max(0.0, P._num(pendiente))
    if f + p <= 0.005:
        return None
    return max(0, min(100, _pct_tabla(100.0 * f / (f + p))))


def _cartera_lista(proys, alarmas, delays, aheads, costos, pendientes=None,
                   grupo="", puede_facturar=False, facturados=None):
    """Vista LISTA de la cartera (v228): la típica tabla — proyectos por filas, datos por
    columnas. Alternativa a `_cartera_clickeable`; se elige con el toggle de vista.

    ⚠️ v402: **elegir una fila ya no abre el proyecto**. Antes lo abría al instante, y eso
    dejaba la Lista como un sitio donde solo se MIRA el dinero: se veía «Sin facturar» y no
    se podía cobrar sin salir. Ahora la fila se selecciona y aparecen debajo las dos
    acciones explícitas — «Abrir →» y «Facturar» —, que es como ya funcionan Finanzas·Gastos
    (v215) y Usuarios (v226). Decisión del usuario, sabiendo el coste: **abrir pasa de 1 clic
    a 2**, y abrir es lo más frecuente.

    ⚠️ Y NO se hizo con un enlace en la celda, que era la idea de partida. Medido en el
    bundle que distribuye Streamlit (`DataFrame.*.js`), el clic de una celda de enlace hace
    `window.open(url, "_blank", …)` + `preventDefault()`: no recarga la pestaña actual
    —bien—, pero **abre una pestaña nueva**, y una pestaña nueva es una SESIÓN nueva, así
    que sin la cookie de «mantener la sesión» (opcional y desmarcada desde v221) el usuario
    aterriza en el login. Además un `LinkColumn` **ordena por la URL, no por el importe**
    (medido: $980 · $5,200 · $27,883 · $2,960, que es el orden alfabético de los PRJ-####),
    y esta columna existe justamente para ordenar por dónde está el dinero.
    """
    pendientes = pendientes or {}
    proys = sorted(proys, key=lambda p: (-delays.get(str(p.get("ID", "")), 0),
                                         -alarmas.get(str(p.get("ID", "")), 0)))

    def _ddmm(s):
        from core.num import parse_date as _pdt     # v767 · A15
        _d = _pdt(s)
        return _d.strftime("%d/%m/%y") if _d else "—"

    _rows = []
    for p in proys:
        _pid = str(p.get("ID", ""))
        _dl, _ah, _al = delays.get(_pid, 0), aheads.get(_pid, 0), alarmas.get(_pid, 0)
        _c = costos.get(_pid) or {}
        _ppto = (f"{int(round(P._num(_c.get('pct'))))}%" + (" over" if _c.get("over") else "")
                 if P._num(_c.get("presupuesto")) > 0 else "—")
        _users = len([x for x in str(p.get("FieldAssigned", "")).split(";") if x.strip()])
        _sit = (f"{int(round(_dl))} d behind" if _dl
                else (f"{int(round(_ah))} d ahead" if _ah else "—"))
        _rows.append({
            # v306: el ID primero. Es la identidad real (el nombre puede repetirse), y
            # tenerlo en la tabla permite dictarlo, buscarlo y cruzarlo con la hoja.
            "ID": _pid,
            "Project": str(p.get("Name", "")),
            # ⚠️ v398: junto al nombre, no al final. Medido en producción: con 13
            # columnas y la tabla a ~520 px, puesta la décima **había que hacer
            # scroll para encontrarla** — o sea que no cumplía su función, que es
            # ver el dinero pendiente de un vistazo. Existir no es servir.
            "Not invoiced": round(pendientes.get(_pid, 0.0), 2),
            # ⚠️ v408 · el ORDEN de estas claves es el de las columnas (pandas respeta
            # el orden de inserción), y aquí decide qué se ve sin desplazarse. Medido en
            # producción a 1440: la tabla ocupaba 1339 px en 1054 visibles, así que
            # `Usuarios`, `Situación` y `Alertas` —las tres señales de «esto necesita
            # atención»— quedaban al otro lado del scroll, y al ir a buscarlas se
            # perdía el `ID` por la izquierda.
            # ⚠️ NO se arregló encogiendo columnas: se probó y NO cabe. Con 12-13
            # columnas y nombres de obra reales no hay reparto de anchos que quepa sin
            # CORTAR texto — glide recorta por *clip*, SIN elipsis, así que el corte no
            # deja «…» ni se ve en el DOM: hubo que medir `measureText` del canvas
            # contra el ancho de cada columna para descubrir que se comía 60 px del
            # nombre de obra y 60 del cliente. Encoger habría cambiado un problema
            # visible (hay que desplazarse) por uno invisible (lees un nombre a medias).
            # La cura es la de v398: no achicar, PRIORIZAR lo que se ve primero.
            "Progress": max(0, min(100, _pct_tabla(p.get("Progress")))),     # v731 · nunca «0%» con algo hecho
            # v758 · #58: cuánto del precio está facturado (sin GST), junto al avance (maqueta D11). Facturado / (facturado
            # + por facturar) = facturado / el precio de hoy, la misma base que la barra de la cabecera; a costo, el
            # precio de hoy es lo trabajado (M3). Sin nada que facturar ni facturado, vacío (no «0%»).
            "Invoiced": _pct_facturado((facturados or {}).get(_pid, 0.0), pendientes.get(_pid, 0.0)),
            # ⚠️ v558 · «Pace», su propia clave. La migración al inglés (v444) dejó
            # «Situación» y «Estado» las dos como «Status»: en un dict la segunda PISA a
            # la primera, así que el ritmo no salía nunca (visto en producción: 12
            # columnas y ninguna «Pace», con las 3 obras en retraso).
            "Pace": _sit,
            "Alerts": str(_al) if _al else "",
            "Status": _etq(str(p.get("Status", ""))) or "—",
            "Users": _users,
            # De aquí en adelante, contexto: se consulta, no se vigila.
            "Client": str(p.get("Client", "") or "—"),
            "Type": str(p.get("Type", "") or "—"),
            "Inicio": _ddmm(p.get("StartDate")),
            "Fin": _ddmm(p.get("EndDateEst")),
            "Ppto": _ppto,
        })
    # v771 · PRA-17: con las obras que se ven. Tocar Hurstville y buscar «ryde» dejaba «Open → / Invoice» sobre Ryde 2
    _clave_t = edicion.de_filas("cart_tbl", [p.get("ID", "") for p in proys])
    _ev = st.dataframe(
        pd.DataFrame(_rows), hide_index=True, width="stretch",
        # ⚠️ v598 · `single-cell`, como Files en v592: con `single-row` un toque en el NOMBRE solo
        # enmarcaba la celda y la tira de acciones salía únicamente marcando la casilla (visto en
        # producción, con «Tap a row and choose what to do with it» debajo).
        on_select="rerun", selection_mode="single-cell", key=_clave_t,
        column_config=tabla.cfg(None, {
            "Progress": st.column_config.ProgressColumn(
                t("Progress"), min_value=0, max_value=100, format="%d%%", width=78),
            "Invoiced": st.column_config.ProgressColumn(
                t("Invoiced"), min_value=0, max_value=100, format="%d%%", width=82,
                help=t("How much of the price is already invoiced, ex GST. A cost-plus project has no fixed price: "
                       "there it is the share of the work done so far.")),
            # ⚠️ v399: la coma del formato NO es cosmética. Con `"$%.0f"` esta
            # celda pintaba `$27883` mientras la tarjeta de al lado —y el pie de
            # esta misma tabla, que sale de `theme.dinero`— ponían `$27,883`: la
            # misma cifra con dos caras en la misma pantalla. Medido interceptando
            # `fillText` (el DOM no sirve: glide pinta en canvas y su nodo
            # accesible lleva el valor CRUDO, `27882.67`). Se corrigieron los 39
            # formatos de dinero de la app, no solo este.
            # ⚠️ `%d` NO se cambió por `%.0f` en ningún sitio: uno TRUNCA y el otro
            # REDONDEA (3305.76 → $3,305 vs $3,306), así que sustituirlo movería
            # cifras en pantalla sin que nadie lo pidiera.
            "Not invoiced": st.column_config.NumberColumn(
                t("Not invoiced · ex GST"), format="$%,.0f", width=150,
                help=t("The project's estimated revenue minus what has already been invoiced, ex GST (like the invoice lines). You invoice from the card or from the project itself.")),
            # ⚠️ v408 · `pinned` en las dos de identidad. Antes, al desplazarse para
            # llegar a `Ritmo`/`Avisos`, el `ID` se salía por la izquierda — o sea que
            # justo mientras mirabas qué obra tiene problemas dejabas de saber CUÁL es,
            # y el ID es la identidad (el nombre puede repetirse). Verificado con un
            # scroll real: tras 255 px, `ID` y `Proyecto` siguen en su sitio.
            "ID":        st.column_config.TextColumn("ID", width=76, pinned=True),
            # ⚠️ v414 · 248 → 272. Medido en producción: el nombre más largo del grupo
            # («Stockland Wetherill Park — Instalación») ocupa 224 px de los 232 útiles,
            # o sea **8 px de margen**: un nombre 2-3 caracteres más largo se cortaba.
            # Y el corte es SILENCIOSO — comprobado a propósito en una mini-app: glide
            # NO dibuja «…», recorta en seco, así que un nombre a medias parece completo.
            # A 272 el margen pasa a 32 px (~5 caracteres) y ⚠️ **no se pierde ninguna
            # columna de la vista inicial**: siguen entrando las mismas 10, solo hay 24 px
            # más de scroll hacia lo que YA estaba fuera (Inicio · Fin · Ppto).
            # ⚠️ No se sube más: a 300 se cae `Tipo` de la vista. 272 es el máximo que
            # no cuesta nada.
            # Un ancho fijo nunca puede garantizar que quepa cualquier nombre; lo que
            # cierra el caso es que al seleccionar la fila la tira de acciones muestra el
            # nombre COMPLETO (v402).
            "Project":  st.column_config.TextColumn(t("Project"), width=272, pinned=True),
            # Anchos medidos contra el texto REAL más largo de cada columna (peor caso),
            # no elegidos a ojo: con estos, 0 textos cortados.
            "Pace": st.column_config.TextColumn(
                t("Pace"), width=100,
                help=t("Days behind or ahead of the plan.")),
            "Alerts":   st.column_config.TextColumn(
                t("Alerts"), width=70, help=t("Open alerts on the project.")),
            "Status":    st.column_config.TextColumn(t("Status"), width=92),
            "Users":  st.column_config.NumberColumn(
                t("Team"), width=70, help=t("Field staff assigned.")),
        }))
    _tot = sum(pendientes.get(str(p.get("ID", "")), 0.0) for p in proys)
    if _tot > 0:
        # ⚠️ `theme` se importa por función en este módulo, no arriba (v342).
        from core import theme as _Tl
        _n = sum(1 for p in proys if pendientes.get(str(p.get("ID", "")), 0.0) > 0)
        st.caption(t(":material/receipt: **{x}** not invoiced (ex GST) in {n} of the projects shown.",
                     x=_Tl.dinero(_tot, 0), n=_n))
    st.caption(t(":material/touch_app: Tap a row and choose what to do with it.  Budget = % of the budget used (:orange[:material/warning:] if it went over) and over = over budget."))
    try:
        _s = _ev.selection        # v598 · la fila de la CELDA tocada (o la de la casilla)
        _sr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    except Exception:
        _sr = []
    if _sr and _sr[0] < len(proys):
        # ⚠️ La selección NO actúa por sí sola (v402): solo muestra las acciones. Si volviera
        # a abrir el proyecto aquí, el mismo clic tendría dos significados y el botón de
        # facturar no se llegaría a ver nunca.
        from core import theme as _Tb
        _sp = proys[_sr[0]]
        _spid = str(_sp.get("ID", ""))
        _spf = float((pendientes or {}).get(_spid, 0.0) or 0)
        _con_fac = _spf > 0 and puede_facturar
        _cs = st.columns([4.4, 1.5, 1.5]) if _con_fac else st.columns([5.9, 1.5])
        _cs[0].markdown(
            f"**{_sp.get('Name', '')}**  \n"
            # v758 · M2: el importe sin GST, dicho (como la columna y la barra de la obra)
            + (t(":material/receipt: {x} not invoiced (ex GST)", x=_Tb.dinero(_spf, 0))
               if _spf > 0 else t(":material/check: nothing left to invoice")))
        if _cs[1].button(t("Open →"), key="cartlist_open", width="stretch"):
            st.session_state["_admin_open_proj"] = _spid
            st.session_state.pop(_clave_t, None)   # limpia la selección → no re-abre al volver
            st.rerun()
        if _con_fac and _cs[2].button(
                t(":material/receipt_long: Invoice"), key="cartlist_fac", type="primary",
                width="stretch",
                help=f"New invoice with this project and its client already chosen · "
                     f"outstanding {_Tb.dinero(_spf, 0)}"):
            _ir_a_facturar(_spid, grupo)
            st.session_state.pop(_clave_t, None)
            st.rerun()


def _panel_proyectos(grupo: str):
    # ── Proyecto ABIERTO (de una tarjeta, de HOME "ver completo", o del crear) ──
    _pp = st.session_state.pop("_prjsel_pending", None)
    if _pp:
        st.session_state["_admin_open_proj"] = str(_pp)
    _open = st.session_state.get("_admin_open_proj")
    if _open:
        # v726 · un trabajo (JOB-####), o una obra que se convirtió en trabajo (T1: PRJ-0028…), se abre en Projects →
        # Jobs. Un enlace viejo (`&p=PRJ-0028`, una alarma, un correo) no se queda en «not found».
        _jal = str(_open) if P.es_trabajo(str(_open)) else ""
        if not _jal and not P.get_project(str(_open)):
            from core import jobs as _JB
            _jal = _JB.por_alias(str(_open))
        if _jal:
            st.session_state.pop("_admin_open_proj", None)
            st.session_state["_job_open"] = _jal
            st.session_state["_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")
            st.rerun()
        # v315: sin el `---` de debajo. El botón ya iba en su propia fila y el separador
        # metía otros ~35 px entre él y la tarjeta, en una cabecera que ya era la parte
        # más pesada de la pantalla.
        if st.button(t("← Back to the portfolio"), key="pp_back_cartera"):
            st.session_state.pop("_admin_open_proj", None)
            st.rerun()
        _detalle_proyecto(str(_open), grupo)
        return

    # ── Cartera (tarjetas clickeables → abren el detalle) ──
    # v558 · lo que pide el Home («Go to Projects» de un indicador): se empieza LIMPIO y
    # con la vista que se tocó. Se aplica ANTES de instanciar los controles (regla v111).
    _ph = st.session_state.pop("_cart_pending", None)
    if _ph is not None:
        st.session_state["cart_q"] = ""
        st.session_state["cpxseg_cart_filt"] = _ph.get("filtro") or "Todos"
        st.session_state["cart_tipo"] = "Todos"
        if _ph.get("solo"):
            st.session_state["_cart_solo"] = _ph["solo"]
        else:
            st.session_state.pop("_cart_solo", None)
    _fp = st.session_state.pop("_cart_filt_pending", None)     # el contador de la cabecera
    if _fp:
        st.session_state["cpxseg_cart_filt"] = _fp
    # ⚠️ v558 · `persist_state="session"` en los cinco controles: sin él, salir de la cartera
    # (p. ej. «Invoice» y volver con «←») la devolvía a Lista y sin filtros — Streamlit
    # borra el valor de un control que deja de pintarse. Visto en producción.
    # ⚠️ «session», no «page»: medido en AppTest, «page» marca el control para SOLTARLO
    # en cuanto deja de pintarse (como si se cambiara de página) y al volver nace en su
    # valor por defecto; «session» lo devuelve tras varias pasadas fuera. La app es UNA
    # página, así que para ella son lo mismo.
    _ver_arch = st.checkbox(t(":material/archive: Show archived ones too"), key="ver_arch_admin",
                            persist_state="session",
                            help=t("Archived ones do not appear in lists or reports; open them from here to restore them."))
    proys = P.list_projects(grupo=grupo, incluir_archivados=_ver_arch)
    # ⚠️ v781 · INI-09: una alarma de SEGURIDAD de una obra archivada cuenta en el Home a propósito (v694), y al tocarla la cartera decía
    # «0 of 12»: quien iba a resolverla creía que no había nada. Las que pide el Home, estén archivadas o no.
    _pide = {str(x) for x in (st.session_state.get("_cart_solo") or {}).get("ids", [])}
    if _pide and not _ver_arch:
        _estan = {str(p.get("ID", "")) for p in proys}
        proys = proys + [p for p in P.list_projects(grupo=grupo, incluir_archivados=True)
                         if str(p.get("ID", "")) in _pide - _estan]
    if not _ver_arch:
        _n_arch = len([p for p in P.list_projects(grupo=grupo, incluir_archivados=True)
                       if str(p.get("Status", "")) == P.ARCHIVADO])
        if _n_arch:
            st.caption(f":material/inventory_2: {_n_arch} archived project(s) hidden.")
    if not proys:
        # ⚠️ El formulario va ANTES del return: desde v135 el survey ya no crea
        # proyectos, así que si aquí se cortara no habría forma de crear el primero.
        st.info(t("No projects in this company yet. Create the first one here; after that the Survey and the other tools can feed it."))
        _nuevo_proyecto_form(grupo, key="adm")
        return

    # % de presupuesto ejecutado por proyecto — de group_expenses (1 lectura CACHEADA,
    # no N): {pid: {pct, presupuesto, over, ...}}. v223.
    costos = {}
    try:
        from core import expenses as _exp
        _ge = _exp.group_expenses(grupo)
        costos = {str(r.get("id")): r for r in (_ge.get("proyectos") or [])}
    except Exception:
        pass
    alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    delays = P.delays_of_group(grupo)     # {pid: días de retraso} (cacheado)
    aheads = P.aheads_of_group(grupo)     # {pid: días de adelanto} (cacheado)

    # ── Filtro rápido (v209): búsqueda + tipo arriba, el ritmo en su propia fila ──
    # ⚠️ v560 · el ritmo iba en la columna derecha de un [2, 3] junto a la búsqueda: a
    # 846 px con el menú abierto le tocaban 275 px y pedía ~315, así que «On hold» caía
    # a una SEGUNDA línea (medido en producción). En su fila tiene todo el ancho.
    # v306: filtro por TIPO. Solo aparece si el grupo tiene proyectos de más de un tipo
    # (o alguno sin marcar): con todo igual sería un desplegable que no filtra nada.
    _SIN_T = "— no type —"
    _tipos_pres = sorted({str(p.get("Type", "")).strip() or _SIN_T for p in proys})
    _tsel = "Todos"
    if len(_tipos_pres) > 1:
        _fc1, _fc2 = st.columns([3, 2])
    else:
        _fc1, _fc2 = st.container(), None
    _q = _fc1.text_input(t("Search"), key="cart_q", label_visibility="collapsed",
                         persist_state="session",
                         placeholder=t("Search project or client…"))
    if _fc2 is not None:
        # ⚠️ Lo recordado puede ser un tipo que ya no está (se archivó su única obra):
        # se ASIGNA «Todos» antes de instanciar — un valor fuera de las opciones no vale.
        if st.session_state.get("cart_tipo", "Todos") not in ["Todos"] + _tipos_pres:
            st.session_state["cart_tipo"] = "Todos"
        # v558 · «Todos» es el ID interno; en pantalla decía «Todos» (visto en producción).
        _tsel = _fc2.selectbox(t("Type"), ["Todos"] + _tipos_pres, key="cart_tipo",
                               format_func=lambda o: t("All types") if o == "Todos" else o,
                               label_visibility="collapsed", persist_state="session")
    # v558 · clave `cpxseg_*`: el selector segmentado de la app (v551) en vez de bolitas.
    _filt = st.radio(t("Filter"), ["Todos", "🔴 Retraso", "🟢 Adelanto", "⏸ En pausa"],
                     format_func=lambda o: {"Todos": t("All"),
                                            "🔴 Retraso": ":red[:material/trending_down:] " + t("Behind"),
                                            "🟢 Adelanto": ":green[:material/trending_up:] " + t("Ahead"),
                                            "⏸ En pausa": ":material/pause: " + t("On hold")}.get(o, o),
                     horizontal=True, key="cpxseg_cart_filt", label_visibility="collapsed",
                     persist_state="session")
    _ql = (_q or "").strip()
    # v558 · lo que llegó del Home (un indicador): solo esas obras, hasta quitarlo.
    _solo = st.session_state.get("_cart_solo") or None
    _ids_solo = {str(x) for x in (_solo or {}).get("ids", [])}

    def _pasa_sin_ritmo(p):
        _pid = str(p.get("ID", ""))
        if _solo and _pid not in _ids_solo:
            return False
        # El ID entra en la búsqueda: es la identidad del proyecto y ahora se ve, así
        # que tiene que poder buscarse por él (pegar "PRJ-0007" y que salga).
        # v743 · sin acentos ni mayúsculas (A7), la regla de `busqueda`
        if _ql and not busqueda.contiene(_ql, p.get('Name', ''), p.get('Client', ''), _pid):
            return False
        if _tsel != "Todos" and (str(p.get("Type", "")).strip() or _SIN_T) != _tsel:
            return False
        return True

    def _pasa(p):
        _pid = str(p.get("ID", ""))
        if not _pasa_sin_ritmo(p):
            return False
        if _filt == "🔴 Retraso":
            return bool(delays.get(_pid))
        if _filt == "🟢 Adelanto":
            return bool(aheads.get(_pid))
        if _filt == "⏸ En pausa":
            return str(p.get("Status", "")) == "On hold"
        return True
    _base_f = [p for p in proys if _pasa_sin_ritmo(p)]
    _proys_f = [p for p in _base_f if _pasa(p)]

    if _solo:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown(t(":material/filter_alt: From Home: only **{m}** ({n})",
                          m=t(str(_solo.get("motivo", ""))), n=len(_ids_solo)),
                        width="content")
            if st.button(t(":material/close: Show all"), key="cart_solo_x", type="tertiary",
                         width="content"):
                st.session_state.pop("_cart_solo", None)
                st.rerun()

    # ⚠️ v558 · los contadores cuentan LO QUE SE VE (búsqueda, tipo, Home) y son ACTIVOS:
    # antes «3 behind schedule» contaba el grupo entero aunque el filtro dejara 1 obra
    # («1 of 3 · 3 behind», visto en producción) y no hacía nada al tocarlo.
    _nr = sum(1 for p in _base_f if delays.get(str(p.get("ID", ""))))
    _na = sum(1 for p in _base_f if aheads.get(str(p.get("ID", ""))))
    _hc1, _hc2 = st.columns([3, 2], vertical_alignment="center")
    with _hc1.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(f"**{t('Portfolio')} — {len(_proys_f)} of {len(proys)}**", width="content")
        for _cnt, _val, _etq_c, _kc in (
                (_nr, "🔴 Retraso", ":red[:material/cancel:] " + t("{n} behind schedule", n=_nr),
                 "cart_cnt_retraso"),
                (_na, "🟢 Adelanto", ":green[:material/check_circle:] " + t("{n} ahead", n=_na),
                 "cart_cnt_adelanto")):
            if not _cnt:
                continue
            _activo = _filt == _val
            if st.button(_etq_c, key=_kc, type="tertiary", width="content",
                         help=(t("Show all again") if _activo else t("Show only these"))):
                st.session_state["_cart_filt_pending"] = "Todos" if _activo else _val
                st.rerun()
    # v228: toggle de vista — tarjetas (resumen visual) o lista (tabla clásica).
    _view = _hc2.radio(t("View"), ["📋 Lista", "🃏 Tarjetas"], horizontal=True,
                       format_func=lambda o: {"🃏 Tarjetas": t(":material/grid_view: Cards"),
                                              "📋 Lista": t(":material/list: List")}.get(o, o),
                       key="cpxseg_cart_view", label_visibility="collapsed",
                       persist_state="session")
    # Pendiente de facturar de TODO el grupo, en UNA pasada (v397). Medido: ~32 ms y
    # 0 llamadas nuevas a Sheets en un rerun normal — por eso puede ir en la lista
    # (regla v142: medir antes de poner un dato derivado en cada fila).
    try:
        from core import invoices as _INV
        _pend = _INV.pendiente_por_proyecto(grupo)
    except Exception:
        _pend = {}
    try:
        _facd = _INV.facturado_por_proyecto(grupo)          # v758 · la columna «Invoiced»
    except Exception:
        _facd = {}
    if not _proys_f:
        # v558 · con los filtros recordados, «nada coincide» necesita una salida a mano.
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.caption(t("No project matches the filter."), width="content")
            if st.button(t(":material/filter_alt_off: Clear filters"), key="cart_limpiar",
                         type="tertiary", width="content"):
                st.session_state["_cart_pending"] = {}
                st.rerun()
    elif _view == "📋 Lista":
        _cartera_lista(_proys_f, alarmas, delays, aheads, costos, pendientes=_pend,
                       grupo=grupo, puede_facturar=True, facturados=_facd)
    else:
        st.caption(t("Each card shows the summary; tap «Open» to see the detail."))
        _cartera_clickeable(_proys_f, alarmas, delays, aheads, costos,
                            pendientes=_pend, grupo=grupo, puede_facturar=True)
    # `_nuevo_proyecto_form` ya se pliega solo (tiene su propio expander) → no envolver
    # otra vez, o quedan dos expanders "Nuevo proyecto" anidados (v210).
    _nuevo_proyecto_form(grupo, key="adm")


def _portfolio_html(proys, horas, alarmas, ags, delays=None, aheads=None,
                    show_group=False) -> str:
    """Lista de tarjetas de proyecto: punto de estado, nombre/cliente, ubicación,
    píldora, barra de avance, horas y badges de alarmas / retraso / adelanto.
    Retraso → borde rojo + badge ⏰ · Adelanto → borde verde + badge ⏩."""
    delays = delays or {}
    aheads = aheads or {}
    parts = []
    for p in proys:
        est = str(p.get("Status", ""))
        bg, fg, bar = _estado_colors(est)
        av  = P._num(p.get("Progress"))
        nom = str(p.get("Name", "")) or "(no name)"
        pid = str(p.get("ID", ""))
        hrs = horas.get(str(p.get("ID", "")), 0.0)
        na  = alarmas.get(pid, 0)
        ag  = ags.get(str(p.get("GroupingID", "")), "")
        sub = f"{pid} · {str(p.get('Client','')) or '—'}" + (f" · {ag}" if ag else "")
        if show_group and p.get("Group"):
            sub = f"{p.get('Group')} · " + sub     # v653 · el icono va fuera: `sub` se escapa entero
        ubic = str(p.get("Location", "") or "")
        ubic_html = (f'<div style="font-size:11px;white-space:nowrap;overflow:hidden;'
                     f'text-overflow:ellipsis;">{maps.maps_link_html(ubic, ubic, color="#2e6da4")}</div>'
                     if ubic else "")
        alarm = (f'<div style="width:44px;text-align:center;flex:none;color:#c0392b;'
                 f'font-size:12px;font-weight:600;">{_MI('notifications')} {na}</div>'
                 if na else '<div style="width:44px;flex:none;"></div>')
        # Retraso (rojo) / adelanto (verde) → borde + badge de días
        d, adel = delays.get(pid), aheads.get(pid)
        card_border = "border:1px solid #e6e9ef"
        retraso_badge = ""
        if d:
            card_border = "border:1px solid #e6e9ef;border-left:4px solid #c0392b"
            retraso_badge = (f'<span style="font-size:12px;padding:3px 9px;border-radius:20px;'
                             f'background:#fcebeb;color:#a32d2d;white-space:nowrap;flex:none;'
                             f'font-weight:600;">{_MI('alarm')} {d:.0f} d</span>')
        elif adel:
            card_border = "border:1px solid #e6e9ef;border-left:4px solid #1e8449"
            retraso_badge = (f'<span style="font-size:12px;padding:3px 9px;border-radius:20px;'
                             f'background:#eaf3de;color:#3b6d11;white-space:nowrap;flex:none;'
                             f'font-weight:600;">{_MI('trending_up')} {adel:.0f} d</span>')
        parts.append(
            f'<div style="display:flex;align-items:center;gap:12px;padding:11px 14px;'
            f'{card_border};border-radius:10px;margin-bottom:8px;background:#fff;">'
            f'<div style="width:9px;height:9px;border-radius:50%;background:{bar};flex:none;"></div>'
            '<div style="flex:1;min-width:0;">'
            f'<div style="font-size:14px;font-weight:600;color:#1f2937;white-space:nowrap;'
            f'overflow:hidden;text-overflow:ellipsis;">{_esc_html(nom)}</div>'
            f'<div style="font-size:12px;color:#6b7280;white-space:nowrap;overflow:hidden;'
            f'text-overflow:ellipsis;">{(_MI("business") + " ") if show_group and p.get("Group") else ""}{_esc_html(sub)}</div>'
            + ubic_html +
            '</div>'
            + retraso_badge +
            f'<span style="font-size:12px;padding:3px 10px;border-radius:20px;background:{bg};'
            f'color:{fg};white-space:nowrap;flex:none;">{_esc_html(_etq(est))}</span>'
            '<div style="width:118px;flex:none;">'
            '<div style="display:flex;justify-content:space-between;font-size:11px;'
            # v731 · «Avance» en español (sin acento ni artículo: invisible para las redes de idioma, trampa 28)
            f'color:#6b7280;margin-bottom:3px;"><span>{t("Progress")}</span>'
            f'<span style="color:#1f2937;font-weight:600;">{_pct(av)}%</span></div>'
            '<div style="height:6px;background:#eef1f5;border-radius:20px;overflow:hidden;">'
            f'<div style="height:100%;width:{av:.0f}%;background:{bar};"></div></div>'
            '</div>'
            f'<div style="width:54px;text-align:right;flex:none;font-size:12px;color:#6b7280;">'
            f'{_MI("schedule")} {hrs:.0f}h</div>'
            + alarm +
            '</div>'
        )
    return "".join(parts)


def _induccion_section(pid, prj, grupo=None, allow_send=False):
    """Muestra instrucciones particulares + inducciones (links) del proyecto.
    Si allow_send, el admin puede (re)enviarlas por Telegram/email a los asignados."""
    instr = str(prj.get("Instructions", "") or "").strip()
    links = P.parse_links(prj.get("InductionLinks", ""))
    if not instr and not links:
        return
    with st.expander(t(":material/push_pin: Project instructions and inductions"), expanded=bool(links), key=f"exp_ind_{pid}_{bool(links)}"):
        if instr:
            st.markdown(t("**Specific instructions**"))
            st.markdown(instr)
        if links:
            st.markdown(t("**Inductions to complete**"))
            for l in links:
                st.markdown(f"- [{l}]({l})")
            if allow_send and notify.any_channel_configured():
                asignados = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
                if asignados and st.button(t(":material/send: Resend the induction to those assigned"),
                                           key=f"send_ind_{pid}"):
                    n = 0
                    for un in asignados:
                        try:
                            rr = notify.notify_induction(un, prj.get("Name", ""), links)
                            if rr.get("email") or rr.get("telegram"):
                                n += 1
                        except Exception:
                            pass
                    st.success(t(":material/send: Sent to {n} of the crew.", n=n))


def _diagnostico(ps: dict) -> dict:
    """Traduce el cronograma a lo accionable. Todo sale de `ps`; no lee nada nuevo.

    ⚠️ "SPI 0.47" no le dice nada a nadie en obra. Lo que sí: a qué ritmo vas, a
    qué ritmo tendrías que ir, **qué actividad tocaba hoy y sigue sin arrancar**
    y cuál es el próximo hito. Eso es lo que explica el retraso; el % solo lo
    constata.
    """
    sched = ps["sched"]
    acts  = sched["activities"]
    av    = ps.get("avances") or []
    ow    = ps.get("owners") or []          # v502, paralela a `av` (misma regla de indice)
    proj  = ps.get("proj") or {}
    hoy   = ps["today_day"]
    total = max(1, sched["total_dias"])
    ini   = sched["start_date"]

    ev = proj.get("ev", 0.0)

    # Ritmo: %/dia hecho vs %/dia que hace falta para llegar a la fecha
    ritmo_real = (ev / hoy) if hoy and hoy > 0 else None
    dias_rest  = total - hoy
    ritmo_nec  = ((100.0 - ev) / dias_rest) if dias_rest > 0 else None
    factor     = (ritmo_nec / ritmo_real) if (ritmo_real and ritmo_real > 0.01
                                              and ritmo_nec) else None

    tocaban, en_curso, proximo = [], [], None
    for i, a in enumerate(acts):
        pct  = float(av[i]) if i < len(av) else 0.0
        fin  = a["inicio"] + a["duracion"]
        # v698 · D1: la fecha del día N del plan, de su calendario (de lunes a viernes, fuera de pausa)
        f_i  = sched["cal"].fecha(a["inicio"]) if sched.get("cal") else ini + timedelta(days=int(a["inicio"]))
        # `inicio < hoy` (estricto): el dia en que se abre la ventana aun no
        # cuenta como retraso — si no, un proyecto recien creado nace en rojo.
        _ow = str(ow[i]) if i < len(ow) else ""      # v502: LOGIN, se traduce al pintar
        # v505: el nº de Orden viaja para poder casar con las ordenes de compra que
        # esperan a esta actividad. Por ORDEN y no por nombre: el nombre se edita.
        _or = a.get("orden")
        # ⚠️ v772 · INI-02: una a 0 % sigue siendo «debía haber empezado» cuando su ventana ya pasó entera. Desaparecía de aquí, y una
        # obra sin empezar y fuera de fecha decía «Last steps» en verde
        if a["inicio"] < hoy and pct < 100 and (pct <= 0 or hoy <= fin):
            tocaban.append({"nombre": a["nombre"], "avance": pct, "owner": _ow,
                            "orden": _or, "desde": f_i, "dur": a["duracion"]})
        if 0 < pct < 100:
            en_curso.append({"nombre": a["nombre"], "avance": pct, "owner": _ow,
                             "orden": _or,
                             "tarde": hoy > fin})     # arrastrada: ya paso su ventana
        # ⚠️ v665 · el hito es lo que QUEDA por hacer: una actividad ya al 100 % no lo es (ciclo 1:
        # una obra completada seguía diciendo «Next milestone: Prepping starts tomorrow»)
        # v697 · H19 del ciclo 6: tampoco una ya EMPEZADA («Prepping starts on 24/11» con Prepping al 24 %)
        if proximo is None and a["inicio"] > hoy and pct <= 0:
            proximo = {"nombre": a["nombre"], "fecha": f_i,
                       "faltan": a["inicio"] - hoy, "orden": _or}     # v710 · su pedido, si espera uno

    # Sin arrancar y ya tocaba: es LA causa del retraso, no un detalle
    paradas = [x for x in tocaban if x["avance"] <= 0]
    hoy_empieza = [a["nombre"] for i, a in enumerate(acts) if a["inicio"] == hoy and (float(av[i]) if i < len(av) else 0.0) <= 0]
    return {"hoy_empieza": hoy_empieza, "ritmo_real": ritmo_real, "ritmo_nec": ritmo_nec, "factor": factor,
            "dias_rest": dias_rest, "tocaban": tocaban, "paradas": paradas,
            "en_curso": en_curso, "arrastradas": [x for x in en_curso if x["tarde"]],
            "proximo": proximo, "ev": ev, "pv": proj.get("pv", 0.0)}


def _equipo_proyecto(pid, grupo):
    """:material/engineering: Quién ha trabajado en ESTE proyecto y cuántas horas (v216). El dato ya
    estaba (labor_breakdown, usado en 💰 Costos); aquí se surfacea, sin el costo."""
    try:
        from core import expenses as E
        if not E.is_configured():
            return
        _lb = E.labor_breakdown(pid, grupo)
    except Exception:
        return
    st.markdown(t("**:material/groups: Who has worked here**"))
    if not _lb["items"]:
        st.caption(t("Nobody has clocked hours to this project yet."))
        _firmaron_sin_fichar(pid, grupo)            # v694 · H25
        return
    # v559 · por su NOMBRE: salían «Admin2» y «campo000» (Admin2 es «Bobo»).
    _nm = _etq_us([x["usuario"] for x in _lb["items"]])
    st.dataframe(pd.DataFrame([{"Persona": _nm.get(x["usuario"], x["usuario"]),
                                "Horas": x["horas"]}
                               for x in _lb["items"]]),
                 hide_index=True, width="stretch", column_config=tabla.cfg())
    st.caption(f"Total: **{_lb['horas']:.1f} h**")
    _firmaron_sin_fichar(pid, grupo)                # v694 · H25


def _firmaron_sin_fichar(pid, grupo) -> None:
    """v694 · H25 del ciclo 6: quien firmó el Pre-Start de un día y no fichó aquí ese día. helper 1 firmó la charla de
    C6 sin fichar: ni sus horas ni su falta de credencial salían en ningún sitio."""
    try:
        from core import handover as _H
        from core import handover_ui as _HU
        _x = _H.firmaron_sin_fichar(_HU.asistencia(pid, grupo, P.get_project(pid) or {}))
    except Exception as e:
        logger.warning("_firmaron_sin_fichar %s: %s", pid, e)
        return
    if _x:
        _nm = _etq_us(sorted({u for u, _d in _x}))
        st.caption(t(":orange[:material/person_alert:] Signed the Pre-Start but did not clock in here: {l}",
                     l=", ".join("%s (%s)" % (maps.literal_md(_nm.get(u, u)), _fmt_fecha(d)) for u, d in _x[:8])))


# ⚠️ Las CLAVES son los nombres REALES de columna (`auditoria` guarda por ellos): no se
# tocan. Lo que se traduce son los VALORES, que es lo único que se pinta.
_CAMPO_LEGIBLE = {
    "MarginPct": "Margin (%)", "Budget": "Budget", "Progress": "Progress (%)",
    "Status": "Status", "ManualStatus": "Manual status", "StartDate": "Start date",
    "EndDateEst": "Estimated end date", "Client": "Client", "ClientID": "Client",
    "Name": "Name", "FieldAssigned": "Assigned staff",
    "GroupingID": "Grouping", "WeightInGrouping": "Weight in the grouping",
    "HourlyRate": "Hourly rate",
}


def _historial_section(pid: str):
    """Quién cambió qué y cuándo en este proyecto (v342).

    Solo aparece si hay algo anotado: un desplegable vacío en cada proyecto sería
    ruido, y los proyectos anteriores a v342 no tienen rastro.
    """
    try:
        from core import auditoria, theme        # `theme` se importa local en este módulo
        filas = auditoria.historial(entidad="proyecto", entidad_id=pid, limite=50)
    except Exception:
        return
    if not filas:
        return
    # v559 · quién por su NOMBRE, la fecha en DD/MM/YYYY y la plantilla también con
    # nombres (salía «campo000 → campo000;helper leader» y «2026-10-09 10:52:39»).
    _logins = {str(r.get("User", "") or "") for r in filas}
    for r in filas:
        for campo, (antes, despues) in (r.get("cambios") or {}).items():
            if campo == "FieldAssigned":
                for v in (antes, despues):
                    _logins |= {x.strip() for x in str(v or "").split(";") if x.strip()}
    _nm = _etq_us(sorted(x for x in _logins if x))

    def _valor(campo, v):
        # ⚠️ Un 0 es un VALOR, no un vacío: `str(v or "")` lo pintaba «(empty)» y el
        # avance que volvía a 0 parecía borrado («Progress (%): 2.0 → (empty)»).
        if v is None or str(v).strip() == "":
            return t("(empty)")
        if campo == "FieldAssigned":
            return ", ".join(_nm.get(x.strip(), x.strip())
                             for x in str(v).split(";") if x.strip()) or t("(empty)")
        if campo in ("StartDate", "EndDateEst"):
            return _fmt_fecha(v)
        return str(v).strip()

    with st.expander(f":material/history: Change history ({len(filas)})"):
        st.caption(t("Changes that move money or the project's status are recorded (profit per hour, "
                 "fixed profit, budget, dates, progress, client, staff)."))
        for r in filas:
            _u = str(r.get("User", "") or "")
            _quien = _nm.get(_u, _u) or "—"
            _f = str(r.get("Date", "") or "")
            st.markdown(f"**{_fmt_fecha(_f)} {_f[11:16]}** · {_quien}")
            for campo, (antes, despues) in (r.get("cambios") or {}).items():
                _lbl = _CAMPO_LEGIBLE.get(campo, campo)
                _a = _valor(campo, antes)
                _d = _valor(campo, despues)
                st.markdown(
                    f"&nbsp;&nbsp;&nbsp;&nbsp;{_esc_html(str(_lbl))}: "
                    f"<span style='color:{theme.GRIS_SUAVE}'>{_esc_html(_a)}</span> → <b>{_esc_html(_d)}</b>",
                    unsafe_allow_html=True)


def _completada(prj) -> bool:
    """¿La obra está al 100 % (o marcada «Completed»)? (v665; la regla vive en `projects.es_completada` desde v673)"""
    return P.es_completada(prj)


def _guardar_datos_obra(pid, grupo, prj, campos, ctx, cierre="", liberar=False):
    """Guarda el formulario «Project data» y avisa (lo que hacía el botón, v670 sacado aquí para poder confirmarlo
    antes al cancelar o pausar). `cierre` = «Cancelled» / «On hold» cuando viene de `_confirmar_cierre`: entonces el
    aviso a la gente lo DICE (ciclo 2: les llegó «The project details were updated.») y, con `liberar`, se les quita
    del tablero desde hoy. Acaba en `st.rerun()`."""
    # ⚠️ v771 · PRA-05: las altas y bajas que hizo ESTA persona, sobre la cuadrilla de AHORA (la pregunta de cancelar puede
    # confirmarse horas después)
    def _difs(suyo, antes):
        return [x for x in suyo if x not in antes], [x for x in antes if x not in suyo]
    nombre = ctx["nombre"]
    _mas, _menos = _difs(ctx["asignados"], ctx["actuales"])
    actuales = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
    asignados = [x for x in actuales if x not in _menos] + [x for x in _mas if x not in actuales]
    _sobre = {"FieldAssigned": P.altas_bajas(_mas, _menos)} if _mas or _menos else {}
    _cm, _cq = _difs(ctx.get("certs") or [], ctx.get("certs0") or [])
    if _cm or _cq:
        _sobre["RequiredCerts"] = P.altas_bajas(_cm, _cq)
    if not campos and not _sobre:                     # v771 · sin nada cambiado no hay aviso a la cuadrilla
        flash.info(t("No changes to save."))
        st.rerun()
    # ⚠️ v703 · H14 del ciclo 7: al REANUDAR una obra en pausa (o cancelada) solo salía «Changes saved.», y a la
    # cuadrilla —a la que se le dijo «You are off it until it restarts»— le llegaba «The project details were updated.»
    _parada = ("On hold", "Cancelled")
    _reanuda = bool(not cierre and str(prj.get("ManualStatus", "") or "") in _parada
                    and str(campos.get("ManualStatus", prj.get("ManualStatus", "")) or "") not in _parada)
    # ⚠️ v742 · si no se guarda, se dice y NADA más: decía «Changes saved.» y avisaba a la cuadrilla de un cambio que
    # la hoja no tenía.
    _okg, _msgg = P.update_project(pid, campos, **({"sobre": _sobre} if _sobre else {}))
    if not _okg:
        flash.error(t("The changes were NOT saved: {e}", e=_msgg))
        st.rerun()
    # Notificar a los usuarios de campo recién asignados
    nuevos = [x for x in asignados if x not in actuales]
    _sent, _avisados = 0, []
    if nuevos and not cierre:
        _info = {"Name": nombre, "Client": ctx["cliente"], "Location": ctx["ubic"],
                 "StartDate": ctx["f_ini"], "EndDateEst": ctx["f_fin"], "InductionLinks": ctx["ind"]}
        for un in nuevos:
            try:
                rr = notify.notify_assignment(un, _info)
                if rr.get("email") or rr.get("telegram"):
                    _sent += 1
                    _avisados.append(un)
            except Exception:
                pass
    # Si cambiaron las inducciones, reenviarlas a los ya asignados
    if not cierre and str(ctx["ind"]).strip() != str(prj.get("InductionLinks", "")).strip():
        _links = P.parse_links(ctx["ind"])
        if _links:
            for un in [x for x in asignados if x not in nuevos]:
                try:
                    notify.notify_induction(un, nombre, _links)
                except Exception:
                    pass

    # Aviso de cambio al campo ya asignado (los nuevos ya recibieron la asignación). v670 · al cancelar o pausar,
    # el aviso DICE qué pasó, a todos los asignados.
    _txt = {"Cancelled": "This project has been cancelled. You are off it from today.",
            "On hold": "This project is on hold from today. You are off it until it restarts."}.get(
        cierre, "The project details were updated.")
    if _reanuda:
        _txt = "This project has restarted. You are back on it: the office will put your days on the board."
    _dest = asignados if cierre else [x for x in asignados if x not in nuevos]
    # ⚠️ v706 · V4 del ciclo 7 (lo de V1, del lado del CAMPO): «the office will put your days on the board» llegaba
    # aunque la pausa dejó sus días en el tablero (C7: 8 días). A quien sigue en él desde hoy se le dice que siguen.
    _envios = [(_txt, _dest)]
    if _reanuda:
        try:
            from core import roster as _R
            _dias = _R.dias_desde(grupo, pid, clock.today(grupo))
        except Exception:
            _dias = {}
        _con = [x for x in _dest if _dias.get(x)]
        _envios = [(_txt, [x for x in _dest if x not in _con]),
                   ("This project has restarted. You are back on it: your days on the board stay as they were.", _con)]
    for _t_av, _d_av in _envios:
        if not _d_av:
            continue
        try:
            alerts.notify_change(pid, grupo, _t_av, st.session_state.get("auth", {}).get("usuario", ""),
                                 _d_av, nombre)
        except Exception:
            pass
    # v219: sincronizar el planificador — poner a los nuevos en el
    # proyecto entre sus fechas y quitar del roster a los desasignados.
    _quitados = [x for x in actuales if x not in asignados]
    # ⚠️ v667 · por `flash`: el `st.toast` y los avisos del tablero se pintaban justo antes
    # del `st.rerun()` y se perdían (ciclo 1: «Save changes» asignó y avisó a 3 sin decir nada,
    # mientras el alta sí dice «2 field user(s) notified»)
    if cierre:
        flash.exito(t("Project cancelled.") if cierre == "Cancelled" else t("Project put on hold."))
    elif _reanuda:
        # v703 · H14: la confirmación va con «Plan it» encima del formulario (`_aviso_reanudada`), no como aviso suelto
        st.session_state[f"_prj_reanudada_{pid}"] = {
            "n": len([x for x in asignados if x not in nuevos]), "nuevos": _sent,
            "avisados": ", ".join(_nombres_de(_avisados, grupo))}
        st.session_state["_reanudada_bajar"] = True
    else:
        flash.exito(t("Changes saved.") + (" " + t(":material/send: {n} of the crew notified: {l}.",
                                                  n=_sent, l=", ".join(_nombres_de(_avisados, grupo)))
                                           if _sent else ""))
    if liberar:
        try:
            from core import roster as _R
            _n = _R.limpiar_proyecto(grupo, pid, desde=clock.today(grupo))
            if _n is None:                   # v777 · PRA-09: el aviso de abajo estaba escrito y no saltaba nunca
                raise _R.SinTablero()
            if _n:
                flash.info(t(":material/calendar_month: Board: {n} day(s) cleared from today.", n=_n))
        except Exception as e:
            logger.warning("_guardar_datos_obra liberar %s: %s", pid, e)
            flash.aviso(t("The board could not be cleared: do it in Planning."))
    # ⚠️ v777 · PRA-16: una obra que YA estaba parada no se planifica: pausar es justo lo que vació el tablero (v670)
    _sigue_parada = not cierre and str(campos.get("ManualStatus", prj.get("ManualStatus", "")) or "") in (*_parada, P.ARCHIVADO)
    if nuevos and _sigue_parada:
        flash.info(t(":material/pause_circle: The project is stopped, so nobody was put on the board. Plan them when it restarts."))
    _autoagenda(grupo, pid, [] if cierre or _sigue_parada else nuevos, _quitados, ctx["f_ini"], ctx["f_fin"], al_flash=True)
    st.rerun()


def _aviso_reanudada(pid, info, grupo=None):
    """v703 · H14 del ciclo 7: «Job restarted.» con a quién se avisó y «Plan it» (la pausa quitó a la cuadrilla del
    tablero desde ese día: nadie vuelve a él solo). Encima del formulario de datos, donde se pulsó «Save changes»."""
    with st.container(border=True, key="cpx_obra_reanudada"):
        _bajar_a("cpx_obra_reanudada", "_reanudada_bajar")
        _n = int(info.get("n") or 0)
        st.success(t(":material/play_circle: **Project restarted.**") + " "
                   + (t("{n} of the crew told they are back on it.", n=_n) if _n
                      else t("Nobody is assigned to it yet.")))
        if info.get("nuevos"):
            st.caption(t(":material/send: {n} of the crew notified: {l}.", n=info["nuevos"], l=info.get("avisados", "")))
        # Planning es de la oficina (el propietario no lo tiene, como en `_plan_semana_section`)
        _plan = str((st.session_state.get("auth") or {}).get("rol", "")) == "administrator"
        if _plan:
            # v704 · V1 del ciclo 7: lo que HAY en el tablero desde hoy, al pintar (tras guardar ya está al día). La
            # casilla de quitarlo al pausar se puede desmarcar: «The pause took the crew off the board» no era verdad.
            _tab = None
            if grupo:
                try:
                    from core import roster as _R
                    _tab = sum(_R.dias_desde(grupo, pid, clock.today(grupo)).values())
                except Exception:
                    _tab = None
            st.caption(t("Nobody is on the board for it from today: plan their days.") if _tab == 0
                       else t("{n} day(s) on the board for it from today: check they still hold.", n=_tab)
                       if _tab else t("Check its days on the board."))
        _y, _k = st.columns(2)
        if _plan:
            _y.button(t(":material/bolt: Plan it"), key=f"reanudada_plan_{pid}", type="primary", width="stretch",
                      on_click=_planificar_reanudada, args=(str(pid),))
        if _k.button(t("Not now") if _plan else t("OK"), key=f"reanudada_no_{pid}", width="stretch"):
            st.session_state.pop(f"_prj_reanudada_{pid}", None)
            st.rerun()


def _planificar_reanudada(pid) -> None:
    """v703 · «Plan it» tras reanudar: olvida el aviso y va a Planning → Assign con la obra (callback)."""
    st.session_state.pop(f"_prj_reanudada_{pid}", None)
    _planificar_obra(pid)


def _confirmar_cierre(pid, grupo, prj, pend):
    """«¿Cancelar esta obra?» con lo que queda abierto (v670, H18 del ciclo 2), encima del formulario de datos."""
    _canc = pend.get("est") == "Cancelled"
    # clave LITERAL (verif_v585): hay una sola ficha abierta a la vez
    with st.container(border=True, key="cpx_cierre_obra"):
        _bajar_a("cpx_cierre_obra", "_cierre_bajar")       # el botón quedó al pie del formulario
        st.markdown(t("#### :material/block: Cancel this project?") if _canc
                    else t("#### :material/pause_circle: Put this project on hold?"))
        _l = lista_abierta(pid, grupo, prj)
        if _l:
            st.warning(t(":material/flag: **Still open on it:**") + "\n\n" + "\n".join(f"- {x}" for x in _l))
        else:
            st.caption(t("Nothing is left open on it (invoices, claims, orders, board, people)."))
        try:
            from core import roster as _R
            _n_tab = sum(_R.dias_desde(grupo, pid, clock.today(grupo)).values())
        except Exception:
            _n_tab = 0
        _lib = (st.checkbox(t("Take it off the board from today ({n} day(s))", n=_n_tab), value=True,
                            key=f"cierre_lib_{pid}") if _n_tab else False)
        if [x for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]:
            st.caption(t("The people assigned are told the project is cancelled.") if _canc
                       else t("The people assigned are told the project is on hold."))
        _y, _k = st.columns(2)
        if _y.button(t(":material/block: Yes, cancel it") if _canc else t(":material/pause_circle: Yes, put it on hold"),
                     key=f"cierre_si_{pid}", type="primary", width="stretch"):
            st.session_state.pop(f"_prj_cierre_{pid}", None)
            _guardar_datos_obra(pid, grupo, prj, pend["campos"], pend["ctx"], cierre=pend["est"], liberar=_lib)
        if _k.button(t("Back (nothing saved)"), key=f"cierre_no_{pid}", width="stretch"):
            st.session_state.pop(f"_prj_cierre_{pid}", None)
            st.rerun()


def lista_abierta(pid: str, grupo: str, prj: dict) -> list:
    """Lo que queda ABIERTO al CANCELAR o PAUSAR una obra, como frases (v670, H18 del ciclo 2).

    Ciclo 2: PRJ-0043 se canceló con «Changes saved.» y nada más, con una factura por cobrar, una certificación
    emitida y su retención, $39,200 gastados, una persona asignada y en el tablero HOY. Cada fuente en su `try`: una
    que falle se dice, y no se afirma «nada abierto» de lo que no se miró (como `lista_cierre`)."""
    from core import theme as _T
    out = []
    try:
        from core import invoices as _I
        if _I.is_configured():
            for f in _I.list_facturas(grupo):
                if _I.estado_cobro(f) in ("anulada", "cobrada"):
                    continue
                if any(str(ln.get("proyecto_id", "")) == str(pid) for ln in _I.lineas_de(f)):
                    _s = round(P._num(f.get("Total")) - P._num(f.get("Collected")), 2)
                    if _s > 0.005:
                        out.append(t("Invoice No. {n}: **{x}** still to collect.", n=f.get("Number", ""),
                                     x=_T.dinero(_s)))
    except Exception as e:
        logger.warning("lista_abierta facturas %s: %s", pid, e)
        out.append(t("The invoices could not be checked."))
    try:
        from core import claims as _CL
        if _CL.is_configured():
            for r in _CL.reclamaciones(pid):
                if str(r.get("Status", "")) == _CL.EMITIDA and not _CL.es_liberacion(r):
                    out.append(t("Claim #{n} issued and not paid: net **{x}**.", n=r.get("Number", "?"),
                                 x=_T.dinero(P._num(r.get("ThisClaim")) - P._num(r.get("Retention")))))
            _ret = _CL.retenido(pid)["pendiente"]
            if _ret > 0.005:
                out.append(t("**{x}** of retention still held by the client.", x=_T.dinero(_ret)))
    except Exception as e:
        logger.warning("lista_abierta certificaciones %s: %s", pid, e)
        out.append(t("The progress claims could not be checked."))
    try:
        from core import orders as _O
        if _O.is_configured():
            for o in _O.list_for(pid, _O.PENDIENTE):
                out.append(t("Order {o} ({s}): **{x}** ordered and not received.", o=o.get("ID", ""),
                             s=maps.literal_md(str(o.get("Supplier", ""))), x=_T.dinero(P._num(o.get("Amount")))))
    except Exception as e:
        logger.warning("lista_abierta órdenes %s: %s", pid, e)
        out.append(t("The purchase orders could not be checked."))
    try:
        from core import roster as _R
        _d = _R.dias_desde(grupo, pid, clock.today(grupo))
        if _d:
            out.append(t("**{n} day(s)** on the board from today: {l}.", n=sum(_d.values()),
                         l=", ".join(maps.literal_md(x) for x in _nombres_de(sorted(_d), grupo))))
    except Exception as e:
        logger.warning("lista_abierta tablero %s: %s", pid, e)
        out.append(t("The board could not be checked."))
    _as = [x.strip() for x in str((prj or {}).get("FieldAssigned", "")).split(";") if x.strip()]
    if _as:
        out.append(t("Assigned to it: {l}.", l=", ".join(maps.literal_md(x) for x in _nombres_de(_as, grupo))))
    return out


def lista_cierre(pid: str, grupo: str, prj: dict) -> list:
    """Lo que sigue ABIERTO en una obra terminada, como frases (v665).

    Ciclo 1: PRJ-0039 pasó a «Completed» con una alarma del false car con X, tareas de To-do sin
    hacer, un activo en la obra y parte del precio sin facturar, y nada lo dijo. Cada fuente va en su
    `try`: una que falle no se lleva a las demás (y no se dice «nada abierto» de lo que no se miró).
    """
    from core import theme as _T
    out = []
    try:
        if alerts.is_configured():
            # v711 · solo las ALARMAS: un aviso que la oficina mandó al campo no impide archivar
            _n = len([a for a in alerts.list_alerts(pid, "abierta") if alerts.es_alarma(a)])
            if _n:
                out.append(t("**{n}** open alert(s): resolve them in «Alerts» (a safety one needs a note).", n=_n))
    except Exception as e:
        logger.warning("lista_cierre alertas %s: %s", pid, e)
        out.append(t("The alerts could not be checked."))
    try:
        from core import tareas as _TA
        if _TA.is_configured():
            _n = len(_TA.pendientes(pid))
            if _n:
                out.append(t("**{n}** To-do item(s) still pending.", n=_n))
    except Exception as e:
        logger.warning("lista_cierre tareas %s: %s", pid, e)
        out.append(t("The To-do list could not be checked."))
    # v676 · y el TABLERO desde mañana (H4 del ciclo 3: installer CI 1 seguía planificado en PRJ-0039, terminada el
    # 09/11, esta semana y la siguiente). El botón para liberarlo va en `_cierre_section`.
    try:
        from core import roster as _RO
        _dd = _RO.dias_desde(grupo, pid, clock.today(grupo) + timedelta(days=1))
        if _dd:
            out.append(t("**{n}** day(s) still on the board from tomorrow: {who}.", n=sum(_dd.values()),
                         who=", ".join(_nombres_de(list(_dd), grupo))))
    except Exception as e:
        logger.warning("lista_cierre tablero %s: %s", pid, e)
        out.append(t("The board could not be checked."))
    try:
        from core import inventory as _INV
        if _INV.is_configured():
            _a = [a for a in _INV.list_activos(grupo)
                  if str(a.get("LocationType", "")).strip().lower() == "project"
                  and str(a.get("LocationRef", "")).strip() == str(pid)]
            if _a:
                out.append(t("**{n}** asset(s) still on site: {l}.", n=len(_a),
                             l=", ".join(maps.literal_md(a.get("Name", "")) for a in _a[:5])))
    except Exception as e:
        logger.warning("lista_cierre activos %s: %s", pid, e)
        out.append(t("The assets on site could not be checked."))
    try:
        from core import invoices as _I
        if _I.is_configured():
            _p = _I.pendiente_de_facturar(pid, grupo, prj)
            if _p > 0.5:
                out.append(t("**{x}** of the price still to invoice.", x=_T.dinero(_p)))
    except Exception as e:
        logger.warning("lista_cierre facturas %s: %s", pid, e)
        out.append(t("What is left to invoice could not be checked."))
    return out


def _liberar_tablero_obra(grupo, pid) -> None:
    """Callback (v676): quita la obra del tablero desde MAÑANA; lo pasado se queda como se planificó."""
    from core import roster as _RO
    _man = clock.today(grupo) + timedelta(days=1)
    n = _RO.limpiar_proyecto(grupo, pid, desde=_man)
    # v677 · con el NOMBRE de la obra, como el Radar (decía «PRJ-0039: 40 day(s) freed…»)
    _nom = str((P.get_project(pid) or {}).get("Name", "") or "").strip()
    if n is None:                            # v777 · PRA-09
        flash.error(t("The board could not be changed just now: {p} is still on it. Try again.", p=_nom or pid))
        return
    flash.exito(t("{p}: {n} day(s) freed on the board from {f}.", p=f"{_nom} ({pid})" if _nom else pid, n=n,
                  f=_fmt_fecha(_man.isoformat())))


def _cierre_section(pid: str, grupo: str, prj: dict):
    """La lista de cierre de una obra al 100 % (v665)."""
    if not _completada(prj):
        return
    _l = lista_cierre(pid, grupo, prj)
    if _l:
        st.warning(t(":material/flag: **The project is complete — before closing it:**") + "\n\n"
                   + "\n".join(f"- {x}" for x in _l))
        # v676 · liberar el tablero desde mañana, aquí mismo (H4 del ciclo 3; cancelar ya lo ofrecía desde v670)
        if str((st.session_state.get("auth") or {}).get("rol", "")) == "administrator":
            try:
                from core import roster as _RO
                _hay = bool(_RO.dias_desde(grupo, pid, clock.today(grupo) + timedelta(days=1)))
            except Exception:
                _hay = False
            if _hay:
                st.button(t(":material/event_busy: Free it on the board from tomorrow"), key=f"cierre_lib_{pid}",
                          on_click=_liberar_tablero_obra, args=(grupo, str(pid)))
    else:
        st.success(t(":material/task_alt: **The project is complete and nothing is left open** (alerts, To-do, "
                     "assets on site, invoicing). You can archive it in «Data»."))


def _planificar_obra(pid) -> None:
    """v666 · A Planning → Panel con «Assign» abierto y esta obra elegida (callback: sin `st.rerun`)."""
    st.session_state["ai_prj"] = str(pid)
    st.session_state["_panel_tool"] = "asignar"
    st.session_state["_admin_nav_pending"] = ("planificacion", "🎛 Panel")


def _plan_semana_section(pid: str, grupo: str, prj: dict):
    """v666 · Si nadie está planificado en esta obra esta semana, se dice aquí, con el botón para hacerlo.

    Ciclo 1: PRJ-0040 nació sin nadie en el tablero («nothing was overwritten») y nada lo señalaba
    después, ni en la ficha ni en Planning. Solo la oficina (el propietario no tiene Planning)."""
    if str((st.session_state.get("auth") or {}).get("rol", "")) != "administrator":
        return
    try:
        from core import roster as R
        if str(prj.get("Status", "")) not in R.ACTIVAS_PLAN:
            return
        sp = R.sin_planificar(grupo, R.lunes_de(clock.today(grupo)))
    except Exception as e:
        logger.warning("_plan_semana_section %s: %s", pid, e)
        return
    if str(pid) in sp["obras"]:
        c1, c2 = st.columns([4, 1])
        c1.warning(t(":material/event_busy: **Nobody is planned on this project this week.** The Radar in Planning "
                     "lists it too."))
        c2.button(t(":material/bolt: Plan it"), key=f"plan_sp_{pid}", width="stretch",
                  on_click=_planificar_obra, args=(str(pid),))
        return
    _jf = [u for u, p in sp["jefes"] if p == str(pid)]
    _van = [u for u in _jf if u in sp.get("fuera", ())]             # v787 · de vacaciones no es «sin planificar»
    _jf = [u for u in _jf if u not in _van]
    if _van:
        st.caption(t(":material/beach_access: Head installer {x}: away all this week.", x=", ".join(_nombres_de(_van, grupo))))
    if _jf:
        st.caption(t(":material/engineering: Head installer {x}: no day on this project this week.",
                     x=", ".join(_nombres_de(_jf, grupo))))


def _estado_section(pid: str, grupo: str, prj: dict):
    """Pestaña :material/bar_chart: Estado (v211: doble columna arriba — cómo va | alarmas + equipo; el
    ritmo, el desglose y el cronograma van a ancho completo abajo)."""
    _cierre_section(pid, grupo, prj)                 # v665 · lo que queda abierto al terminar
    _plan_semana_section(pid, grupo, prj)            # v666 · nadie planificado esta semana
    ps = P.project_schedule(pid)
    if not (ps and ps["sched"].get("activities")):
        _alerts_section(pid, grupo, prj.get("Name", ""), allow_report=False)
        st.info(t("This project has no activities, so there is no schedule to follow. Add them in :material/edit: Data."))
        return

    d    = _diagnostico(ps)
    proj = ps.get("proj") or {}
    dv   = proj.get("desvio", 0.0)
    # v500: el retraso y el fin previsto salen de la CADENA, no del ritmo (SPI).
    dg   = proj.get("dias_cadena", 0.0)
    # ⚠️ v673 · una obra TERMINADA ya no tiene plan por delante (H3 del ciclo 2: «Projected finish 16/12/2026» de una
    # obra acabada), y una cancelada o en pausa tampoco (visto verificando v672: PRJ-0043, cancelada, decía «11 points
    # behind plan» y «not started, should have started»). Sin proyección, sin ritmo y sin actividades «paradas».
    _hecha = _completada(prj)
    _quieta = (not _hecha) and (P.es_cancelada(prj) or str(prj.get("Status", "")) == "On hold")
    if _hecha or _quieta:
        # v675 · y sin «Next milestone» (verificando v673: PRJ-0043, cancelada, decía «… starts on 19/11 (in 4 days)»)
        d = dict(d, paradas=[], arrastradas=[], en_curso=[dict(x, tarde=False) for x in (d.get("en_curso") or [])],
                 proximo=None)
    _fin_real = P.fecha_terminada(pid) if _hecha else None
    # v676 · una obra que AÚN NO HA EMPEZADO tampoco va «on plan · day -1 of 25» (H5 del ciclo 3): dice cuándo empieza
    from core.num import parse_date as _pd0
    _ini0, _hoy0 = _pd0(prj.get("StartDate")), clock.today(grupo)
    _antes = (not _hecha) and (not _quieta) and _ini0 is not None and _ini0 > _hoy0

    # ── Titular: una frase que diga como va, antes de cualquier numero ──
    # ⚠️ v311: el titular se pintaba con `**...**` DENTRO de un `<div>` y Streamlit no
    # procesa markdown dentro de HTML → en pantalla salían los asteriscos literales
    # ("Vas **54 puntos por debajo** del plan"). Se emite `<b>` con el color del estado.
    # ⚠️ v452: la frase va ENTERA como clave de traduccion (con `{n}` de marcador), no
    # partida en `t("You are") + ... + t("plan")`: el orden de palabras cambia entre
    # idiomas y tres claves sueltas no se pueden recomponer en otro idioma.
    if _hecha:
        _tit_html, _col = ((t("The project <b>finished on {f}</b>").replace("{f}", _fmt_fecha(_fin_real.isoformat()))
                            if _fin_real else t("The project is <b>complete</b>")), "#1e8449")
    elif _quieta:
        _tit_html, _col = ((t("The project is <b>cancelled</b>: there is no plan to follow") if P.es_cancelada(prj)
                            else t("The project is <b>on hold</b>: the plan is paused")), "#6b7280")
    elif _antes:
        _faltan0 = (_ini0 - _hoy0).days
        _tit_html, _col = (t("The project <b>starts on {f}</b> ({c})").replace("{f}", _fmt_fecha(_ini0.isoformat()))
                           .replace("{c}", t("tomorrow") if _faltan0 == 1 else t("in {n} days", n=_faltan0)), "#2e6da4")
    elif dv <= -1:
        _tit_html, _col = (t("You are <b>{n} points behind</b> plan").replace("{n}", f"{abs(dv):.0f}"), "#c0392b")
    elif dv >= 1:
        _tit_html, _col = (t("You are <b>{n} points ahead of</b> plan").replace("{n}", f"{dv:.0f}"), "#1e8449")
    else:
        _tit_html, _col = ("You are <b>on plan</b>", "#2e6da4")
    # ⚠️ proj["today_day"] viene CLAMPADO al total: en un proyecto pasado de fecha
    # diria "día 29 de 29" llevando 40. El real es ps["today_day"].
    _hoy_real = ps["today_day"]
    _tot      = proj.get("total", 0)
    # v698 · D1: días de TRABAJO (de lunes a viernes, fuera de pausa)
    _dia_txt  = (f"working day {_hoy_real} of {_tot}" if _hoy_real <= _tot
                 else f"working day {_hoy_real} — {_hoy_real - _tot} more than the {_tot} planned")

    # ── KPIs (tarjetas, no st.metric planos) ──
    _fin = (proj["fecha_cadena"].strftime("%d/%m/%Y")
            if proj.get("fecha_cadena") else "—")
    _pd  = proj.get("dias_cadena")
    _cf  = "#c0392b" if (_pd is not None and _pd > 0.5) else (
           "#1e8449" if (_pd is not None and _pd < -0.5) else None)
    _est = ("On time" if abs(dg) < 0.5
            else f"{abs(dg):.0f} d {"behind" if dg > 0 else "ahead"}")
    # v212: "Avance real" ya está en la cabecera del detalle (métrica + barra) → no
    # repetirlo aquí. "Debería ir" y "Desvío" se leen contra ese avance de la cabecera.
    tarj = [_kpi_card(t("Should be at"), f"{_pct(d['pv'])}%"),       # v732 · `_pct` (la red de v731 no veía `pv`)
            _kpi_card(t("Variance"), f"{dv:+.0f}%", _col),
            _kpi_card(t("Situation"), _est, "#c0392b" if dg > 0.5 else None),
            _kpi_card(t("Projected finish"), _fin, _cf)]
    if _hecha:                     # v673 · H3: cuándo terminó, frente a lo planificado
        from core.num import parse_date as _pdt
        _pf = _pdt(prj.get("EndDateEst"))
        _vs = (_fin_real - _pf).days if (_fin_real and _pf) else None
        tarj = [_kpi_card(t("Finished on"), _fmt_fecha(_fin_real.isoformat()) if _fin_real else "—", "#1e8449"),
                _kpi_card(t("Planned finish"), _fmt_fecha(prj.get("EndDateEst")) or "—"),
                _kpi_card(t("Vs the planned finish"),
                          "—" if _vs is None else (t("on the date") if _vs == 0 else f"{_vs:+d} d"),
                          "#c0392b" if (_vs or 0) > 0 else ("#1e8449" if (_vs or 0) < 0 else None))]
        _dia_txt = ""
    elif _quieta:
        tarj, _dia_txt = [], ""
    elif _antes:                   # v676 · H5: sin desvío ni «situación» antes de empezar
        tarj = [_kpi_card(t("Starts on"), _fmt_fecha(_ini0.isoformat()), "#2e6da4"),
                _kpi_card(t("Planned finish"), _fmt_fecha(prj.get("EndDateEst")) or "—"),
                _kpi_card(t("Working days planned"), f"{_tot}")]
        _dia_txt = ""

    # ── v311: titular + KPIs a ANCHO COMPLETO ────────────────────
    # Antes iban en la columna izquierda de un [3,2] cuya derecha llevaba 6 alarmas
    # y una tabla: el bloque corto quedaba enfrente del largo y la izquierda se veía
    # vacía ~800 px. Ahora lo corto va arriba a lo ancho y abajo se enfrentan dos
    # bloques LARGOS (actividades | alarmas), que es lo que equilibra la pantalla.
    # ⚠️ El titular va en `st.markdown` SIN html: iba dentro de un `<div>` y ahí el
    # markdown NO se procesa, así que los `**` salían literales en pantalla.
    st.markdown(f"<span style='font-size:16px'>{_tit_html}</span>"
                + (f"<span style='color:#6b7280;font-size:14px'> · {_dia_txt}</span>" if _dia_txt else ""),
                unsafe_allow_html=True)
    # v581 · rejilla: a 846 px con el menú «Projected finish» caía sola a 472 px
    if tarj:
        st.markdown('<div class="cpx-kpis" style="margin:8px 0 10px">'
                    + "".join(tarj) + "</div>", unsafe_allow_html=True)

    # ── v501: contra el plan ACORDADO (la línea base) ────────────
    # ⚠️ Hasta aquí todo se compara contra el plan VIGENTE, que se recalcula solo: si
    # alguien alarga una actividad, el plan nuevo pasa a ser «el plan» y la obra parece
    # ir bien. Esto es lo único que dice que la obra se REPLANIFICÓ, y cuánto.
    _cmp = _BL.comparar(ps.get("sched") or {}, P.get_baseline(pid, prj))
    if _cmp.get("hay"):
        _mv = _cmp["movio"]
        _c_bl = "#c0392b" if _mv > 0.5 else ("#1e8449" if _mv < -0.5 else None)
        _n_re = _cmp["replanificaciones"]
        st.markdown('<div class="cpx-kpis" style="margin:0 0 10px">'           # v581
                    + _kpi_card(t("Agreed delivery"), _fmt_fecha(_cmp["entrega_base"]),
                                pie=t("baseline set on {f}", f=_fmt_fecha(_cmp["fijada"][:10])))   # v667 · DD/MM/YYYY
                    + _kpi_card(t("Vs the agreed plan"),
                                (t("on the agreed plan") if abs(_mv) < 0.5
                                 else f"{_mv:+.0f} d"), _c_bl)
                    + _kpi_card(t("Re-planned"), _n_re,
                                pie=(t("never") if not _n_re else None))
                    + "</div>", unsafe_allow_html=True)
        if _cmp["actividades"]:
            with st.expander(t(":material/difference: What changed against the agreed plan "
                               "({n})", n=len(_cmp["actividades"]))):
                st.dataframe(pd.DataFrame([{
                    "Orden": f["orden"], "Actividad": f["nombre"],
                    "Estado": _etq(f["estado"]),
                    # los días ACORDADOS → los de HOY, en una sola columna: se lee de un
                    # golpe, y ⚠️ las claves son de UNA palabra como el resto del repo
                    # (son el identificador del cuadro; la etiqueta la pone `tabla`).
                    "Días": (f"{f['dur_base']:.0f} → {f['dur_hoy']:.0f}"
                             if f["dur_base"] is not None and f["dur_hoy"] is not None
                             else (f"{f['dur_base']:.0f}" if f["dur_base"] is not None
                                   else f"{f['dur_hoy']:.0f}")),
                    "Desfase": (f"{f['movio']:+.0f} d" if f["movio"] is not None else "")}
                    for f in _cmp["actividades"]]),
                    width="stretch", hide_index=True,
                    # ⚠️ Las cabeceras salen de `tabla.CABECERAS` —UNA definición para las
                    # 66 tablas (v450)—, no traducidas a mano aquí: eso es lo que aquella
                    # versión vino a eliminar, y lo que deja media tabla en cada idioma.
                    column_config=tabla.cfg())
        if _n_re:
            with st.expander(t(":material/history: Re-planning history ({n})", n=_n_re)):
                for _h in _cmp["historial"]:
                    st.markdown(t("· {f} — {q} moved the delivery {m} d "
                                  "(from {a} to {b})",
                                  # v667 · DD/MM/YYYY HH:MM y la persona por su NOMBRE
                                  f=_fecha_hora(_h.get("fijada", "")), q=_nombres_de([_h.get("por", "?")], grupo)[0],
                                  m=f"{_h.get('movio', 0):+.0f}",
                                  a=_fmt_fecha(_h.get("desde", "")),
                                  b=_fmt_fecha(_h.get("entrega", ""))))

    # ── El ritmo: mas accionable que el SPI (banner, ancho completo) ──
    # ⚠️ v324: la guarda pedía `ritmo_nec is not None`, pero `ritmo_nec` vale None
    # EXACTAMENTE cuando `dias_rest <= 0` → el `if dias_rest <= 0` de dentro no
    # podía cumplirse nunca y su aviso era CÓDIGO MUERTO: un proyecto pasado de
    # fecha se quedaba sin banner de ritmo, en silencio. Ahora ese caso se atiende
    # ANTES de exigir `ritmo_nec`, y a partir de ahí sí está garantizado.
    if d["ritmo_real"] is not None and not (_hecha or _quieta or _antes):   # v673/v676 · sin plan en marcha, sin ritmo
        if d["dias_rest"] <= 0 or d["ritmo_nec"] is None:
            st.warning(f":material/schedule: The planned finish date has already passed and there is "
                       f"**{_pct(100 - d['ev'])}%** still to complete.")   # v732 · con 99,6 hecho decía «0%»
        elif d["ritmo_real"] <= 0.01:
            # ⚠️ v324: sin este caso, un proyecto SIN AVANCE caía en el `else` y
            # recibía el mensaje MÁS TRANQUILO de los tres ("justo el ritmo que
            # hace falta"). Pasaba porque `factor` se deja en None para no dividir
            # por cero, y `factor and …` es falsy → se saltaban las dos ramas de
            # aviso. El proyecto que peor va era el que menos alarma daba.
            st.error(f":material/schedule: **No progress yet**: you need "
                     f"**{d['ritmo_nec']:.1f} %/day** over the {d['dias_rest']:.0f} days "
                     f"left to make the date.")
        elif d["factor"] and d["factor"] > 1.15:
            st.error(f":material/schedule: You are running at **{d['ritmo_real']:.1f} %/day** and you need "
                     f"**{d['ritmo_nec']:.1f} %/day** to make the date: "
                     f"you have to **speed up ×{d['factor']:.1f}** over the "
                     f"{d['dias_rest']:.0f} days left.")
        elif d["factor"] and d["factor"] < 0.85:
            st.success(f":material/schedule: You are running at **{d['ritmo_real']:.1f} %/day** and at "
                       f"**{d['ritmo_nec']:.1f} %/day** you make it: there is room.")
        else:
            st.info(f":material/schedule: You are running at **{d['ritmo_real']:.1f} %/day**, exactly the "
                    f"rate needed ({d['ritmo_nec']:.1f} %/day).")

    # El diagnostico: el equipo sigue en trabajo viejo y lo de hoy no arranca
    if d["paradas"] and d["arrastradas"]:
        st.warning(t(":material/stethoscope: The crew is still finishing **{a}**, so **{b}** "
                     "has not started yet. That is where the delay is.")
                   .replace("{a}", ", ".join(x["nombre"] for x in d["arrastradas"][:3]))
                   .replace("{b}", ", ".join(x["nombre"] for x in d["paradas"][:3])))
    elif d["paradas"]:
        st.warning(t(":material/stethoscope: Not started and already due: **{x}**.")
                   .replace("{x}", ", ".join(x["nombre"] for x in d["paradas"][:3])))

    # ── Dos bloques LARGOS enfrentados: actividades | alarmas y equipo ──
    _izq, _der = st.columns([3, 2], gap="large")
    with _izq:
        # v311: «Tocaba hoy» y «En curso ahora» eran dos columnas, una con UNA línea
        # y otra con diez → media pantalla vacía. Se fusionan en UNA lista con el
        # estado de cada actividad, que además es como se lee el Gantt de al lado.
        st.markdown(t("**:material/checklist: Activities**"))
        # v502: el retraso con NOMBRE. Solo en lo que va tarde (parada o arrastrada):
        # ponerlo en TODAS las filas es ruido, y lo accionable es justo esto —
        # «la 3 lleva 4 días sin arrancar» no se puede resolver hasta saber de quién es.
        _dw = _etq_us([str(x.get("owner", "") or "").strip()
                       for x in (d["paradas"] + d["en_curso"]) if x.get("owner")])

        def _dueno(x):
            _u = str(x.get("owner", "") or "").strip()
            return (" · :material/person: " + _dw.get(_u, _u)) if _u else ""

        # v505: la CAUSA material al lado del sintoma. «La 3 lleva 4 días sin arrancar»
        # con un dueño ya es accionable; con «espera el riel, llega el 25» es una
        # decisión. ⚠️ Una orden sin fecha esperada bloquea pero NO se dice atrasada:
        # no se puede afirmar que llega tarde si nadie dijo cuándo llegaba (v504/orders).
        _blq = _bloqueos_de(pid, grupo)

        def _espera(x):
            _o = _blq.get(x.get("orden")) if x.get("orden") is not None else None
            if not _o:
                return ""
            _b = _o[0]
            _qué = _b["descripcion"] or _b["proveedor"] or t("material")
            if _b["esperada"]:
                _cu = _b["esperada"].strftime("%d/%m")
                _txt = (t("late since {f}", f=_cu) if _b["tarde"]
                        else t("due {f}", f=_cu))
            else:
                _txt = t("no date given")
            _mas = t(" +{n} more", n=len(_o) - 1) if len(_o) > 1 else ""
            _col = "red" if _b["tarde"] else "orange"
            return f" · :{_col}[:material/inventory_2: {_qué} ({_txt}){_mas}]"

        _vistas = set()
        for x in d["paradas"]:
            _vistas.add(x["nombre"])
            # ⚠️ v672 · «(2 d)» pegado a «it was due on» se leía como 2 días de RETRASO, y era la duración de la
            # actividad (H28 del ciclo 2); y la frase iba sin `t()`.
            st.markdown(t(":red[:material/cancel:] **{n}** — not started, should have started on {f} · {d}-day activity",
                          n=x["nombre"], f=x["desde"].strftime("%d/%m"), d=f"{x['dur']:.0f}")
                        + _dueno(x) + _espera(x))
        for x in d["tocaban"]:
            if x["nombre"] in _vistas or x["avance"] <= 0:
                continue
            _vistas.add(x["nombre"])
            # ⚠️ v710 · el pedido que espera la actividad, también en la que va AL DÍA (reportes de uso, C2-C03:
            # «Set Up — 8% · due today» con su pedido 2 días tarde, que solo se veía en Costs y Expenses)
            st.markdown(f":green[:material/check_circle:] {x['nombre']} — "
                        f"{_pct(x['avance'])}% · due today" + _espera(x))
        for x in d["en_curso"]:
            if x["nombre"] in _vistas:
                continue
            st.markdown((":orange[:material/hourglass_top:] " if x["tarde"]
                         else ":blue[:material/play_arrow:] ")
                        + f"{x['nombre']} — {_pct(x['avance'])}%"
                        + (t(" _(carried over)_") + _dueno(x) if x["tarde"] else "")
                        + _espera(x))                       # v710 · el pedido, vaya tarde o no la actividad
        if not _vistas and not d["en_curso"]:
            st.caption(t("No open or overdue activity."))
        if d["proximo"]:
            _fl = round(d["proximo"]["faltan"])
            st.caption(f":material/flag: Next milestone: **{d['proximo']['nombre']}** starts on "
                       f"{d['proximo']['fecha'].strftime('%d/%m/%Y')} "
                       + ("(today)." if _fl <= 0 else
                          "(next working day)." if _fl == 1 else f"(in {_fl:.0f} working days).")      # v698 · D1
                       + _espera(d["proximo"]))       # v710 · y el material que espera, antes de que empiece
    with _der:
        _alerts_section(pid, grupo, prj.get("Name", ""), allow_report=False)
        st.markdown("")
        _equipo_proyecto(pid, grupo)
        _equipos_en_obra(pid, grupo)                 # v691 · ciclo 5, H12

    # ── Cumplimiento de certificados del equipo (si el proyecto exige alguno) ──
    _cumplimiento_equipo(pid, grupo, prj)

    # ── La grafica, a ANCHO COMPLETO y con lienzo ancho ──
    st.markdown(t("**:material/calendar_month: Schedule and progress**"))
    n = len(ps["sched"]["activities"])
    # ⚠️ v559 · TRES lienzos y el recuadro elige. El SVG se dibujaba a 1280 de ancho y se
    # ENCOGÍA al hueco: a 1024 px con el menú abierto el hueco mide 650, así que el texto de
    # 8,5 px quedaba en ~4 px (visto en producción: ilegible). Los márgenes del dibujo son
    # fijos (214 + 116), así que con un lienzo más estrecho las letras encogen menos. El
    # recuadro mide lo que su hueco, y una media query DENTRO de él enseña el lienzo cuyo
    # ancho más se parece al hueco; cada uno, como mucho, a su tamaño natural.
    _lienzos = ((700, "(max-width:819px)"), (1000, "(min-width:820px) and (max-width:1159px)"),
                (1280, "(min-width:1160px)"))
    _css = "".join(f".cpx-l{w}{{display:none}}@media {q}{{.cpx-l{w}{{display:block}}}}"
                   for w, q in _lienzos)
    incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
        + f"<style>{_css}</style>"
        + "".join(f'<div class="cpx-l{w}">'
                  + schedule_svg(ps["sched"], real_curve=ps["real"], today_day=ps["today_day"],
                                 avances=ps.get("avances"), proj=proj,
                                 titulo=prj.get("Name", ""), vw=w,
                                 animar=True)      # v336: pantalla sí, PDF no
                  + "</div>" for w, _q in _lienzos)
        + '</body></html>', schedule_svg_alto(n))
    st.caption(t("The **coloured band** between the two curves is the gap against the plan (red if you are behind, green if ahead). ● red = the activity should already have started."))

    # v516 · Los partes del campo, al final del Estado. Van DEBAJO de la curva y no
    # arriba a propósito: la curva contesta «¿cómo va?» de un vistazo y el texto
    # contesta «¿por qué?», que es la pregunta que viene después. Solo lectura — el
    # parte es de quien lo escribió (ver `daily_log_ui.render_admin`).
    try:
        from core import daily_log_ui as _DLU
        _DLU.render_admin(pid, grupo, key_prefix="adm")
    except Exception as e:
        # ⚠️ No tumba la pantalla de Estado: los partes son un añadido, y la curva, el
        # SPI y las alarmas tienen que seguir en pie aunque su hoja esté caída.
        logger.warning("projects_ui: no se pudieron pintar los partes de %s: %s", pid, e)


def umbral_cuatro_cifras(cifras) -> int:
    """Ancho del bloque (px) por debajo del cual las cuatro cifras de la barra de dinero van 2 por fila (v759).

    Medido en producción (v758, 26 px en negrita): «$3,660.80» pide 112 px → ~14 por dígito, ~7 por coma o punto y
    ~15 el «$»; cada columna pierde 31 px de relleno y el bloque 3 huecos de ~17. Nunca menos de 600: por debajo,
    las etiquetas («BUDGET (COST)», ~95 px) ya no caben en cuatro.
    """
    def _ancho(s):
        # la etiqueta es markdown: `dinero()` escapa el «$» (`\$`) y esa barra no se pinta
        return sum(14 if c.isdigit() else 7 if c in ",." else 15 for c in str(s).replace("\\", ""))
    _w = max((_ancho(c) for c in cifras), default=0)
    return max(600, int(4 * (_w + 34) + 52))


def _barra_dinero(pid: str, grupo: str, prj: dict, pendiente: float):
    """La barra de dinero de la cabecera de la obra (v758, #58 del tracker; maqueta D11 aprobada, M2 y M3).

    Azul = facturado; ámbar = hecho y sin facturar (dinero esperando); gris = el resto del contrato; la marca negra =
    cuánto va hecho. Todo SIN GST, dicho en la barra (M2). A costo, sin total (M3): lo facturado y lo hecho sin facturar
    sobre lo trabajado hasta hoy. Debajo, el caso en un chip y las cuatro cifras de la maqueta, que se pulsan:
    «Invoiced» → las facturas de la obra; «Not invoiced» → «Invoice» (el alta con la obra y su cliente; `pendiente` es
    `pendiente_de_facturar`, como el botón de antes); «Work done» → Status; «Budget (cost)» → Costs (sin presupuesto,
    Data, donde se pone).
    """
    from core import invoices as _INV
    from core import theme as _T
    try:
        b = _INV.barra_dinero(pid, grupo, prj)
    except Exception as e:
        logger.warning("barra de dinero %s: %s", pid, e)
        b = {}
    if not b:
        # sin dinero propio (una cancelada: lo dice la cabecera); «Invoice» sigue si quedara algo por pedir
        if pendiente > 0 and st.button(t(":material/receipt_long: Invoice"), key=f"faccab_{pid}", type="primary",
                                       help=t("New invoice with this project and its client already chosen.")):
            _ir_a_facturar(pid, grupo)
            st.rerun()
        return
    _dh = lambda v: _T.dinero_justo(v, html=True)   # noqa: E731 (la d sola es del motor de idioma, verif_v443)
    _cerrado = b["cerrado"]
    if _cerrado:
        _tot = t("Contract {x} ex GST", x=f'<b style="color:#1f2937;font-size:16px;">{_dh(b["total"])}</b>')
    else:
        _tot = t("Cost plus · {x} · ex GST", x='<b style="color:#1f2937;">' + t("no fixed price") + "</b>")
    _seg = (f'<span style="width:{b["pct_facturado"]}%;background:{_T.AZUL};"></span>'
            f'<span style="width:{b["pct_listo"]}%;background:{_T.AMBAR};"></span>')
    _marca = ""
    if _cerrado:
        _x = min(b["pct_hecho"], 99.6)
        _marca = (f'<i style="position:absolute;top:-4px;bottom:-4px;left:{_x}%;width:0;'
                  f'border-left:2px solid #1f2937;"></i>')
    _cua = ('<i style="display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:6px;'
            'vertical-align:-1px;background:{c};{x}"></i>')
    _gris = "border:1px solid #d5dae1;"
    _ley = []
    if b["certificable"] > 0.005 and not _cerrado:
        _ley.append(_cua.format(c=_T.AMBAR, x="") + t("Work done, not invoiced {x}", x=f'<b>{_dh(b["certificable"])}</b>'))
    _ley.append(_cua.format(c=_T.AZUL, x="") + t("Invoiced {x}", x=f'<b>{_dh(b["facturado"])}</b>')
                + (f' · {_pct(b["pct_facturado"])}%' if _cerrado else ""))
    _rete = b.get("retenido", 0.0)            # v773 · COB-04
    if _rete > 0.005:
        _ley.append(_cua.format(c=_T.PISTA, x=_gris) + t("Retention held by the client {x}", x=f'<b>{_dh(_rete)}</b>'))
    if _cerrado and b["certificable"] > 0.005:
        _ley.append(_cua.format(c=_T.AMBAR, x="") + t("Work done, not invoiced {x}", x=f'<b>{_dh(b["certificable"])}</b>'))
        _resto = round(b["pendiente"] - b["certificable"] - _rete, 2)
        if _resto > 0.005:
            _ley.append(_cua.format(c=_T.PISTA, x=_gris) + t("Rest of the contract {x}", x=f'<b>{_dh(_resto)}</b>'))
    elif _cerrado and b["pendiente"] - _rete > 0.005:
        _ley.append(_cua.format(c=_T.PISTA, x=_gris) + t("Not invoiced {x}", x=f'<b>{_dh(round(b["pendiente"] - _rete, 2))}</b>'))
    if _cerrado:
        _ley.append('<span style="color:#c5cbd3;">|</span> '
                    + t("Work done {x}", x=f'<b>{_pct(b["avance"])}%</b>')
                    + (f' · {_dh(b["ganado"])}' if b["ganado"] > 0.005 else ""))
    _pie = t("All amounts <b>ex GST</b>, the same as on the invoices.")
    st.markdown(
        '<div class="cpx-money" style="border:1px solid #e6e9ef;border-radius:10px;padding:10px 16px 12px;'
        'margin:2px 0 6px;background:#fff;">'
        '<div style="display:flex;justify-content:space-between;align-items:baseline;gap:4px 12px;flex-wrap:wrap;'
        'margin-bottom:8px;">'
        f'<div style="font-weight:600;color:#1f2937;">{t("Invoicing")}</div>'
        f'<div style="font-size:13px;color:{_T.GRIS_TXT};">{_tot}</div></div>'
        '<div style="position:relative;">'
        f'<div style="height:14px;border-radius:6px;background:{_T.PISTA};overflow:hidden;display:flex;">'
        f'{_seg}</div>{_marca}</div>'
        f'<div style="display:flex;flex-wrap:wrap;gap:4px 18px;margin-top:9px;font-size:13px;color:{_T.GRIS_TXT};">'
        + "".join(f"<span>{x}</span>" for x in _ley) + '</div>'
        f'<div style="font-size:12px;color:{_T.GRIS_SUAVE};margin-top:5px;">{_pie}</div></div>',
        unsafe_allow_html=True)
    _chips = {"adelantado": (t("Invoiced ahead of the work · {x}", x=_dh(b["adelantado"])), "#fff4e0", _T.AMBAR_TXT),
              "listo": (t("Ready to invoice · {x}", x=_dh(b["certificable"])), "#fff4e0", _T.AMBAR_TXT),
              "entera": (t("Fully invoiced"), "#e8f6ee", _T.VERDE),
              "retenido": (t("Invoiced, less the retention · {x}", x=_dh(_rete)), "#e8f6ee", _T.VERDE),
              "nada": (t("Nothing to invoice yet"), "#eef1f5", _T.GRIS_SUAVE)}
    _c, _bg, _fg = _chips[b["caso"]]
    st.markdown(f'<div><span style="display:inline-block;border-radius:999px;padding:3px 10px;font-size:13px;'
                f'font-weight:600;background:{_bg};color:{_fg};">{_c}</span></div>', unsafe_allow_html=True)
    # las cuatro cifras (maqueta D11): cada una lleva a su sitio (elementos activos)
    _facs = []
    try:
        _facs = _INV.facturas_de_proyecto(grupo, pid)
    except Exception as e:
        logger.warning("facturas de %s: %s", pid, e)
    _abierto = bool(st.session_state.get(f"_prj_facs_{pid}"))
    # ⚠️ v759 · medido en producción (v758): con el menú abierto la barra mide 422 px y las cuatro en fila dejaban 62 px
    # de texto a una cifra de 112 («$3,660.8», «NOT INV…»). Sin céntimos, como las cifras de Invoices (la leyenda las
    # lleva), y 2 por fila por el ancho del BLOQUE (`@container`, el reparto de Invoices y Gastos, v568) cuando las
    # cifras de ESTA obra no caben en cuatro: a 650 px (1024 con el menú) caben cuatro de 150 con 119 de texto.
    _m = lambda v: _T.dinero(v, 0)                                     # noqa: E731
    _pp = b["presupuesto"]
    _cifras = [_m(b["facturado"]), _m(b["pendiente"]), _m(b["ganado"] if _cerrado else b["ingreso"]),
               _m(_pp) if _pp > 0 else "—"]
    _umbral = umbral_cuatro_cifras(_cifras)
    _ck = f".st-key-cpx_money_kpis_{pid}"
    st.markdown(f"<style>.st-key-cpxkpi_money_fac_{pid} button{{border-left-color:{_T.AZUL}!important}}"
                + (f".st-key-cpxkpi_money_pend_{pid} button{{border-left-color:{_T.AMBAR}!important}}"
                   if b["certificable"] > 0.005 else "")
                + f"{_ck}{{container-type:inline-size}}"
                f"@container (max-width:{_umbral}px){{{_ck} [data-testid='stHorizontalBlock']"
                f"{{flex-wrap:wrap!important}}{_ck} [data-testid='stHorizontalBlock']"
                ">[data-testid='stColumn']{flex:0 1 calc(50% - 0.5rem)!important;"
                "min-width:calc(50% - 0.5rem)!important;width:calc(50% - 0.5rem)!important}}"
                + "</style>", unsafe_allow_html=True)
    k1, k2, k3, k4 = st.container(key=f"cpx_money_kpis_{pid}").columns(4)
    if _facs:
        _p1 = (t("Hide its invoices") if _abierto else t("Its invoices ({n})", n=len(_facs)))
    else:
        _p1 = t("No invoices yet")
    if _cerrado and _facs and not _abierto:
        _p1 = f"{_pct(b['pct_facturado'])}% · " + _p1
    if k1.button(f"{t('Invoiced')}\n\n{_cifras[0]}\n\n{_p1}", key=f"cpxkpi_money_fac_{pid}",
                 width="stretch", disabled=not _facs,
                 help=t("This project's invoices, ex GST (the line amounts). Tap one to open it in Finance → Invoices.")):
        st.session_state[f"_prj_facs_{pid}"] = not _abierto
        st.rerun()
    if k2.button(f"{t('Not invoiced')}\n\n{_cifras[1]}\n\n"
                 + (t("New invoice") if pendiente > 0 else t("Nothing left")),
                 key=f"cpxkpi_money_pend_{pid}", width="stretch", disabled=not pendiente > 0,
                 help=t("New invoice with this project and its client already chosen.")):
        _ir_a_facturar(pid, grupo)
        st.rerun()
    if k3.button(f"{t('Work done')}\n\n{_cifras[2]}\n\n"
                 + (t("{p}% of the contract", p=_pct(b["avance"])) if _cerrado else t("So far, at its price")),
                 key=f"cpxkpi_money_done_{pid}", width="stretch",
                 help=t("What the work done is worth, ex GST. Opens Status (progress and schedule).")):
        st.session_state["_prj_sec_pending"] = "📊 Estado"
        st.rerun()
    if k4.button(f"{t('Budget (cost)')}\n\n{_cifras[3]}\n\n"
                 + (t("Costs") if _pp > 0 else t("Set it in Data")),
                 key=f"cpxkpi_money_bud_{pid}", width="stretch",
                 help=t("What the project is planned to COST (not its price).")):
        st.session_state["_prj_sec_pending"] = "💰 Costos" if _pp > 0 else "✏️ Datos"
        st.rerun()
    if _facs and _abierto:
        from core import invoices_ui as _IU
        # la tabla de Finance → Invoices: lleva su generación en la clave (trampa 31: al volver no reabre la misma)
        _fsel = _IU.tabla_facturas(_facs, f"prj_facs_tbl_{pid}", con_cliente=False)
        if _fsel:
            _IU.abrir(_fsel.get("ID", ""))                # v773 · XER-11
            st.session_state["_admin_nav_pending"] = ("finanzas", "🧾 Facturas")
            st.rerun()


def _detalle_proyecto(pid: str, grupo: str = None):
    prj = P.get_project(pid)          # (el propietario llega ya dentro del libro de la empresa: v769)
    if not prj:
        st.error(t("Project not found."))
        return
    # ⚠️ v351 — EL CASO PEOR del aislamiento. La línea de abajo ADOPTA el grupo del
    # proyecto, así que sin esta comprobación un administrador abría el detalle
    # completo de otra empresa —costos, horas, personal y archivos— solo cambiando
    # `?p=` en la URL (los deep-links se cablearon en v337).
    if not tenant.exigir(prj, "This project"):
        st.session_state.pop("_admin_open_proj", None)
        return
    # El grupo se toma del propio proyecto (así el propietario puede abrir cualquiera)
    grupo = str(prj.get("Group", "")) or (grupo or "")

    # ⚠️ v379: el PROPIETARIO entra aquí en datos de OTRO libro (v359). Su sesión no
    # tiene grupo, así que sin declarar el ámbito todo lo de abajo —costos, horas,
    # alarmas, actividades, archivos— se leería del MAESTRO y saldría vacío.
    # Se re-entra una sola vez bajo el ámbito en vez de envolver 300 líneas en un
    # `with`: reindentar un bloque así es justo lo que rompió v120 y v148. La propia
    # condición corta la recursión (en la re-entrada el grupo activo ya es este).
    if grupo and tenant.es_propietario() and tenant.grupo_activo() != grupo:
        with tenant.como_grupo(grupo):
            return _detalle_proyecto(pid, grupo)

    avance = P._num(prj.get("Progress"))
    est    = str(prj.get("Status", ""))
    _bg, _fg, _bar = _estado_colors(est)
    _cli  = str(prj.get("Client", "")) or "—"
    _ubic = (" · " + maps.maps_link_html(prj.get("Location"))) if prj.get("Location") else ""
    # v306: el ID a la vista. Es LA identidad del proyecto (el nombre puede repetirse),
    # así que se muestra siempre y en monoespaciada, para poder dictarlo o buscarlo.
    _tp = str(prj.get("Type", "")).strip()
    # v315: TODO en la tarjeta. Antes debajo iban dos `st.metric` de ~660 px para dos
    # números y una barra de progreso a ancho completo que repetía el mismo %: ~130 px
    # de cabecera para lo que cabe en una línea. La derecha de la tarjeta estaba vacía.
    _horas = P.project_hours(prj.get("Name"), grupo, pid=pid)
    _av = max(0, min(100, int(round(avance))))
    st.markdown(
        f'<div style="border:1px solid #e6e9ef;border-left:4px solid {_bar};border-radius:10px;'
        'padding:12px 16px;margin-bottom:10px;background:#fff;">'
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;'
        'flex-wrap:wrap;">'
        f'<div style="font-size:18px;font-weight:800;color:#1f2937;">{_esc_html(str(prj.get("Name", "")))}'
        f'<span style="font-family:monospace;font-size:12px;color:#667080;font-weight:500;'
        f'margin-left:8px;">{_esc_html(str(pid))}</span></div>'
        f'<span style="font-size:12px;padding:3px 11px;border-radius:20px;background:{_bg};'
        f'color:{_fg};white-space:nowrap;">{_esc_html(_etq(est))}</span></div>'
        f'<div style="font-size:12px;color:#6b7280;margin-top:3px;">'
        + (f'{_esc_html(_tp)} · ' if _tp else '')
        + f'{_esc_html(_cli)}{_ubic}</div>'
        # barra + las dos cifras en la MISMA línea: la barra ya dice el %, así que el
        # número va a su lado en vez de en una tarjeta propia.
        '<div style="display:flex;align-items:center;gap:12px;margin-top:11px;">'
        '<div style="flex:1;height:8px;background:#eef1f5;border-radius:20px;overflow:hidden;">'
        f'<div style="height:100%;width:{_av}%;background:{_bar};border-radius:20px;"></div></div>'
        f'<span style="font-size:13px;color:#374151;white-space:nowrap;">'
        # ⚠️ v731 · el número por `_pct`: es la cabecera de H10 (PRJ-0049, 0,5 → «0% progress», medido en producción
        # con v730 desplegada: la red de B2 solo veía la forma «:.0f» entre llaves y aquí iba `int(round())` en una variable)
        f'<b>{_pct(avance)}%</b> ' + t('progress') + '</span>'
        f'<span style="font-size:13px;color:#6b7280;white-space:nowrap;">'
        # v580 · «0 h», no «0.0 h» (el helper de v565, que ya usaban las localizaciones)
        f'<b style="color:#374151">{_horas_txt(_horas)}</b> {t("worked")}</span>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    # ── Facturar, EN LA CABECERA (v397) ──────────────────────────────────────
    # El atajo existe desde v357 pero vivía al final de 💰 Costos, por debajo de la
    # tabla de mano de obra: 3 clics desde la cartera y solo visible en una de las
    # cuatro sub-pestañas. Aquí se ve siempre, y solo cuando hay algo que pedir.
    # ⚠️ `_detalle_proyecto(pid, grupo)` NO recibe `can_delete` (lo resuelve cada
    # sección por su cuenta) y este módulo importa `theme` DENTRO de cada función,
    # no a nivel de módulo: escribir `can_delete` y `theme.` aquí sin más eran dos
    # NameError seguros — el fallo de ámbito de v342.
    from core import theme as _Tc
    _rol_ok = str((st.session_state.get("auth") or {}).get("rol", "")).lower() in (
        "administrator", "owner")
    if _rol_ok:                         # solo gestión: el campo no factura
        try:
            from core import invoices as _INV
            _pend_cab = _INV.pendiente_de_facturar(pid, grupo, prj)
            _demas_cab = _INV.facturado_de_mas(pid, grupo, prj)
        except Exception:
            _pend_cab = _demas_cab = 0.0
        # v669 · una CANCELADA ya no tiene nada por facturar (ciclo 2: seguía «Not invoiced: $51,350»), y lo
        # facturado POR ENCIMA del precio se dice (H29: el `max(0, …)` del pendiente lo escondía)
        if P.es_cancelada(prj):
            st.caption(t(":material/block: Cancelled · nothing more to invoice. Anything the client still owes "
                         "(a cancellation charge) goes in a new invoice."))
        if _demas_cab > 0.5:
            # v670 · la salida depende del precio: con cotización, una variación; por horas, la ganancia fija
            if _INV.es_cotizada(pid):
                st.warning(t(":material/warning: Invoiced **{x}** over the price of this project. If it was extra work, "
                             "record it as a variation (Costs → Progress claims) so the price includes it.",
                             x=_Tc.dinero(_demas_cab)))
            else:
                st.warning(t(":material/warning: Invoiced **{x}** over the price of this project. It has no quote, so its "
                             "price is its cost plus the profit set in Costs: if the client agreed to pay this, add it "
                             "there as a fixed profit.", x=_Tc.dinero(_demas_cab)))
        # v758 · #58: la barra de dinero (maqueta D11): lo facturado, lo hecho sin facturar y el resto del contrato,
        # sin GST (M2); a costo, sin total (M3). Sus cifras llevan a su sitio: las facturas de la obra y «Invoice».
        _barra_dinero(pid, grupo, prj, _pend_cab)

    # v718 · con false car y SIN encargado, el checklist se pide a todos: la alerta se queda arriba mientras falte
    # (decisión del usuario) y lleva a elegirlo (nada pasivo).
    _sin_enc = False
    if _rol_ok and not (P.es_completada(prj) or P.es_cancelada(prj) or est == "Archived"):
        try:
            from core import falsecar as _FCe
            _sin_enc = _FCe.tiene(prj) and not _FCe.encargados(prj)
        except Exception as e:
            logger.warning("ficha %s: no se pudo leer el encargado: %s", pid, e)
    if _sin_enc:
        st.warning(t(":material/engineering: This project uses a false car and has no **head installer**. Until it has "
                     "one, everyone on site has to sign the daily false car check to clock out."))
        if st.button(t(":material/engineering: Choose the head installer"), key=f"prj_enc_{pid}", type="tertiary"):
            st.session_state["_prj_sec_pending"] = "✏️ Datos"
            st.session_state["_bajar_cpx_prj_sin_enc"] = True
            st.rerun()

    # v730 · B1 (A08 de Codex): las paradas del plano y las de la obra no coinciden (PRJ-0052: 4 y 2). Arriba mientras
    # dure, con el botón a Data (como el encargado de v718); no se cambia solo — el NS lo usan el parte y el expediente.
    _dif_ns = None
    if _rol_ok and not (P.es_interno(prj) or P.es_completada(prj) or P.es_cancelada(prj) or est == "Archived"):
        _dif_ns = plan_data.ns_distinto(prj)
    if _dif_ns:
        st.warning(t(":material/warning: The drawing says **{a} stops** and this project has **{b}**: the daily log "
                     "credits level by level and the handover pack goes by the project's.", a=_dif_ns[0], b=_dif_ns[1]))
        if st.button(t(":material/edit: Set the stops in Data"), key=f"prj_ns_{pid}", type="tertiary"):
            st.session_state["_prj_sec_pending"] = "✏️ Datos"
            st.session_state["_bajar_cpx_prj_ns"] = True
            st.rerun()

    # ── Sub-navegacion: 11 secciones en un scroll unico era el mismo
    # problema que tenia el Survey antes de v114. Radio, NO st.tabs (v56).
    # v234: format_func muestra iconos Material; las OPCIONES siguen siendo el ID (con
    # emoji) → el match de abajo y cualquier deep-link no cambian.
    # v559 · un botón de OTRA pestaña puede pedir esta (Costs → «Set the budget in Data»):
    # se aplica ANTES de instanciar el selector (regla v111).
    _psp = st.session_state.pop("_prj_sec_pending", None)
    if _psp:
        st.session_state["cpxseg_prj_sec"] = _psp
    # v615 · «To-do»: la misma lista de pendientes que ve la cuadrilla; la oficina también apunta
    # (decisión del usuario) y borra cualquiera. Al final: las 4 de siempre conservan su sitio.
    # v722 · «WhatsApp» (etapa 2): lo que el asistente sacó de los chats de esta obra, para confirmar. Solo la oficina
    # (E3) y solo si la obra tiene un chat o propuestas (las demás no ganan una pestaña vacía).
    _wa_sec = []
    if str((st.session_state.get("auth") or {}).get("rol", "")).lower() == "administrator":
        try:
            from core import whatsapp_ui as _WAU
            _wa_sec = ["💬 WhatsApp"] if _WAU.tiene(pid, grupo) else []
        except Exception as e:
            logger.warning("projects_ui: no se pudo saber si la obra tiene WhatsApp: %s", e)
    _sec = st.radio(t("Project section"),
                    ["📊 Estado", "✏️ Datos", "💰 Costos", "📎 Archivos", "✅ Tareas"] + _wa_sec,
                    format_func=lambda o: {"📊 Estado": t(":material/insights: Status"),
                                           "✏️ Datos": t(":material/edit: Data"),
                                           "💰 Costos": t(":material/payments: Costs"),
                                           "📎 Archivos": t(":material/folder: Files"),
                                           "✅ Tareas": t(":material/checklist: To-do"),
                                           "💬 WhatsApp": t(":material/forum: WhatsApp")}.get(o, o),
                    # v316: key `cpxseg_*` → el SEGMENTADO del kit (v292): sin bolitas,
                    # con marco y el elegido resaltado. Es la pieza para "una de N", que
                    # es lo que son estas 4 secciones. ⚠️ NO se usa la fila de botones del
                    # Panel: aquella es un acordeón de herramientas OPCIONALES (se pueden
                    # cerrar todas); aquí siempre hay una sección abierta. Medido: la fila
                    # de botones sale a 1120 px estirados y necesita CSS propio para el
                    # activo; el segmentado ocupa 412 y ya lo hace.
                    horizontal=True, key="cpxseg_prj_sec",
                    label_visibility="collapsed")
    # v316: sin el `---` de debajo. El segmentado ya lleva marco propio, así que el
    # separador era una raya más en la cabecera que justo acabamos de adelgazar.

    if _sec == "📊 Estado":
        # ── Alarmas / avisos del proyecto ──
        _estado_section(pid, grupo, prj)

    elif _sec == "✏️ Datos":
        # ── Instrucciones e inducciones ──
        _induccion_section(pid, prj, grupo, allow_send=True)


        # ── Asignar campo: FUERA del form ──
        # Dentro de un `st.form` los widgets no escriben en session_state hasta
        # el submit, asi que un aviso "en vivo" ahi dentro es imposible. Es el
        # mismo motivo por el que v127 lo saco del form en el Survey; aqui se
        # habia quedado dentro, y asignar gente a un proyecto EXISTENTE es la
        # accion del dia a dia.
        _campos_disp = _field_users(grupo)
        _actuales = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";")
                     if x.strip()]
        # ⚠️ v771 · PRA-05: la caja sigue a lo guardado mientras no se toque, y tocada lleva las altas y bajas de ESTA persona
        # sobre la cuadrilla de ahora. Se quedaba con la de cuando se abrió la ficha, y cambiar solo el presupuesto sacaba de la
        # obra (y del tablero) a quien otra persona acababa de asignar.
        _opts = sorted(set(_campos_disp) | set(_actuales) | set(st.session_state.get(f"asig_{pid}") or []))
        edicion.seguir(f"asig_{pid}", _actuales, edicion.mezclar_lista)
        # v559 · por su NOMBRE (salían los logins); se guarda el login, como siempre.
        _nm_asig = _etq_us(_opts)
        asignados = st.multiselect(t(":material/engineering: Crew"), _opts, key=f"asig_{pid}",
                                   format_func=lambda u: _nm_asig.get(u, u),
                                   select_all=False)            # v564 · avisaría a todos
        _certs_act = [x.strip() for x in str(prj.get("RequiredCerts", "")).split(";")
                      if x.strip()]
        _ocerts = list(credentials.CATALOGO) + [x for x in _certs_act if x not in credentials.CATALOGO]
        edicion.seguir(f"certs_{pid}", _certs_act, edicion.mezclar_lista, _ocerts)
        _ecerts = st.multiselect(
            t(":material/badge: Certificates the project requires"), _ocerts,
            key=f"certs_{pid}",
            help=t("When staff are assigned, anyone who does not meet them is flagged."))
        # ⚠️ v559 · Estos dos van FUERA del formulario (los avisos de debajo tienen que
        # reaccionar al momento), pero se GUARDAN con «Save changes», mucho más abajo — y
        # nada lo decía: se podía cambiar la gente e irse creyendo que estaba guardado.
        if set(asignados) != set(_actuales) or set(_ecerts) != set(_certs_act):
            st.warning(t(":material/edit_note: **Not saved yet.** Staff and certificates are "
                         "saved with **Save changes**, at the end of the project data below."))
        else:
            st.caption(t("Staff and certificates are saved with **Save changes**, below."))
        # feature 1 (ya en otro proyecto) + feature 3 (cumplimiento vs certs requeridos)
        # + v432: las ausencias que cruzan las fechas DE ESTA obra (aquí sí se saben;
        # en el alta nueva las fechas viven dentro del form y aún no están escritas,
        # así que allí se avisa de las ausencias que todavía no han terminado).
        _avisar_asignados(asignados, grupo, exclude_pid=pid, certs_req=_ecerts,
                          fechas=(prj.get("StartDate"), prj.get("EndDateEst")))

        # ── Ubicación en el mapa (fuera del form: el mapa necesita reruns) — v193 ──
        from core import location_ui
        # ⚠️ v419: el caso inverso — dirección escrita pero SIN pin. Esa obra no sale en
        # el mapa de Home ni en la Ruta del día, y hasta ahora no lo decía nadie: había
        # que abrir el proyecto y darse cuenta. Se avisa, pero NO se geocodifica sola
        # (decisión del usuario): un pin inventado que nadie ha mirado puede mandar a
        # alguien al sitio equivocado, y esto es una app de obra.
        _sin_pin = (str(prj.get("Location", "") or "").strip()
                    and location_ui.to_float(prj.get("Lat")) is None)
        if _sin_pin:
            st.warning(":material/wrong_location: **This project is not on the map.** It has an "
                       f"address (*{prj.get('Location')}*) but no point, so it does not "
                       "appear on the Home map or in the Day route. Open it below and "
                       "press **Search** to place it.")
        with st.expander(t("Location on the map (project pin)"), icon=":material/map:",
                         expanded=not location_ui.to_float(prj.get("Lat")), key=f"exp_ubic_{pid}_{not location_ui.to_float(prj.get('Lat'))}"):
            _plat, _plng = location_ui.location_picker(
                f"edloc_{pid}",
                lat=location_ui.to_float(prj.get("Lat")),
                lng=location_ui.to_float(prj.get("Lng")),
                direccion=str(prj.get("Location", "")))

        # ── Cliente: elegir existente o escribir uno nuevo (fuera del form) — v256 ──
        from core import clientes as _C
        _cli_fichas = _C.list_clientes(grupo)
        _cli_names = [str(c.get("Name", "")) for c in _cli_fichas]
        _CLI_NONE, _CLI_OTRO = "— no client —", t("➕ Other (type a new one)")
        _opts_cli = [_CLI_NONE] + _cli_names + [_CLI_OTRO]
        _cur_cid = str(prj.get("ClientID", "")).strip()
        _cur_txt = str(prj.get("Client", "")).strip()
        _cur_name = ""
        if _cur_cid:
            _cur_name = next((str(c.get("Name", "")) for c in _cli_fichas
                              if str(c.get("ID", "")) == _cur_cid), "")
        if not _cur_name and _cur_txt:
            _cur_name = next((n for n in _cli_names if _C._norm(n) == _C._norm(_cur_txt)), "")
        _cidx = (_opts_cli.index(_cur_name) if _cur_name
                 else (_opts_cli.index(_CLI_OTRO) if _cur_txt else 0))
        edicion.seguir(f"ed_clisel_{pid}", _opts_cli[_cidx], opciones=_opts_cli)          # v771 · PRA-05
        _ecli_sel = st.selectbox(t(":material/contacts: Client"), _opts_cli,
                                 key=f"ed_clisel_{pid}",
                                 help=t("Choose a client from Contacts or type a new one."))
        _ecli_new = ""
        if _ecli_sel == _CLI_OTRO:
            edicion.seguir(f"ed_clinew_{pid}", _cur_txt if not _cur_name else "")
            _ecli_new = st.text_input(t("New client's name"), key=f"ed_clinew_{pid}")

        # ── Editar datos ──
        # v670 · cancelar o pausar, pendiente de confirmar (H18): la pregunta va encima del formulario
        _cierre_pend = st.session_state.get(f"_prj_cierre_{pid}")
        # v771 · PRA-05: la pregunta se queda puesta; si mientras tanto otra persona cambió el estado, ya no vale
        if _cierre_pend and _cierre_pend.get("est0", "") != str(prj.get("ManualStatus", "") or ""):
            st.session_state.pop(f"_prj_cierre_{pid}", None)
            _cierre_pend = None
        if _cierre_pend:
            _confirmar_cierre(pid, grupo, prj, _cierre_pend)
        _reanudada = st.session_state.get(f"_prj_reanudada_{pid}")
        if _reanudada and not _cierre_pend:
            _aviso_reanudada(pid, _reanudada, grupo)
        # v718 · a donde baja «Choose the head installer» (la ficha y la campana)
        if _sin_enc:
            with st.container(key="cpx_prj_sin_enc"):
                _bajar_a("cpx_prj_sin_enc", "_bajar_cpx_prj_sin_enc", bloque="start")
                st.info(t(":material/engineering: Choose the head installer in **Head installer/s** below and save."))
        else:
            st.session_state.pop("_bajar_cpx_prj_sin_enc", None)
        # v730 · a donde baja «Set the stops in Data» (B1)
        if _dif_ns:
            with st.container(key="cpx_prj_ns"):
                _bajar_a("cpx_prj_ns", "_bajar_cpx_prj_ns", bloque="start")
                st.info(t(":material/edit: The drawing says {a} stops: if it is right, set them in **Number of stops "
                          "(NS)** below and save.", a=_dif_ns[0]))
        else:
            st.session_state.pop("_bajar_cpx_prj_ns", None)
        with st.form(f"edit_{pid}", enter_to_submit=False):
            st.markdown(t("**Project data**"))
            nombre   = st.text_input(t("Name"), value=prj.get("Name", ""))
            e1, e2 = st.columns(2)
            # v306: tipo editable. `_SIN_TIPO` primero para los proyectos anteriores a
            # v306, que lo tienen vacío: se ven como "sin tipo" hasta que se marquen, en
            # vez de fingir que todos eran instalaciones.
            _TIPO_VACIO = "— no type —"
            _tp_cur = str(prj.get("Type", "")).strip()
            # ⚠️ v487: un tipo NO vacio que no este en la lista se conserva. Antes caia
            # en «— no type —» y al guardar se BORRABA el tipo de la obra.
            if _tp_cur:
                _tp_opts, _tp_i = ui.opciones_con_actual(P.TIPOS, _tp_cur)
            else:
                _tp_opts, _tp_i = [_TIPO_VACIO] + list(P.TIPOS), 0
            tipo = e1.selectbox(t("Project type"), _tp_opts,
                                index=_tp_i,
                                help=t("Changing the type here does NOT rebuild the schedule: that would wipe the progress the crew has already reported. Add or remove activities below instead."))
            # ⚠️ v419: la ubicación sale del MAPA, no de un campo suelto. v272 ya lo hizo
            # al CREAR («ya no se pide dos veces») y la edición se quedó con el
            # `text_input` desconectado del pin: por eso un proyecto podía tener pin sin
            # dirección —y entonces Home, Ruta del día, Pre-Start y los avisos, que leen
            # el TEXTO, lo mostraban como si no estuviera ubicado— o dirección sin pin.
            # Dos entradas para un dato es la fuente del problema, no su síntoma.
            # ⚠️ Solo se pisa el texto si el pin se ha TOCADO en esta pantalla
            # (`_addr`/`_q` del picker). Si no, se conserva el que hay: reescribir en
            # frío cambiaría direcciones puestas a mano («Gagiope», «259 Cleveland
            # Redfern») por la versión del geocoder sin que nadie lo pidiera — es la
            # lección de v360.
            # ⚠️ Solo `_addr` —la dirección CONFIRMADA por el geocoder—, nunca `_q`. `_q`
            # es la caja de búsqueda: si alguien teclea media dirección y no pulsa
            # Buscar, se guardaría ese texto a medias como ubicación del proyecto. (Al
            # CREAR sí se usa `_q` de respaldo porque allí no hay valor previo que
            # conservar; aquí sí lo hay.)
            ubic = str(prj.get("Location", "") or "")
            _ubi_mapa = str(st.session_state.get(f"edloc_{pid}_addr") or "").strip()
            if _ubi_mapa:
                ubic = _ubi_mapa
            e2.text_input(t("Location"), value=ubic, disabled=True,
                          help=t("It comes from the map pin (above). Move it or search the address to change it."))
            modelo   = e2.text_input(t("Model"), value=prj.get("Model", ""))
            # ⚠️ v730 · B1: el NS solo se ponía al CREAR la obra; desde aquí no había forma de corregirlo. Se guarda SOLO si
            # se cambia (v672: guardar no escribe lo que nadie tocó) y no rehace el cronograma (sus días son los de alta).
            _con_ns = not P.es_interno(prj)
            _ns_cur = int(P._num(prj.get("NS")))
            _ns_pl = plan_data.ns_del_plano(prj) if _con_ns else 0
            _ns_ini = _ns_cur if _ns_cur >= 2 else (_ns_pl if _ns_pl >= 2 else 2)
            ns_ed = _ns_ini
            if _con_ns:
                ns_ed = e2.number_input(
                    t("Number of stops (NS)"), min_value=2, max_value=50, step=1, value=min(50, _ns_ini),
                    help=t("The levels the lift serves: the daily log credits level by level against them and the "
                           "handover pack shows them. Changing it does not redo the schedule."))
                if _ns_pl >= 2 and _ns_pl != _ns_cur:
                    e2.caption(t(":material/warning: The drawing says {n}.", n=_ns_pl))
            _cmp_ed = _field_users(grupo)
            # v697 · H2: la cuadrilla primero y los demás marcados (como al crear)
            _cmp_ed = [u for u in _cmp_ed if u in (asignados or [])] + [u for u in _cmp_ed if u not in (asignados or [])]
            # ⚠️ v777 · PRA-15: el guardado que ya no es de campo (o ya no está activo) se conserva y se dice (v487); se borraba al
            # cambiar cualquier otro
            _hi_fuera = [u for u in P.head_installers(prj) if u not in _cmp_ed]
            _cmp_ed = _hi_fuera + _cmp_ed
            _ing0 = P.head_installers(prj)
            ing = e1.multiselect(
                t("Head installer/s"), _cmp_ed,
                default=_ing0,
                format_func=lambda u: _etq_us(_cmp_ed).get(u, u) + ("  · " + t("not a field worker now") if u in _hi_fuera else
                                                                    "" if (not asignados or u in asignados)
                                                                    else "  · " + t("not in the crew")),
                select_all=False,
                help=(t("Workers of this company.") if _cmp_ed else
                      t("No workers yet: add them in Planning → Workers.")))
            try:
                from core import falsecar as _FCd
                _con_fc = _FCd.tiene(prj)
            except Exception:
                _con_fc = False
            if _con_fc:               # v718 · lo que hace el encargado en una obra con false car
                e1.caption(t(":material/engineering: With a false car, the head installer does its daily check. "
                             "Without one, everyone on site has to sign it."))
            # Calendario, no texto libre: ver `_a_fecha`. El valor se guarda
            # siempre en ISO, que es lo unico que `project_schedule` sabe leer.
            # ⚠️ v559 · el inicio a la IZQUIERDA (salía el fin primero) y en DD/MM/YYYY
            # como el resto de la app: `format` es solo cómo se ve, se guarda en ISO igual.
            f_ini    = e1.date_input(t("Start date"), value=_a_fecha(prj.get("StartDate")),
                                     format="DD/MM/YYYY")
            f_fin    = e2.date_input(t("Estimated finish date"), value=_a_fecha(prj.get("EndDateEst")),
                                     format="DD/MM/YYYY")
            instr    = st.text_area(t(":material/push_pin: Specific instructions"), value=prj.get("Instructions", ""))
            ind      = st.text_area(t(":material/description: Inductions (one link per line)"),
                                    value=prj.get("InductionLinks", ""),
                                    help=t("They are sent by Telegram/email when a field user is assigned."))

            actuales = _actuales

            ags = P.list_groupings(grupo=grupo)
            ag_opts = ["(none)"] + [f"{a['ID']} · {a['Name']}" for a in ags]
            ag_cur  = str(prj.get("GroupingID", ""))
            ag_idx  = next((i for i, a in enumerate(ags) if a["ID"] == ag_cur), None)
            ag_sel  = st.selectbox(t("Group of lifts"), ag_opts,
                                   index=(ag_idx + 1) if ag_idx is not None else 0)
            # Peso por defecto 1: si queda en 0 el avance de la agrupación da 0
            # aunque los elevadores estén al 100% (Σpeso·avance / Σpeso).
            # v767 · D1: como mínimo `P.PESO_MIN` (con 0 el ascensor no cuenta en el avance del edificio)
            peso    = st.number_input(t("Weight in the group"), min_value=P.PESO_MIN, step=0.5,
                                      value=max(P.PESO_MIN, P._num(prj.get("WeightInGrouping")) or 1.0),
                                      help=t("How much this lift weighs in its group's consolidated progress."))
            # ⚠️ v487: un override que no este en la lista se CONSERVA. Antes caia en «»
            # y al guardar se borraba — que podia des-archivar un proyecto sin querer.
            _ems, _emi = ui.opciones_con_actual(P.ESTADOS_MANUAL, prj.get("ManualStatus", ""))
            # v559 · sin estado manual salía «Choose an option» (la etiqueta vacía hace que
            # Streamlit pinte su marcador): ahí el estado lo decide el avance.
            est_man = st.selectbox(t("Manual status (override)"), _ems,
                                   format_func=lambda v: _etq(v) if str(v or "").strip()
                                   else t("— automatic (from the progress) —"), index=_emi)
            presup  = st.number_input(t(":material/payments: Project budget ($) — 0 = no budget"),
                                      min_value=0.0, step=100.0, value=P._num(prj.get("Budget")))

            if st.form_submit_button(t(":material/save: Save changes"), width="stretch"):
                # Validar sin `st.stop()`: pararia el render de TODO lo que va
                # debajo (actividades, archivar...) y la pagina quedaria a medias.
                _err = ""
                if not str(nombre).strip():
                    _err = "The project name cannot be left empty."
                elif f_ini and f_fin and f_fin < f_ini:
                    _err = "The end date cannot be earlier than the start date."
                f_ini, f_fin = _iso(f_ini), _iso(f_fin)
                if _err:
                    st.error(_err)
                else:
                    ag_id = "" if ag_sel == "(none)" else ag_sel.split(" · ")[0]
                    # Cliente elegido/escrito → texto + ClienteID (v256)
                    if _ecli_sel in _cli_names:
                        cliente = _ecli_sel
                        _ecli_id = next((str(c.get("ID", "")) for c in _cli_fichas
                                         if str(c.get("Name", "")) == _ecli_sel), "")
                    elif _ecli_sel == _CLI_OTRO:
                        # v771 · sin tocarlo conserva SU ficha: una archivada no sale en la lista, y guardar cualquier otra cosa le
                        # borraba el enlace
                        cliente = _ecli_new.strip()
                        # v781 · PRA-14: y un nombre escrito que ya tiene ficha es esa ficha (nacía otro cliente suelto con el mismo nombre)
                        _ecli_id = _cur_cid if cliente == _cur_txt else next(
                            (str(c.get("ID", "")) for c in _cli_fichas if _C._norm(c.get("Name", "")) == _C._norm(cliente)), "")
                    else:
                        cliente, _ecli_id = "", ""
                    _campos = {   # todo en UNA escritura (batch) → sin rate limit
                        "Name": nombre, "Client": cliente, "ClientID": _ecli_id,
                        "Type": ("" if tipo == _TIPO_VACIO else tipo),
                        "Location": ubic, "Model": modelo,
                        "HeadInstallers": ";".join(ing), "StartDate": f_ini, "EndDateEst": f_fin,
                        # ⚠️ v672 · sin grupo, el peso guardado se queda como está: la caja enseña 1.0 cuando vale 0 (para
                        # que un grupo no promedie a 0) y al guardar escribía 1.0 sin que nadie lo tocara (H30: el rastro
                        # apuntaba «WeightInGrouping: 0 → 1.0» al cancelar una obra)
                        "GroupingID": ag_id,
                        "WeightInGrouping": peso if ag_id else prj.get("WeightInGrouping", ""),
                        # ⚠️ v422: el tipo que se está GUARDANDO, no el que tenía. Si en
                        # esta misma edición pasa a ser una localización interna, su
                        # estado tiene que salir «Abierta» en la misma escritura — con
                        # el tipo viejo quedaría «Planificado al 0%» para siempre.
                        "ManualStatus": est_man,
                        "Status": P.derive_estado(avance, est_man,
                                                  "" if tipo == _TIPO_VACIO else tipo),
                        "Instructions": instr, "InductionLinks": ind, "Budget": presup,
                        "Lat": "" if _plat is None else _plat,
                        "Lng": "" if _plng is None else _plng,
                    }
                    if _con_ns and int(ns_ed) != _ns_ini:          # v730 · B1: solo si se cambió
                        _campos["NS"] = str(int(ns_ed))
                    # ⚠️ v771 · PRA-05: se escribe SOLO lo que cambió (eran ~20 columnas siempre, con lo que otra persona
                    # hubiera tocado mientras). Lo que la pantalla enseña distinto sin que nadie lo cambie, no cuenta: una fecha
                    # guardada en otro formato, un encargado que ya no está en la lista.
                    _campos = edicion.cambiado(
                        dict(prj, StartDate=_iso(_a_fecha(prj.get("StartDate"))), EndDateEst=_iso(_a_fecha(prj.get("EndDateEst"))),
                             HeadInstallers=";".join(ing) if set(ing) == set(_ing0) else prj.get("HeadInstallers", "")), _campos)
                    _ctx = {"nombre": nombre, "cliente": cliente, "ubic": ubic, "f_ini": f_ini, "f_fin": f_fin,
                            "ind": ind, "asignados": list(asignados), "actuales": list(actuales),
                            "certs": list(_ecerts), "certs0": list(_certs_act)}
                    # ⚠️ v670 · CANCELAR o PAUSAR se confirma con la lista de lo que queda abierto (ciclo 2, H18:
                    # «Changes saved.» y nada más, con factura por cobrar, certificación, retención y gente en el
                    # tablero de hoy). Se guarda lo del formulario y se pregunta arriba (`_confirmar_cierre`).
                    if est_man in ("Cancelled", "On hold") and est_man != str(prj.get("ManualStatus", "") or ""):
                        st.session_state[f"_prj_cierre_{pid}"] = {"campos": _campos, "ctx": _ctx, "est": est_man,
                                                                  "est0": str(prj.get("ManualStatus", "") or "")}
                        st.session_state["_cierre_bajar"] = True
                        st.rerun()
                    _guardar_datos_obra(pid, grupo, prj, _campos, _ctx)

        # helper: avisar al campo asignado de un cambio del admin
        _asig_now = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
        def _aviso_cambio(txt):
            try:
                alerts.notify_change(pid, grupo, txt,
                                     st.session_state.get("auth", {}).get("usuario", ""),
                                     _asig_now, prj.get("Name", ""))
            except Exception:
                pass

        # ── Actividades: tabla EDITABLE (nombre/días/peso/orden); avance = campo ──
        st.markdown(t("**Schedule activities** — editable table · progress is set by the field team"))
        acts = P.list_activities(pid)
        if acts:
            # ── v502: quien responde de cada actividad ──────────────────────
            # Se GUARDA el login y se MUESTRA el nombre: el login es la identidad y el
            # nombre se repite (v306/v413/v459). Las opciones son la gente asignada a la
            # obra, que es `_asig_now`, ya calculado arriba.
            # ⚠️ Los responsables YA guardados entran en la lista aunque esa persona ya
            # no esté asignada. Si no, su fila se pintaría vacía y el primer guardado
            # borraría el responsable sin que nadie lo pidiera — es el fallo de v499 con
            # las predecesoras: un guardado PARCIAL tirando datos en silencio.
            _due0 = [str(a.get("Owner", "") or "").strip() for a in acts]
            _op_us = list(dict.fromkeys([u for u in _asig_now if u]
                                        + [o for o in _due0 if o]))
            # ⚠️ `_etq_us` es la funcion de modulo (L54) y esta funcion YA la llama mas
            # arriba. Asignarle aqui una variable con ese nombre la volvia LOCAL en todo
            # el ambito y reventaba la llamada anterior con UnboundLocalError — la
            # trampa nº29, los dos fallos de v439. Ademas hace el desempate sobre TODO
            # el grupo (v413), que es mejor que lo que yo habia reimplementado.
            _lbl_de = _etq_us(_op_us)
            _login_de = {v: k for k, v in _lbl_de.items()}
            # ⚠️ El «sin responsable» es una opcion con TEXTO, no la cadena vacia: medido
            # en produccion interceptando `fillText` (v398/nº18), un `SelectboxColumn` con
            # "" pinta la palabra **None** en cada celda vacia — 20 veces en la columna
            # Owner con las 5 actividades sin dueño. «After», que tambien es opcional,
            # queda en blanco porque es TextColumn. No se ve en el DOM: hay que leer el
            # canvas. `_login_de` no tiene esta clave, asi que la vuelta da "" sola.
            _SIN = t("— nobody —")
            _op_lbl = [_SIN] + [_lbl_de[u] for u in _op_us]
            _adf = pd.DataFrame([{
                "Orden": int(P._num(a.get("Order"))),
                "Actividad": a.get("Name"),
                "Responsable": _lbl_de.get(str(a.get("Owner", "") or "").strip(), _SIN),
                "Días": int(P._num(a.get("DurationDays")) or 1),
                # v499: detrás de qué va. Vacío = detrás de la anterior (lo de siempre).
                "Detras": str(a.get("Predecessors", "") or ""),
                "Peso": P._num(a.get("Weight")),
                "Avance %": P._num(a.get("Progress")),
            } for a in acts])
            # ⚠️ v771 · PRA-03: tras guardar un cambio de orden, Streamlit volvía a poner lo tecleado encima, por número de fila:
            # enseñaba el orden de antes y el siguiente «Save» lo deshacía
            _tb = edicion.tabla(
                _adf, f"acted_{pid}", [a.get("Order") for a in acts], width="stretch", hide_index=True,
                disabled=["Avance %"],
                column_config=tabla.cfg(None, {
                    "Orden": st.column_config.NumberColumn(t("Order"), min_value=1, step=1,
                                                           help=t("Change the number to reorder: it goes to that place and "
                                                                  "the others move to make room")),
                    "Días":  st.column_config.NumberColumn(t("Days"), min_value=1, step=1),
                    "Peso":  st.column_config.NumberColumn(t("Weight"), min_value=0.0, step=1.0,
                                                           help=t("Relative weight (the % is worked out proportionally)")),
                    "Detras": st.column_config.TextColumn(
                        t("After"),
                        help=t("Which activity it goes after, by its Order number. Empty = right "
                               "after the previous one. «-» = starts on day one. «3» = after nº 3; "
                               "«3+2» waits 2 days; «3-1» overlaps it by a day; «3;5» after both.")),
                    # v502: se elige de la gente asignada a la obra. Empty = sin dueño,
                    # que es como se comportaba hasta v501.
                    "Responsable": st.column_config.SelectboxColumn(
                        t("Owner"), options=_op_lbl,
                        help=t("Who answers for this activity. The list is the people "
                               "assigned to this project. Empty = nobody in particular.")),
                }))
            st.caption(t("Edit name, days, weight, order and what each activity goes after; "
                         "the progress % is read-only (the field team updates it)."))
            # v499: lo que el encadenado no pudo resolver, DICHO (un plan que se dibuja
            # bien con una referencia rota es un plan que miente).
            _sched_av = (P.project_schedule(pid) or {}).get("sched", {}).get("avisos_plan") or []
            if _sched_av:
                _n_ciclo = sum(1 for m, _i, _o in _sched_av if m == "ciclo")
                _faltan = [str(o) for m, _i, o in _sched_av if m == "falta"]
                if _n_ciclo:
                    st.warning(t("{n} activity(ies) end up depending on themselves: they were put "
                                 "back after the previous one. Fix the «After» column.", n=_n_ciclo))
                if _faltan:
                    st.warning(t("«After» points to activities that no longer exist: {l}",
                                 l=", ".join(_faltan)))
            if st.button(t(":material/save: Save activity table"), key=f"savetbl_{pid}"):
                # ⚠️ Las claves son las del CUADRO («Peso», «Orden»), no las etiquetas que se ven («Weight», «Order»): leer por la
                # etiqueta es un KeyError que tumbaba el guardado entero (v471, el mismo fallo en Costos).
                _A = {"Actividad": ("Name", lambda v: str(v).strip()), "Días": ("DurationDays", int), "Peso": ("Weight", float),
                      "Orden": ("Order", int), "Detras": ("Predecessors", lambda v: str(v or "").strip()),
                      # v502: de vuelta a LOGIN. Una etiqueta que no reconozcamos no se inventa: vuelve vacía.
                      "Responsable": ("Owner", lambda v: _login_de.get(str(v or "").strip(), ""))}
                edits, _vacias = [], []
                for _oid, _antes, _c in _tb.por_fila():
                    # v771 · viajan TODAS las filas (el orden se remapea con el plan entero) y de cada una solo lo que se tocó
                    _e = {"orden0": _oid, "Name0": str(_antes["Actividad"])}
                    for _col, _v in _c.items():
                        if _col in ("Actividad", "Días", "Peso", "Orden") and (_v is None or not str(_v).strip()):
                            _vacias.append(str(_antes["Actividad"]))          # PRA-13: vaciarla reventaba o guardaba «nan»
                        else:
                            _e[_A[_col][0]] = _A[_col][1](_v)
                    edits.append(_e)
                if _vacias:
                    st.error(t("The name, days, weight and order cannot be empty. Fill them in: {l}. Nothing was saved.",
                               l=", ".join(dict.fromkeys(_vacias))))
                elif not any(len(e) > 2 for e in edits):
                    flash.info(t("No changes to save."))
                    st.rerun()
                else:
                    ok, msg = P.save_activities(pid, edits)
                    if ok or msg == P.texto_cambio():
                        _tb.soltar()                                          # otra tabla: con lo guardado y nada tecleado
                    if ok:
                        flash.exito(msg)
                        _aviso_cambio("The schedule's activity table was updated.")
                        st.rerun()
                    if msg == P.texto_cambio():
                        flash.error(msg)
                        st.rerun()
                    st.error(msg)

            # ── v501: congelar el plan ACORDADO ──────────────────
            # ⚠️ Va AQUÍ, donde se ajusta el plan, y con un botón (decisión del usuario):
            # fijarla al crear la obra congelaría una plantilla que nadie llegó a acordar.
            # Y ⚠️ re-fijar NO borra la original: eso es lo que sostiene el reclamo.
            _bl_act = P.get_baseline(pid, prj)
            _tiene = bool(_bl_act.get("original"))
            if _tiene:
                _o = _bl_act["original"]
                # v667 · la fecha DD/MM/YYYY y la persona por su NOMBRE (salía «2026-11-09 by Admin2», ciclo 1)
                st.caption(t("Baseline: delivery {f}, set on {c} by {q}.",
                             f=_fmt_fecha(_o.get("entrega", "")),
                             c=_fmt_fecha(str(_o.get("fijada", ""))[:10]),
                             q=_nombres_de([_o.get("por", "?")], grupo)[0]))
            else:
                st.caption(t("No baseline yet: until you freeze it, changing a duration "
                             "rewrites the plan and nothing records that it moved."))
            if st.button(t(":material/flag: Re-set the baseline to today's plan") if _tiene
                         else t(":material/flag: Set this as the agreed plan (baseline)"),
                         key=f"blset_{pid}"):
                ok, msg = P.fijar_baseline(pid, (st.session_state.get("auth") or {}).get("usuario", ""))
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
        else:
            st.caption(t("No activities recorded."))

        # ⚠️ v470 · Cambiar el tipo NO regenera el cronograma, y es lo correcto:
        # regenerarlo borraría el avance que el campo ya haya reportado (la razón por la
        # que `attach_survey` tampoco lo toca desde v135). Pero hasta aquí eso pasaba en
        # SILENCIO: se marcaba la obra como «Ripout + Installation» y su plan seguía sin
        # el desmontaje, sin que nada lo dijera. Se avisa por CONDICIÓN, no por evento
        # (un aviso que solo sale al cambiar el tipo se pierde en el primer rerun,
        # v375/v383), y aquí —donde está el botón que lo arregla—, no junto al selector.
        # ⚠️ v515 · El desmontaje ya no es UNA actividad con un nombre fijo
        # (`schedule.FASE_RIPOUT`, borrada): son las etapas de la pista `ripout` del
        # catálogo. El aviso se conserva porque el PRINCIPIO no cambió —el tipo dice que
        # hay desmontaje y el plan no lo tiene—, pero los nombres se DERIVAN del catálogo
        # en vez de escribirse aquí (trampa nº16). ⚠️ El nombre viejo se sigue aceptando:
        # está GUARDADO en la hoja `Activities` de las obras anteriores a v512, así que
        # rechazarlo les sacaría un aviso falso a obras que sí llevan su desmontaje.
        if P.con_ripout(prj.get("Type", "")) and acts:
            from core import stages as _S
            _nom = {str(a.get("Name", "")).strip() for a in acts}
            _rip = [e[2] for e in _S.etapas(_S.PISTA_RIPOUT)]
            if not (_nom & set(_rip)) and "Ripout of existing lift" not in _nom:
                st.warning(t("This project is a rip-out plus installation, but its schedule "
                             "has no strip-out stages. Changing the type does not "
                             "rebuild the schedule (that would wipe the progress already "
                             "reported), so add them below: «{act}».",
                             act="», «".join(_rip)))

        with st.expander(t("Add / delete activity (the % is recalculated automatically)"),
                         icon=":material/playlist_add:", key=f"exp_act_{pid}"):
            # ⚠️ v560 · conserva días y peso si falta el nombre (antes los devolvía a 2 y
            # 10); se vacía al añadir, con otra generación del formulario.
            _ag = st.session_state.get(f"_addact_gen_{pid}", 0)
            with st.form(f"addact_{pid}" + (f"_{_ag}" if _ag else ""), clear_on_submit=False, enter_to_submit=False):
                st.markdown(t("**:material/add: Add activity**"))
                an = st.text_input(t("Name"))
                ac1, ac2 = st.columns(2)
                ad = ac1.number_input(t("Duration (days)"), min_value=1, value=2, step=1)
                ap = ac2.number_input(t("Weight (relative to the others)"), min_value=0.0, value=10.0, step=1.0)
                if st.form_submit_button(t("Add")):
                    if not an.strip():
                        st.error(t("The name is required."))
                    else:
                        ok, msg = P.add_activity(pid, an.strip(), ad, ap)
                        (flash.exito if ok else st.error)(msg)
                        if ok:
                            _aviso_cambio(f"Activity added: {an.strip()}.")
                            st.session_state[f"_addact_gen_{pid}"] = _ag + 1
                            st.rerun()
            if acts:
                st.markdown(t("**:material/delete: Delete activity**"))
                _dmap = {f"{int(P._num(a.get('Order')))} · {a.get('Name')}": (a.get("Order"), str(a.get("Name", "")))
                         for a in acts}
                _orden = ui.elegir(t("Activity to delete"), _dmap, key=f"delact_{pid}",
                                   vacio=t("— none —"))
                if _orden is not None:
                    # v772 · PRA-01: una ETAPA del plan se puede borrar, pero lo que el campo marque en ella ya no se podrá guardar
                    from core import stage_progress as _SPd
                    if _orden[1].strip() in {e["nombre"] for e in _SPd.plan_de_obra(prj)}:
                        st.warning(t(":material/warning: It is a stage of this project's plan: without it, what the crew ticks in "
                                     "that stage cannot be saved."))
                    _ok_del = ui.confirmar_borrado(f"delactok_{pid}",
                                                   t("I confirm I want to delete this activity"))
                    if st.button(t("Delete"), key=f"delactb_{pid}", disabled=not _ok_del):
                        ok, msg = P.delete_activity(pid, *_orden)
                        (flash.exito if ok else st.error)(msg)
                        if ok:
                            _aviso_cambio("An activity was removed from the schedule.")
                            st.rerun()
        # ── Rastro de cambios (v342) ──
        _historial_section(pid)

        # ── Archivar / eliminar ──
        _archivado = str(prj.get("Status", "")) == P.ARCHIVADO
        if _archivado:
            st.info(t(":material/inventory_2: This project is **archived**: it does not appear in lists or reports, but nothing has been lost."))
            if st.button(t(":material/recycling: Restore project"), key=f"unarch_{pid}",
                         width="stretch"):
                ok, msg = P.set_archivado(pid, False)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.rerun()
        else:
            with st.expander(t(":material/inventory_2: Archive project"), key=f"exp_arch_{pid}"):
                st.caption(t("It disappears from lists and reports, but is kept in full and can be restored whenever you want. This is what is recommended when a project closes."))
                # v694 · H26 del ciclo 6: lo que sigue ABIERTO, ANTES de archivar, y una casilla si hay algo. C6 al 3 % se
                # archivó al instante con una alarma de seguridad abierta, dos tareas, gente en el tablero y $63 sin
                # facturar: la lista de cierre solo salía al 100 %. La MISMA lista (`lista_cierre`).
                _abierto = lista_cierre(pid, grupo, prj)
                if not _completada(prj) and not P.es_cancelada(prj):
                    # v731 · `_pct`: con 99,6 decía «at 100%: it is not finished»
                    _abierto.insert(0, t("The project is at **{p}%**: it is not finished.", p=_pct(avance)))
                _ok_arch = True
                if _abierto:
                    st.warning(t(":material/flag: **Still open on this project:**") + "\n\n"
                               + "\n".join(f"- {x}" for x in _abierto))
                    _ok_arch = st.checkbox(t("Archive it anyway: I know what is still open."),
                                           key=f"arch_conf_{pid}")
                if st.button(t(":material/inventory_2: Archive"), key=f"arch_{pid}", width="stretch",
                             disabled=not _ok_arch):
                    ok, msg = P.set_archivado(pid, True)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()

        # Borrado de verdad: SOLO propietario. `delete_project` quita el proyecto
        # y sus actividades, pero deja huerfanos documentos (con sus archivos en
        # Drive), gastos, calculos, pre-starts, alarmas y fichajes — por eso se
        # enseña el inventario antes y se exige teclear el nombre.
        if st.session_state.get("auth", {}).get("rol") == "owner":
            with st.expander(t(":material/delete_forever: Delete permanently (irreversible)"), key=f"exp_del_{pid}"):
                _aso = P.datos_asociados(pid)
                _hay = {k: v for k, v in _aso.items() if v and k not in P.SE_BORRAN}
                _van = {k: v for k, v in _aso.items() if v and k in P.SE_BORRAN}
                # v615 · lo que se va CON la obra, entero: también sus partes (v516), el avance
                # acreditado (v514) y su lista de pendientes (v615); antes decía «y sus actividades».
                # ⚠️ v779 · PRB-08: y sus checks del false car (registros de seguridad FIRMADOS), que salían en la lista de «NOT deleted»
                st.warning(t("The project will be deleted together with its activities and their progress, its daily logs, its to-do list, its false car checks and its days on the board. **This cannot be undone.** Almost always what you want is to archive it."))
                _ETQ_VAN = {"Activities": (t("activity"), t("activities")), "Daily logs": (t("daily log"), t("daily logs")),
                            "To-do tasks": (t("to-do task"), t("to-do tasks")), "False car checks": (t("false car check"), t("false car checks")),
                            "Days on the board": (t("day on the board"), t("days on the board"))}
                if _van:
                    st.markdown(t("It will be deleted with it:") + " " + " · ".join(
                        f"**{v}** " + _ETQ_VAN.get(k, (k, k))[0 if v == 1 else 1] for k, v in _van.items()))
                try:
                    _ab = lista_abierta(pid, grupo, prj)
                except Exception as e:
                    logger.warning("borrar %s: lista_abierta: %s", pid, e)
                    _ab = []
                if _ab:
                    st.warning(t("**Still open on this project:**") + "\n\n" + "\n".join(f"- {x}" for x in _ab))
                if _hay:
                    # v590 · las claves son de la app («Expenses»…); se pinta su nombre con
                    # su plural (antes salían «documentos», «gastos» en la pantalla en inglés).
                    _ETQ_ASO = {
                        "Documents":    (t("document"), t("documents")),
                        "Expenses":     (t("expense"), t("expenses")),
                        "Calculations": (t("calculation"), t("calculations")),
                        "Pre-Starts":   (t("pre-start"), t("pre-starts")),
                        "Alerts":       (t("alert"), t("alerts")),
                        "Time entries": (t("time entry"), t("time entries")),
                        "Purchase orders": (t("purchase order"), t("purchase orders")),
                        "Progress claims": (t("progress claim"), t("progress claims")),
                        "Variations":   (t("variation"), t("variations")),
                        "Invoices":     (t("invoice"), t("invoices")),
                        "Quotes":       (t("quote"), t("quotes")),
                        "Jobs":         (t("job of this project"), t("jobs of this project")),
                    }
                    st.markdown(t("It will be left with no project:") + " "
                                + " · ".join(f"**{v}** "
                                             + _ETQ_ASO.get(k, (k, k))[0 if v == 1 else 1]
                                             for k, v in _hay.items()))
                    st.caption(t("Those rows and their files in Drive are NOT deleted: they end up pointing at a project that no longer exists."))
                _tecleado = st.text_input(
                    t("Type «{x}» to confirm", x=prj.get('Name', '')), key=f"delnom_{pid}")
                if st.button(t("Delete permanently"), key=f"del_{pid}",
                             width="stretch",
                             disabled=(_tecleado.strip() != str(prj.get("Name", "")).strip())):
                    ok, msg = P.delete_project(pid)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()

    elif _sec == "💰 Costos":
        # ── Gastos / compras ──
        render_expenses(pid, grupo, can_delete=True, key_prefix="adm", ver_costos=True)
        # v726 · los TRABAJOS de esta obra (entregas, andamios…): sus horas y costes son de ella (T5)
        if not P.es_interno(prj):
            from core import jobs_ui as _JBU
            _JBU.bloque_obra(pid, grupo)

    elif _sec == "✅ Tareas":
        # v615 · la lista de pendientes de la obra (`tareas_ui`): la oficina apunta, marca y
        # borra cualquiera (`gestor`).
        from core import tareas_ui as _TDU
        _TDU.render(pid, grupo, (st.session_state.get("auth") or {}).get("usuario", ""),
                    gestor=True, key_prefix="adm")

    elif _sec == "💬 WhatsApp":
        from core import whatsapp_ui as _WAU
        _WAU.render_obra(pid, grupo)

    elif _sec == "📎 Archivos":
        _plano_section(pid, prj)
        st.markdown("---")

        # ── Reconstruir el survey guardado ──
        with st.expander(t(":material/sync: Rebuild the project in the Survey (regenerate reports)"), key=f"exp_rebuild_{pid}"):
            st.caption(t("Loads the saved parameters and matrix into the :material/architecture: Survey tab. Then press **Calculate** there to regenerate diagrams and reports."))
            if st.button(t(":material/sync: Load this project into the Survey"), key=f"rebuild_{pid}"):
                full = P.get_project_full(pid)
                params, matriz = full.get("params") or {}, full.get("matriz") or []
                if not params:
                    st.error(t("This project has no saved parameters."))
                else:
                    _cargar_en_survey(pid, prj, grupo, params, matriz)
                    # v681 · H12 del ciclo 4: decía «Go to Survey and press Calculate» y se quedaba aquí. Ahora lleva
                    # (como el Survey de campo, `_decidir_survey`); allí lo dice «You loaded project…».
                    st.session_state["_admin_nav_pending"] = ("herramientas", "📐 Survey")
                    st.rerun()
        # ── Archivos del proyecto (buscable) ──
        _archivos_section(pid)
        # ── v506: el expediente de entrega, justo debajo de los archivos ──
        # Va aquí y no en Estado porque responde «¿puedo entregar esto?», que se
        # pregunta mirando documentos, no avance. Import local (patrón v342).
        try:
            from core import handover_ui as _HO
            _HO.render(pid, grupo, prj, editable=True)
        except Exception as _e:                      # nunca tumba el detalle de la obra
            logger.warning("handover_ui.render: %s", _e)


# ── Panel de agrupaciones ────────────────────────────────────────
def _curva_agrupacion(cur):
    """Curva S del conjunto (v563) con el MISMO lenguaje que la de la ficha de una obra
    (`schedule.schedule_svg`): plan naranja discontinuo, real verde, HOY en rojo, eje en
    DD/MM y el % a la vista.

    ⚠️ Era un `st.line_chart` genérico: dos azules casi iguales, sin HOY ni «%», y el eje
    mezclaba «Mon 07», «Sep 27» y «October» (visto en el recorrido de Groupings).
    """
    import altair as alt
    _pl, _re = t("Planned"), t("Actual")
    filas = []
    for f, pl, rl in zip(cur["fechas"], cur["plan"], cur["real"]):
        filas.append({"Fecha": pd.Timestamp(f), "Serie": _pl, "Pct": pl})
        if rl is not None:
            filas.append({"Fecha": pd.Timestamp(f), "Serie": _re, "Pct": rl})
    df = pd.DataFrame(filas)
    lineas = alt.Chart(df).mark_line(strokeWidth=2.5).encode(
        x=alt.X("Fecha:T", title=None, axis=alt.Axis(format="%d/%m", labelAngle=0)),
        y=alt.Y("Pct:Q", title=None, scale=alt.Scale(domain=[0, 100]),
                axis=alt.Axis(labelExpr="datum.value + '%'")),
        color=alt.Color("Serie:N", scale=alt.Scale(domain=[_pl, _re],
                                                   range=["#BA7517", "#1e8449"]),
                        legend=alt.Legend(orient="bottom", title=None)),
        strokeDash=alt.StrokeDash("Serie:N", scale=alt.Scale(domain=[_pl, _re],
                                                             range=[[6, 4], [1, 0]]),
                                  legend=None),
        tooltip=[alt.Tooltip("Fecha:T", title=t("Date"), format="%d/%m/%Y"),
                 alt.Tooltip("Serie:N", title=" "),
                 alt.Tooltip("Pct:Q", title="%", format=".1f")])
    capas = [lineas]
    if cur.get("hoy"):
        _h = pd.DataFrame({"Fecha": [pd.Timestamp(cur["hoy"])]})
        capas.append(alt.Chart(_h).mark_rule(color="#c0392b", strokeDash=[5, 3])
                     .encode(x="Fecha:T"))
        capas.append(alt.Chart(_h).mark_text(text=t("TODAY"), color="#c0392b", fontSize=11,
                                             fontWeight="bold", align="left", dx=4,
                                             baseline="top")
                     .encode(x="Fecha:T", y=alt.value(2)))
    return alt.layer(*capas).properties(height=240)


def _dashboard_agrupacion(ag, grupo):
    """Vista consolidada de una agrupación (un edificio con varios elevadores).

    ⚠️ El avance consolidado (promedio ponderado) NO responde la pregunta que
    importa: el edificio se entrega cuando termina **el último** elevador, no el
    promedio. De ahí la fecha de entrega del conjunto y el elevador crítico.
    """
    from core import expenses as E
    from core import theme
    aid = ag["ID"]
    proys = P.list_projects(grupo=grupo, agrupacion_id=aid, incluir_archivados=True)
    if not proys:
        st.info(t("This group has no lifts yet. Add them below."))
        return

    pr      = P.grouping_progress(aid)
    delays  = P.delays_of_group(grupo)
    aheads  = P.aheads_of_group(grupo)
    horas   = P.project_hours_bulk(grupo)
    alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    proj    = P.grouping_projection(aid, grupo)

    tot_h    = sum(horas.get(str(p.get("ID", "")), 0.0) for p in proys)
    costos   = [E.project_cost(p.get("ID"), grupo) for p in proys] if E.is_configured() else []
    tot_c    = sum(c["total"] for c in costos)
    tot_pres = sum(c["presupuesto"] for c in costos)
    n_alarm  = sum(alarmas.get(str(p.get("ID", "")), 0) for p in proys)
    n_retras = sum(1 for p in proys if str(p.get("ID", "")) in delays)

    # ── Tarjetas KPI (mismo lenguaje que la cartera de proyectos) ──
    _fecha = (proj["fecha"].strftime("%d/%m/%Y") if proj.get("fecha") else "—")
    _col_f = "#c0392b" if n_retras else "#1e8449"
    # ⚠️ v563 · «HOURS 0» con 0,45 h cargadas (redondeaba a entero): un decimal por
    # debajo de 10 h, como en el resto de la app.
    _h = f"{tot_h:.1f} h" if tot_h < 10 else f"{tot_h:.0f} h"
    # v774 · PRB-15: su coste cuenta las horas de los trabajos (el andamio) y «Hours», no: se dicen
    _hj = sum(E.costo_trabajos(p.get("ID"), grupo)["horas"] for p in proys) if E.is_configured() else 0.0
    if _hj >= 0.05:
        _h += " " + t("+ {n} h in jobs", n=f"{_hj:.1f}" if _hj < 10 else f"{_hj:.0f}")
    tarjetas = [
        _kpi_card(t("Consolidated progress"), f"{_pct(pr['avance'])}%"),
        _kpi_card(t("Lifts"), pr["n_proyectos"]),
        _kpi_card(t("Delivery of the whole group"), _fecha, _col_f),
        _kpi_card(t("Behind schedule"), n_retras, "#c0392b" if n_retras else None),
        _kpi_card(t("Alerts"), n_alarm, "#c0392b" if n_alarm else None),
        _kpi_card(t("Hours"), _h),
        _kpi_card(t("Total cost"), theme.dinero_html(tot_c, 0)),
    ]
    # ⚠️ v563 · REJILLA, no flex: con `flex:1 1 150px` la última fila se ESTIRABA (5 + 2
    # a 1280 px; a 846 px, 3 + 3 + 1 con «Total cost» de 472 px). Con `auto-fill` cada
    # tarjeta conserva su ancho y las 7 caben en una fila cuando hay sitio.
    st.markdown('<div style="display:grid;grid-template-columns:repeat(auto-fill,'
                'minmax(150px,1fr));gap:10px;margin-bottom:10px">'
                + "".join(tarjetas) + "</div>", unsafe_allow_html=True)
    st.progress(min(1.0, pr["avance"] / 100.0))

    # ── Quién manda la fecha de entrega ──
    if proj.get("critico"):
        _d = delays.get(proj["critico_id"])
        st.markdown(
            (t(":material/event: **Delivery is set by «{c}»** — expected **{f}**, with "
               "**{d} days behind**.") .replace("{d}", f"{_d:.0f}") if _d else
             t(":material/event: **Delivery is set by «{c}»** — expected **{f}**, on time."))
            .replace("{c}", str(proj["critico"])).replace("{f}", str(_fecha))
            + "  " + t("That is where reinforcing pays off most."))
    if proj.get("sin_datos"):
        st.caption(t("No schedule to project from: {x}").replace("{x}", ", ".join(proj["sin_datos"])))
    if proj.get("canceladas"):                    # v772 · PRB-07
        st.caption(t(":material/block: Cancelled, not counted in the progress or the date: {x}",
                     x=", ".join(maps.literal_md(x) for x in proj["canceladas"])))

    if tot_pres > 0:
        _p = round(100 * tot_c / tot_pres)
        (st.error if tot_c > tot_pres else st.caption)(
            t("Grouping budget {b} · {p}% used").replace("{b}", theme.dinero(tot_pres, 0))
            .replace("{p}", str(_p))
            + (" :red[:material/block:] " + t("OVER BUDGET") if tot_c > tot_pres else ""))

    # ── Curva S CONSOLIDADA (plan vs real de todo el conjunto) ──
    try:
        cur = P.grouping_curve(aid, grupo)
    except Exception:
        cur = {}
    if cur and cur.get("fechas"):
        st.markdown(t("**:material/trending_up: Progress of the whole group — plan vs actual**"))
        st.altair_chart(_curva_agrupacion(cur), width="stretch")
        st.caption(t("Weighted by each lift's weight. The actual curve stops at TODAY."))

    # ── Comparativa entre elevadores ──
    # En un edificio son unidades casi gemelas, así que la desviación respecto
    # al promedio delata al que se sale de lo normal.
    st.markdown(t("**:material/analytics: Comparison between lifts**"))
    _hs = [horas.get(str(p.get("ID", "")), 0.0) for p in proys]
    _cs = [c.get("total", 0) for c in costos] if costos else [0] * len(proys)
    _hm = (sum(_hs) / len(_hs)) if _hs else 0
    _cm = (sum(_cs) / len(_cs)) if _cs else 0

    def _dev(v, med):
        if med <= 0:
            return ""
        d = round(100 * (v - med) / med)
        return f"{d:+d}%" if abs(d) >= 15 else "≈"

    rows = []
    for i, p in enumerate(proys):
        pid = str(p.get("ID", ""))
        _na = alarmas.get(pid, 0)
        _pf = next((x["fecha"] for x in proj.get("detalle", []) if x["id"] == pid), None)
        # ⚠️ v563 · el ORDEN es la prioridad (trampa 22): lo que se mira primero va
        # delante y el ascensor queda fijado; antes, a 846 px, las 11 columnas no cabían en
        # 472 px y el nombre se iba al desplazar.
        rows.append({
            "Elevador": p.get("Name"),
            # v782 · B15 (AG08, AW05 de Codex): el número va AL LADO del nombre de la barra, con la regla de la ficha («<1%»: la barra
            # solo sabe pintar un entero y decía «1%»)
            "Avance %": _pct_tabla(p.get("Progress")),
            "Avance txt": _pct(p.get("Progress")) + "%",
            # ⚠️ v558 · era otra «Status» (v444) y pisaba el estado del ascensor.
            "Pace": (f"{delays[pid]:.0f} d behind" if pid in delays
                     else (f"{aheads[pid]:.0f} d ahead" if pid in aheads else "on time")),
            # v563 · con año (salía «29/10»)
            "Entrega prev.": _pf.strftime("%d/%m/%Y") if _pf else "—",
            "Status": _etq(str(p.get("Status", ""))),
            "Hours": _hs[i], "vs media h": _dev(_hs[i], _hm),
            "Cost": _cs[i], "vs media $": _dev(_cs[i], _cm),
            "Alerts": _na or "",
            "Weight": P._num(p.get("WeightInGrouping")),
        })
    # v563 · el avance, como BARRA dentro de la tabla. Había además un `st.bar_chart` que
    # repetía esta columna y, con todo al 0 %, era una caja vacía de 230 px con una marca
    # «0.000000» y los nombres girados y cortados.
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config=tabla.cfg(None, {
        "Elevador": st.column_config.Column(t("Lift"), pinned=True),
        "Avance txt": st.column_config.TextColumn("%", width=52),
        "Avance %": st.column_config.ProgressColumn(t("Progress"), min_value=0, max_value=100,
                                                    format=" ", width="small"),
        "Hours": st.column_config.NumberColumn(t("Hours"), format="%.2f", width="small"),
        "Cost": st.column_config.NumberColumn(t("Cost"), format="$%,.2f", width="small"),
        "Alerts": st.column_config.Column(t("Alerts"), width="small"),
        "Weight": st.column_config.NumberColumn(t("Weight"), format="%g", width="small"),
    }))
    st.caption(t("«vs avg» compares each lift with the group average; it is only flagged if it differs by 15% or more."))

    _out = [r["Elevador"] for r in rows if r["vs media h"].startswith("+")]
    if _out:
        st.info(t(":material/warning: They use noticeably more hours than their twins: **{x}**. "
                  "Worth looking into why.").replace("{x}", ", ".join(_out)))

    # ── v712 · el paquete del expediente de entrega del EDIFICIO (decidido por el usuario, 30/11) ──
    try:
        from core import handover_ui as _HO
        _HO.boton_paquete_agrupacion(ag, grupo, proys)
    except Exception as _e:                          # nunca tumba el panel de la agrupación
        logger.warning("handover_ui.boton_paquete_agrupacion: %s", _e)


def _miembros_editor(ags_proys, todos, key, pesos_actuales=None):
    """Tabla para elegir QUÉ proyectos componen una agrupación y con qué peso.

    Devuelve ({pid: peso} de los marcados, [los que tienen un peso que no vale], {pid: peso} de los que ENSEÑABA al nacer:
    v771 · con ellos sabe `set_grouping_members` qué cambió esta persona). Peso por defecto **1** (todos
    cuentan igual): antes había que ponerlo a mano en cada proyecto y, si quedaba en 0,
    el avance de la agrupación daba 0 aunque los elevadores fueran al 100%.
    ⚠️ v767 · D1: un peso menor que `P.PESO_MIN` en una fila que la persona CAMBIÓ (o en una alta) se dice; antes
    `or 1.0` lo volvía 1 sin decirlo. Uno viejo que no se toca se deja (y se ve tal cual).
    """
    pesos_actuales = pesos_actuales or {}
    filas = []
    for p in todos:
        pid = str(p.get("ID", ""))
        otra = str(p.get("GroupingID", ""))
        filas.append({
            "In the grouping": pid in pesos_actuales,
            "Project": f"{p.get('Name')} ({pid})",
            "Weight": float(pesos_actuales.get(pid, 1.0)),
            "Avance %": P._num(p.get("Progress")),
            "Already in another": (ags_proys.get(otra, "") if otra and otra not in
                           (None, "") and pid not in pesos_actuales else ""),
        })
    if not filas:
        st.caption(t("There are no projects in this company yet."))
        return {}, [], {}
    _tb = edicion.tabla(
        pd.DataFrame(filas), key, [str(p.get("ID", "")) for p in todos], hide_index=True, width="stretch",
        disabled=["Project", "Avance %", "Already in another"],
        # ⚠️ v563 · las cabeceras de una tabla NO interpretan `:material/…:` (salía el
        # código literal) y «In the grouping» se cortaba en «In the grou…».
        column_config=tabla.cfg(None, {
            "In the grouping": st.column_config.CheckboxColumn(t("In group"), width="small"),
            "Weight": st.column_config.NumberColumn(
                t("Weight"), min_value=P.PESO_MIN, step=0.5,
                help=t("How much this lift weighs in the consolidated progress.")),
            "Already in another": st.column_config.TextColumn(
                t("Already in another group"), help=t("Ticking it here MOVES it to this group.")),
        }))
    out, malos, antes = {}, [], {}
    for i, (pid, b, _c) in enumerate(_tb.por_fila()):
        r = _tb.ed.iloc[i]
        if bool(b["In the grouping"]):
            antes[pid] = float(b["Weight"])
        if bool(r["In the grouping"]):
            out[pid] = P._num(r["Weight"], -1.0)
            if P.problema_peso(out[pid]) and (pid not in antes or abs(out[pid] - antes[pid]) > 1e-9):
                malos.append(str(r["Project"]))
    return out, malos, antes


def _aviso_pesos(malos) -> str:
    """v767 · D1 · El mensaje cuando un peso no vale."""
    return t(":material/warning: The weight of a lift has to be at least {m}: with 0 it would not count in the "
             "building's progress. Fix it in: {l}.", m=P.PESO_MIN, l=", ".join(malos))


def _cartera_agrupaciones(ags, grupo):
    """Agrupaciones como botones CLICKEABLES (v214): tocar abre su tablero. Fondo =
    avance consolidado; borde = salud (entrega del elevador más lento). Ordenadas por
    urgencia. Mismo lenguaje que la cartera de proyectos."""
    # ⚠️ CON archivados: el avance consolidado (`grouping_progress`) los cuenta,
    # así que el nº de elevadores, la fecha de entrega y las alarmas de la tarjeta
    # tienen que salir del MISMO conjunto o la tarjeta se contradice a sí misma.
    proys_all = P.list_projects(grupo=grupo, incluir_archivados=True)
    alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    rows = []
    for a in ags:
        aid = str(a.get("ID", ""))
        miemb = [p for p in proys_all if str(p.get("GroupingID", "")) == aid]
        # v772 · PRB-07: la MISMA cuenta que el panel del edificio (aquí contaban otras: la tarjeta en rojo y dentro «on time»)
        _pg = P.grouping_progress(aid)
        av = _pg["avance"]
        try:
            _pj = P.grouping_projection(aid, grupo)
        except Exception as e:
            logger.warning("projects_ui: la entrega de %s: %s", aid, e)
            _pj = {}
        fecha, gap = _pj.get("fecha"), _pj.get("gap") or 0.0
        n_al = sum(alarmas.get(str(p.get("ID", "")), 0) for p in miemb)
        rows.append({"a": a, "aid": aid, "n": _pg["n_proyectos"], "av": av,
                     "gap": gap, "n_al": n_al, "fecha": fecha})
    rows.sort(key=lambda r: -r["gap"])

    _css = ["<style>"]
    for _i, r in enumerate(rows):
        _av = max(0, min(100, int(r["av"])))
        _col = "#c0392b" if r["gap"] > 0.5 else ("#1e8449" if r["gap"] < -0.5 else "#2e6da4")
        _tint = "#fdecec" if r["gap"] > 0.5 else ("#e8f5ee" if r["gap"] < -0.5 else "#e8eef6")
        _css.append(
            f".st-key-agrc_{_i} button{{background:linear-gradient(to right,"
            f"{_tint} {_av}%,#f4f6f9 {_av}%)!important;border-left:5px solid {_col}!important;"
            "justify-content:flex-start!important;padding-left:12px!important;}"
            f".st-key-agrc_{_i} button>div{{justify-content:flex-start!important;width:100%!important;}}"
            f".st-key-agrc_{_i} button p{{text-align:left!important;width:100%!important;}}")
    # ⚠️ v563 · si no caben dos tarjetas por fila (a 846 px con el menú abierto medían 233
    # px y partían líneas), una por fila: por el ancho de la LISTA, como el Home (v561).
    _css.append(".st-key-cpx_agr_cartas{container-type:inline-size;}"
                "@container (max-width:620px){.st-key-cpx_agr_cartas "
                "[data-testid='stHorizontalBlock']>[data-testid='stColumn']"
                "{flex:1 1 100% !important;}}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)

    # v563 · con UNA sola agrupación, a todo el ancho (ocupaba media fila y la otra mitad
    # quedaba vacía).
    _por_fila = 1 if len(rows) == 1 else 2
    with st.container(key="cpx_agr_cartas"):
        for _r0 in range(0, len(rows), _por_fila):
            _cols = st.columns(_por_fila)
            for _j in range(_por_fila):
                _idx = _r0 + _j
                if _idx >= len(rows):
                    break
                r = rows[_idx]
                _extra = ""
                if r["gap"] > 0.5:
                    _extra += f" · :material/alarm: {r['gap']:.0f} d"
                elif r["gap"] < -0.5:
                    _extra += f" · :material/trending_up: {abs(r['gap']):.0f} d"
                if r["n_al"]:
                    _extra += f" · :material/notifications: {r['n_al']}"
                if r["fecha"]:
                    # v563 · con año (salía «09/11»)
                    _extra += f" · :material/event: {r['fecha'].strftime('%d/%m/%Y')}"
                # v563 · «2 elev» → «2 lifts» (la abreviatura venía de «elevadores»)
                _nl = (t("1 lift") if r["n"] == 1 else t("{n} lifts").replace("{n}", str(r["n"])))
                # v731 · el avance por `_pct` (con `int()` 0,5 salía «0%»); la barra de fondo la pinta el CSS de arriba
                _lbl = f"**:material/account_tree: {r['a'].get('Name', '')}** · {_nl} · {_pct(r['av'])}%{_extra}"
                if _cols[_j].button(_lbl, key=f"agrc_{_idx}", width="stretch"):
                    st.session_state["_admin_open_agr"] = r["aid"]
                    st.rerun()


def _panel_agrupaciones(grupo: str):
    ags = P.list_groupings(grupo=grupo)
    todos = P.list_projects(grupo=grupo)
    nom_ags = {a["ID"]: a["Name"] for a in ags}

    # ── Agrupación ABIERTA (de una tarjeta) → tablero + gestión, sin anidar ──
    _open = st.session_state.get("_admin_open_agr")
    if _open:
        _ag = next((a for a in ags if str(a.get("ID", "")) == str(_open)), None)
        if st.button(t("← Back to the groups"), key="agr_back"):
            st.session_state.pop("_admin_open_agr", None)
            st.rerun()
        if not _ag:
            st.warning(t("Group not found."))
            st.session_state.pop("_admin_open_agr", None)
            return
        _dashboard_agrupacion(_ag, grupo)      # sin expanders internos → seguro
        st.markdown("---")
        with st.expander(t(":material/build: Projects in this group"), key=f"exp_agmem_{_ag['ID']}"):
            st.caption(t("Tick the lifts that belong to it. Unticking one **ungroups** it, it is not deleted."))
            # v767 · D1: el peso GUARDADO, también 0 (con `or 1.0` el editor enseñaba 1 y el avance contaba 0)
            _act = {str(p.get("ID")): P._num(p.get("WeightInGrouping"))
                    for p in P.list_projects(grupo=grupo, agrupacion_id=_ag["ID"], incluir_archivados=True)}
            # ⚠️ Un miembro ARCHIVADO no está en `todos` (la lista oculta archivados
            # desde v149), así que no tendría casilla y `set_grouping_members` lo
            # leería como una BAJA → se desagruparía solo al guardar. Se añade a la
            # lista para que siga marcable.
            _falta = [p for p in P.list_projects(grupo=grupo, incluir_archivados=True)
                      if str(p.get("ID")) in _act
                      and str(p.get("ID")) not in {str(q.get("ID")) for q in todos}]
            # ⚠️ v771 · PRB-02: `_visto` = los que enseñaba la tabla al nacer. Con los de esta pasada, un ascensor que otra persona
            # llevó a otra agrupación volvía aquí al cambiar solo un peso (AGL04, que v767 dio por cerrado)
            _sel, _malos, _visto = _miembros_editor(nom_ags, todos + _falta, f"agmem_{_ag['ID']}", _act)
            if len(_sel) > 12:
                st.warning(t("{n} projects: each change is a write to the sheet; it may "
                             "take a few seconds.").replace("{n}", str(len(_sel))))
            if st.button(t(":material/save: Save the group's projects"),
                         key=f"agmemsave_{_ag['ID']}", width="stretch"):
                # v563 · sin cambios no es un éxito (salía en verde): aviso neutro, y sin
                # tocar la hoja.
                if _malos:
                    st.error(_aviso_pesos(_malos))           # v767 · D1
                elif set(_sel) == set(_visto) and all(abs(float(_sel[k]) - float(_visto[k])) < 1e-9
                                                      for k in _sel):
                    flash.info(t("No changes to save."))
                    st.rerun()
                else:
                    # ⚠️ v767 · Codex AGL04: con lo que se VIO (`antes`): solo se escribe lo que se cambió aquí
                    with st.spinner(t("Saving…")):
                        ok, msg = P.set_grouping_members(_ag["ID"], _sel, grupo, antes=_visto)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        edicion.soltar(f"agmem_{_ag['ID']}")
                        st.rerun()
        with st.expander(t(":material/delete: Delete group"), key=f"exp_agr_del_{_ag['ID']}"):
            st.caption(t("The projects are not deleted; they are only ungrouped."))
            _ok_del = ui.confirmar_borrado("del_agr_ok", t("I confirm I want to delete this group"))
            if st.button(t("Delete group"), disabled=not _ok_del, key="del_agr_btn"):
                # v563 · con el grupo: el motor DESAGRUPA sus ascensores antes de borrarla
                ok, msg = P.delete_grouping(_ag["ID"], grupo)
                (flash.exito if ok else st.error)(msg)
                if ok:
                    st.session_state.pop("_admin_open_agr", None)
                    st.rerun()
        return

    # ── Lista de agrupaciones CLICKEABLES ──
    if ags:
        st.markdown(t("**Groups of lifts — {n}**").replace("{n}", str(len(ags))))
        st.caption(t("Tap a group to open its dashboard."))
        _cartera_agrupaciones(ags, grupo)
    else:
        st.info(t("No groups yet. Create one below and choose which lifts belong to it."))

    # ── Crear: la agrupación se arma CON sus proyectos (v141), plegada ──
    # v563 · sin ninguna agrupación nace ABIERTO (es lo único que se puede hacer aquí); la
    # condición va en la clave, que si no el desplegable conservaría su estado (v547).
    with st.expander(t("New group of lifts"), icon=":material/create_new_folder:",
                     expanded=not ags, key=f"exp_agr_new_{not ags}"):
        st.caption(t("Projects are created first; here you choose which ones belong."))
        # ⚠️ v563 · tras crear, el formulario se quedaba con el nombre y las obras
        # MARCADAS (con «Already in another: <la nueva>»): un segundo «Create» daba «ya
        # existe» o MOVÍA esas obras a otra agrupación. Se vacía al crear con otra
        # generación de claves (trampa 31); con la generación 0, las de siempre.
        _ng = st.session_state.get("_agr_new_gen", 0)
        _sf = f"_{_ng}" if _ng else ""
        nom = st.text_input(t("Group name"), key=f"nueva_agr_nom{_sf}")
        des = st.text_input(t("Description (optional)"), key=f"nueva_agr_des{_sf}")
        _nuevos, _malos_n, _ = _miembros_editor(nom_ags, todos, f"agmem_nueva{_sf}")
        if st.button(t("Create group"), key="nueva_agr_btn", width="stretch"):
            if not nom.strip():
                st.error(t("The name is required."))
            elif _malos_n:
                st.error(_aviso_pesos(_malos_n))             # v767 · D1: ni se crea
            else:
                ok, res = P.create_grouping(grupo, nom.strip(), des.strip())
                if not ok:
                    st.error(res)
                else:
                    _n = 0
                    if _nuevos:
                        with st.spinner(t("Assigning projects…")):
                            ok2, msg2 = P.set_grouping_members(res, _nuevos, grupo)
                        # ⚠️ v767 · Codex AGL03: los que de verdad quedaron en ella (decía los marcados, con uno fallido)
                        try:
                            _n = len(P.list_projects(grupo=grupo, agrupacion_id=res, incluir_archivados=True))
                        except Exception:
                            _n = len(_nuevos) if ok2 else 0
                        if not ok2:
                            flash.aviso(t("Group created, but: {m}").replace("{m}", str(msg2)))
                    flash.exito(
                        (t("Grouping created ({id}) with {n} lift(s).").replace("{n}", str(_n))
                         if _n else t("Grouping created ({id}). Add lifts to it from its panel."))
                        .replace("{id}", str(res)))
                    st.session_state["_agr_new_gen"] = _ng + 1
                    st.rerun()


# ── Panel del PROPIETARIO: todos los proyectos (todos los grupos) ──
def render_owner_projects():
    st.markdown(t("### :material/folder: All projects"))
    if not P.is_configured():
        st.warning(t("Project management needs Google Sheets configured."))
        return
    _ver_arch = st.checkbox(t(":material/archive: Show archived ones too"), key="ver_arch_owner")
    proys = P.list_projects(incluir_archivados=_ver_arch)   # todos los grupos
    _grupos = []
    try:
        _grupos = [g["Group"] for g in auth.list_groups(only_active=True)]
    except Exception:
        pass
    if _grupos:
        _g = st.selectbox(t("Company for the new project"), _grupos, key="own_np_grupo")
        # ⚠️ v769 · PRB-01: en el libro de ESA empresa. La fila iba al MAESTRO: ni el cliente ni el propietario la veían.
        with tenant.como_grupo(_g):
            _nuevo_proyecto_form(_g, key="own")
    if not proys:
        if not _grupos:
            st.info(t("No companies yet. Create one in **:material/business: Companies** so projects can be recorded."))
        return
    # ⚠️ v769 · ACC-04: todo lo que va por ID de obra, EMPRESA a empresa y dentro de su libro: el ID es único por libro, y
    # con dos clientes las alarmas, el retraso y las horas de la PRJ-0001 de uno salían en la del otro.
    _por_emp = {}
    for p in proys:
        _por_emp.setdefault(str(p.get("Group", "")), []).append(p)
    _datos_emp = {}
    for _ge, _ps in _por_emp.items():
        with tenant.como_grupo(_ge):
            _datos_emp[_ge] = {
                "ags": {a["ID"]: a["Name"] for a in P.list_groupings()},
                "alarmas": alerts.open_counts_all() if alerts.is_configured() else {},
                "delays": _delays(_ps), "aheads": _aheads(_ps),
                "horas": {str(p.get("ID", "")): P.project_hours(p.get("Name"), p.get("Group"), pid=str(p.get("ID", "")))
                          for p in _ps}}
    rows = []
    for p in proys:
        _de = _datos_emp[str(p.get("Group", ""))]
        ags, alarmas, delays, aheads = _de["ags"], _de["alarmas"], _de["delays"], _de["aheads"]
        est = str(p.get("Status", ""))
        pid = str(p.get("ID", ""))
        _na = alarmas.get(pid, 0)
        _d  = delays.get(pid)
        _ad = aheads.get(pid)
        ubic = str(p.get("Location", "") or "")
        rows.append({
            "ID":        p.get("ID"),
            "Group":     p.get("Group"),
            "Project":  p.get("Name"),
            "Alerts":     f"{_na}" if _na else "",
            "Client":   p.get("Client"),
            "Location": ubic,
            "Mapa":        maps.maps_url(ubic),
            "Status":    _etq(est),
            "Behind": f"{_d:.0f} d" if _d else "",
            "Ahead": f"{_ad:.0f} d" if _ad else "",
            "Avance %":  P._num(p.get("Progress")),
            "Hours":     _de["horas"].get(pid, 0),
            "Grouping": ags.get(str(p.get("GroupingID", "")), ""),
        })
    # Cartera de tarjetas (mismo look del admin) + tabla detallada abajo
    _n_tarde = sum(len(d["delays"]) for d in _datos_emp.values())
    _n_antes = sum(len(d["aheads"]) for d in _datos_emp.values())
    st.markdown(f"**{t('Portfolio')} — {len(proys)} project(s)**"
                + (f"  ·  :red[:material/cancel:] {_n_tarde} behind schedule" if _n_tarde else "")
                + (f"  ·  :green[:material/check_circle:] {_n_antes} ahead" if _n_antes else ""))
    st.markdown("".join(_portfolio_html(_ps, _datos_emp[_ge]["horas"], _datos_emp[_ge]["alarmas"], _datos_emp[_ge]["ags"],
                                        _datos_emp[_ge]["delays"], _datos_emp[_ge]["aheads"], show_group=True)
                        for _ge, _ps in _por_emp.items()), unsafe_allow_html=True)

    with st.expander(t(":material/assignment: See detailed table")):
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True,
                     column_config=tabla.cfg(None, {"Mapa": st.column_config.LinkColumn(t("Map"), display_text="Abrir")}))

    st.markdown(t("#### :material/search: Open project"))
    idmap = {f"{p.get('Group')} · {p.get('ID')} · {p.get('Name')}": p for p in proys}
    _opts = [_VACIO] + list(idmap.keys())
    sel = st.selectbox(t("Project"), _opts, key="ownerproj_sel")
    if sel and sel != _VACIO:
        # ⚠️ v769 · ACC-04: con la EMPRESA de la fila elegida. El ID es único por libro: con dos empresas, elegir la
        # PRJ-0001 de una abría (y editaba) la PRJ-0001 de la otra.
        with tenant.como_grupo(idmap[sel].get("Group", "")):
            _detalle_proyecto(idmap[sel].get("ID"), str(idmap[sel].get("Group", "")))


# ── Pestaña del usuario de CAMPO: mis proyectos ──────────────────
def _field_activities(pid):
    """Tabla editable del avance del campo (v162): una tabla, un guardado.

    Antes eran N expandibles con un guardado cada uno (hasta 5 update_cell por
    actividad). Ahora `save_field_progress` escribe solo lo que cambio en 1 batch,
    y las fechas reales se registran solas (no se teclean).
    """
    st.markdown(t("#### Activities — update your progress"))
    acts = P.list_activities(pid)
    if not acts:
        st.caption(t("This project has no activities recorded."))
        return
    # v505: el campo ve POR QUÉ no puede arrancar algo, sin poder tocarlo. Va ANTES de la
    # tabla y NO como columna: ya son seis y el campo entra por el móvil, donde una
    # séptima corta los nombres (medido en v408, interceptando `fillText`). Evitar el
    # viaje en balde a una obra cuyo material no ha llegado es justo para lo que sirve.
    _blq = _bloqueos_de(pid, st.session_state.get("auth", {}).get("grupo", ""))
    if _blq:
        _nom_de = {int(P._num(a.get("Order"))): a.get("Name") for a in acts}
        for _k in sorted(_blq):
            _b = _blq[_k][0]
            _que = _b["descripcion"] or _b["proveedor"] or t("material")
            if _b["esperada"]:
                _cu = (t("late since {f}", f=_b["esperada"].strftime("%d/%m")) if _b["tarde"]
                       else t("due {f}", f=_b["esperada"].strftime("%d/%m")))
            else:
                _cu = t("no date given")
            st.warning(t(":material/inventory_2: **{a}** is waiting for {q} ({c}).",
                         a=_nom_de.get(_k, _k), q=_que, c=_cu))
    _df = pd.DataFrame([{
        "N": int(P._num(a.get("Order"))),
        "Actividad": a.get("Name"),
        "Avance %": int(P._num(a.get("Progress"))),
        "Inicio real": str(a.get("ActualStartDate", "")) or "—",
        "Fin real": str(a.get("ActualEndDate", "")) or "—",
        "Nota": str(a.get("Note", "")),
    } for a in acts])
    # ⚠️ v771 · PRB-02: Ana guardaba 50 %, la oficina lo subía a 80 % y, al apuntar Ana 10 % en OTRA, el 50 volvía
    _tb = edicion.tabla(
        _df, f"fldacts_{pid}", [a.get("Order") for a in acts], hide_index=True, width="stretch",
        disabled=["N", "Actividad", "Inicio real", "Fin real"],
        column_config=tabla.cfg(None, {
            "Avance %": st.column_config.NumberColumn(min_value=0, max_value=100, step=5,
                                                      help=t("Your progress on this activity")),
            "Nota": st.column_config.TextColumn(help=t("Optional")),
        }))
    st.caption(t("The dates record themselves: **start** when it goes above 0, **end** when it reaches 100."))
    if st.button(t(":material/save: Save progress"), key=f"fldsave_{pid}", width="stretch"):
        cambios, _vacias = [], []
        for _oid, _antes, _c in _tb.por_fila():
            # ⚠️ La columna del cuadro es «Nota»; leerla por su ETIQUETA («Note») es un
            # KeyError que tumba el guardado del campo entero (v499, mismo fallo que v471).
            # ⚠️ Una celda BORRADA llega como `None`: vaciar no es poner 0, se deja como estaba (y se dice).
            if "Avance %" in _c and _c["Avance %"] is None:
                _vacias.append(str(_antes["Actividad"]))
                continue
            if not _c:
                continue
            _x = {"orden": _oid, "nombre": str(_antes["Actividad"]),
                  "avance": int(P._num(_c.get("Avance %", _antes["Avance %"])))}
            if "Avance %" not in _c:                    # solo la nota: el avance, el de AHORA (otra persona pudo subirlo)
                _x["avance"] = next((P._num(a.get("Progress")) for a in acts if str(a.get("Order")) == _oid), _x["avance"])
            if "Nota" in _c:
                _x["nota"] = str(_c["Nota"] or "")
            cambios.append(_x)
        _msg_vac = ("You left the progress blank on: **" + "**, **".join(_vacias)
                    + "**. Those are left as they were — type a number (0-100) if you meant to change them.") if _vacias else ""
        if not cambios:
            # Sin rerun: se pinta aquí mismo (encolarlo lo dejaría de fantasma)
            if _msg_vac:
                st.warning(_msg_vac)
            else:
                st.info(t("You did not change any progress."))
        else:
            # ⚠️ El rerun de abajo descarta los deltas de esta pasada (v365), así
            #    que este aviso tiene que ir por la cola para llegar a la pantalla.
            # ⚠️ v570 · pero SOLO si hay rerun: encolado antes de guardar, si el guardado
            #    fallaba se quedaba en la cola y salía un clic tarde (barrido de verif_v570).
            ok, msg = P.save_field_progress(pid, cambios)
            if ok:
                _tb.soltar()
                if _msg_vac:
                    flash.aviso(_msg_vac)
                flash.exito(msg)
                st.rerun()
            elif msg == P.texto_cambio():
                _tb.soltar()
                flash.error(msg)
                st.rerun()
            else:
                st.error(msg)
                if _msg_vac:
                    st.warning(_msg_vac)


def _ir_avance_campo():
    """v586 · Del parte a «Progress» (la sub-sección de la obra del campo). Va en
    `on_click`: corre antes de pintar el selector, así que se puede ASIGNAR."""
    st.session_state["cpxseg_fld_sec"] = "🏗 Avance"


def _ir_tareas_mias_campo(pid):
    """v747 · D1 · De «n tasks for you» a To-do con «Mine». En `on_click`: corre antes de pintar los dos selectores."""
    from core import tareas_ui as _TDU
    st.session_state["cpxseg_fld_sec"] = "✅ Tareas"
    st.session_state[_TDU.clave_filtro("fld", pid)] = "mine"


def _equipos_de_la_obra(grupo, pid) -> list:
    try:
        from core import inventory as _INV
        return _INV.en_obra(grupo, pid) if _INV.is_configured() else []
    except Exception as e:
        logger.warning("projects_ui: los equipos de %s no se pudieron leer: %s", pid, e)
        return []


def _equipos_en_obra(pid, grupo) -> None:
    """Los equipos que están en la obra, con su responsable y su vuelta; cada uno abre su ficha de Inventory (v691,
    ciclo 5 H12: con el polipasto en PRJ-0045, la obra no decía nada; solo la lista de cierre los contaba)."""
    _eq = _equipos_de_la_obra(grupo, pid)
    if not _eq:
        return
    from core import inventory as _INV
    st.markdown(t("**:material/construction: Equipment on site**"))
    _nm = _etq_us([str(a.get("AssignedTo", "")) for a in _eq if str(a.get("AssignedTo", "")).strip()])
    for a in sorted(_eq, key=lambda x: str(x.get("Name", "")).lower()):
        _fd, _dd = _INV.vuelta_de(a)
        _q = _nm.get(str(a.get("AssignedTo", "")), str(a.get("AssignedTo", "")))
        _l = (f"{maps.literal_md(a.get('Name', ''))} · {a.get('ID', '')} · "
              + (maps.literal_md(_q) if _q else t("nobody responsible"))
              + (" · " + (t("{n} d late", n=-_dd) if _dd < 0 else t("back by {f}", f=_fd.strftime("%d/%m/%Y")))
                 if _fd else ""))
        if _dd is not None and _dd < 0:
            _l = f":red[{_l}]"
        if st.button(":material/inventory_2: " + _l, key=f"prj_eq_{pid}_{a.get('ID', '')}", type="tertiary"):
            from core import home_ui
            st.session_state.pop("_inv_nuevo", None)
            st.session_state["_inv_open"] = str(a.get("ID", ""))
            home_ui.navegar("inventario", None)


def _equipos_en_obra_campo(prj, grupo, usuario) -> None:
    """Lo mismo para el CAMPO, en una línea y de solo lectura: qué equipos hay en su obra y cuáles tiene él (v691)."""
    _eq = [] if P.es_interno(prj) else _equipos_de_la_obra(grupo, str(prj.get("ID", "")))
    if not _eq:
        return
    from core import inventory as _INV
    _p = []
    for a in sorted(_eq, key=lambda x: str(x.get("Name", "")).lower()):
        _s = maps.literal_md(a.get("Name", ""))
        if str(a.get("AssignedTo", "")).strip() == str(usuario):
            _fd, _ = _INV.vuelta_de(a)
            _s += " (" + t("with you") + (", " + t("back by {f}", f=_fd.strftime("%d/%m/%Y")) if _fd else "") + ")"
        _p.append(_s)
    st.caption(":material/construction: " + t("Equipment on site: {x}", x=" · ".join(_p)))


def _contacto_cliente_campo(prj) -> None:
    """La persona de contacto del cliente y su teléfono (con «call»), de su ficha en Contacts (v690, D2 del usuario:
    el campo veía solo el nombre del cliente). Solo por el `ClientID` de la obra: sin ficha enlazada no se adivina."""
    _cid = "" if P.es_interno(prj) else str(prj.get("ClientID", "") or "").strip()
    if not _cid:
        return
    try:
        from core import clientes as _CL
        _f = _CL.get_cliente(_cid) or {}
    except Exception as e:
        logger.warning("projects_ui: la ficha del cliente %s no se pudo leer: %s", _cid, e)
        return
    import html as _h
    _nom = str(_f.get("ContactName", "") or "").strip()
    _tel = str(_f.get("Phone", "") or "").strip()
    _partes = []
    if _nom:
        _partes.append(_h.escape(_nom))
    if _tel and _CL.solo_digitos(_tel):
        _n = ("+" if _tel.startswith("+") else "") + _CL.solo_digitos(_tel)
        _partes.append(f'<a href="tel:{_n}">{_h.escape(_tel)}</a>')
    if _partes:
        # ⚠️ en HTML: el markdown de Streamlit no deja pasar un enlace `tel:` (v602, `clientes_ui._contactar`)
        st.markdown(":material/contact_phone: " + f'<span style="font-size:0.875rem">{_h.escape(t("Client contact"))}: '
                    + " · ".join(_partes) + "</span>", unsafe_allow_html=True)


def render_field_projects(usuario: str, grupo: str):
    st.markdown(t("### :material/assignment: My projects"))
    if not P.is_configured():
        st.warning(t("Project management needs Google Sheets configured."))
        return

    # ── Hoy: UNA linea, arriba del todo (v274/v277) ──
    try:
        from core import roster
        if roster.is_configured():
            _aa = roster.asignaciones_dia(grupo, usuario)   # v274/v277: varias, con franja
            if _aa:
                _parts = []
                for a in _aa:
                    if not a.get("etiqueta"):
                        continue
                    _fl = roster.franja_label(a.get("ini", ""), a.get("fin", ""))
                    _parts.append(a["etiqueta"] + (f" {_fl}" if _fl else ""))
                _ets = " · ".join(_parts)
                _nt = next((a["nota"] for a in _aa if str(a.get("nota", "")).strip()), "")
                _n = f" · {_nt}" if _nt else ""
                _est = all(a.get("es_estado") for a in _aa)
                (st.info if _est else st.success)(
                    f"{t(':material/calendar_month: **Today:**')} {_ets}{_n}")
    except Exception:
        pass

    def _contexto():
        """El plan de la semana y la ruta — contexto, no la tarea (v480).

        ⚠️ MEDIDO a 375x812: plegados ocupaban ~95 px ARRIBA y empujaban la tabla de
        «update your progress» a y=676 de 812, o sea la unica tarea de esta pantalla
        bajo el pliegue. No se quita nada ni se encoge nada (v408): se ponen DESPUES
        del trabajo, que es donde se consultan —la ruta se mira al salir, no mientras
        se reporta avance—. La linea «Hoy:» si se queda arriba: eso si es lo primero
        que hay que ver por la mañana.
        ⚠️ Se llama tambien en las dos salidas tempranas (sin obras asignadas, sin obra
        elegida): moverlas al final SIN esto las habria hecho desaparecer justo para
        quien todavia no tiene obra — el caso en que la ruta y el plan son lo unico
        que esa pantalla puede ofrecer.
        """
        try:
            from core import roster, roster_ui
            if roster.is_configured():
                with st.expander(t(":material/calendar_month: See the week's plan (the whole crew)"), key="exp_plan_semana"):
                    roster_ui.render_board_readonly(grupo, resaltar_usuario=usuario)
        except Exception:
            pass
        # v616 · con clave, como todo desplegable (trampa 35).
        # ⚠️ v687 · y con `on_change="rerun"`, para saber si está ABIERTO: el mapa se dibujaba con el desplegable cerrado
        # (0 px), `fit_bounds` encuadraba con 0 px y al abrirlo salía el mundo entero con las obras en un punto sobre
        # Sídney (visto con la sesión de campo el 17/11; al cambiar de día sí encuadraba, ya visible). Ahora la ruta se
        # pinta solo abierta y el mapa nace con su tamaño; cerrado, ni se lee el tablero.
        _exp_ruta = st.expander(t(":material/route: My route (my sites on the map)"), key="exp_mi_ruta",
                                on_change="rerun")
        with _exp_ruta:
            if _exp_ruta.open:
                try:
                    from core import route_ui
                    route_ui.render_mi_ruta(usuario, grupo)
                except Exception:
                    st.caption(t("The route could not be loaded right now."))

    # v423: **con las internas**. Quien trabaja en la oficina o el almacén tiene su sitio
    # asignado ahí (v422) y necesita lo mismo que en una obra: ver sus avisos, cargar
    # recibos y llegar a los archivos. Lo que NO tiene sentido para ella —la tabla de
    # avance— se le quita abajo, en vez de dejarla fuera de la vista entera.
    proys = P.list_projects_for_field(usuario, grupo=grupo, incluir_internos=True)
    # v726 · sus TRABAJOS (entregas, jaulas, andamios…): fichar, navegar y «Done» con foto y una línea (D4)
    _n_jobs = 0
    try:
        from core import jobs_ui as _JBU
        _n_jobs = _JBU.tarjetas_campo(usuario, grupo)
    except Exception as e:
        logger.warning("render_field_projects: los trabajos de %s: %s", usuario, e)
    if not proys:
        if not _n_jobs:
            st.info(t("You have no projects assigned yet. The administrator assigns you to a project."))
        _contexto()                      # v480: sin obra, esto es lo unico que hay
        return

    # ⚠️ v526 · `{ID: etiqueta}` y el desplegable guarda el ID. Hasta v525 guardaba la
    # ETIQUETA, que lleva el estado («— Planned»): al acreditar lo primero la obra pasa a
    # «In progress», la etiqueta guardada deja de existir y Streamlit tira la selección
    # — el trabajador confirmaba su parte y volvía a «— choose a project —». Lo vio la
    # prueba en producción; el ID no cambia nunca (regla «el ID es la identidad»).
    # ⚠️ v527 · Y la etiqueta YA NO lleva el estado. Con el ID guardado la selección se
    # conservaba, pero el desplegable CERRADO no repinta su texto mientras no cambie la
    # obra elegida: decía «— In progress» con la tarjeta de debajo en «Planned» (visto en
    # producción; AppTest no lo ve, es del navegador). El estado ya está en esa tarjeta.
    idmap = {str(p.get("ID")): f"{p.get('Name')} ({p.get('ID')})" for p in proys}
    _prev = st.session_state.get("fieldproj_sel")
    if _prev is not None and _prev != _VACIO and _prev not in idmap:
        # Una etiqueta de antes de v526, o una obra que ya no es suya: se rescata el ID
        # si está dentro; si no, se vuelve a «elegir» — nunca una selección fantasma.
        st.session_state["fieldproj_sel"] = next(
            (i for i in idmap if f"({i})" in str(_prev)), _VACIO)
    # Si el usuario tiene fichaje abierto, se abre ESE proyecto: es donde está
    # trabajando ahora (mismo criterio que usan las herramientas desde v137).
    # v694 · H5 del ciclo 6: al fichar (menú lateral o Fichaje), esta pantalla abre ESA obra. Solo se elegía sola si
    # el desplegable aún no existía: con «— choose —» ya puesto, fichar no lo movía hasta otra visita.
    _pend = st.session_state.pop("_fieldproj_pending", None)
    if _pend and str(_pend) in idmap:
        st.session_state["fieldproj_sel"] = str(_pend)
    _opts = [_VACIO] + list(idmap.keys())
    if "fieldproj_sel" not in st.session_state:
        _fich = ""
        try:
            _au = st.session_state.get("auth", {}) or {}
            _ses = timeclock.open_sessions(_au.get("nombre", ""), grupo, usuario)
            # ⚠️ v779 · PRB-04: por el ID del fichaje (lo trae). Por el principio del nombre, con «Tower (East)» y «Tower» se abría la
            # otra, y con dos ascensores llamados igual, siempre la primera: el parte y los recibos iban a otra obra. Un fichaje de
            # antes de tener ID, por el nombre y solo si es de UNA (`plan_ui.obra_del_fichaje`)
            from core import plan_ui
            _fich = str((plan_ui.obra_del_fichaje(_ses.get(timeclock.TIPO_PROYECTO) or _ses.get(timeclock.TIPO_GENERAL) or {},
                                                  proys) or {}).get("ID", ""))
        except Exception:
            pass
        if _fich in idmap:
            st.session_state["fieldproj_sel"] = _fich
        # v480 · Si solo tiene UNA obra asignada, se abre sola. MEDIDO en el movil: el
        # desplegable era un toque para elegir de una lista de uno, y hasta elegir la
        # pantalla no enseñaba nada. ⚠️ No es «el primero de la lista» que evitó v139:
        # `list_projects_for_field` devuelve solo las SUYAS, asi que uno significa que no
        # hay nada que elegir. Se MUESTRA en el desplegable y se puede cambiar (v138).
        if "fieldproj_sel" not in st.session_state and len(idmap) == 1:
            st.session_state["fieldproj_sel"] = next(iter(idmap))
    sel = st.selectbox(t("Assigned project"), _opts, key="fieldproj_sel",
                       format_func=lambda i: idmap.get(i, i))
    if not sel or sel == _VACIO:
        st.caption(t("Choose the project you are working on. If you clock in at :material/schedule: Time clock, it opens on its own."))
        _contexto()                      # v480
        return
    pid = sel
    prj = P.get_project(pid)
    if not prj:
        st.error(t("Project not found."))
        return

    # ── Cabecera: tarjetas KPI (mismo lenguaje que el resto) ──
    avance = P._num(prj.get("Progress"))
    est    = str(prj.get("Status", ""))
    _ub = str(prj.get("Location", "") or "")
    # v423: una localización interna no tiene avance ni cliente — enseñar «0%» y «—»
    # no informa de nada; en su sitio va lo que sí la identifica.
    if P.es_interno(prj):
        tarj = [_kpi_card(t("Status"), _etq(est)),
                _kpi_card(t("Type"), _etq(str(prj.get("Type", ""))) or t("Internal")),
                _kpi_card(t("Person in charge"),
                          P.head_installers_label(prj, grupo) or "—")]
    else:
        # ⚠️ v616 · DOS tarjetas: con tres, en el móvil «Client» se quedaba SOLA en una segunda
        # fila con media fila vacía, y empujaba la lista de trabajo ~90 px abajo (medido a 375).
        # El cliente no se pierde: va en la línea de la dirección, que es donde se lee.
        tarj = [_kpi_card(t("Status"), est),
                _kpi_card(t("Project progress"), f"{_pct(avance)}%")]
    st.markdown('<div class="cpx-kpis" style="margin:0 0 8px">'             # v581
                + "".join(tarj) + "</div>", unsafe_allow_html=True)
    if not P.es_interno(prj):
        st.progress(min(1.0, avance / 100.0))
    _cli = "" if P.es_interno(prj) else str(prj.get("Client") or "").strip()
    _linea = ([":material/business: " + maps.literal_md(_cli)] if _cli else []) + \
             ([":material/place: " + maps.maps_link_md(_ub, _ub)] if _ub else [])
    if _linea:
        st.caption("  ·  ".join(_linea))
    _contacto_cliente_campo(prj)                     # v690 · D2 del usuario (ciclo 5, H23)
    _equipos_en_obra_campo(prj, grupo, usuario)      # v691 · ciclo 5, H12
    # v747 · D1 (R02–R05 de Codex): las tareas de To-do PARA esta persona en esta obra, a un toque
    from core import tareas_ui as _TDU0
    _TDU0.boton_mias(pid, usuario, grupo, key=f"fld_td_mias_{pid}", on_click=_ir_tareas_mias_campo, args=(pid,))

    # ── Sub-navegación (radio, NO st.tabs — regla v56; como el detalle del admin) ──
    # ⚠️ v423: una localización interna NO tiene actividades, así que «Avance» sería una
    # tabla vacía y un 0% permanente. Se le quita esa pestaña y se queda con lo que sí
    # usa quien trabaja en la oficina o el almacén: avisos, recibos y archivos.
    # v516 · «Parte» va DETRÁS de «Avance» y no dentro: son dos actos distintos. En
    # Avance se marca lo hecho contra el catálogo; aquí se cuenta el día en palabras,
    # incluido lo que el catálogo no tiene casilla para recoger (esperas, un acceso
    # cerrado, material que no llegó). Meterlo dentro de Avance habría hecho que el
    # texto pareciera opcional al lado de las casillas.
    # v615 · «To-do» (la lista de pendientes de la obra, decisión del usuario) va DETRÁS del
    # parte: el parte cuenta lo que pasó; la lista, lo que falta.
    _opts = ["🏗 Avance", "📝 Parte", "✅ Tareas", "🚨 Avisos", "💰 Recibos", "📎 Archivos"]
    if P.es_interno(prj):
        _opts = _opts[1:]
    _sec = st.radio(t("Section"), _opts,
                    format_func=lambda o: {"🏗 Avance": t(":material/trending_up: Progress"),
                                           "📝 Parte": t(":material/edit_note: Daily log"),
                                           "✅ Tareas": t(":material/checklist: To-do"),
                                           "🚨 Avisos": t(":material/report: Alerts"),
                                           "💰 Recibos": t(":material/receipt: Receipts"),
                                           "📎 Archivos": t(":material/folder: Files")}.get(o, o),
                    # v316: mismo segmentado que el detalle del admin. El campo ve la
                    # misma pieza que el admin: la coherencia entre pantallas es lo que
                    # hace que parezca un producto y no cuatro cosas pegadas.
                    horizontal=True, key="cpxseg_fld_sec", label_visibility="collapsed")
    # v616 · casillas de «Progress» marcadas y SIN guardar: se conservan al cambiar de pestaña
    # (`stage_progress_ui`), y aquí se dice, con la vuelta a un toque — si no, quien marcó y se fue
    # a escribir el parte no sabría que aquello no cuenta.
    try:
        from core import stage_progress_ui as _SPU0
        _npend = len(_SPU0.pendientes("fld", pid))
    except Exception:
        _npend = 0
    if _npend and _sec != "🏗 Avance":
        # v706 · V5 del ciclo 7: con una, «1 unsaved ticks»
        st.warning(t(":material/edit_note: **1 unsaved tick in «Progress».** It only counts once saved.")
                   if _npend == 1 else
                   t(":material/edit_note: **{n} unsaved ticks in «Progress».** They only count "
                     "once saved.", n=_npend))
        st.button(t(":material/trending_up: Go to Progress and save"), key=f"fld_ir_pend_{pid}",
                  on_click=_ir_avance_campo)
    if _sec == "🏗 Avance":
        _induccion_section(pid, prj, grupo, allow_send=False)
        # v514: si la obra tiene plan de etapas, el campo marca QUÉ hizo y el % sale
        # solo. ⚠️ Si no lo tiene —toda obra anterior a v512— se pinta la rejilla de
        # siempre: el día del despliegue la cartera existente tiene que seguir igual.
        from core import stage_progress_ui as _SPU
        if not _SPU.render(pid, grupo, prj, key_prefix="fld"):
            _field_activities(pid)
    elif _sec == "📝 Parte":
        from core import daily_log_ui as _DLU
        _DLU.render_campo(pid, grupo,
                          (st.session_state.get("auth") or {}).get("usuario", ""),
                          key_prefix="fld",
                          # v586 · en una obra sin plan, el parte lleva a «Progress»
                          ir_avance=_ir_avance_campo)
    elif _sec == "✅ Tareas":
        from core import tareas_ui as _TDU
        _TDU.render(pid, grupo, (st.session_state.get("auth") or {}).get("usuario", ""),
                    gestor=False, key_prefix="fld")
    elif _sec == "🚨 Avisos":
        _alerts_section(pid, grupo, prj.get("Name", ""), allow_report=True)
    elif _sec == "💰 Recibos":
        # v616 · el campo ve SOLO sus recibos (decisión del usuario): el dinero de la obra
        # —lo que compró la oficina, lo de los compañeros— es de gestión (v481).
        render_expenses(pid, grupo, can_delete=False, key_prefix="fld",
                        solo_de=(st.session_state.get("auth") or {}).get("usuario", ""))
    else:   # :material/attach_file: Archivos
        _archivos_section(pid)

    # v480 · el contexto, DESPUES de la tarea
    _contexto()


# ── Gastos / compras por proyecto (admin, campo) ──
def _barras_html(pares, total, color=None) -> str:
    """Barras horizontales ordenadas: etiqueta · barra · valor · %.

    Para desgloses cortos (categorias de gasto, personas). Un `st.bar_chart` aqui
    obliga a leer un eje para nada; la barra con su numero al lado se lee sola.
    v283: los colores salen del SISTEMA DE DISEÑO (`core/theme.py`), no hardcodeados.
    """
    from core import theme
    if not pares or total <= 0:
        return ""
    color = color or theme.AZUL
    out = []
    # ⚠️ v703 · H8 del ciclo 7: con anchos FIJOS (118 + 96 + 42 px y los huecos, 286 px sin la barra), en una ventana
    # de escritorio estrecha con el menú abierto la columna medía menos: la barra quedaba a 0 y «100%» se salía, con
    # scroll horizontal en la página. Ahora la etiqueta cede (con «…») y la barra guarda un mínimo; cifra y % no se parten.
    # Y la etiqueta, ESCAPADA: llegan nombres de cliente y categorías de la hoja.
    from html import escape as _esc
    for et, val in pares:
        pct = 100.0 * float(val) / total
        out.append(
            '<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;min-width:0;max-width:100%;">'
            f'<div style="flex:0 1 118px;min-width:40px;font-size:12px;color:{theme.TXT};'
            f'white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{_esc(str(et))}</div>'
            f'<div style="flex:1 1 40px;min-width:28px;height:9px;background:{theme.PISTA};border-radius:20px;'
            'overflow:hidden;">'
            f'<div style="height:9px;width:{max(1.5, pct):.1f}%;background:{color};'
            f'border-radius:20px;"></div></div>'
            f'<div style="flex:0 0 auto;white-space:nowrap;text-align:right;font-size:12px;'
            f'color:{theme.TXT};font-weight:600;">${float(val):,.0f}</div>'
            f'<div style="flex:0 0 auto;min-width:30px;white-space:nowrap;text-align:right;font-size:11px;'
            f'color:{theme.GRIS_SUAVE};">{_esc(_pct(pct))}%</div></div>')       # v782 · $56 de $73,603 decía «0%»
    return "".join(out)


def _torta_html(pares, total) -> str:
    """Diagrama de torta (pie) con CSS `conic-gradient` + leyenda (color · rubro · $ · %).
    Sin dependencias de charting (nada de plotly/matplotlib): mismo enfoque HTML que
    `_barras_html`, se renderiza en `st.markdown`. Para el gasto por rubro del grupo
    (mano de obra + cada categoría de compra). v224."""
    from core import theme
    pares = [(k, float(v)) for k, v in pares if v and float(v) > 0]
    if not pares or total <= 0:
        return ""
    _pal = theme.PALETA          # v283: paleta única del sistema de diseño
    _stops, _leg, _acc = [], [], 0.0
    for _i, (et, val) in enumerate(pares):
        _prc = 100.0 * val / total
        _col = _pal[_i % len(_pal)]
        _stops.append(f"{_col} {_acc:.2f}% {_acc + _prc:.2f}%")
        _acc += _prc
        _leg.append(
            '<div style="display:flex;align-items:center;gap:8px;margin-bottom:5px;">'
            f'<span style="width:12px;height:12px;border-radius:3px;background:{_col};'
            'flex:none;"></span>'
            f'<span style="flex:1;font-size:12px;color:{theme.TXT};overflow:hidden;'
            f'text-overflow:ellipsis;white-space:nowrap;">{et}</span>'
            f'<span style="font-size:12px;font-weight:600;color:{theme.TXT};">${val:,.0f}</span>'
            f'<span style="width:40px;flex:none;text-align:right;font-size:11px;'
            f'color:{theme.GRIS_SUAVE};">{_esc_html(_pct(_prc))}%</span></div>')
    _grad = "conic-gradient(" + ", ".join(_stops) + ")"
    # v225: centrado — se agrupan torta + leyenda y la leyenda se ACOTA (antes flex:1
    # la estiraba a todo el ancho y el monto/% se iban al borde → "todo separado").
    return (
        '<div style="display:flex;align-items:center;justify-content:center;gap:32px;'
        'flex-wrap:wrap;margin:4px 0 16px;">'
        f'<div style="width:150px;height:150px;border-radius:50%;background:{_grad};'
        'flex:none;"></div>'
        f'<div style="width:300px;max-width:100%;">{"".join(_leg)}</div></div>')


_ORD_ICONO = {"pending": ":material/schedule:", "received": ":material/check_circle:",
              "cancelled": ":material/cancel:"}


def _ordenes_section(pid, grupo, editable=True, key_prefix="ord"):
    """Órdenes de compra del proyecto (v343): lo pedido y aún no recibido.

    Al recibir una orden se crea su recibo en `Gastos`, así que el costo real sigue
    saliendo de una sola fuente (regla v310) y esta lista solo contiene lo pendiente.
    """
    from core import clock, theme
    from core import expenses as E
    from core import orders as O
    from core.num import num as _n
    if not O.is_configured():
        return
    try:
        ords = O.list_for(pid)
    except Exception:
        return
    _pend = [o for o in ords if str(o.get("Status", "")) == O.PENDIENTE]
    _tit = f"Purchase orders ({len(_pend)} pending)"

    with st.expander(f":material/shopping_cart: {_tit}", expanded=False, key=f"{key_prefix}_exp_ord"):
        st.caption(t("What has already been ordered from the supplier and has not arrived yet. When it is marked **received** it is charged to the project cost on its own."))

        if ords:
            _hoy = clock.today(grupo)
            for o in ords:
                _est = str(o.get("Status", ""))
                _oid = str(o.get("ID", ""))
                _fesp = O._parse_date(o.get("ExpectedDate"))
                _tarde = bool(_est == O.PENDIENTE and _fesp and _fesp < _hoy)
                _lin = (f"{_ORD_ICONO.get(_est,'')} **{o.get('Supplier','')}** · "
                        f"{theme.dinero(_n(o.get('Amount')))} · "
                        f"{o.get('Description','') or '—'}")
                if _fesp:
                    # v559 · «llega» seguía en español.
                    _lin += f" · due {_fesp.strftime('%d/%m')}"
                if _tarde:
                    _lin += f"  :red[**{(_hoy - _fesp).days} d late**]"
                # ⚠️ v664 · recibida por OTRO importe: se dice cuánto y la diferencia con lo pedido
                if _est == O.RECIBIDA:
                    _rv = O.valor_recibido(o)
                    if _rv is not None and abs(_rv - _n(o.get("Amount"))) > 0.005:
                        _df = _rv - _n(o.get("Amount"))
                        _lin += ("  " + t("received **{r}** ({d} vs ordered)")
                                 .replace("{r}", theme.dinero(_rv))
                                 .replace("{d}", ("+" if _df > 0 else "−") + theme.dinero(abs(_df))))
                st.markdown(_lin)
                # v703 · H6 del ciclo 7: el estado suelto, con mayúscula («Pending»), como en el resto (v672)
                from core.i18n import estado as _est_txt
                st.caption(f"{_oid} · {_est_txt(_est)} · ordered {_fmt_fecha(o.get('Date', ''))}")

                if _est == O.RECIBIDA and not str(o.get("ExpenseID", "")).strip():
                    # ⚠️ Se marcó recibida pero su gasto no llegó a escribirse: ese
                    # costo NO está contado en ningún sitio hasta completarlo.
                    st.warning(t(":material/warning: This order is received but **its cost was not recorded**, so it is not being counted."))
                    if editable and st.button(t("Record the cost now"),
                                              key=f"{key_prefix}_ordfix_{_oid}"):
                        ok, msg = O.completar_gasto(
                            _oid, st.session_state.get("auth", {}).get("usuario", ""))
                        (flash.exito if ok else st.error)(msg)
                        if ok:
                            st.rerun()

                if editable and _est == O.PENDIENTE:
                    _a, _b, _c2 = st.columns([2, 1, 1])
                    _real = _a.number_input(
                        t("Value received (incl. GST)") if E.lleva_impuesto(grupo) else t("Value received"),
                        min_value=0.0, step=10.0,
                        value=float(_n(o.get("Amount"))), key=f"{key_prefix}_ordv_{_oid}",
                        help=t("If it arrived at a different amount, correct it here before receiving."))
                    if _b.button(t("Receive"), key=f"{key_prefix}_ordr_{_oid}",
                                 width="stretch"):
                        ok, msg = O.marcar_recibida(
                            _oid, _real, st.session_state.get("auth", {}).get("usuario", ""))
                        (flash.exito if ok else st.error)(msg)
                        if ok:
                            st.rerun()
                    # ⚠️ v670 · PREGUNTA antes (ciclo 2, H7: cancelaba de un clic y sin vuelta atrás)
                    if _c2.button(t("Cancel"), key=f"{key_prefix}_ordc_{_oid}",
                                  width="stretch"):
                        st.session_state[f"_{key_prefix}_ordconf"] = ("cancelar", _oid)
                        st.rerun()
                # v670 · la vuelta atrás: reabrir una cancelada; deshacer la recepción (lo único que quita su gasto)
                if editable and _est == O.CANCELADA:
                    if st.button(t(":material/undo: Reopen"), key=f"{key_prefix}_ordre_{_oid}"):
                        ok, msg = O.reabrir(_oid)
                        (flash.exito if ok else st.error)(msg)
                        if ok:
                            st.rerun()
                if editable and _est == O.RECIBIDA and str(o.get("ExpenseID", "")).strip():
                    if st.button(t(":material/undo: Undo the receipt"), key=f"{key_prefix}_ordun_{_oid}",
                                 type="tertiary"):
                        st.session_state[f"_{key_prefix}_ordconf"] = ("deshacer", _oid)
                        st.rerun()
                _conf = st.session_state.get(f"_{key_prefix}_ordconf")
                if editable and _conf and _conf[1] == _oid:
                    _qui = theme.dinero(_n(o.get("Amount")))
                    if _conf[0] == "cancelar":
                        st.warning(t("Cancel order {o} for {m} ({s})? You can reopen it later.",
                                     o=_oid, m=_qui, s=maps.literal_md(str(o.get("Supplier", "")))))
                    else:
                        _rv = O.valor_recibido(o)
                        st.warning(t("Undo the receipt of {o}? Its cost of {m} is taken off the project and the "
                                     "order goes back to pending.", o=_oid,
                                     m=theme.dinero(_rv if _rv is not None else _n(o.get("Amount")))))
                    _y, _k = st.columns(2)
                    if _y.button(t("Yes"), key=f"{key_prefix}_ordsi_{_oid}", type="primary"):
                        st.session_state.pop(f"_{key_prefix}_ordconf", None)
                        ok, msg = (O.cancelar(_oid) if _conf[0] == "cancelar" else O.deshacer_recepcion(_oid))
                        (flash.exito if ok else flash.error)(msg)
                        st.rerun()
                    if _k.button(t("No, keep it"), key=f"{key_prefix}_ordno_{_oid}"):
                        st.session_state.pop(f"_{key_prefix}_ordconf", None)
                        st.rerun()
                st.markdown("---")
        else:
            st.caption(t("No orders recorded on this project yet."))

        if editable:
            # ⚠️ v703 · H5 del ciclo 7: tras «Record order» el formulario conservaba todo y otro clic creaba una orden
            # IDÉNTICA (ORD-00006, $77,000 comprometidos). Se vacía al GUARDAR (otra generación de formulario: con
            # `clear_on_submit` se vaciaría también cuando la orden se rechaza, y habría que teclearla entera otra vez)
            # y avisa de una igual de hace minutos.
            _ogen = int(st.session_state.get(f"_{key_prefix}_ordgen_{pid}", 0))
            with st.form(f"{key_prefix}_ordnew_{pid}_{_ogen}", enter_to_submit=False):
                st.markdown(t("**New order**"))
                _c1, _c2 = st.columns(2)
                _prov = _c1.text_input(t("Supplier"))
                _val  = _c2.number_input(t("Value (incl. GST)") if E.lleva_impuesto(grupo) else t("Value"),
                                         min_value=0.0, step=10.0)
                _c3, _c4 = st.columns(2)
                _desc = _c3.text_input(t("Description"), placeholder=t("e.g. T75-3/B rails ×12"))
                _cat  = _c4.selectbox(t("Category"), E.CATEGORIAS)
                _c5, _c6 = st.columns(2)
                _fe   = _c5.date_input(t("Expected delivery date"), value=None,
                                       format="DD/MM/YYYY",       # v559 · salía «yyyy/mm/dd»
                                       help=t("Optional. Without it the order is never flagged as late — you cannot say it is late if nobody said when it was due."))
                # v505: a qué actividad está esperando este material. ⚠️ La opción de
                # «ninguna» lleva TEXTO: un selector cuyo vacío es "" pinta «None» y
                # además aquí confundiría —«None» parece un valor, no una ausencia—
                # (medido en v504 en el canvas). Se guarda el nº de ORDEN, no el nombre.
                _SIN_ACT = t("— not tied to an activity —")
                _acts_o = P.list_activities(pid) or []
                _op_act = [_SIN_ACT] + ["%d · %s" % (int(P._num(a.get("Order"))),
                                                     a.get("Name", "")) for a in _acts_o]
                _act = _c6.selectbox(
                    t("Activity waiting for it"), _op_act,
                    help=t("Optional. If you set it, the activity says what it is waiting "
                           "for and until when, both in Status and to the field team."))
                _kpend = f"_{key_prefix}_ordpend_{pid}"

                def _crear_orden(_d):
                    ok, msg = O.crear(
                        pid, grupo, _d["proveedor"], _d["valor"], descripcion=_d["descripcion"],
                        categoria=_d["categoria"], fecha_esperada=_d["fecha_esperada"], actividad=_d["actividad"],
                        creado_por=st.session_state.get("auth", {}).get("usuario", ""))
                    if ok:
                        st.session_state.pop(_kpend, None)
                        flash.exito(msg)
                        st.session_state[f"_{key_prefix}_ordgen_{pid}"] = _ogen + 1
                        st.rerun()
                    else:
                        st.error(msg)

                if st.form_submit_button(t(":material/add_circle: Record order"),
                                         width="stretch"):
                    _datos = {"proveedor": _prov, "valor": _val, "descripcion": _desc, "categoria": _cat,
                              "fecha_esperada": _fe.strftime("%Y-%m-%d") if _fe else "",
                              "actividad": ("" if _act == _SIN_ACT else _act.split(" · ", 1)[0])}
                    _igual = O.igual_reciente(pid, _prov, _val, _desc)      # ANTES de crear la nueva
                    if _igual:
                        # ⚠️ v764 · D2 del usuario (Codex Y05: el compromiso pasó de 83,47 a 166,94): se PREGUNTA antes
                        # de crear una orden igual a una de hace minutos; antes se avisaba después, con la otra ya hecha
                        st.session_state[_kpend] = {"datos": _datos, "igual": _igual}
                        st.rerun()
                    st.session_state.pop(_kpend, None)
                    _crear_orden(_datos)
            _dup = st.session_state.get(_kpend)
            if _dup:
                with st.container(border=True, key=f"cpx_{key_prefix}_orddup_{pid}"):
                    st.warning(t(":material/content_copy: An identical order was recorded **{m} min ago** ({o}). "
                                 "Create another?", m=_dup["igual"]["minutos"], o=_dup["igual"]["id"]))
                    _dp1, _dp2 = st.columns(2)
                    if _dp1.button(t(":material/add_circle: Yes, create another"), key=f"{key_prefix}_orddup_si_{pid}",
                                   type="primary", width="stretch"):
                        _crear_orden(_dup["datos"])
                    if _dp2.button(t(":material/close: No, do not create it"), key=f"{key_prefix}_orddup_no_{pid}",
                                   width="stretch"):
                        st.session_state.pop(_kpend, None)
                        st.rerun()


def _ganancia_section(pid, grupo):
    """Ganancia por trabajador y hora en ESTA obra (v360).

    La ganancia dejó de ser un % del proyecto: es un importe por rubro, y el trabajador
    es un rubro. Aquí se pone cuánto quieres ganar por cada hora de cada persona; el
    precio/hora al cliente y el % salen solos.
    """
    from core import expenses as E
    from core import finance as F
    from core import theme as _T
    try:
        rev = F.project_revenue(pid, grupo)
        lb = E.labor_breakdown(pid, grupo)
    except Exception:
        return
    _gh    = P.ganancia_hora(pid)
    _fija  = P.ganancia_fija(pid)
    _items = lb.get("items") or []
    _modelo = str(rev.get("modelo", ""))
    # ⚠️ Hasta v373 aquí se volvía si nadie había fichado — y esa es JUSTO la obra que
    #    necesita la ganancia fija: un delivery no tiene horas, así que la pantalla
    #    donde ponerla no se dibujaba nunca y no había forma de darle valor.
    _a_costo = P._num(rev.get("ganancia")) <= 0

    with st.expander(t(":material/savings: How much you make on this project"),
                     expanded=bool(rev.get("sin_ganancia")) or _a_costo, key=f"exp_ganancia_{pid}_{bool(rev.get('sin_ganancia')) or _a_costo}"):
        if _modelo == "cotizado":
            # ⚠️ v701 · H4 del ciclo 7: decía «quote COT-0018» (el ID interno; el usuario ve «No. 0009 v2») y «The 0%
            # follows from that price» sin decir de qué. Ahora: el número que se ve, el precio, la ganancia esperada y
            # contra QUÉ costo sale (H11: lo que costará al terminar, el cotizado hasta el 10 %, o el final).
            _qn = str(rev.get("cotizacion_numero", "") or rev.get("cotizacion", ""))
            _qv = int(rev.get("cotizacion_version") or 1)
            _qlbl = t("No. {n}", n=_qn) + (f" v{_qv}" if _qv > 1 else "")
            _base = rev.get("ganancia_base")
            _cst = _T.dinero(rev.get("costo_estimado", rev.get("costo", 0)), 0)
            _bt = (t("on the cost expected at completion, {c}", c=_cst) if _base == "proyectada" else
                   t("on the quoted cost, {c}: the cost at completion is projected from {x}% progress",
                     c=_cst, x=E.AVANCE_MIN_PROYECCION) if _base == "presupuesto" else
                   t("on the cost so far, {c}", c=_cst))
            st.success(t(":material/check_circle: This project's revenue is the **agreed price** of quote **{q}** "
                         "({p}). Expected profit: **{g}**, {m}% {b}.")
                       .replace("{q}", _qlbl).replace("{p}", _T.dinero(rev.get("ingreso", 0), 0))
                       .replace("{g}", _T.dinero(rev.get("ganancia", 0), 0))
                       .replace("{m}", f"{rev['margen_pct']:.0f}").replace("{b}", _bt))
            if P._num(rev.get("fija_ignorada")) > 0:
                st.warning(t(":material/info: This project has a fixed profit of {x} that is **not "
                             "used**: the price the client signed wins. Set it to 0 to remove the "
                             "noise.").replace("{x}", _T.dinero(rev["fija_ignorada"])))
                _ganancia_fija_ui(pid, rev, _fija, _T, _modelo)
            # v701 · H4: con precio pactado, ni la ganancia por hora ni la fija cuentan: no se ofrecen
            return
        elif _modelo == "a_costo":
            # ⚠️ Aquí iba el aviso del MODELO VIEJO (un % sobre la mano de obra),
            # eliminado a petición del usuario. Ahora, sin ganancia definida, la obra
            # vale su costo — y eso hay que DECIRLO, no dejarlo en un cero silencioso.
            st.warning(t(":material/info: This project has **no profit set**, so it would be "
                         "invoiced at cost. Set what you want to earn per hour below, or a "
                         "fixed profit for the whole project."))
        else:
            st.success(t(":material/check_circle: This project already uses the per-line model. The "
                         "{m}% margin follows from it; it is not something you typed.")
                       .replace("{m}", f"{rev['margen_pct']:g}"))
        if rev.get("sin_ganancia"):
            # v559 · por su NOMBRE (salía «Admin2, campo000»).
            _nm_sg = _etq_us(list(rev["sin_ganancia"]))
            st.warning(t(":material/person_alert: With no profit set, their work would be "
                         "invoiced **at cost**: **{x}**.")
                       .replace("{x}", ", ".join(_nm_sg.get(u, u) for u in rev["sin_ganancia"])))

        # ⚠️ El editor solo si hay gente: con la lista vacía, `disabled=[...]` y
        #    `column_config` apuntarían a columnas que no existen.
        if not _items:
            st.caption(t("Nobody has clocked hours on this project yet, so there is no hourly profit to set. If its value is not in the time (supply, for example), use the **fixed profit** below."))
        else:
            _editor_ganancia_hora(pid, _items, _gh, _T)
        _ganancia_fija_ui(pid, rev, _fija, _T, _modelo)


def _editor_ganancia_hora(pid, _items, _gh, _T):
    """La tabla persona × ganancia/h (v360). Extraída de `_ganancia_section` en v373
    para poder no dibujarla cuando la obra no tiene horas fichadas."""
    # ⚠️ v559 · «Persona» enseña el NOMBRE; la ganancia se guarda por LOGIN, que va en una
    # columna OCULTA (`Usuario`: None en el column_config) y es la que se lee al guardar.
    # Leer el nombre para guardar sería indexar por algo que puede repetirse (v306).
    _nm = _etq_us([str(x.get("usuario", "")) for x in _items])
    # ⚠️ v771 · PRB-02: la tabla va por COSTE. Guardado el $10/h de Ana, si Ben sumaba horas y pasaba delante, el siguiente
    # «Save» se lo ponía a Ben. Cada ganancia, de su persona; y solo las que se tocan.
    _tb = edicion.tabla(
            pd.DataFrame([{
                "Usuario": str(x.get("usuario", "")),
                "Persona": _nm.get(str(x.get("usuario", "")), str(x.get("usuario", ""))),
                "Horas": round(P._num(x.get("horas")), 2),
                "Costo/h": round(P._num(x.get("tarifa")), 2),
                "Ganancia/h": round(P._num(_gh.get(str(x.get("usuario", "")), 0)), 2),
                "Precio/h": round(P._num(x.get("tarifa"))
                                  + P._num(_gh.get(str(x.get("usuario", "")), 0)), 2),
                "Ganas": round(P._num(x.get("horas"))
                               * P._num(_gh.get(str(x.get("usuario", "")), 0)), 2),
            } for x in _items]),
            f"gh_ed_{pid}", [str(x.get("usuario", "")) for x in _items], hide_index=True, width="stretch",
            # ⚠️ Solo se teclea la GANANCIA. Precio/h y «Ganas» son consecuencia y van
            # bloqueados, igual que en la cotización (v355).
            disabled=["Usuario", "Persona", "Horas", "Costo/h", "Precio/h", "Ganas"],
            column_config=tabla.cfg(None, {
                "Usuario": None,
                "Costo/h": st.column_config.NumberColumn(t("Cost/h"), format="$%,.2f",
                                                         help=t("Their rate. What it costs you.")),
                "Ganancia/h": st.column_config.NumberColumn(
                    t("Profit/h"), format="$%,.2f", min_value=0.0,
                    help=t("What you want to make on each of their hours on this project.")),
                "Precio/h": st.column_config.NumberColumn(t("Price/h"), format="$%,.2f",
                                                          help=t("Cost + profit. What the client is charged.")),
                "Ganas": st.column_config.NumberColumn(t("You make"), format="$%,.2f",
                                                       help=t("Hours × profit/h."))}))

    _ed = _tb.ed
    # ⚠️ La clave de la fila es "Horas" (v360). v468 renombro ESTA LECTURA a
    # "Hours" y no la clave, asi que `_ed.iloc[i]["Hours"]` lanzaba KeyError y el
    # bloque reventaba en cuanto alguien tuviera horas fichadas en la obra. Llevaba
    # dos versiones asi, invisible solo porque la demo esta vacia.
    _tot = sum(P._num(_ed.iloc[i]["Horas"]) * P._num(_ed.iloc[i]["Ganancia/h"])
               for i in range(len(_ed)))
    # v559 · sin «(decision from v360)»: una referencia interna a la vista del cliente.
    st.caption(t("With these values you would make **{x}** on the labour clocked so far. "
                 "Materials are invoiced at cost.")
               .replace("{x}", _T.dinero(_tot)))
    _por_oficio(pid, _items, _gh, _nm, _T)        # v757 · D7: el precio de su oficio, con un botón
    _c1, _c2 = st.columns([2, 1])
    if _c1.button(t(":material/save: Save profits"), key=f"gh_save_{pid}",
                  type="primary", width="stretch"):
        _cam = {u: P._num(c["Ganancia/h"]) for u, c in _tb.cambios().items() if "Ganancia/h" in c}
        if not _cam:
            flash.info(t("No changes to save."))
            st.rerun()
        ok, msg = P.cambiar_ganancia_hora(pid, _cam)
        (flash.exito if ok else st.error)(msg)
        if ok:
            _tb.soltar()
            st.rerun()
    # ⚠️ La vuelta atrás ya NO es «volver al %» —ese modelo se eliminó—: es dejar la
    # obra SIN ganancia por hora, o sea valiendo su costo, que es lo que la app avisa.
    if _gh and _c2.button(t(":material/undo: Clear the hourly profits"), key=f"gh_undo_{pid}",
                          width="stretch",
                          help=t("Removes what you set per hour. The project then goes back to being "
                                 "worth its cost until you set a profit again.")):
        ok, msg = P.set_ganancia_hora(pid, {})
        (flash.exito if ok else st.error)(msg)
        if ok:
            _tb.soltar()                 # v771 · la hoja quedaba vacía y la tabla seguía con los $10: otro «Save» los reponía
            st.rerun()


def _por_oficio(pid, _items, _gh, _nm, _T):
    """v757 · D7 del tracker: el precio por hora del OFICIO de cada persona (Planning → Workers → Trade, un servicio
    del Catálogo con precio de venta). Se ofrece, no se aplica solo: «Use their trade prices» pone la ganancia/h =
    precio de venta − su costo/h de los que tienen oficio (los demás se quedan como estaban) y se guarda con el botón.
    Un oficio que vende por debajo de lo que cuesta esa persona no se aplica: se dice."""
    from core import auth, catalogo as CAT
    try:
        # ⚠️ v758 · la columna es «Group» (la hoja va en inglés): con «Grupo» salía vacío y no se ofrecía NADA (visto al
        # medir v757 en producción; el guardián le pasaba una obra falsa con «Grupo», la trampa 42)
        _g = str((P.get_project(pid) or {}).get("Group", ""))
        _of = auth.trade_map(_g) if _g else {}
    except Exception:
        return
    _usa, _bajo = {}, []
    for x in _items:
        u = str(x.get("usuario", ""))
        it = CAT.get_item(_of.get(u, "")) if _of.get(u) else None
        v = CAT.tarifa_venta(it) if it else 0.0
        if v <= 0:
            continue
        c = P._num(x.get("tarifa"))
        if v <= c:
            _bajo.append(f"{_nm.get(u, u)} ({str(it.get('Name', ''))} {_T.dinero_justo(v)}/h ≤ {_T.dinero_justo(c)}/h)")
            continue
        _usa[u] = (round(v - c, 2), v, str(it.get("Name", "")))
    if not _usa and not _bajo:
        return
    if _usa:
        st.caption(t(":material/engineering: Their trades sell at: {x}.", x="; ".join(
            f"{_nm.get(u, u)} {_T.dinero_justo(v)}/h ({n})" for u, (_g, v, n) in _usa.items())))
    if _bajo:
        st.caption(t(":material/warning: These trades sell at or below what the person costs, so they are not used: {x}.",
                     x="; ".join(_bajo)))
    _igual = all(abs(P._num(_gh.get(u, 0)) - g) < 0.005 for u, (g, _v, _n) in _usa.items())
    if _usa and st.button(t(":material/sell: Use their trade prices"), key=f"gh_oficio_{pid}", width="stretch",
                          disabled=_igual,
                          help=t("Sets each person's profit/h so that their price/h is the sell price of their trade. "
                                 "Whoever has no trade keeps what they have.")):
        ok, msg = P.cambiar_ganancia_hora(pid, {u: g for u, (g, _v, _n) in _usa.items()})
        (flash.exito if ok else st.error)(msg)
        if ok:
            edicion.soltar(f"gh_ed_{pid}")
            st.rerun()


def _ganancia_fija_ui(pid, rev, _fija, _T, _modelo):
    """Ganancia FIJA de la obra, en dinero (v373).

    Cubre el hueco que v370 dejó abierto: una obra creada A MANO cuyo valor no está
    en las horas (un delivery, un suministro) valía exactamente lo que costó, porque
    el margen solo se aplica a la mano de obra y los materiales van a costo. Medido:
    «Bespoke — Delivery Chullora» estimado en $380 habiendo facturado $5.200.
    """
    st.markdown("---")
    st.markdown(t("**Fixed profit for the project**"))
    st.caption(t("What this project is worth in itself, **on top of** what you make on the hours. For deliveries, supply or any work whose value is not in the time. Leave it at 0 if it does not apply."))
    _c1, _c2 = st.columns([2, 1])
    _nf = _c1.number_input(t("Fixed profit ($)"), min_value=0.0, step=100.0,
                           value=float(_fija), key=f"gf_{pid}",
                           help=t("It is added to the project's estimated revenue. A project that came from an accepted quote does NOT use it: there the price the client signed wins."))
    _costo = P._num(rev.get("costo"))
    if _modelo == "cotizado":
        _c1.caption(t(":orange[This project has an agreed price, so this amount is not used.]"))
    else:
        # Lo que pasaría a valer la obra con este número, para no teclear a ciegas.
        # Se parte del ingreso SIN la fija actual, así el cálculo no la cuenta dos veces.
        _ing = round(P._num(rev.get("ingreso")) - P._num(rev.get("ganancia_fija")) + _nf, 2)
        _c1.caption(t("With this amount, the project's estimated revenue would be **{a}** on a "
                      "cost of {b}.")
                    .replace("{a}", _T.dinero(_ing)).replace("{b}", _T.dinero(_costo)))
    if _c2.button(t(":material/save: Save fixed profit"), key=f"gf_save_{pid}",
                  width="stretch"):
        ok, msg = P.set_ganancia_fija(pid, _nf)
        (flash.exito if ok else st.error)(msg)
        if ok:
            st.rerun()


def _nom_trabajo(jid, nombre) -> str:
    """v728 · Un trabajo (JOB-####) siempre con su ID: «Nombre (JOB-0008 · job)», la forma de Profitability."""
    return f"{nombre} ({jid} · " + t("job") + ")"


def _rot_sinfac(pid, nombre, importe, grupo) -> str:
    """v727 · La etiqueta de una fila de «done and not invoiced» (Summary): un trabajo aislado con su icono y «· job»;
    una obra a la que sus trabajos SUBEN el ingreso (todo modelo salvo el precio pactado), «· incl. $X of jobs».
    ⚠️ v728 · el trabajo, con su ID (`_nom_trabajo`): dos de prueba se llamaban igual y salían dos líneas idénticas
    («C8 — Test delivery (v726) · $500 · job»); el ID es la identidad, como en Profitability y Expenses."""
    from core import theme as T
    if P.es_trabajo(pid):
        return f":material/handyman: {_nom_trabajo(pid, nombre)} · {T.dinero(importe, 0)}"
    _txt = f":material/receipt: {nombre} · {T.dinero(importe, 0)}"
    try:
        from core import expenses as E
        from core import finance as F
        _tr = E.costo_trabajos(pid, grupo)["total"]
        if _tr > 0.005 and F.project_revenue(pid, grupo).get("modelo") not in ("cotizado", "cancelada"):
            _txt += " · " + t("incl. {x} of jobs", x=T.dinero(_tr, 0))
    except Exception as e:
        logger.warning("_rot_sinfac %s: %s", pid, e)
    return _txt


def _ir_a_facturar(pid, grupo):
    """Abre el alta de factura con este cliente y este proyecto ya elegidos (v357).

    ⚠️ UNA sola definición: la usan el botón de la ficha y el de la tarjeta de la
    cartera (v397). Duplicar esta preparación es cómo divergen dos caminos que
    deberían hacer lo mismo (v323); y aquí lo que se duplicaría es justo la parte
    delicada — la resolución del cliente.
    """
    prj = P.get_project(pid) or {}
    st.session_state["_fac_nueva"] = True
    # ⚠️ El selectbox de cliente se indexa por NOMBRE, y `Proyectos.Cliente` es TEXTO
    # LIBRE: en producción hay obras con «vd» y «ci», que no son fichas de cliente.
    # Preseleccionar un valor que no está entre las opciones **revienta el widget**.
    # Se resuelve por ClienteID (la relación de verdad, v306) y solo se preselecciona
    # si el nombre existe de veras entre las opciones.
    try:
        from core import clientes as _C
        _fichas = _C.list_clientes(grupo)
    except Exception:
        _fichas = []
    _nombres = {str(f.get("Name", "")) for f in _fichas}
    _porid = next((str(f.get("Name", "")) for f in _fichas
                   if str(f.get("ID", "")) == str(prj.get("ClientID", ""))), "")
    _cli = _porid or str(prj.get("Client", "") or "")
    if _cli in _nombres:
        st.session_state["fac_cli"] = _cli
    else:
        st.session_state["_fac_aviso_cli"] = str(prj.get("Client", "") or "—")
    st.session_state["_fac_prj_pending"] = str(pid)
    st.session_state["_admin_nav_pending"] = ("finanzas", "🧾 Facturas")


def _facturar_atajo(pid, grupo, prj_nombre=""):
    """Facturar la obra desde la propia obra (v357).

    Reutiliza el alta de `invoices_ui` (no se duplica el creador de facturas) y le pasa
    el ID del proyecto; la etiqueta la resuelve allí. Muestra lo pendiente para que se
    sepa de antemano si hay algo que facturar.
    """
    try:
        from core import invoices as I
        from core import theme as _T
        pend = I.pendiente_de_facturar(pid, grupo)
        facturado = I.facturado_por_proyecto(grupo).get(str(pid), 0.0)
    except Exception:
        return
    if pend <= 0 and facturado <= 0:
        return                          # nada que facturar y nada facturado: no estorbar
    # ⚠️ v559 · Con algo pendiente, lo dice la CABECERA de la ficha («Not invoiced» +
    # «Invoice», v397), que se ve en las cuatro pestañas: aquí salía repetido, con otro
    # botón de facturar (visto en producción). Aquí solo queda lo que la cabecera no
    # dice: que ya está todo facturado. Sin botón: no queda nada que pedir.
    if pend > 0:
        return
    st.markdown(t(":material/check_circle: **Everything invoiced**") + " ("
                + _T.dinero(facturado, 0) + ")")


def _costos_section(pid, grupo, gastos, can_delete, key_prefix):
    """El dinero de la obra: proyección, presupuesto, compras, mano de obra y curva.

    ⚠️ v481 · Extraído de `render_expenses` porque **el campo ya no lo ve** (decisión
    del usuario). Antes vivía suelto en esa función, así que lo veía cualquiera que
    abriera 💰 Recibos — incluida la **mano de obra persona por persona**, de donde se
    deduce lo que cobra cada compañero. El campo conserva lo suyo: cargar recibos y
    verlos.

    ⚠️ Se extrajo TAL CUAL, sin reindentar ni una línea: el bloque ya estaba a
    profundidad de cuerpo de función. Envolverlo en un `if` habría movido 125 líneas,
    que es la clase de cambio que rompió v120 y v148.
    """
    from core import expenses as E
    cp    = E.cost_projection(pid, grupo)      # incluye todo lo de project_cost
    lb    = E.labor_breakdown(pid, grupo)
    pres  = cp["presupuesto"]
    proy  = cp["proyectado"]

    # ⚠️ v429: una LOCALIZACIÓN interna no termina, no lleva presupuesto (decisión del
    # usuario en v423) y su costo no se compara con nada. Las tres piezas que siguen
    # están escritas para una OBRA:
    #   · «Costará al terminar» proyecta con `total × 100 / avance`, y aquí no hay
    #     avance → salía «—» fijo;
    #   · «Presupuesto» salía «—» fijo, porque su ficha ni siquiera lo ofrece;
    #   · y el titular decía «no tiene presupuesto asignado… se define en Datos»,
    #     que es **falso**: en la ficha de una localización ese campo NO existe, así
    #     que mandaba a buscar algo que no está.
    # Quitar solo la primera dejaría las otras dos diciendo lo mismo a medias — el
    # desajuste de media-unificación de v419.
    _loc = P.es_interno(P.get_project(pid) or {})
    # v697 · H23 del ciclo 6: con muy poco avance la proyección es ruido («$1,980 … within the budget of $40,000» con
    # un 3 % y 0,27 h): hasta `AVANCE_MIN_PROYECCION`, sin cifra de cierre
    _av_obra = P._num((P.get_project(pid) or {}).get("Progress"))

    # ── Titular: una frase antes de cualquier numero ──
    # ⚠️ v349: los importes van por `theme.dinero` (formatea Y escapa el `$`). Con dos
    # `$` sueltos en la misma cadena, Streamlit la renderiza como LaTeX (regla v309).
    from core import theme as _T
    if _loc:
        _t = (t("**Overhead** spend: it is not charged to any project or job and not invoiced to a client.")
              if cp["total"] > 0 else
              t("No spend has been recorded at this location yet."))
        _c, _fn = "#6b7280", st.info
    # ⚠️ salvo que lo GASTADO ya pase del presupuesto: eso no es una proyección, es un hecho, y se dice abajo
    # v766 · D5: la regla es UNA (`expenses.publica_prevision`) y `cost_projection` ya la aplica: la ficha lee su marca
    elif cp.get("prematuro"):
        _t = t("Too early to project the cost: **{g}** spent so far with {a}% progress. The cost at completion "
               "appears from {m}% progress.", g=_T.dinero(cp["total"], 0), a=_pct(_av_obra),   # v731 · no «with 0%»
               m=AVANCE_MIN_PROYECCION)
        _c, _fn = "#6b7280", st.info
        proy = 0                                  # la tarjeta, «—»
    # v766 · Codex ASL05: lo GASTADO por encima del presupuesto es un exceso, sin tolerancia (el 2 % es solo de la
    # proyección): con 1,010 gastados de 1,000 el titular decía «within the budget» y el pie y Expenses, «over»
    elif pres > 0 and cp["total"] > pres:
        _t = (t("**{o} over budget** already: **{g}** spent of the {b} budget.")
              .replace("{o}", _T.dinero(cp["total"] - pres, 2)).replace("{g}", _T.dinero(cp["total"], 2))
              .replace("{b}", _T.dinero(pres, 0)))
        if proy and proy > cp["total"] + 0.005:
            _t += " " + t("At this rate it will cost **{p}**.").replace("{p}", _T.dinero(proy, 0))
        _c, _fn = "#c0392b", st.error
    elif proy and pres > 0 and proy > pres * 1.02:
        # v564 · los titulares con `t()` (iban por una variable: la trampa 30)
        _t = (t("At this rate the project will cost **{p}**, **{o} over** budget")
              .replace("{p}", _T.dinero(proy, 0)).replace("{o}", _T.dinero(proy - pres, 0)))
        _c, _fn = "#c0392b", st.error
    elif proy and pres > 0:
        _t = (t("At this rate the project will cost **{p}**, within the budget of {b}")
              .replace("{p}", _T.dinero(proy, 0)).replace("{b}", _T.dinero(pres, 0)))
        _c, _fn = "#1e8449", st.success
    elif cp["total"] > 0 and pres <= 0:
        # v559 · decía «Set it in ✏ Details» y la pestaña se llama Data: ahora lleva allí.
        _t = t("This project **has no budget set**, so there is nothing to compare the spend against. Set it in :material/edit: Data.")
        _c, _fn = "#6b7280", st.info
    elif cp["total"] > 0:
        # ⚠️ v663 · con gasto y presupuesto pero sin avance no hay proyección, y caía en «No costs
        # have been recorded…» con 1.910 $ de coste en las tarjetas de debajo (ciclo 1).
        _t = (t("**{g}** spent of the **{b}** budget so far. The cost at completion appears once "
                "there is progress.").replace("{g}", _T.dinero(cp["total"], 0))
              .replace("{b}", _T.dinero(pres, 0)))
        _c, _fn = "#6b7280", st.info
    else:
        _t, _c, _fn = (t("No costs have been recorded on this project yet."),
                       "#6b7280", st.info)

    # ── Tarjetas KPI ──
    _ex = lambda v: t("Exact: {m}", m=f"${v:,.2f}")       # noqa: E731 · v710 · al pasar por la tarjeta
    tarj = [_kpi_card(t("Total cost"), f"${cp['total']:,.0f}", exacto=_ex(cp["total"])),
            _kpi_card(t("Purchases"), f"${cp['compras']:,.0f}", exacto=_ex(cp["compras"]),
                      # v774 · GAS-06 (D4): sin el GST de los recibos, como en Finance y en las facturas
                      pie=t("ex GST") if E.lleva_impuesto(grupo) else ""),
            _kpi_card(t("Labour"), f"${cp['mano_obra']:,.0f}", exacto=_ex(cp["mano_obra"]))]
    # v727 · lo de sus TRABAJOS (una entrega, un andamio: D3, «como parte de sus costos»), solo si hay
    if cp.get("trabajos"):
        _nj = len(cp.get("trabajos_items") or [])
        tarj.append(_kpi_card(t("Jobs"), f"${cp['trabajos']:,.0f}", "#16a085", exacto=_ex(cp["trabajos"]),
                              pie=t("{n} job(s) · see below", n=_nj)))
    if not _loc:                       # v429: ninguna de las dos aplica a una localización
        tarj += [_kpi_card(t("Budget"), f"${pres:,.0f}" if pres > 0 else "—"),
                 _kpi_card(t("Cost at completion"), f"${proy:,.0f}" if proy else "—", _c)]
    # v343: lo COMPROMETIDO solo se enseña si hay algo pedido — una tarjeta en $0
    # en todos los proyectos sería ruido.
    if cp.get("comprometido"):
        from core import theme as _th
        tarj.insert(3, _kpi_card(t("Committed"), f"${cp['comprometido']:,.0f}",
                                 _th.AMBAR, pie=t("ordered, not received yet"), exacto=_ex(cp["comprometido"])))
    # v559 · base de 110 px: con la de 150 del tema, a 1024 px con el menú abierto la
    # quinta («Cost at completion») caía sola a otra fila, a todo el ancho.
    # ⚠️ v581 · y a 846 px seguía cayendo sola (4 + 1 de 472 px): ahora es la rejilla del
    # tema con esa base, y la que cae a otra fila conserva su ancho de columna.
    st.markdown('<div class="cpx-kpis" style="--cpx-min:110px;margin:0 0 10px">'
                + "".join(tarj) + "</div>", unsafe_allow_html=True)
    # ⚠️ v710 · redondeadas a dólares, las tarjetas no siempre suman a la vista ($120 + $0 = «$121»: reportes de uso,
    # COST-01). Solo entonces, la cuenta exacta debajo (con céntimos siempre sería ruido).
    _trj = float(cp.get("trabajos") or 0)                      # v727 · + los trabajos de la obra
    if (int(f"{cp['compras']:.0f}") + int(f"{cp['mano_obra']:.0f}") + int(f"{_trj:.0f}")) != int(f"{cp['total']:.0f}"):
        if _trj:
            st.caption(t(":material/info: Rounded to whole dollars. Exact: purchases {c} + labour {m} + jobs {j} = "
                         "{tot}.", c=_T.dinero(cp["compras"], 2), m=_T.dinero(cp["mano_obra"], 2),
                         j=_T.dinero(_trj, 2), tot=_T.dinero(cp["total"], 2)))
        else:
            st.caption(t(":material/info: Rounded to whole dollars. Exact: purchases {c} + labour {m} = {tot}.",
                         c=_T.dinero(cp["compras"], 2), m=_T.dinero(cp["mano_obra"], 2),
                         tot=_T.dinero(cp["total"], 2)))
    _fn(_t)
    # v701 · H19 del ciclo 7: cómo sale la cifra de cierre (era una regla de tres sobre TODO lo gastado)
    if proy and cp.get("metodo") in ("cotizada", "sin_cotizacion"):
        st.caption({"cotizada": t("Cost at completion: labour at the current rate, plus purchases as bought and "
                                  "ordered — at least what the quote has for materials."),
                    "sin_cotizacion": t("Cost at completion: labour at the current rate, plus purchases as bought "
                                        "and ordered. Materials not bought or ordered yet are not in it.")}[cp["metodo"]])
    if cp["total"] > 0 and pres <= 0 and not _loc and can_delete:
        if st.button(t(":material/edit: Set the budget in Data"), key=f"cst_ir_datos_{pid}",
                     type="tertiary"):
            st.session_state["_prj_sec_pending"] = "✏️ Datos"
            st.rerun()

    if pres > 0:
        st.progress(min(1.0, (cp["pct"] or 0) / 100.0))
        # ⚠️ v349: DOS `$` en la misma cadena = LaTeX (regla de v309). Se veía en
        # producción como «Llevas **0** de 10,000»: los `$` desaparecían y los `**`
        # salían literales. `theme.dinero` formatea Y escapa.
        from core import theme as _T
        # v564 · con `t()` y marcadores (salía en inglés con la app en español)
        _l = (t("You have spent **{g}** of {p} · **{pct}% used**")
              .replace("{g}", _T.dinero(cp['total'], 0)).replace("{p}", _T.dinero(pres, 0))
              .replace("{pct}", str(cp['pct'])))
        if cp["avance"] > 0:
            _l += " " + t("with **{a}% progress**").replace("{a}", _pct(cp['avance']))
            if cp["por_punto"]:
                _l += " " + t("({x} per point)").replace("{x}", _T.dinero(cp['por_punto'], 0))
        st.caption(_l + (("  :red[:material/block:] " + t("OVER BUDGET")) if cp["over"] else ""))
        # ⚠️ v343: el caso que nadie veía — todavía dentro de presupuesto, pero con
        # lo ya PEDIDO se pasa seguro. Antes esto solo se sabía al llegar la factura.
        if cp.get("over_comp"):
            st.warning(
                t(":material/shopping_cart: You are within budget, but with the **{c} already "
                  "ordered** the project reaches **{tc}**, **{o} over** the {p} budgeted.")
                .replace("{c}", _T.dinero(cp['comprometido'], 0))
                .replace("{tc}", _T.dinero(cp['total_comp'], 0))
                .replace("{o}", _T.dinero(cp['total_comp'] - pres, 0))
                .replace("{p}", _T.dinero(pres, 0)))

    # ⚠️ v564 · Lo que una LOCALIZACIÓN no tiene, porque nunca se le factura a nadie: ni
    # beneficio por hora ni fijo, ni atajo de facturar, ni reclamaciones de obra. Se le
    # pintaban (visto en el recorrido de Locations: «would be invoiced at cost», «Fixed
    # profit», «Progress claims»), aunque su propia pantalla dice «never invoiced» — y
    # v423 ya lo prohibía en sus funciones, pero llegaba por aquí.
    # ── Cuánto ganas con cada persona (v360) ─────────────────────
    if can_delete and not _loc:
        _ganancia_section(pid, grupo)

    # ── Facturar esta obra (atajo, v357) ─────────────────────────
    if can_delete and not _loc:         # solo gestión: el campo no factura
        _facturar_atajo(pid, grupo, prj_nombre=str(P.get_project(pid).get("Name", "")))

    # ── Órdenes de compra: el dinero comprometido (v343) ──
    # (sí en una localización: comprar para la oficina o el almacén también compromete)
    _ordenes_section(pid, grupo, editable=can_delete, key_prefix=key_prefix)
    # ── v507: el cobro de obra, junto a las órdenes ──
    # Va en Costos y no en Finanzas porque la pregunta es de OBRA («¿cuánto puedo
    # reclamar de ésta?»), no de cartera. Import local (patrón v342).
    if not _loc:
        try:
            from core import claims_ui as _CLU
            _CLU.render(pid, grupo, P.get_project(pid) or {}, editable=can_delete,
                        key_prefix=key_prefix)
        except Exception as _e:                      # nunca tumba la pestaña de costos
            logger.warning("claims_ui.render: %s", _e)

    # ── Reparto del costo | Compras por categoría (doble columna, v213) ──
    _rep = cp["total"] > 0
    _cat = gastos.get("por_categoria") or {}

    def _blq_reparto():
        st.markdown(t("**Cost split**"))
        st.markdown(_barras_html([(t("Labour"), cp["mano_obra"]),
                                  (t("Purchases"), cp["compras"])]
                                 + ([(t("Jobs"), cp["trabajos"])] if cp.get("trabajos") else []), cp["total"]),
                    unsafe_allow_html=True)

    def _blq_categorias():
        st.markdown(t("**Purchases by category**"))
        st.markdown(_barras_html(sorted(_cat.items(), key=lambda x: -x[1]),
                                 gastos["total"], "#BA7517"), unsafe_allow_html=True)

    if _rep and _cat:
        _bc1, _bc2 = st.columns(2, gap="large")
        with _bc1:
            _blq_reparto()
        with _bc2:
            _blq_categorias()
    elif _rep:
        _blq_reparto()
    elif _cat:
        _blq_categorias()

    # ── Mano de obra por persona: labor_cost solo daba el total ──
    if lb["items"]:
        st.markdown(t("**Labour by person**"))
        # v559 · por su NOMBRE, y la tarifa y el coste con «$» (salían «45» y «1.8»).
        _nm = _etq_us([x["usuario"] for x in lb["items"]] + list(lb["sin_tarifa"]))
        st.dataframe(pd.DataFrame([{
            "Persona": _nm.get(x["usuario"], x["usuario"]), "Horas": x["horas"],
            "Rate/h": x["tarifa"], "Costo": x["costo"],
        } for x in lb["items"]]), hide_index=True, width="stretch",
            column_config=tabla.cfg(None, {
                "Rate/h": st.column_config.NumberColumn(t("Rate/h"), format="$%,.2f"),
                "Costo": st.column_config.NumberColumn(t("Cost"), format="$%,.2f")}))
        # v782 · B21 (AY05 de Codex): 7,98 h × $40 no da los $319,37 de la fila
        st.caption(t("The cost uses the exact time clocked; the hours shown are rounded to 2 decimals."))
        if lb["sin_tarifa"]:
            st.warning(t(":material/warning: With no hourly rate, their hours add **$0** to the "
                         "cost: **{x}**. The rate is set in each person's record, in "
                         "Planning → Workers.",
                         x=", ".join(_nm.get(u, u) for u in lb["sin_tarifa"])))
            # v559 · decía «It is set in 🔧 Users» y Users vive en Planning: ahora lleva allí.
            if can_delete and st.button(t(":material/group: Go to Workers"),
                                        key=f"cst_ir_users_{pid}", type="tertiary"):
                _ir_a("planificacion", "👷 Usuarios")
        if lb.get("de_baja"):          # v325: cuenta eliminada ≠ tarifa sin poner
            st.info(t(":material/person_off: **{x}**: hours from someone **no longer on the books**, so they add $0 and there is nowhere to set a rate.")
                    .replace("{x}", ", ".join(lb["de_baja"])))

    # ── Curva de gasto acumulado ──
    _curva = E.spend_curve(pid, grupo)
    _svg   = E.spend_svg(_curva, proy, str(P.get_project(pid).get("Name", ""))) if _curva else ""
    if _svg:
        incrustar.dibujo('<!DOCTYPE html><html><body style="margin:0;background:transparent">'
            + _svg + '</body></html>', 320)
        # v559 · la leyenda solo nombra lo que se dibuja: hablaba de la línea del
        # presupuesto y de la proyección en obras que no tienen ni una ni otra.
        _ley = [t("Cumulative cost day by day.")]
        if pres > 0:
            _ley.append(t("The dashed grey line is the budget."))
        if proy:
            _ley.append(t("The dashed coloured one is where you end up at the current rate."))
        st.caption(" ".join(_ley))
    elif _curva:
        st.caption(t("More than one movement is needed to draw the spend curve."))



def render_expenses(pid, grupo, can_delete=False, key_prefix="ex",
                    ver_costos=False, solo_de=None):
    """Costos del proyecto (v144).

    ⚠️ Antes respondia solo "cuanto llevas gastado". La pregunta accionable es
    **cuanto vas a gastar**: la barra de presupuesto se ponia roja al pasarse,
    o sea cuando ya no se puede hacer nada. Ahora la proyeccion al terminar va
    arriba del todo.
    """
    from core import expenses as E
    from core import theme
    if not E.is_configured():
        return

    gastos = E.project_expenses(pid)
    # ⚠️ v481 · El bloque de dinero, solo para gestión. `ver_costos` por defecto
    # es False: un sitio de llamada que se olvide NO enseña finanzas.
    if ver_costos:
        _costos_section(pid, grupo, gastos, can_delete, key_prefix)

    # ── Cargar recibo ──
    with st.expander(t("Upload receipt"), icon=":material/receipt:", key=f"{key_prefix}_exp_upgasto"):
        # ⚠️ v560 · `clear_on_submit=True` borraba proveedor, descripción y la FOTO del
        # recibo si faltaba el importe (visto en el recorrido de la ficha): se conserva lo
        # escrito y se vacía solo al guardar, con otra generación de claves (trampa 31).
        # Con la generación 0 las claves son las de siempre.
        _rg = st.session_state.get(f"_rec_gen_{key_prefix}_{pid}", 0)
        # v771 · PRB-13: con la obra en las claves. Un recibo a medias en una obra ($240, faltaba la foto) aparecía escrito en la
        # siguiente que se abriera, y se guardaba en ella.
        _sf = f"_{pid}" + (f"_{_rg}" if _rg else "")
        # ⚠️ v617 · SIN Enter: visto en producción, un Enter en el importe GUARDÓ el recibo a medias
        # (sin proveedor ni foto); el «Ir» del teclado del móvil hace lo mismo. Barrido a toda la app:
        # todo formulario de 2 campos o más (`verif_v617`); los de UNO conservan el Enter.
        with st.form(f"{key_prefix}_add{_sf}", clear_on_submit=False, enter_to_submit=False):
            c1, c2 = st.columns(2)
            cat = c1.selectbox(t("Category"), E.CATEGORIAS, key=f"{key_prefix}_cat{_sf}")
            val = c2.number_input(t("Total value of the receipt (incl. GST)") if E.lleva_impuesto(grupo)
                                  else t("Total value of the receipt"), min_value=0.0, step=1.0,
                                  key=f"{key_prefix}_val{_sf}")
            prov = c1.text_input(t("Supplier"), key=f"{key_prefix}_prov{_sf}")
            desc = c2.text_input(t("Description"), key=f"{key_prefix}_desc{_sf}")
            # ⚠️ v774 · GAS-13: la fecha del RECIBO, no la del día en que se sube: gasolina del 29/09 subida el 02/10 iba a
            # octubre, a otro trimestre de GST, y no había forma de corregirlo
            _hoy_r = clock.today(grupo)
            _fr = st.date_input(t("Date on the receipt"), value=_hoy_r, max_value=_hoy_r, format="DD/MM/YYYY",
                                key=f"{key_prefix}_fecha{_sf}_{_hoy_r.isoformat()}")
            f = st.file_uploader(t("Photo / PDF of the receipt"), type=["pdf", "png", "jpg", "jpeg"],
                                 key=f"{key_prefix}_file{_sf}")
            # ⚠️ v665 · el comprobante es la prueba para las cuentas: sin foto ni PDF hay que decirlo a
            # propósito (ciclo 1: «Receipt added (37.80)» sin nada, y la oficina no lo distinguía)
            _sin = st.checkbox(t("I have no receipt for this (the office will see it as «no receipt»)"),
                               key=f"{key_prefix}_sinrec{_sf}")
            if st.form_submit_button(t("Save receipt")):
                if val <= 0:
                    st.error(t("Enter the value of the receipt."))
                elif f is None and not _sin:
                    st.error(t("Add the photo or PDF of the receipt: it is the proof for the accounts. "
                               "If there is none, tick «I have no receipt for this»."))
                else:
                    did, fn = "", ""
                    if f is not None:
                        fn = f.name
                        did = E.upload_receipt(pid, f.name, f.getvalue(),
                                               f.type or "application/octet-stream")
                    ok, msg = E.add(pid, grupo, val, cat, prov, desc, did, fn,
                                    st.session_state.get("auth", {}).get("usuario", ""),
                                    fecha=(_fr or _hoy_r).isoformat())
                    (flash.exito if ok else st.error)(msg)
                    # v665 · la foto que no se pudo subir se dice (el recibo queda «no receipt»)
                    if ok and f is not None and not did:
                        flash.aviso(t(":material/warning: The photo could not be uploaded: the receipt "
                                      "was saved without it, marked «no receipt»."))
                    if ok:
                        st.session_state[f"_rec_gen_{key_prefix}_{pid}"] = _rg + 1
                        st.rerun()

    items = gastos["items"]
    # ⚠️ v616 · `solo_de`: el CAMPO ve solo los recibos que subió él (decisión del usuario). Veía
    # TODOS los de la obra, con importe y proveedor —también lo que compró la oficina—, cuando el
    # dinero de la obra es de gestión desde v481.
    if solo_de is not None:
        items = [r for r in items if str(r.get("CreatedBy", "")) == str(solo_de)]
    if items:
        # v213: recibos ACTIVOS — tocar uno muestra su foto inline (antes: tabla
        # redundante + botones de solo-descarga).
        _titr = (t(":material/receipt_long: Your receipts ({n})", n=len(items)) if solo_de is not None
                 else t(":material/receipt_long: Receipts ({n})").replace("{n}", str(len(items))))
        with st.expander(_titr, key=f"{key_prefix}_exp_recibos"):
            # v618 · Solo si hay alguna foto que ver: sin ella, el recibo no se puede tocar
            if any(str(r.get("DriveID", "")).strip() for r in items):
                st.caption(t("Tap a receipt to see the photo."))
            # v670 · {ID del gasto: su orden} — el gasto de una orden recibida se trata aparte (H8/H9)
            try:
                from core import orders as _O
                _de_orden = ({str(o.get("ExpenseID", "")).strip(): o for o in _O.list_for(pid)
                              if str(o.get("ExpenseID", "")).strip()} if _O.is_configured() else {})
            except Exception:
                _de_orden = {}
            for r in items:
                _rid = str(r.get("ID", ""))
                _did = str(r.get("DriveID", "")).strip()
                # v616 · la fecha DD/MM/YYYY (salía en ISO), la categoría por su etiqueta, el
                # «$» escapado (dos «$» en la etiqueta abren una fórmula) y el texto de la
                # persona, tal cual (v603).
                # v617 · con sus CÉNTIMOS si los tiene («$12.50», no «$12»: el formato los
                # redondeaba); `theme.dinero` ya escapa el «$».
                _amt = E._num(r.get('Amount'))
                _lbl = (f":material/receipt_long: {_fmt_fecha(r.get('Date'))} · "
                        f"{maps.literal_md(_etq(str(r.get('Category') or '')))} · "
                        f"{theme.dinero(_amt, 2 if abs(_amt - round(_amt)) > 1e-9 else 0)}")
                _ex = " · ".join(maps.literal_md(x) for x in [str(r.get('Supplier') or ''),
                                                             str(r.get('Description') or '')] if x)
                if _ex:
                    _lbl += f" · {_ex}"
                _por = str(r.get("CreatedBy", "") or "").strip()      # v697 · H24 del ciclo 6: quién lo cargó
                if _por:
                    _lbl += " · " + t("by {x}", x=maps.literal_md(_etq_us([_por]).get(_por, _por)))
                # v670 · el gasto de una ORDEN recibida (H8): su comprobante es la factura del proveedor, y se quita
                # deshaciendo la recepción, no con la papelera (H9: la orden se quedaba «received» sin costo)
                _ord = _de_orden.get(_rid) or {}
                cc = st.columns([6, 1])
                if _did:
                    if cc[0].button(_lbl, key=f"{key_prefix}_open_{_rid}",
                                    width="stretch"):
                        _cur = st.session_state.get(f"{key_prefix}_rcb")
                        st.session_state[f"{key_prefix}_rcb"] = None if _cur == _rid else _rid
                        st.rerun()
                elif _ord:
                    cc[0].caption(f"{_lbl} · :orange[**{t('from order {o}, no supplier invoice', o=_ord.get('ID', ''))}**]")
                else:
                    # v665 · «no receipt», que se vea (era «no file» en gris)
                    cc[0].caption(f"{_lbl} · :orange[**{t('no receipt')}**]")
                if can_delete and not _ord and cc[1].button(":material/delete:", key=f"{key_prefix}_del_{_rid}"):
                    # ⚠️ v670 · PREGUNTA antes (ciclo 2, H9: un clic lo borraba para siempre)
                    st.session_state[f"_{key_prefix}_delconf"] = _rid
                    st.rerun()
                if can_delete and st.session_state.get(f"_{key_prefix}_delconf") == _rid:
                    st.warning(t("Delete this receipt of {m}? It cannot be undone.",
                                 m=theme.dinero(_amt, 2 if abs(_amt - round(_amt)) > 1e-9 else 0))
                               + "  \n" + _lbl)           # v782 · B13 (AD17): cuál es (fecha, categoría, proveedor, descripción)
                    _y, _k = st.columns(2)
                    if _y.button(t(":material/delete: Yes, delete it"), key=f"{key_prefix}_delsi_{_rid}",
                                 type="primary"):
                        st.session_state.pop(f"_{key_prefix}_delconf", None)
                        ok, msg = E.delete(_rid)
                        (flash.exito if ok else flash.error)(msg)
                        st.session_state.pop(f"{key_prefix}_rcb", None)
                        st.rerun()
                    if _k.button(t("Keep it"), key=f"{key_prefix}_delno_{_rid}"):
                        st.session_state.pop(f"_{key_prefix}_delconf", None)
                        st.rerun()
                if can_delete and _ord and not _did:
                    _fa = st.file_uploader(t("Attach the supplier invoice ({o})", o=_ord.get("ID", "")),
                                           type=["pdf", "png", "jpg", "jpeg"], key=f"{key_prefix}_adj_{_rid}")
                    if _fa is not None and st.button(t(":material/attach_file: Attach it"),
                                                     key=f"{key_prefix}_adjok_{_rid}"):
                        _dadj = E.upload_receipt(pid, _fa.name, _fa.getvalue(), _fa.type or "application/octet-stream")
                        ok, msg = E.adjuntar(_rid, _dadj, _fa.name)
                        (flash.exito if ok else flash.error)(msg)
                        st.rerun()

            # ── Recibo abierto: foto inline (imagen) o descarga (PDF) ──
            _sel = st.session_state.get(f"{key_prefix}_rcb")
            _ro = next((x for x in items if str(x.get("ID")) == str(_sel)), None) if _sel else None
            if _ro and str(_ro.get("DriveID", "")).strip():
                _arch = str(_ro.get("File", "recibo"))
                try:
                    from core import drive_store
                    _data = drive_store.download(str(_ro.get("DriveID", "")).strip())
                    if _arch.lower().endswith((".png", ".jpg", ".jpeg")):
                        st.image(_data, caption=_arch, width="stretch")
                    else:
                        st.info(t(":material/description: {a} — it is a PDF; download it to view it.")
                                .replace("{a}", _arch))
                    st.download_button(t(":material/download: Download receipt"), data=_data, file_name=_arch,
                                       key=f"{key_prefix}_dlrcb_{_sel}")
                except Exception:
                    st.caption(t("The receipt file could not be loaded."))


# ── Reporte del ADMIN: gastos de todos los proyectos del grupo ──
def render_pnl(grupo: str):
    """Resumen financiero del grupo: torre de control, no una lista de cifras (v317).

    Toma las dos mecanicas que ya funcionan en la app: la **rejilla fija de indicadores
    clickeables** del «Resumen del dia» de HOME (v196/v199) y la **fila de herramientas
    que se abren debajo** del Panel de planificacion (v287). Todo sale de lectores
    cacheados -> 0 lecturas nuevas de Sheets.

    ⚠️ v566 · LO PENDIENTE (por cobrar, vencido, por pagar, sin facturar, sin tarifa…) es
    un SALDO A HOY, no lo emitido en el periodo: con «This month», una factura de
    septiembre sin cobrar no salía como pendiente. El periodo manda en ingresos, costes,
    beneficio, la conciliación y los desgloses. Y un periodo SIN movimiento ya no deja la
    pantalla en blanco: lo pendiente sigue ahí (visto en el recorrido de Summary).
    """
    from core import finance as F
    from core import theme as T
    st.caption(t("What was actually invoiced minus the costs (payroll + purchases) = profit. "
                 "«Profitability» is the estimate from the profit set on each item; this is what "
                 "actually happened."))

    # ── Periodo ──────────────────────────────────────────────────
    _hoy = clock.today(grupo)
    # ⚠️ Los valores se comparan justo debajo → se traduce el display, no la opción.
    _PER = {"Este mes": "This month", "Trimestre": "Quarter",
            "Este año": "This year", "Todo": "All"}
    # v566 · «See All» (más abajo) pide el periodo así: se ASIGNA antes de instanciar
    # el selector (regla v111; trampa 31).
    _pp = st.session_state.pop("_pnl_per_pending", None)
    if _pp in _PER:
        st.session_state["cpxseg_pnl_per"] = _pp
    # ⚠️ v566 · `persist_state="session"`: al ir a Invoices y volver con «←», el periodo
    # volvía a «This month» — que suele estar vacío (visto en el recorrido de Summary).
    _per = st.radio(t("Period"), list(_PER), format_func=lambda o: t(_PER[o]),
                    horizontal=True, key="cpxseg_pnl_per", label_visibility="collapsed",
                    persist_state="session")
    _modo = {"Este mes": "mes", "Trimestre": "trimestre", "Este año": "anio"}.get(_per)
    if _per == "Este mes":
        _desde, _hasta = _hoy.replace(day=1), _hoy
    elif _per == "Trimestre":
        _desde = _hoy.replace(day=1, month=((_hoy.month - 1) // 3) * 3 + 1)
        _hasta = _hoy
    elif _per == "Este año":
        _desde, _hasta = _hoy.replace(day=1, month=1), _hoy
    else:
        _desde = _hasta = None

    d = F.pnl(grupo, _desde, _hasta)
    _dt = d if _desde is None else F.pnl(grupo)          # v566 · saldos a hoy
    _vacio = d["facturado"] == 0 and d["costo_total"] == 0
    if _vacio:
        st.info(t(":material/info: There are no invoices or costs (payroll/purchases) in this period.")
                if _desde else
                t(":material/info: No invoices or costs (payroll/purchases) have been recorded yet."))
        if _desde and st.button(t(":material/date_range: See All"), key="pnl_ver_todo",
                                type="tertiary"):
            st.session_state["_pnl_per_pending"] = "Todo"
            st.rerun()
    else:
        _pnl_kpis(grupo, d, _desde, _hasta, _modo, F, T)

    # ── Rejilla FIJA de pendientes, clickeables (patron del Resumen del dia) ──
    # ⚠️ Estructura fija (v196): siempre los mismos 8 y en el mismo orden, con su 0
    # incluido. Que aparezcan y desaparezcan segun el dia es lo que hacia ilegible
    # el resumen antes de v196.
    _cc = {}
    try:
        _cc = F.conciliacion_mo(grupo, _desde, _hasta) or {}
    except Exception:
        pass
    # v566 · los pendientes de personas (sin tarifa, cargado sin jornada) son de HOY: a
    # quien trabajó en septiembre sin tarifa hay que ponérsela igual aunque se mire octubre.
    _ccp = _cc
    if _desde is not None:
        try:
            _ccp = F.conciliacion_mo(grupo) or {}
        except Exception:
            _ccp = {}
    # v774 · GAS-19: las cuatro salen de la misma cuenta por obra; en UNA pasada se hace una vez (eran ~5 s por toque con un
    # año de datos)
    from core import pasada
    with pasada.una():
        try:
            _sf = F.sin_facturar_ids(grupo)
        except Exception:
            _sf = []
        try:
            # v669 · lo que el contrato tiene por delante y aún NO se ha ganado (H22): aparte, no como «trabajo hecho»
            _sfc = F.contrato_sin_ganar_ids(grupo)
        except Exception:
            _sfc = []
        try:
            _sfr = F.retenido_ids(grupo)                 # v773 · COB-04
        except Exception:
            _sfr = []
        try:
            # ⚠️ v579 · la obra que NO tiene ganancia (`a_costo`), la misma regla que
            # Profitability: por el % de mano de obra contaba también la de ganancia FIJA
            # (en producción, «No margin · 3 jobs» con una de ellas a $50 de ganancia)
            _sinmar = [(str(r["id"]), r["nombre"]) for r in F.group_profitability(grupo)["rows"]
                       if r.get("a_costo")]
        except Exception:
            _sinmar = []
    try:
        from core import expenses as _E
        _over = [(str(r["id"]), r["nombre"]) for r in _E.over_budget(grupo)]
    except Exception:
        _over = []

    def _n_obras(n):
        return t("1 project") if n == 1 else t("{n} projects").replace("{n}", str(n))

    def _ir_obra(pid, sec=None):
        """Abre la obra (en la sección `sec`) — el mismo camino que «See the full project»
        del Home (`_prjsel_pending`)."""
        st.session_state["_prjsel_pending"] = str(pid)
        if sec:
            st.session_state["_prj_sec_pending"] = sec
        _ir_a("proyectos", "📊 Proyectos")

    def _obras_botones(lista, pref, sec):
        for _pid, _nom in _primeras(lista, pref):
            if st.button(f":material/open_in_new: {_nom}", key=f"{pref}_{_pid}", type="tertiary"):
                _ir_obra(_pid, sec)

    def _primeras(lista, pref):
        """Las 8 primeras y, si hay más, el botón que las enseña (v779 · PRB-17: la cifra sumaba 12 obras y salían 8)."""
        _k = f"_pnl_todas_{pref}"
        if len(lista) > 8 and not st.session_state.get(_k):
            if st.button(t("Show all {n}", n=len(lista)), key=f"pnltodas_{pref}"):
                st.session_state[_k] = True
                st.rerun()
            return lista[:8]
        return lista

    def _det_venc():
        st.caption(t("{x} in invoices past their due date.").replace("{x}", T.dinero(_dt["vencido"])))

    def _det_cobrar():
        st.caption(t("{x} invoiced and not yet collected.").replace("{x}", T.dinero(_dt["por_cobrar"])))

    def _det_sinfac():
        # v566 · ACTIVO: cada obra abre SU factura ya preparada (el atajo de la cartera,
        # `_ir_a_facturar`). Antes «→ Ir a Facturas» dejaba en «No invoices yet».
        if not _sf:
            st.caption(t("Everything worked has been invoiced."))
        else:
            st.caption(t("Work done and not invoiced yet. Tap a project or a job to prepare its invoice:"))
            for _pid, _nom, _v in _primeras(_sf, "pnlfac"):
                if st.button(_rot_sinfac(_pid, _nom, _v, grupo), key=f"pnlfac_{_pid}", type="tertiary"):
                    _ir_a_facturar(_pid, grupo)
                    st.rerun()
            if any(P.es_trabajo(_p) for _p, _n, _v in _sf):
                # v727 · E1–E3: cuándo entra un trabajo aislado en esta lista
                st.caption(t("A standalone job counts once its crew marks it Done, at its price, minus what is "
                             "already invoiced. A job of a project counts inside its project."))
        if _sfr:                                     # v773 · COB-04: se pide liberándola, no con una factura
            st.caption(t("Retention the clients hold: {x}. It is released in the project (Costs → Progress claims), not "
                         "invoiced:", x=T.dinero(sum(v for _p, _n, v in _sfr), 0)))
            for _pid, _nom, _v in _primeras(_sfr, "pnlret"):
                if st.button(f":material/lock: {_nom} · {T.dinero_justo(_v)}", key=f"pnlret_{_pid}", type="tertiary"):
                    _ir_obra(_pid, "💰 Costos")
        # ⚠️ v669 · el contrato que queda por delante NO es trabajo hecho (ciclo 2, H22): se dice aparte, y
        # facturarlo es pedir un adelanto
        if _sfc:
            st.caption(t("Contract still ahead, not earned yet: {x} on {n} project(s) or job(s). Invoicing it now would be "
                         "in advance (a deposit):", x=T.dinero(sum(v for _p, _n, v in _sfc), 0), n=len(_sfc)))
            for _pid, _nom, _v in _primeras(_sfc, "pnlcon"):
                if st.button(f":material/schedule: {_nom_trabajo(_pid, _nom) if P.es_trabajo(_pid) else _nom} · "
                             f"{T.dinero_justo(_v)}", key=f"pnlcon_{_pid}", type="tertiary"):
                    _ir_a_facturar(_pid, grupo)
                    st.rerun()

    def _det_pagar():
        st.caption(t("{x} in payslips issued and not marked paid.").replace("{x}", T.dinero(_dt["por_pagar"])))

    def _det_sinnom():
        st.caption(t("Hours charged to a project or job with NO workday open: they are billed to the client "
                     "but do not enter any payslip, so they inflate the margin. Find them in "
                     "Hours and open the workday in Timeclock."))

    def _det_sintar():
        # v566 · cada persona abre SU ficha en Users (donde se pone la tarifa).
        _cl = _ccp.get("sin_tarifa_claves") or {}
        if _ccp.get("sin_tarifa"):
            st.caption(t("Their work counts as $0. Tap a person to set their rate:"))
            for _i, _nom in enumerate(_ccp.get("sin_tarifa") or []):
                if _cl.get(_nom):
                    if st.button(f":material/person: {_nom}", key=f"pnlrate_{_i}", type="tertiary"):
                        st.session_state["gp_fichasel"] = f"{_nom} ({_cl[_nom]})"
                        _ir_a("planificacion", "👷 Usuarios")
                else:
                    st.caption(f"· {_nom}")
        if _ccp.get("de_baja"):
            st.caption(t("With hours but NO account any more (no rate can be set for them): {x}")
                       .replace("{x}", ", ".join(_ccp.get("de_baja") or [])))

    def _det_sinmar():
        if not _sinmar:
            st.caption(t("Every project has its profit set."))
            return
        st.caption(t("No profit set: they would be invoiced at cost (estimated profit $0). "
                     "Tap a project to set it in its Costs:"))
        _obras_botones(_sinmar, "pnlmar", "💰 Costos")

    def _det_over():
        if not _over:
            st.caption(t("No active project is over budget."))
            return
        _obras_botones(_over, "pnlover", "💰 Costos")

    _nst = len(_ccp.get("sin_tarifa") or [])
    # slug, icono, etiqueta, valor, urgente, hay_algo, seccion, sub, detalle()
    _IND = [
        ("venc", ":material/warning:", t("Overdue"), T.dinero(_dt["vencido"], 0), True,
         _dt["vencido"] > 0, "finanzas", "🧾 Facturas", _det_venc),
        ("cobrar", ":material/receipt:", t("To collect"), T.dinero(_dt["por_cobrar"], 0), False,
         _dt["por_cobrar"] > 0, "finanzas", "🧾 Facturas", _det_cobrar),
        # v669 · lo GANADO y sin facturar (H22); el contrato por delante sale en su detalle
        ("sinfac", ":material/request_quote:", t("Earned, not invoiced"),
         T.dinero(sum(v for _p, _n, v in _sf), 0), bool(_sf), bool(_sf) or bool(_sfc) or bool(_sfr), "finanzas", "🧾 Facturas",
         _det_sinfac),
        ("pagar", ":material/payments:", t("To pay"), T.dinero(_dt["por_pagar"], 0), False,
         _dt["por_pagar"] > 0, "finanzas", "👥 Nóminas", _det_pagar),
        # v566 · se llamaba «Hours with no payslip» y mide otra cosa: horas CARGADAS a una
        # obra sin jornada abierta (la conciliación hablaba de $145 sin nómina y esto
        # decía $0). Y va a Hours, donde se ven — no a Payroll, donde no se arregla.
        ("sinnom", ":material/schedule:", t("Charged with no workday"),
         T.dinero(_ccp.get("cobrado_no_pagado", 0), 0), True,
         _ccp.get("cobrado_no_pagado", 0) >= 1, "finanzas", "⏱ Horas", _det_sinnom),
        # ⚠️ v325: el indicador cuenta SOLO a quien se le puede poner tarifa. Quien
        # ya no está dado de alta no es un pendiente accionable —no hay fila donde
        # ponerla— y sumarlo aquí mandaba a Usuarios a no hacer nada; se menciona
        # en el detalle, que es donde informa sin fingir que hay una tarea.
        ("sintar", ":material/person_off:", t("No rate"),
         t("1 person") if _nst == 1 else t("{n} people").replace("{n}", str(_nst)), False,
         bool(_ccp.get("sin_tarifa")), "planificacion", "👷 Usuarios", _det_sintar),
        ("sinmar", ":material/percent:", t("No margin"), _n_obras(len(_sinmar)), False,
         bool(_sinmar), "finanzas", "📈 Rentabilidad", _det_sinmar),
        ("over", ":material/trending_down:", t("Over budget"), _n_obras(len(_over)), True,
         bool(_over), "finanzas", "💰 Gastos", _det_over),
    ]
    st.markdown(t("**:material/notifications: Pending**"))
    # ⚠️ v566 · etiqueta ARRIBA y cifra DEBAJO (dos <p>): en una línea, el valor caía suelto
    # («Not / invoiced · $270», «Sobre ppto. / · 0»). Y 2 por fila si la rejilla mide menos
    # de 760 px (`@container`, como el Home en v561): a 846 px con el menú, «Reconciliation»
    # se partía en «Reconciliatio / n», y en un móvil eran 12 botones apilados. Medido en
    # producción con un estilo temporal: 228 px (846 con menú) y 181 px (390), sin cortes.
    _css = ["<style>",
            ".st-key-cpx_pnl_ind,.st-key-cpx_pnl_tools{container-type:inline-size}",
            "[class*='st-key-pnlind_'] button [data-testid='stMarkdownContainer']"
            "{white-space:normal!important;width:100%}",
            "[class*='st-key-pnlind_'] button [data-testid='stMarkdownContainer'] p"
            "{display:block!important;margin:0!important;text-align:center}",
            "[class*='st-key-pnlind_'] button p:first-child:not(:last-child)"
            "{font-size:12px!important;line-height:1.3!important}",
            "[class*='st-key-pnlind_'] button p:last-child:not(:first-child)"
            "{font-size:16px!important;font-weight:700!important;white-space:nowrap!important}",
            "@container (max-width:760px){"
            ".st-key-cpx_pnl_ind [data-testid='stHorizontalBlock'],"
            ".st-key-cpx_pnl_tools [data-testid='stHorizontalBlock']{flex-wrap:wrap!important}"
            ".st-key-cpx_pnl_ind [data-testid='stHorizontalBlock']>[data-testid='stColumn'],"
            ".st-key-cpx_pnl_tools [data-testid='stHorizontalBlock']>[data-testid='stColumn']"
            "{flex:1 1 calc(50% - 0.5rem)!important;min-width:calc(50% - 0.5rem)!important;"
            "width:calc(50% - 0.5rem)!important}}"]
    for _s, _i, _l, _v, _u, _hay, _sec, _sub, _fn in _IND:
        # ⚠️ v326: mismo caso que en el resumen del día — el reposo era 2.26:1.
        _bg, _fg = (("#fdecec", "#c0392b") if _u else ("#fff4e0", "#8a5600")) \
                   if _hay else ("#f4f6f9", T.GRIS_SUAVE)
        # ⚠️ v326: el `min-height:0` anulaba la altura mínima del kit y dejaba
        # estos botones en 32 px. Son los que llevan a resolver cada pendiente.
        _css.append(f".st-key-pnlind_{_s} button{{background:{_bg}!important;"
                    f"color:{_fg}!important;border-color:{_bg}!important;"
                    "min-height:38px!important;padding:4px 8px!important;}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)
    # 2 filas de 4 (v305: 3 filas era mas alto y una sola no cabe sin partir etiquetas)
    with st.container(key="cpx_pnl_ind"):
        for _fila in (_IND[:4], _IND[4:]):
            for _col, _x in zip(st.columns(4), _fila):
                if _col.button(f"{_x[1]} {_x[2]}\n\n{_x[3]}", key=f"pnlind_{_x[0]}",
                               width="stretch",
                               help=t("See the detail and go and sort it out")):
                    _cur0 = st.session_state.get("_pnl_ind")
                    st.session_state["_pnl_ind"] = None if _cur0 == _x[0] else _x[0]
                    st.rerun()
    _sel = st.session_state.get("_pnl_ind")
    _it = next((x for x in _IND if x[0] == _sel), None) if _sel else None
    if _it:
        st.markdown(f"**{_it[1]} {_it[2]} — {_it[3]}**")
        _it[8]()
        # v566 · «→ Go to Invoices», no «→ Ir a Facturas» (salía el ID interno, en español)
        from core import home_ui as _H
        _dsub = dict((_H._SUBSECCIONES.get(_it[6]) or ("", []))[1]).get(_it[7], _it[7])
        if st.button(t("→ Go to {x}").replace("{x}", t(_dsub)), key=f"pnlgo_{_it[0]}",
                     type="primary"):
            _ir_a(_it[6], _it[7])

    # ── Herramientas, se abren debajo (patron del Panel) ──────────
    # La composicion del costo entra aqui como una mas (el usuario la probo fija y
    # prefirio tenerla bajo demanda): asi la pantalla arranca en la rejilla y cada
    # grafico se pide cuando se quiere mirar.
    _TOOLS = [("conc", t(":material/compare_arrows: Reconciliation")),
              ("cli", t(":material/groups: By client")),
              ("comp", t(":material/pie_chart: Breakdown")),
              ("prj", t(":material/apartment: By project"))]
    _cur = st.session_state.get("_pnl_tool", "")
    with st.container(key="cpx_pnl_tools"):
        _tc = st.columns(len(_TOOLS))
        for _i2, (_k, _lbl) in enumerate(_TOOLS):
            if _tc[_i2].button(_lbl, key=f"pnltool_{_k}", width="stretch"):
                st.session_state["_pnl_tool"] = "" if _cur == _k else _k
                st.rerun()
    if _cur:
        with st.container(border=True, key="cpx_pnl_panel"):
            # ⚠️ v567 · abierta desde una TARJETA, la vista baja a ella UNA vez (el patrón de
            # la ficha del Panel, v553). v568 · con `_bajar_a`, la definición que comparte
            # con Gastos (una sola copia del script).
            _bajar_a("cpx_pnl_panel", "_pnl_tool_ir")
            if _cur == "conc":
                _pnl_conciliacion(_cc, T, periodo_completo=(_desde is None))
            elif _cur == "cli":
                # v782 · B20 (AP03 de Codex): «Income» va sin GST y este detalle con él
                st.markdown(t("**Invoiced by client**") + " " + t("— GST included; «Income» above is without it"))
                if d.get("por_cliente"):
                    st.markdown(_barras_html(d["por_cliente"], d["facturado"] or 1, T.AZUL),
                                unsafe_allow_html=True)
                else:
                    st.caption(t("No invoices in this period."))
            elif _cur == "comp":
                _comp = [(x, y) for x, y in ((t("Payroll"), d["costo_nomina"]),
                                             (t("Purchases / materials, ex tax") if d.get("compras_sin_gst")
                                              else t("Purchases / materials"), d["compras"]))
                         if y > 0]
                if len(_comp) > 1:
                    st.markdown(t("**Cost breakdown**"))
                    st.markdown(_torta_html(_comp, d["costo_total"]), unsafe_allow_html=True)
                elif _comp:
                    st.caption(t("All the cost in the period is **{x}** ({v}): there is nothing "
                                 "to split.").replace("{x}", _comp[0][0])
                               .replace("{v}", T.dinero(_comp[0][1], 0)))
                else:
                    st.caption(t("No costs in this period."))
                _cats = d.get("compras_por_categoria") or {}
                if len(_cats) > 1:       # v782 · B13 (AD12 de Codex): Expenses las separa y Summary no. También sin nóminas en el periodo
                    st.markdown(t("**Purchases by category**"))
                    st.markdown(_barras_html([(_etq(k), v) for k, v in sorted(_cats.items(), key=lambda x: -x[1])],
                                             d["compras"] or 1, "#BA7517"), unsafe_allow_html=True)
            else:
                _pnl_por_proyecto(grupo, T)


def _pnl_kpis(grupo, d, desde, hasta, modo, F, T):
    """Las 3 cifras del periodo, ACTIVAS (v566, «elementos activos»): Income lleva a
    Invoices, Costs abre su desglose y Profit el resultado por obra. Eran tarjetas HTML
    que solo se miraban.

    ⚠️ La comparación es con el MISMO tramo del periodo anterior (`periodo_comparable`), y
    su texto en inglés: decía «vs. periodo anterior».
    """
    try:
        _cmp = F.pnl_comparado(grupo, desde, hasta, modo)
        _v = _cmp.get("var") or {}
    except Exception:
        _cmp, _v = {}, {}
    # ⚠️ En un COSTO, subir es peor: se invierte el sentido de `mejor`.
    _vc = dict(_v.get("costo_total") or {})
    if _vc:
        _vc["mejor"] = not _vc.get("mejor")

    def _sub(var, pie):
        """(texto del pie, color o None)."""
        if var and var.get("en_dinero"):
            # v701 · H12 del ciclo 7: «▲ 13337%» sobre una base de ~$250 no dice nada: la diferencia en dinero
            _f = "▲" if var["dif"] > 0 else ("▼" if var["dif"] < 0 else "=")
            return (t("{f} {d} vs previous").replace("{f}", _f).replace("{d}", T.dinero(abs(var["dif"]), 0)),
                    T.VERDE if var.get("mejor") else T.ROJO)
        if var and var.get("pct") is not None:
            _f = "▲" if var["dif"] > 0 else ("▼" if var["dif"] < 0 else "=")
            return (t("{f} {p}% vs previous").replace("{f}", _f)
                    .replace("{p}", f"{abs(var['pct']):.0f}"),
                    T.VERDE if var.get("mejor") else T.ROJO)
        return pie, None

    _gcol = T.VERDE if d["ganancia"] >= 0 else T.ROJO
    # ⚠️ v663 · el ingreso es lo facturado SIN impuesto (el GST se le debe al ATO); antes salía
    # el total con GST y el beneficio quedaba inflado en ese 10 %.
    _K = [("ing", t("Income"), T.dinero(d.get("ingresos", d["facturado"]), 0),
           _sub(_v.get("ingresos"), t("invoiced, ex tax")), T.AZUL, None),
          # ⚠️ «What you pay», no «Costs» a secas: el P&L nombra la cifra por lo que es
          # (v313: «costo» eran tres cosas). «Costs (what you pay)» no cabe en la línea
          # única de la tarjeta-botón (se recorta con «…»).
          ("cos", t("What you pay"), T.dinero(d["costo_total"], 0),
           # v765 · D4: las compras van sin el GST, como en el exporte contable
           _sub(_vc or None, t("payroll + purchases ex tax") if d.get("compras_sin_gst")
                else t("payroll + purchases")), T.AZUL, None),
          ("gan", t("Profit"), T.dinero(d["ganancia"], 0),
           _sub(_v.get("ganancia"), t("income − costs")), _gcol, _gcol)]
    _css = ["<style>"]
    for _s, _l, _val, (_pie, _pc), _acc, _vcol in _K:
        _css.append(f".st-key-cpxkpi_pnl_{_s} button{{border-left-color:{_acc}!important}}")
        if _vcol:
            _css.append(f".st-key-cpxkpi_pnl_{_s} button p:nth-child(2):not(:last-child)"
                        f"{{color:{T.texto_seguro(_vcol)}!important}}")
        if _pc:
            _css.append(f".st-key-cpxkpi_pnl_{_s} button p:last-child:not(:first-child)"
                        f"{{color:{T.texto_seguro(_pc)}!important}}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)
    for _col, (_s, _l, _val, (_pie, _pc), _acc, _vcol) in zip(st.columns(3), _K):
        if _col.button(f"{_l}\n\n{_val}\n\n{_pie}", key=f"cpxkpi_pnl_{_s}", width="stretch"):
            if _s == "ing":
                _ir_a("finanzas", "🧾 Facturas")
            st.session_state["_pnl_tool"] = "comp" if _s == "cos" else "prj"
            # v567 · la herramienta se pinta debajo de la rejilla: desde la tarjeta quedaba
            # FUERA de la vista (y=1168 con 698 de alto) y el toque parecía no hacer nada.
            st.session_state["_pnl_tool_ir"] = True
            st.rerun()
    _nfac = len(d.get("por_cliente") or [])
    _ing = d.get("ingresos", d["facturado"])                          # v663: sin impuesto
    _mrg = (100 * d["ganancia"] / _ing) if _ing > 0 else None
    _pie = [t("{n} client(s) invoiced").replace("{n}", str(_nfac)) if _nfac
            else t("nothing invoiced")]
    if _mrg is not None:
        _pie.append(t("margin {m}%").replace("{m}", f"{_mrg:.0f}"))
    if d.get("impuesto", 0) > 0.005:
        # v663 · el GST cobrado, aparte: entra en caja pero no es ingreso del negocio
        _pie.append(t("tax collected {x} (owed to the tax office, not income)")
                    .replace("{x}", T.dinero(d["impuesto"], 0)))
    if d.get("compras_sin_gst") and d.get("compras_gst", 0) > 0.005:
        # v765 · D4: y el de las compras, igual que en el exporte (se recupera; no es un coste)
        _pie.append(t("purchases ex tax: {x} of tax in the receipts is left out, as in the accounting export",
                      x=T.dinero(d["compras_gst"], 0)))
    if _cmp.get("rango_previo"):
        _d0, _h0 = _cmp["rango_previo"]
        # v566 · con el AÑO: «21/03–31/12» era de 2025 y no se sabía
        _pie.append(t("compared with {a} → {b}").replace("{a}", _d0.strftime("%d/%m/%Y"))
                    .replace("{b}", _h0.strftime("%d/%m/%Y")))
    st.caption("  ·  ".join(_pie))


def _pnl_conciliacion(cc: dict, T, periodo_completo: bool = True):
    """El puente entre lo que se CARGA a las obras y lo que se PAGA (v313).

    ⚠️ `periodo_completo` (v324) es lo que decide si el residuo es una ALARMA o
    ruido esperable: los dos lados de la cadena se filtran por fechas DISTINTAS
    —las horas por el día trabajado, las nóminas por su `PeriodoHasta` (decisión
    de v309: el costo se devenga en el periodo que cierra)—, así que en una
    ventana corta la cadena NO puede cerrar. Con «Este mes» por defecto, eso
    sacaba un «$1,262.80 sin explicar» que no era ninguna descuadre.
    """
    if not cc:
        st.caption(t("The reconciliation could not be worked out."))
        return
    # ⚠️ v324: el signo va en la ETIQUETA (− / + / =), como en cualquier estado de
    # cuenta; el importe va en magnitud. Antes la fila restada llevaba el signo en
    # los dos sitios y se leía «− horas cobradas … $-358.80», que parece un error.
    # v566 · las etiquetas con `t()`.
    _fil = [(t("Charged to projects and jobs (hours booked × rate)"), cc["cargado"], ""),
            (t("− hours billed that you did NOT pay (charged with no workday)"),
             cc["cobrado_no_pagado"], "#c0392b"),
            (t("+ hours paid that you did NOT charge (travel, waiting)"),
             cc["pagado_no_cargado"], "#c77700")]
    # ⚠️ v425: DESGLOSE de la fila de arriba, no un sumando nuevo — lo interno ya está
    # dentro de «pagadas y no cargadas», y añadirlo como fila propia descuadraría la
    # cadena. Va pegado a lo que desglosa y solo si hay algo: hasta ahora ese renglón
    # era un residuo anónimo donde cabía igual un traslado que una jornada de almacén.
    if cc.get("interno", 0.0) > 0:
        _fil.append((t("· of which, overhead work (office, store)"),
                     cc["interno"], "sub"))
    _fil += [(t("= base pay you should be paying"), cc["base_teorica"], "bold"),
             (t("Base pay actually entered in payslips"), cc["base_nomina"], "")]
    # ⚠️ v430: este SÍ es un sumando (a diferencia del desglose de arriba). Vacaciones
    # y bajas pagadas no son horas fichadas, así que no están en la base ni pueden
    # estarlo —la base es lo que se contrasta contra la jornada—, pero salen de caja.
    if cc.get("ausencias", 0.0) > 0:
        _fil.append((t("+ paid absences (holiday, sick leave)"),
                     cc["ausencias"], "#c77700"))
    # ⚠️ v766 · Codex ADL04: un bono o una dieta en la colilla también es coste (como en el P&L); sin ellos el «real
    # cost» de aquí no era el de la tarjeta del P&L. Con signo: un ajuste puede restar.
    if abs(cc.get("otros_devengos", 0.0)) >= 0.005:
        _fil.append((t("+ other earnings in payslips (bonuses, allowances)"),
                     cc["otros_devengos"], "#c77700"))
    _fil += [(t("+ statutory contributions (super)"), cc["aportes"], "#c77700"),
             (t("= real cost of labour"), cc["costo_real"], "bold")]
    _h = ['<table style="width:100%;border-collapse:collapse;font-size:13px">']
    for _lb, _v, _st in _fil:
        _b = "font-weight:700;border-top:1px solid #e6e9ef;" if _st == "bold" else ""
        # el desglose va sangrado y en gris, para que no se lea como un sumando
        if _st == "sub":
            _b = "padding-left:18px;color:#5b6472;font-size:12px;"
        _c = f"color:{_st};" if _st.startswith("#") else ""
        _h.append(f'<tr><td style="padding:4px 0;{_b}">{T._esc(_lb)}</td>'
                  f'<td style="padding:4px 0;text-align:right;{_b}{_c}">'
                  f'{T._esc(T.dinero(_v))}</td></tr>')
    _h.append("</table>")
    st.markdown("".join(_h), unsafe_allow_html=True)
    if abs(cc["sin_explicar"]) >= 1:
        if periodo_completo:
            st.warning(t(":material/warning: **{x} unexplained** between what you should be "
                         "paying and what is in the payslips: work not yet paid, or payslips "
                         "edited by hand.").replace("{x}", T.dinero(abs(cc['sin_explicar']))))
        else:
            st.info(t(":material/info: With a narrow period the chain **cannot balance by "
                      "construction**: hours count by the day worked and payslips by the "
                      "period they close, so they fall in different months. The {x} of "
                      "difference is not a discrepancy — to reconcile properly, look at the "
                      "**All** period.").replace("{x}", T.dinero(abs(cc['sin_explicar']))))
    st.caption(t("Your margin has to cover the statutory contributions and the hours you pay for without being able to charge them to any project or job."))


def _pnl_por_proyecto(grupo: str, T):
    """Cada obra: facturado vs lo que costo.

    ⚠️ ACUMULADO, ignora el selector de periodo — es justo lo que un P&L por mes
    natural no puede responder: la factura y sus costos caen en meses distintos.
    v566 · la obra FIJADA y el resultado y el margen delante (quedaban fuera de la vista a
    846 px), cabeceras con etiqueta (salían «Facturado»/«Resultado»/«Margen %»: una
    `NumberColumn` sin etiqueta pisa la traducción), y tocar una fila abre esa obra.
    """
    from core import finance as F
    try:
        rows = F.resultado_por_proyecto(grupo)
    except Exception as e:
        st.caption(t("It could not be worked out: {e}").replace("{e}", str(e)))
        return
    if not rows:
        st.caption(t("No project or job has any invoicing or cost yet."))
        return
    st.caption(t(":material/info: **From start to finish of each project and job**, with no period filter: it is what a monthly summary cannot tell you, because the invoice and its costs fall in different months."))
    # ⚠️ La selección de una fila sobrevive en el widget: al volver, la tabla la traería
    # marcada y volvería a saltar. Otra generación de clave tras usarla (trampa 31).
    _gen = st.session_state.get("_pnl_prj_gen", 0)
    # ⚠️ «dollar» y no «$%,.0f»: el formato printf pone el signo DENTRO («$-270»).
    # ⚠️ v567 · el margen va como TEXTO alineado a la derecha: una obra sin facturar no tiene
    # margen y la tabla pintaba «None» (medido en una mini-app 1.64: `None` y `NaN` salen
    # los dos «None»; «—» a la derecha se lee como una cifra más).
    _ev = st.dataframe(pd.DataFrame([{
        # v727 · un trabajo aislado, con su ID y «job» (el de una obra va dentro de la fila de ella)
        "Proyecto": (f"{r['nombre']} ({r['id']} · " + t("job") + ")") if r.get("trabajo") else r["nombre"],
        "Resultado": r["resultado"],
        "Margen %": (f"{r['margen']:.1f}%" if r["margen"] is not None else "—"),
        "Facturado": r["facturado"],
        "Labour": r["mo"],
        "Purchases": r["compras"],
    } for r in rows]), hide_index=True, width="stretch", on_select="rerun",
        # ⚠️ v567 · «single-cell»: con «single-row» la fila solo se elegía con su casilla y
        # tocar la celda solo la enmarcaba (visto en producción). Con celda, un toque en
        # cualquier sitio de la fila la abre (medido en una mini-app 1.64: `cells=[(0, col)]`).
        selection_mode="single-cell", key=edicion.de_filas(f"pnl_prj_tbl_{_gen}", [r["id"] for r in rows]),
        column_config=tabla.cfg(None, {
            "Proyecto":  st.column_config.TextColumn(t("Project"), pinned=True),
            "Resultado": st.column_config.NumberColumn(t("Result"), format="dollar"),
            "Margen %":  st.column_config.TextColumn(t("Margin %"), alignment="right"),
            "Facturado": st.column_config.NumberColumn(t("Invoiced"), format="dollar"),
            "Labour":    st.column_config.NumberColumn(t("Labour"), format="dollar"),
            "Purchases": st.column_config.NumberColumn(t("Purchases"), format="dollar"),
        }))
    _sel = getattr(_ev, "selection", None)
    _filas = [c[0] for c in (getattr(_sel, "cells", None) or [])]         or list(getattr(_sel, "rows", None) or [])
    if _filas and 0 <= _filas[0] < len(rows):
        st.session_state["_pnl_prj_gen"] = _gen + 1
        if rows[_filas[0]].get("trabajo"):
            # v727 · un trabajo se abre en SU ficha (Projects → Jobs), donde está su dinero
            st.session_state["_job_open"] = str(rows[_filas[0]]["id"])
            _ir_a("proyectos", "🧰 Trabajos")
        st.session_state["_prjsel_pending"] = str(rows[_filas[0]]["id"])
        st.session_state["_prj_sec_pending"] = "💰 Costos"
        _ir_a("proyectos", "📊 Proyectos")
    st.caption(t("Tap a project to open it in its Costs, or a job to open its record."))
    if any(r.get("trabajo") for r in rows):
        st.caption(t("A project's row includes the hours and purchases of its jobs; a standalone job has its own row."))
    _t = sum(r["resultado"] for r in rows)
    st.markdown(t("Cumulative result across projects and jobs: **{x}**").replace("{x}", T.dinero(_t, 0)))
    st.caption(t("Cost = what is CHARGED to the project or job (hours charged × rate + purchases). Statutory contributions and unallocated hours do not belong to any one project or job: the margin covers them (see Reconciliation)."))


def render_group_profitability(grupo: str):
    """Rentabilidad del grupo: lo estimado CONTRA lo realmente facturado (v321).

    v579 · probada acción por acción: «sin ganancia» es la obra que no tiene NINGUNA (salía
    la de ganancia fija), el margen es sobre el ingreso (el del Resumen), se dice quién se
    cobra a costo en una obra con ganancia por hora, cabeceras en inglés y con céntimos, y
    todo ACTIVO: las cifras ordenan o abren lo pendiente, los avisos y la tabla abren la obra.

    ⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta «Finanzas · Rentabilidad».
    """
    from collections import Counter
    from core import finance as F
    from core import invoices as INV
    from core import theme as T
    st.caption(t("What each project cost (hours charged × rate + materials) against what you would "
                 "charge: the agreed price if it came from a quote, or cost + the profit set on "
                 "each item — per hour for each person, plus any fixed profit. You can also see "
                 "how much of that estimate is already invoiced."))
    # v701 · H11 del ciclo 7: la ganancia de una obra con precio pactado ya no es «precio − lo gastado hasta hoy»
    st.caption(t("For a project with an agreed price that is not finished, the profit is worked out on what it will "
                 "cost at completion (the quoted cost until {x}% progress), not on what it has cost so far.",
                 x=AVANCE_MIN_PROYECCION))
    data = F.group_profitability(grupo)
    if not data["rows"] and not data.get("trabajos"):
        st.info(t(":material/info: No projects with recorded cost yet (hours or purchases)."))
        # v579 · con salida: el costo sale de las horas fichadas y las compras de cada obra
        if st.button(t(":material/folder: Go to Projects"), key="rent_ir_proy"):
            _ir_a("proyectos", "📊 Proyectos")
        return

    # Lo REALMENTE facturado por obra (1 lectura cacheada). «Por facturar» se calcula
    # como `ingreso estimado − facturado`, que es EXACTAMENTE lo que hace
    # `invoices.pendiente_de_facturar` (misma fórmula de ingreso) sin llamarla N veces.
    try:
        _fac = INV.facturado_por_proyecto(grupo)
    except Exception:
        _fac = {}
    rows = []
    for r in data["rows"]:
        f = P._num(_fac.get(str(r["id"]), 0))
        rows.append({**r, "facturado": round(f, 2),
                     "por_facturar": round(max(0.0, r["ingreso"] - f), 2)})

    _tot = data["totales"]
    _t_fac = round(sum(r["facturado"] for r in rows), 2)
    _t_pdt = round(sum(r["por_facturar"] for r in rows), 2)
    _rep = Counter(r["nombre"] for r in rows)

    def _rot(r):
        """El nombre; con el ID detrás si otra obra se llama igual (el ID es la identidad). v669 · y marcada si está
        cancelada (su ingreso es lo facturado: ya no se le factura más) o archivada (ciclo 2: no se distinguían)."""
        _n = f"{r['nombre']} ({r['id']})" if _rep[r["nombre"]] > 1 else r["nombre"]
        _e = str(r.get("estado", ""))
        if _e in ("Cancelled", "Archived"):
            _n += " · " + _etq(_e)
        return _n

    # ⚠️ v313: sin ganancia definida el "ingreso estimado" es IGUAL al costo, así que la
    # ganancia sale 0 y la pantalla parece rota. No lo está: es que nadie ha dicho cuánto
    # quiere ganar. v579 · cada obra, un botón a sus Costs (donde se pone); y la regla es
    # el MODELO (`a_costo`), no el % de mano de obra, que vale 0 con una ganancia fija.
    _m0 = [r for r in rows if r.get("a_costo")]
    if _m0:
        st.warning(t(":material/percent: **{n} project(s) with no profit set**, so their estimated "
                     "revenue is exactly their cost and the profit comes out at $0. Set it on "
                     "each project, per hour or as a fixed amount — tap a project to open its Costs:",
                     n=len(_m0)))
        _botones_obras([(r["id"], _rot(r)) for r in _m0], "rentmar", "💰 Costos")
    # v579 · con ganancia por hora, quien tiene horas y no la suya se factura a COSTO
    _parc = [r for r in rows if r.get("a_costo_personas")]
    if _parc:
        try:
            from core import auth as _A
            _nom = {str(u.get("User", "")): str(u.get("Name") or u.get("User", ""))
                    for u in _A.list_users(grupo=grupo)}
        except Exception:
            _nom = {}
        st.warning(t(":material/warning: **Hours invoiced at cost**: on these projects some people "
                     "have no profit per hour, so their hours are charged at cost. Tap a project to "
                     "set it in its Costs:"))
        _botones_obras([(r["id"], _rot(r) + " · "
                         + ", ".join(_nom.get(u, u) for u in r["a_costo_personas"]))
                        for r in _parc], "rentpar", "💰 Costos")

    # ── Las cifras, ACTIVAS (v579; eran HTML): ordenan la tabla, o abren lo pendiente ──
    _mrg = (100.0 * _tot["ganancia"] / _tot["ingreso"]) if _tot["ingreso"] > 0 else None
    _npdt = sum(1 for r in rows if r["por_facturar"] > 0)
    _K = [("cost", t("Cost charged"), T.dinero(_tot["costo"], 0), t("hours × rate + materials"),
           "costo"),
          ("ing", t("Estimated revenue"), T.dinero(_tot["ingreso"], 0), t("what you would charge"),
           "ingreso"),
          ("gan", t("Estimated profit"), T.dinero(_tot["ganancia"], 0),
           t("{p}% of revenue", p=f"{_mrg:.1f}") if _mrg is not None else t("no revenue yet"),
           "ganancia"),
          ("fac", t("Already invoiced"), T.dinero(_t_fac, 0), t("invoices issued"), "facturado"),
          ("pdt", t("To invoice"), T.dinero(_t_pdt, 0), t("{n} project(s) pending", n=_npdt), "pdt")]
    _css = []
    if _tot["ganancia"] != 0:
        _cg = T.ROJO if _tot["ganancia"] < 0 else T.VERDE
        _css.append(f".st-key-cpxkpi_rent_gan button{{border-left-color:{_cg}!important}}"
                    f".st-key-cpxkpi_rent_gan button p:nth-child(2):not(:last-child)"
                    f"{{color:{_cg}!important}}")
    if _t_pdt > 0:
        _css.append(f".st-key-cpxkpi_rent_pdt button{{border-left-color:{T.AMBAR}!important}}"
                    f".st-key-cpxkpi_rent_pdt button p:nth-child(2):not(:last-child)"
                    f"{{color:{T.AMBAR_TXT}!important}}")
    if _css:
        st.markdown("<style>" + "".join(_css) + "</style>", unsafe_allow_html=True)
    # una fila que parte sola: 3 por fila, 2 en estrecho (v578)
    st.markdown(T.por_fila("cpx_rent_kpis", 3), unsafe_allow_html=True)
    with st.container(key="cpx_rent_kpis"):
        for _col, (_s, _l, _v, _pie, _ir) in zip(st.columns(len(_K)), _K):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_rent_{_s}", width="stretch"):
                if _ir == "pdt":
                    # un segundo toque lo cierra
                    _abre = st.session_state.get("_rent_vista") != "pdt"
                    st.session_state["_rent_vista"] = "pdt" if _abre else None
                    st.session_state["_rent_bajar_pdt"] = _abre
                else:
                    st.session_state["_rent_orden"] = _ir
                    st.session_state["_rent_bajar_tabla"] = True
                st.rerun()
    st.caption(t("«Cost charged» = hours charged × rate + materials; it does NOT include statutory contributions or unallocated hours — the margin covers those (Summary → Reconciliation)."))

    # ── Lo que falta por facturar: cada obra prepara SU factura (como el Resumen) ──
    if st.session_state.get("_rent_vista") == "pdt":
        with st.container(key="cpx_rent_pdt", border=True):
            _bajar_a("cpx_rent_pdt", "_rent_bajar_pdt")
            _pend = sorted([r for r in rows if r["por_facturar"] > 0], key=lambda x: -x["por_facturar"])
            if not _pend:
                st.caption(t("Everything estimated has been invoiced."))
            else:
                st.caption(t("Estimated and not invoiced yet. Tap a project to prepare its invoice:"))
                # v743 · se cortaba en 12 sin manera de abrir el resto (la familia de A8): «Show all (n)»
                _pv = _pend if st.session_state.get("_rent_pdt_todas") else _pend[:12]
                for r in _pv:
                    if st.button(f":material/receipt: {_rot(r)} · {T.dinero_justo(r['por_facturar'])}",
                                 key=f"rentfac_{r['id']}", type="tertiary"):
                        _ir_a_facturar(r["id"], grupo)
                        st.rerun()
                if len(_pend) > len(_pv) and st.button(t("Show all ({n})", n=len(_pend)), key="rentfac_todas"):
                    st.session_state["_rent_pdt_todas"] = True
                    st.rerun()

    # ── La tabla, de SOLO LECTURA (v455: la ganancia se pone en la obra, no aquí) ──
    # v579 · un toque abre la obra en Costs; cabeceras en inglés (una `NumberColumn` sin
    # etiqueta las dejaba en español), céntimos con el signo delante («dollar»), el
    # proyecto fijado y con su ID si el nombre se repite.
    _con = [r for r in rows if r["costo"] > 0 or r["facturado"] > 0]
    _sin = [r for r in rows if not (r["costo"] > 0 or r["facturado"] > 0)]
    _campo = st.session_state.get("_rent_orden")
    if _campo not in ("costo", "ingreso", "ganancia", "facturado"):
        _campo = "ganancia"
    _orden = sorted(_con, key=lambda x: (-(x.get(_campo) or 0), -x["costo"]))
    _ord_rot = {"costo": t("Cost charged"), "ingreso": t("Estimated revenue"),
                "ganancia": t("Estimated profit"), "facturado": t("Already invoiced")}[_campo]
    if _orden:
        with st.container(key="cpx_rent_tabla"):
            _bajar_a("cpx_rent_tabla", "_rent_bajar_tabla")
            _gen = st.session_state.get("_rent_tbl_gen", 0)
            _ev = st.dataframe(pd.DataFrame([{
                "Proyecto":   _rot(r),
                "Cost":       r["costo"],
                # v701 · H11 del ciclo 7: la ganancia de una cotizada sin terminar sale contra ESTE costo
                "AtEnd":      r.get("costo_estimado", r["costo"]),
                "Revenue":    r["ingreso"],
                "Profit":     r["ganancia"],
                # texto a la derecha: sin ingreso no hay margen («None» en 1.64, v567)
                "Margin":     (f"{r['margen_ing']:.1f}%" if r.get("margen_ing") is not None else "—"),
                "Invoiced":   r["facturado"],
                "To invoice": r["por_facturar"],
            } for r in _orden]), width="stretch", hide_index=True, on_select="rerun",
                selection_mode="single-cell", key=edicion.de_filas(f"rent_tbl_{_gen}", [r["id"] for r in _orden]),
                column_config=tabla.cfg(None, {
                    "Proyecto":   st.column_config.TextColumn(t("Project"), pinned=True),
                    "Cost":       st.column_config.NumberColumn(t("Cost"), format="dollar"),
                    "AtEnd":      st.column_config.NumberColumn(
                        t("Cost at completion"), format="dollar",
                        help=t("What the project will cost when finished: labour at the current rate, purchases as "
                               "bought and ordered (at least what the quote has for materials). Until {x}% progress, "
                               "the quoted cost. Est. profit = Est. revenue − this.", x=AVANCE_MIN_PROYECCION)),
                    "Revenue":    st.column_config.NumberColumn(t("Est. revenue"), format="dollar"),
                    "Profit":     st.column_config.NumberColumn(t("Est. profit"), format="dollar"),
                    "Margin":     tabla.derecha(t("Margin %")),
                    "Invoiced":   st.column_config.NumberColumn(t("Invoiced"), format="dollar"),
                    "To invoice": st.column_config.NumberColumn(t("To invoice"), format="dollar"),
                }))
            st.caption(t("Sorted by «{c}», highest first.", c=_ord_rot) + " "
                       + t("Tap a project to open it in its Costs, where its profit is set. Margin % = "
                           "estimated profit ÷ estimated revenue, as in Summary."))
        _s = getattr(_ev, "selection", None)
        _fs = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
        if _fs and 0 <= _fs[0] < len(_orden):
            # ⚠️ otra generación de clave: soltar la selección no llega al navegador (trampa
            # 31) y al volver la tabla reabriría la misma obra
            st.session_state["_rent_tbl_gen"] = _gen + 1
            st.session_state["_prjsel_pending"] = str(_orden[_fs[0]]["id"])
            st.session_state["_prj_sec_pending"] = "💰 Costos"
            _ir_a("proyectos", "📊 Proyectos")

    if _sin:
        with st.expander(t(":material/visibility_off: {n} project(s) with no movement (no cost and "
                           "no invoicing)", n=len(_sin)), key="exp_rent_sin"):
            st.caption(t("They add nothing to profitability yet. Tap one to open it:"))
            _botones_obras([(r["id"], _rot(r)) for r in _sin], "rentsin", None)

    _rent_trabajos(data, grupo)


def _rent_trabajos(data: dict, grupo: str) -> None:
    """v727 · Profitability: los TRABAJOS AISLADOS aparte (T5), su precio contra su costo —la regla de una obra con
    precio pactado— y las tres cifras: ganancia de las obras, de los trabajos y el total (maqueta E1–E3, 06/12).

    Los de una obra no salen: su costo ya está en la fila de su obra. Cada fila abre el trabajo, donde se pone el
    precio o se factura. Un trabajo sin precio no suma ganancia: «set its price».
    """
    from core import theme as T
    from core import jobs as J
    from core import jobs_ui as JU
    # un archivado sin nada (cancelado antes, sin coste ni ingreso) no se pinta; uno que suma —hecho, cerrado y con
    # precio— sí: la lista enseña todo lo que suman las cifras de abajo
    trab = [x for x in (data.get("trabajos") or [])
            if x.get("estado") != J.ARCHIVADO or x["costo"] > 0 or x["ingreso"] > 0]
    if not trab:
        return
    tt, tot, tg = data["totales_trabajos"], data["totales"], data["total_grupo"]
    with st.container(key="cpx_rent_trab"):
        _bajar_a("cpx_rent_trab", "_rent_bajar_trab")
        T.section(t("Standalone jobs"), t("price against cost, like a project with an agreed price"))
        _ord = st.session_state.get("_rent_trab_orden") or "costo"
        try:
            _jobs = {str(j.get("ID", "")): j for j in J.list_jobs(grupo, incluir_archivados=True)}
        except Exception as _e:
            logger.warning("_rent_trabajos: %s", _e)
            _jobs = {}
        for x in sorted(trab, key=lambda r: (-(r.get(_ord) or 0), str(r["id"]))):
            _j = _jobs.get(str(x["id"])) or {"Type": x.get("tipo", ""), "Status": x.get("estado", "")}
            a, b, c, d, e, f = st.columns([3.2, 1.3, 1.1, 1.1, 1.3, 0.9], vertical_alignment="center")
            a.markdown(f"{JU._chip_tipo(_j)} **{_esc_html(x['id'])}** · {_esc_html(x['nombre'])}",
                       unsafe_allow_html=True)
            b.markdown(T.chip(JU._etq_estado(x.get("estado", "")),
                              JU._EST_COLOR.get(x.get("estado", ""), T.GRIS_TXT)), unsafe_allow_html=True)
            c.markdown(t("price {x}", x=T.dinero(x["ingreso"], 0)) if not x["sin_precio"]
                       else ":orange[" + t("no price") + "]")
            d.markdown(t("cost {x}", x=T.dinero(x["costo"], 0)))
            e.markdown(("**" + t("profit {x}", x=T.dinero(x["ganancia"], 0)) + "**") if not x["sin_precio"]
                       else ":orange[" + t("set its price") + "]")
            if f.button(t("Open"), key=f"rent_job_{x['id']}", width="stretch"):
                st.session_state["_job_open"] = str(x["id"])
                _ir_a("proyectos", "🧰 Trabajos")
        if tt.get("n_sin_precio"):
            st.caption(t("{n} job(s) with no price add nothing to the profit until you set it (open the job).",
                         n=tt["n_sin_precio"]))
        _k = JU._cifras("rentj", [
            ("obras", t("Projects' profit"), T.dinero(tot["ganancia"], 0),
             t("each one includes the cost of its jobs"), T.AZUL),
            ("jobs", t("Jobs' profit"), T.dinero(tt["ganancia"], 0),
             t("{n} job(s) with a price", n=tt["n_precio"]), T.ROJO if tt["ganancia"] < 0 else T.VERDE),
            ("tot", t("Total"), T.dinero(tg["ganancia"], 0), t("projects + standalone jobs"),
             T.ROJO if tg["ganancia"] < 0 else T.VERDE)])
        if _k == "obras":
            st.session_state["_rent_orden"] = "ganancia"
            st.session_state["_rent_bajar_tabla"] = True
            st.rerun()
        elif _k == "jobs":
            st.session_state["_rent_trab_orden"] = "ganancia"
            st.session_state["_rent_bajar_trab"] = True
            st.rerun()
        elif _k == "tot":
            st.session_state["_rent_tot_ver"] = not st.session_state.get("_rent_tot_ver")
            st.rerun()
        if st.session_state.get("_rent_tot_ver"):
            st.caption(t("Total = projects {o} + standalone jobs {j}: cost {c}, estimated revenue {i}, estimated "
                         "profit {g}.", o=T.dinero(tot["ganancia"], 0), j=T.dinero(tt["ganancia"], 0),
                         c=T.dinero(tg["costo"], 0), i=T.dinero(tg["ingreso"], 0), g=T.dinero(tg["ganancia"], 0)))


def _partir_gasto(ge: dict) -> dict:
    """Separa el gasto del grupo en OBRA y ESTRUCTURA (v425).

    ⚠️ `group_expenses` incluye las localizaciones internas desde v422, y con razón:
    su gasto es costo REAL del grupo, y excluirlo repetiría el fallo de v310 con los
    archivados (KPI a $0 mientras la torta mostraba $1.500). Pero el KPI de esa
    pantalla se llama **«Costo cargado a obras»**, así que meterle la oficina lo haría
    MENTIR — el mismo problema que v422 resolvió en las horas. Se parten las dos
    cifras: la de obra conserva su significado y la de estructura se nombra.

    ⚠️ Las compras HUÉRFANAS (sin proyecto, o de uno borrado) se quedan del lado de
    obra: no se sabe de quién son, y moverlas a estructura sería afirmar algo que
    nadie sabe. Por eso `compras_obra` se calcula RESTANDO las internas al total del
    grupo, en vez de sumando las de obra — así se conserva la invariante de v310
    (`compras_grupo == Σ compras por proyecto + huérfanas`) y ninguna compra se pierde.

    Invariante que el guardián comprueba: `total_obra + total_int` es exactamente el
    costo del grupo de antes de v425, así que sin localizaciones NADA se mueve.

    Es una función APARTE, y no aritmética suelta dentro de la vista, para que el
    guardián pueda ejercitar la de verdad en vez de reproducirla (el error de v412).
    """
    filas = ge.get("proyectos") or []
    internas = [f for f in filas if f.get("interno")]
    obras = [f for f in filas if not f.get("interno")]
    mo_int = round(sum(f.get("mano_obra", 0) for f in internas), 2)
    cmp_int = round(sum(f.get("compras", 0) for f in internas), 2)
    # v727 · + la mano de obra de los trabajos de cada obra (va en su fila como `trabajos_mo`; sus compras ya están
    # en `compras_grupo`, que suma por la columna Group)
    mo_obra = round(sum(f.get("mano_obra", 0) + f.get("trabajos_mo", 0) for f in obras), 2)
    cmp_grupo = ge.get("compras_grupo", sum(f.get("compras", 0) for f in filas))
    cmp_obra = round(cmp_grupo - cmp_int, 2)
    return {
        "obras": obras, "internas": internas,
        "mo_obra": mo_obra, "compras_obra": cmp_obra,
        "total_obra": round(mo_obra + cmp_obra, 2),
        "mo_int": mo_int, "compras_int": cmp_int,
        "total_int": round(mo_int + cmp_int, 2),
        "huerfanos": ge.get("huerfanos", {"n": 0, "total": 0.0}),
    }


def _bajar_a(clave: str, marca: str, bloque: str = "nearest"):
    """La vista baja UNA vez al bloque con clave `clave`, si alguien lo pidió poniendo
    `marca` en la sesión (v567 en el Resumen; v568 una sola definición para él y Gastos).

    ⚠️ Una vez por petición (`pop`): en cada pasada devolvería la vista aquí tras
    cualquier clic. `nearest` no mueve nada si ya se ve. Espera a que la pasada TERMINE
    (`data-test-script-state`) para medir con la altura final (el patrón de v553). El
    recuadro del script, fuera del flujo para no dejar hueco.

    ⚠️ Se llama DENTRO de `with st.container(key=clave)`, y ese bloque ENVUELVE lo que se
    quiere ver: vacío y delante (Accounting, v584), la vista se para en él y lo que se abre
    queda debajo del borde. Lo vigila verif_v585 en toda la app.

    v590 · `bloque="start"` para ir al COMIENZO de una sección larga (las cifras de los
    resultados del Survey): con `nearest`, una sección más alta que la vista se quedaba con
    su final abajo y su título fuera de la pantalla. El bloque envuelve el TÍTULO.

    ⚠️ v626 · El margen de arriba es el de `stHeader`: mide 60 px, va encima de la página y es
    transparente. Sin él, lo que se quería ver quedaba DEBAJO (medido en producción a 375 px:
    las cifras de Belting a 0 px, con «Fork» encima de «HGP»).
    """
    if not st.session_state.pop(marca, False):
        return
    # v603 · esta pasada BAJA a un sitio pedido: la shell no la sube arriba (`_subir_arriba`)
    st.session_state["_bajada_pedida"] = True
    bloque = bloque if bloque in ("nearest", "start", "center") else "nearest"
    # ⚠️ v600 · cada petición lleva su NÚMERO en el script: con el mismo texto, dos peticiones en
    # pasadas SEGUIDAS (una fila de los informes de Inventory y después una categoría) dejaban
    # el mismo recuadro con el mismo contenido, Streamlit no lo recargaba y la segunda no bajaba
    # (medido en producción: la tabla se quedó 164 px por encima de la vista).
    _n = st.session_state.get("_bajar_n", 0) + 1
    st.session_state["_bajar_n"] = _n
    with st.container(key=f"ir_{clave}"):
        st.markdown("<style>.st-key-ir_" + clave + ",[data-testid=\"stLayoutWrapper\"]:has(> "
                    ".st-key-ir_" + clave + "){position:absolute!important;width:1px;"
                    "height:1px;overflow:hidden;opacity:0;pointer-events:none;}"
                    "</style>", unsafe_allow_html=True)
        incrustar.script(
            "<script>/*" + str(_n) + "*/(function(){try{var D=window.parent.document,n=0;"
            "function ir(){var c=D.querySelector('.st-key-" + clave + "'),"
            "a=D.querySelector('[data-testid=\"stApp\"]'),"
            "s=a?a.getAttribute('data-test-script-state'):'notRunning';"
            "if(c&&s!=='running'){c.style.scrollMarginTop='68px';"
            "c.scrollIntoView({behavior:'smooth',"
            "block:'" + bloque + "'});return;}"
            "if(++n<40)setTimeout(ir,100);}setTimeout(ir,150);}catch(e){}})();"
            "</script>")


def _subir_arriba(solo_si_aviso_oculto=False):
    """v603 · La página vuelve ARRIBA del todo al acabar la pasada (la llama la shell).

    ⚠️ Streamlit CONSERVA el desplazamiento al cambiar de vista: medido en producción, la
    ficha nueva tras «Create client» se abría ~190 px abajo (el «Client created.» y «Back to
    clients» fuera de la vista), en el móvil un toque en la tabla abría la ficha 917 px abajo
    y tocar «Inventory» en el menú dejaba Inventory donde estaba la lista. Con
    `solo_si_aviso_oculto`, solo si el aviso nuevo de `flash` (`.st-key-cpx_flash`) quedó por
    ENCIMA de la vista: «1 project linked.» salía a -488 px al vincular desde el final de la
    ficha. Recuadro y espera, como `_bajar_a`; el número, para que cada petición corra.
    """
    _n = st.session_state.get("_bajar_n", 0) + 1
    st.session_state["_bajar_n"] = _n
    _solo = "1" if solo_si_aviso_oculto else "0"
    with st.container(key="cpx_arriba"):
        st.markdown("<style>.st-key-cpx_arriba,[data-testid=\"stLayoutWrapper\"]:has(> "
                    ".st-key-cpx_arriba){position:absolute!important;width:1px;"
                    "height:1px;overflow:hidden;opacity:0;pointer-events:none;}"
                    "</style>", unsafe_allow_html=True)
        incrustar.script(
            "<script>/*" + str(_n) + "*/(function(){try{var D=window.parent.document,n=0,"
            "SOLO=" + _solo + ";function ir(){var a=D.querySelector('[data-testid=\"stApp\"]'),"
            "s=a?a.getAttribute('data-test-script-state'):'notRunning';"
            "if(s==='running'){if(++n<40)setTimeout(ir,100);return;}"
            "var m=D.querySelector('[data-testid=\"stMain\"]');"
            "if(SOLO){var f=D.querySelector('.st-key-" + flash.BLOQUE + "');if(!f)return;"
            "var t=m?m.getBoundingClientRect().top:0;if(f.getBoundingClientRect().top>=t-1)return;}"
            "if(m){m.scrollTo({top:0,behavior:SOLO?'smooth':'auto'});}"
            "else{window.parent.scrollTo(0,0);}}setTimeout(ir,150);}catch(e){}})();"
            "</script>")


def _botones_obras(items, pref: str, sec: str = "💰 Costos"):
    """Un botón por obra que la abre en `sec` (v568, «elementos activos»): los avisos de
    Gastos nombraban las obras como texto. `items` = [(id, etiqueta)]; hasta 8."""
    # v743 · se cortaba en 8 sin manera de abrir el resto (la familia de A8): «Show all (n)»
    _tk = f"_bo_todas_{pref}"
    for _i, (_pid, _lbl) in enumerate(items if st.session_state.get(_tk) else items[:8]):
        if st.button(f":material/open_in_new: {_lbl}", key=f"{pref}_{_i}_{_pid}", type="tertiary"):
            if P.es_trabajo(_pid):
                # v727 · un trabajo (JOB-####) se abre en su ficha: la cartera de obras no lo tiene
                st.session_state["_job_open"] = str(_pid)
                _ir_a("proyectos", "🧰 Trabajos")
            st.session_state["_prjsel_pending"] = str(_pid)
            if sec:
                st.session_state["_prj_sec_pending"] = sec
            _ir_a("proyectos", "📊 Proyectos")
    if len(items) > 8 and not st.session_state.get(_tk) and st.button(
            t("Show all ({n})", n=len(items)), key=f"{pref}_todas", type="tertiary"):
        st.session_state[_tk] = True
        st.rerun()


def _tabla_abre_obra(ev, filas, clave_gen: str, sec: str):
    """Tocar una CELDA de la tabla abre esa obra en `sec` (v568, como By project en v567).
    ⚠️ La selección sobrevive en el widget: otra generación de clave tras usarla."""
    _s = getattr(ev, "selection", None)
    _f = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    if _f and 0 <= _f[0] < len(filas):
        st.session_state[clave_gen] = st.session_state.get(clave_gen, 0) + 1
        if P.es_trabajo(filas[_f[0]].get("id", "")):
            st.session_state["_job_open"] = str(filas[_f[0]].get("id", ""))       # v727 · su ficha
            _ir_a("proyectos", "🧰 Trabajos")
        st.session_state["_prjsel_pending"] = str(filas[_f[0]].get("id", ""))
        st.session_state["_prj_sec_pending"] = sec
        _ir_a("proyectos", "📊 Proyectos")


def render_group_expenses(grupo: str):
    """💰 Gastos del grupo (v568, probada acción por acción).

    ⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta «Finanzas · X» encima.
    """
    from core import expenses as E
    from core import theme as T          # v309: `T.dinero` escapa el `$` (LaTeX)
    if not E.is_configured():
        st.warning(t("Costs need Google Sheets configured."))
        return
    # ⚠️ v568 · ACCIÓN DIFERIDA (trampa 37): asignar una compra sin obra escribe en la
    # hoja; el botón solo apunta y relanza, y se hace aquí, antes de pintar nada.
    _pend = st.session_state.pop("_ge_asignar", None)
    if _pend:
        _ok, _msg = E.asignar_proyecto(_pend[0], _pend[1], grupo)
        (flash.exito if _ok else flash.error)(_msg)
        # ⚠️ v570 · y RELANZA: la shell pinta los avisos ANTES de la sección, y sin esto
        # el aviso salía en el clic siguiente (en producción, en v568, «no se llegó a leer»).
        st.rerun()
    ge = E.group_expenses(grupo)
    filas = ge["proyectos"]
    if not filas:
        # v586 · «Llenar, no encoger»: con la empresa vacía la pantalla se quedaba en una
        # línea, sin decir por dónde seguir (visto en producción el 19/10, tras borrar las
        # obras de prueba). Los costes se apuntan a una obra: el botón lleva a crearla.
        st.info(t("There are no projects in this company yet. Costs are recorded against a "
                  "project: create one first."))
        if st.button(t(":material/add_circle: New project"), key="ge_vacio_nueva",
                     type="primary"):
            _ir_a("proyectos", "📊 Proyectos")
        # v779 · PRB-17: borrada la única obra, sus compras quedaban sin obra y esta pantalla no lo decía
        _sueltas = [c for c in ge.get("compras_grupo") or []]
        if _sueltas:
            st.warning(t(":material/receipt_long: {n} purchase(s) point to no project ({x}). Create the project they belong to and assign "
                         "them here.", n=len(_sueltas), x=T.dinero(sum(P._num(c.get("Amount")) for c in _sueltas))))
        return

    # ⚠️ v310: UNA sola definición de gasto del grupo. `filas` ya incluye los
    # proyectos archivados, y `compras_grupo` son TODAS las compras del grupo
    # (incluidas las huérfanas), así que el KPI y la torta por fin dicen lo mismo.
    _p = _partir_gasto(ge)
    _int_filas, filas = _p["internas"], _p["obras"]
    _mo_int, _cmp_int, tot_int = _p["mo_int"], _p["compras_int"], _p["total_int"]
    _mo, tot = _p["mo_obra"], _p["total_obra"]
    _huer = _p["huerfanos"]
    tot_pres = sum(f["presupuesto"] for f in filas)
    con_pres = [f for f in filas if f["presupuesto"] > 0]
    # v727 · un trabajo AISLADO no tiene presupuesto: va en su bloque («Standalone jobs»), no en «sin presupuesto»
    _trab_ais = [f for f in filas if f.get("trabajo")]
    sin_pres = [f for f in filas if f["presupuesto"] <= 0 and not f.get("trabajo")]
    _hay_trab = any(f.get("trabajos") for f in filas)
    n_over   = sum(1 for f in filas if f["over"])
    n_over_p = sum(1 for f in filas if f["over_proj"] and not f["over"])
    # v766 · Codex ASL02: «% used» es lo gastado por las obras CON presupuesto sobre su presupuesto. Con `tot` (que
    # lleva las compras sin obra y las obras sin presupuesto) 300 $ sin destino pasaban una obra de 800/1,000 del 80 al
    # 110 %, con el aviso de debajo diciendo que esas compras «no cuentan en ningún presupuesto»
    tot_con_pres = round(sum(f["total"] for f in con_pres), 2)
    pct_grupo = (100.0 * tot_con_pres / tot_pres) if tot_pres > 0 else None
    # ⚠️ v568 · la PREVISIÓN solo de las obras que la tienen (necesita avance). Antes se
    # sumaba el coste de HOY de las que no la tienen: con las dos obras al 0 %, «Projected
    # at completion $270» para $87,000 de presupuesto (visto en el recorrido de Expenses).
    # v727 · un trabajo aislado no tiene previsión de obra (ni avance): ni suma ni cuenta como «sin previsión»
    _con_prev = [f for f in filas if f["proyectado"] is not None and not f.get("trabajo")]
    _sin_prev = [f for f in filas if f["proyectado"] is None and f["total"] > 0 and not f.get("trabajo")]
    tot_proj = round(sum(f["proyectado"] for f in _con_prev), 2)
    _pres_prev = sum(f["presupuesto"] for f in _con_prev)
    _comp_tot = round(sum(f.get("comprometido", 0.0) for f in filas), 2)

    def _pct_txt(p):
        # v568 · un decimal bajo el 10 % (0,3 % salía «0%»)
        return "—" if p is None else (f"{p:.1f}%" if p < 10 else f"{p:.0f}%")

    # ── Tarjetas, ACTIVAS (v568) ──
    # slug, etiqueta, valor, pie, color del acento (o None)
    _rojo = "#c0392b"
    _K = [("cost", t("Cost charged to projects and jobs"), T.dinero(tot, 0), t("labour + purchases"), None),
          ("pres", t("Budget"), T.dinero(tot_pres, 0) if tot_pres else "—",
           t("{n} project(s) with a budget").replace("{n}", str(len(con_pres))), None),
          ("pct", t("% used"), _pct_txt(pct_grupo), t("of the budget"),
           _rojo if (pct_grupo or 0) > 100 else None),
          ("prev", t("Forecast"), T.dinero(tot_proj, 0) if _con_prev else "—",
           (t("{n} project(s) with no forecast yet").replace("{n}", str(len(_sin_prev)))
            if _sin_prev else t("cost at completion")) if _con_prev else t("no progress yet"),
           _rojo if (_pres_prev and tot_proj > _pres_prev) else None),
          # ⚠️ el identificador NO es una palabra que también se traduzca (verif_v436):
          # «over» coincidía con la etiqueta `t("over")` del estado de la tabla.
          ("sobrep", t("Over budget"), str(n_over),
           t("1 project") if n_over == 1 else t("{n} projects").replace("{n}", str(n_over)),
           _rojo if n_over else None)]
    # v343: lo COMPROMETIDO (pedido y sin recibir) solo si hay algo pedido.
    if _comp_tot:
        _K.insert(1, ("comp", t("Committed"), T.dinero(_comp_tot, 0),
                      t("ordered, not received yet"), T.AMBAR))
    # v425: la estructura, con su nombre. Solo si existe: sin localizaciones la
    # pantalla queda EXACTAMENTE como estaba.
    if tot_int > 0:
        _K.append(("int", t("Overhead spend"), T.dinero(tot_int, 0), t("office and store"), None))
    # ⚠️ v568 · filas FIJAS de 4 columnas (la última conserva el hueco de las vacías: con
    # flex, «Over budget» se quedaba sola a 650 px, medido a 714) y 2 por fila bajo 700 px
    # (`@container`), ocultando las vacías. Medido en una mini-app con la función real:
    # con 7 tarjetas en una fila de 1014 px salían de 122 px y se cortaba hasta la cifra.
    _css = ["<style>.st-key-cpx_ge_kpis{container-type:inline-size}",
            "@container (max-width:700px){.st-key-cpx_ge_kpis [data-testid='stHorizontalBlock']"
            "{flex-wrap:wrap!important}.st-key-cpx_ge_kpis [data-testid='stHorizontalBlock']"
            ">[data-testid='stColumn']{flex:0 1 calc(50% - 0.5rem)!important;"
            "min-width:calc(50% - 0.5rem)!important;width:calc(50% - 0.5rem)!important}"
            ".st-key-cpx_ge_kpis [data-testid='stColumn']:not(:has([data-testid='stButton']))"
            "{display:none!important}}"]
    for _s, _l, _v, _pie, _acc in _K:
        if _acc:
            _css.append(f".st-key-cpxkpi_ge_{_s} button{{border-left-color:{_acc}!important}}"
                        f".st-key-cpxkpi_ge_{_s} button p:nth-child(2):not(:last-child)"
                        f"{{color:{T.texto_seguro(_acc)}!important}}")
    _css.append("</style>")
    st.markdown("".join(_css), unsafe_allow_html=True)
    _sel = st.session_state.get("_ge_kpi")
    with st.container(key="cpx_ge_kpis"):
        for _col, (_s, _l, _v, _pie, _acc) in [
                (c, k) for _i0 in range(0, len(_K), 4)
                for c, k in zip(st.columns(4), _K[_i0:_i0 + 4])]:
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_ge_{_s}", width="stretch"):
                if _s == "int":
                    _ir_a("proyectos", "🏢 Localizaciones")
                if _s in ("sobrep", "comp"):
                    st.session_state["_ge_kpi"] = None if _sel == _s else _s
                else:
                    # Cost, Budget, % used y Forecast están en la tabla: la vista baja a ella
                    st.session_state["_ge_ir_tabla"] = True
                st.rerun()
    if _sel == "sobrep":
        _ov = [(f["id"], f["nombre"]) for f in filas if f["over"]]
        st.caption(t("Projects already over budget — tap one to open its Costs:") if _ov
                   else t("No project is over budget."))
        _botones_obras(_ov, "geover")
    elif _sel == "comp":
        _cm = [(f["id"], f"{f['nombre']} · {T.dinero(f.get('comprometido', 0.0), 0)}")
               for f in sorted(filas, key=lambda x: -x.get("comprometido", 0.0))
               if f.get("comprometido", 0.0) > 0]
        st.caption(t("Material ordered and not received yet, by project — tap one to see its orders:"))
        _botones_obras(_cm, "gecomp")
    if tot_int > 0:
        st.caption(t(":material/business: **{x}** of overhead ({m} of labour + {c} of purchases) "
                     "across {n} location(s). **It is not charged to any project or job and does not count "
                     "towards % used**, but it is a company cost and does count in the P&L.")
                   .replace("{x}", T.dinero(tot_int, 0)).replace("{m}", T.dinero(_mo_int, 0))
                   .replace("{c}", T.dinero(_cmp_int, 0)).replace("{n}", str(len(_int_filas))))

    # Dinero registrado que no cuelga de ningún proyecto: se DICE, no se descarta.
    # ⚠️ v568 · y se puede ARREGLAR: el aviso decía «assign them from the receipt» y no
    # había forma (ni de verlas). Se listan y cada una se asigna a su obra.
    if _huer["n"]:
        st.warning(t(":material/help: **{x} across {n} purchase(s) with no project or job** (or from a "
                     "deleted one). They count towards the company cost, but not towards any "
                     "budget — assign each one to its project or job below.")
                   .replace("{x}", T.dinero(_huer["total"], 0)).replace("{n}", str(_huer["n"])))
        try:
            _orf = E.huerfanos(grupo)
        except Exception:
            _orf = []
        with st.expander(t("Purchases with no project or job ({n})").replace("{n}", str(len(_orf))),
                         icon=":material/help:", key="exp_ge_huerf"):
            _opc = P.list_projects(grupo=grupo, incluir_archivados=True, incluir_internos=True)
            _et = P.etiqueta_proyectos(_opc)
            _ids = [str(x.get("ID", "")) for x in _opc]
            # v727 · y los TRABAJOS, detrás de las obras y marcados; el de una obra dice cuál (cuenta en ella)
            try:
                from core import jobs as _J
                for _j in _J.list_jobs(grupo, incluir_archivados=True):
                    _jid, _par = str(_j.get("ID", "")), str(_j.get("ParentID", "")).strip()
                    _ids.append(_jid)
                    _et[_jid] = (f"{_jid} · {_j.get('Name', '')} · "
                                 + (t("job of {p}", p=_par) if _par else t("job")))
            except Exception as _e:
                logger.warning("render_group_expenses: trabajos para asignar: %s", _e)
            # v743 · se cortaba en 30 sin manera de asignar el resto (la familia de A8): «Show all (n)»
            for r in (_orf if st.session_state.get("_ge_huerf_todas") else _orf[:30]):
                _gid = str(r.get("ID", ""))
                c1, c2, c3 = st.columns([3, 3, 1])
                c1.markdown(f"**{T.dinero(r.get('Amount'))}** · {_fmt_fecha(r.get('Date'))}  \n"
                            f"{r.get('Supplier') or '—'} · {r.get('Category') or '—'}"
                            + (f" · {r.get('Description')}" if r.get("Description") else ""))
                _dest = c2.selectbox(t("Project or job"), [""] + _ids, key=f"ge_huerf_sel_{_gid}",
                                     format_func=lambda i: _et.get(i, i) if i else t("— choose the project or job —"),
                                     label_visibility="collapsed")
                if c3.button(t("Assign"), key=f"ge_huerf_asg_{_gid}", disabled=not _dest):
                    st.session_state["_ge_asignar"] = (_gid, _dest)
                    st.rerun()
            if len(_orf) > 30 and not st.session_state.get("_ge_huerf_todas") and st.button(
                    t("Show all ({n})", n=len(_orf)), key="ge_huerf_todas"):
                st.session_state["_ge_huerf_todas"] = True
                st.rerun()
    if n_over:
        st.error(t(":material/block: **{n} project(s) already over budget:**").replace("{n}", str(n_over)))
        _botones_obras([(f["id"], f["nombre"]) for f in filas if f["over"]], "geerr")
    if n_over_p:
        st.warning(t(":material/warning: **{n} more will go over at the current rate** (still within budget today):")
                   .replace("{n}", str(n_over_p)))
        _botones_obras([(f["id"], f["nombre"]) for f in filas if f["over_proj"] and not f["over"]], "gerisk")
    # ⚠️ v343: dentro de presupuesto HOY, pero con lo ya pedido se pasa seguro. Antes
    # esto solo se sabía cuando llegaba la factura, o sea cuando ya no se podía hacer nada.
    _oc = [(f["id"], f["nombre"]) for f in filas if f.get("over_comp")]
    if _oc:
        st.warning(t(":material/shopping_cart: **{n} will go over with the material already "
                     "ordered** (not received yet):").replace("{n}", str(len(_oc))))
        _botones_obras(_oc, "geoc")
    # Órdenes que debían haber llegado: obra parada esperando material.
    try:
        from core import orders as _O
        _atr = _O.atrasadas(grupo)
    except Exception:
        _atr = []
    if _atr:
        st.warning(t(":material/local_shipping: **{n} purchase order(s) that did not arrive on "
                     "the promised date:**").replace("{n}", str(len(_atr))))
        _botones_obras([(o.get("ProjectID", ""), f"{o.get('Supplier', '') or '—'} · "
                         + t("{d} d late").replace("{d}", str(o["dias"]))) for o in _atr], "geatr")

    # ── Gasto por rubro (mano de obra + cada categoría de compra) ─────────
    # ⚠️ v310: se quitó el bloque de barras «Compras por categoría»: eran los mismos
    # números que la torta. ⚠️ v425: la torta es el gasto de TODO el grupo; la mano de
    # obra se parte en obra y estructura para que siga sumando el grupo entero.
    _catg = ge["por_categoria"]
    _rubros = [(t("Labour (projects and jobs)") if _mo_int > 0 else t("Labour"), _mo)]
    if _mo_int > 0:
        _rubros.append((t("Labour (overhead)"), _mo_int))
    _rubros += sorted(_catg.items(), key=lambda x: -x[1])
    _rubros = [(k, v) for k, v in _rubros if v and v > 0]
    if _rubros:
        st.markdown(t("**Spend by category**"))
        st.markdown(_torta_html(_rubros, sum(v for _, v in _rubros)),
                    unsafe_allow_html=True)
        if tot_int > 0:
            st.caption(t("Overhead included: this chart is the **company's** spend, not only what is charged to projects and jobs."))

    # ── Proyectos CON presupuesto: tocar una celda abre la obra en Costs (v568) ──
    if con_pres:
        st.markdown(t("**Projects with a budget**"))

        def _estado(f):
            if f["over"]:
                return "🔴 " + t("over")
            if f.get("over_comp"):
                return "🟠 " + t("ordered")
            return ("🟡 " + t("at risk")) if f["over_proj"] else ("🟢 " + t("ok"))

        _gen = st.session_state.get("_ge_tbl_gen", 0)
        with st.container(key="cpx_ge_tabla"):
            _bajar_a("cpx_ge_tabla", "_ge_ir_tabla")
            # ⚠️ v568 · el estado CON cabecera y en inglés (salía sin título y «sobre /
            # pedido / riesgo» mientras el pie decía «over / ordered / at risk»), el dinero
            # con $ y miles (salía «42000»), y la previsión como texto a la derecha: una obra
            # sin avance no tiene, y `None` se pinta «None» (medido en v567).
            _gev = st.dataframe(pd.DataFrame([{
                "Proyecto": f["nombre"],
                "Status": _estado(f),
                "Costo": f["total"],
                # v343: la columna solo aparece si el grupo tiene algo pedido
                **({"Comprometido": f.get("comprometido", 0.0)} if _comp_tot else {}),
                "Presupuesto": f["presupuesto"],
                "% used": round(100.0 * f["total"] / f["presupuesto"], 1),
                "Forecast": (T.dinero_html(f["proyectado"], 0) if f["proyectado"] is not None
                             else "—"),
                "Avance %": _pct_tabla(f["avance"]),        # v731 · la columna pinta «%.0f%%»: nunca «0» con algo hecho
            } for f in con_pres]), hide_index=True, width="stretch", on_select="rerun",
                selection_mode="single-cell", key=edicion.de_filas(f"ge_tbl_{_gen}", [f["id"] for f in con_pres]),
                column_config=tabla.cfg(None, {
                    "Proyecto":     st.column_config.TextColumn(t("Project"), pinned=True),
                    "Status":       st.column_config.TextColumn(t("Status")),
                    "Costo":        st.column_config.NumberColumn(t("Cost"), format="$%,.2f"),
                    "Comprometido": st.column_config.NumberColumn(t("Committed"), format="$%,.2f"),
                    "Presupuesto":  st.column_config.NumberColumn(t("Budget"), format="$%,.0f"),
                    "% used":       st.column_config.NumberColumn(t("% used"), format="%.1f%%"),
                    "Forecast":     st.column_config.TextColumn(t("Forecast"), alignment="right"),
                    "Avance %":     st.column_config.NumberColumn(t("Progress %"), format="%.0f%%"),
                }))
            _tabla_abre_obra(_gev, con_pres, "_ge_tbl_gen", "💰 Costos")
        # v766 · D5: una obra por debajo del 10 % (y sin pasarse) no tiene cifra de cierre, como en su ficha
        if any(f.get("prematuro") for f in con_pres):
            st.caption(t(":material/schedule: «—» in Forecast with some progress: under {m}% progress the cost at "
                         "completion is not projected yet, as on the project's Costs (unless it is already over "
                         "budget).", m=E.AVANCE_MIN_PROYECCION))
        st.caption(t(":material/touch_app: Tap a project to open it in its Costs. **Forecast** = cost "
                     "at completion at the current rate (it needs some progress). 🔴 over = "
                     "already over budget · 🟠 ordered = will go over with the material already "
                     "ordered · 🟡 at risk = will go over at the current rate · 🟢 ok = within "
                     "budget."))

    # ── Proyectos SIN presupuesto: tocar una celda abre la obra en Data (v568) ──
    if sin_pres:
        st.markdown(t("**Projects with no budget set**"))
        _gen2 = st.session_state.get("_ge_sin_gen", 0)
        _ev2 = st.dataframe(pd.DataFrame([{
            "Proyecto": f["nombre"], "Purchases": f["compras"],
            "Labour": f["mano_obra"],
            **({"Jobs": f.get("trabajos", 0.0)} if _hay_trab else {}),       # v727 · sus trabajos
            "Total cost": f["total"],
        } for f in sin_pres]), hide_index=True, width="stretch", on_select="rerun",
            selection_mode="single-cell", key=edicion.de_filas(f"ge_sin_{_gen2}", [f["id"] for f in sin_pres]),
            column_config=tabla.cfg(None, {
                "Proyecto":   st.column_config.TextColumn(t("Project"), pinned=True),
                "Purchases":  st.column_config.NumberColumn(t("Purchases"), format="$%,.2f"),
                "Labour":     st.column_config.NumberColumn(t("Labour"), format="$%,.2f"),
                "Jobs":       st.column_config.NumberColumn(t("Jobs"), format="$%,.2f",
                                                            help=t("What its jobs cost (deliveries, scaffolding…).")),
                "Total cost": st.column_config.NumberColumn(t("Total cost"), format="$%,.2f"),
            }))
        _tabla_abre_obra(_ev2, sin_pres, "_ge_sin_gen", "✏️ Datos")
        st.caption(t("{n} project(s) with no budget: there is nothing to compare their spend "
                     "against. Tap a project to set it in its Data.").replace("{n}", str(len(sin_pres))))

    # ── v727 · Los trabajos AISLADOS: su gasto, con su fila (T5: «en Finance el aislado aparte») ──
    if _trab_ais:
        st.markdown(t("**Standalone jobs**"))
        st.caption(t("Deliveries, cages… sold as a service: what each one cost. Their price and profit are in "
                     "Profitability."))
        for f in sorted(_trab_ais, key=lambda x: -x["total"]):
            _jid = str(f["id"])
            c1, c2, c3, c4 = st.columns([3.4, 1.4, 1.4, 1], vertical_alignment="center")
            c1.markdown(f":material/handyman: **{_jid}** · {maps.literal_md(f['nombre'])}")
            c2.markdown(t("purchases {x}", x=T.dinero(f["compras"], 0)) + "  \n"
                        + t("labour {x}", x=T.dinero(f["mano_obra"], 0)))
            c3.markdown("**" + T.dinero(f["total"], 0) + "**")
            if c4.button(t("Open"), key=f"ge_job_{_jid}", width="stretch"):
                st.session_state["_job_open"] = _jid
                _ir_a("proyectos", "🧰 Trabajos")

    # ── Export para contabilidad (v568 · cabeceras y nombre en inglés) ──
    _csv = pd.DataFrame([{
        "Project": f["nombre"] + (f" ({f['id']} · job)" if f.get("trabajo") else ""),
        "Purchases": f["compras"], "Labour": f["mano_obra"],
        "Jobs": f.get("trabajos", 0.0),                                  # v727
        "Total cost": f["total"], "Budget": f["presupuesto"],
        "% used": f["pct"], "Progress %": f["avance"], "Forecast": f["proyectado"],
    } for f in filas])
    st.download_button(t(":material/download: Export CSV (accounting)"),
                       data=csv_seguro.tabla(_csv).to_csv(index=False).encode("utf-8"),   # v654
                       file_name=f"expenses_{grupo}.csv", mime="text/csv", key="ge_csv")


# ── Reporte del ADMIN: horas de TODOS los usuarios del grupo ──
def _gh_abrir_obra(pid: str, internos: set):
    """Abre la obra (o la localización) de un tramo de horas (v577). Una localización no
    vive en la cartera: va a su sección, con `_loc_open` (el mismo camino que `&l=`)."""
    if pid in internos:
        st.session_state["_loc_open"] = pid
        _ir_a("proyectos", "🏢 Localizaciones")
    elif P.es_trabajo(pid):
        st.session_state["_job_open"] = pid            # v727 · un trabajo, a su ficha (su dinero y sus horas)
        _ir_a("proyectos", "🧰 Trabajos")
    else:
        st.session_state["_prjsel_pending"] = pid
        _ir_a("proyectos", "📊 Proyectos")


def olvidadas_section(grupo: str):
    """Las entradas ABIERTAS de un día anterior, con «Close it» (v774 · HOR-07).

    Solo podía cerrarla su dueño: quien se iba de la empresa (o perdía el móvil) con la suya abierta sumaba 24 h al día a la
    obra —481,9 h y $24,095 a los 20 días—, la nómina lo dejaba fuera y a la oficina le decía «close it in Timeclock», donde
    cada uno solo ve lo suyo."""
    from datetime import datetime as _dt
    try:
        _l = timeclock.olvidadas_grupo(grupo)
    except Exception as e:
        logger.warning("olvidadas_section: %s", e)
        return
    if not _l:
        return
    _por = {}
    for x in _l:
        _por.setdefault((x["cuenta"], x["nombre"]), []).append(x)
    with st.container(border=True, key="cpx_gh_olvidadas"):
        st.error(t(":material/error: **{n} person(s) with an entry still open from another day** — it adds hours day and night "
                   "to the project cost, and payroll leaves them out. If they can't close it in Timeclock, close it here:",
                   n=len(_por)))
        _abierta = st.session_state.get("_gh_olv")
        for (_u, _nom), xs in _por.items():
            _id = f"{_u}|{_nom}|{xs[0]['entrada']}"
            i = edicion.clave(_id)
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{maps.literal_md(_nom)}** · " + " · ".join(
                (t("workday") if x["tipo"] == timeclock.TIPO_GENERAL else maps.literal_md(x["proyecto"] or "—"))
                + f" {_fecha_hora(x['entrada'])} → … **{x['horas']:.2f} h**" for x in xs))
            if c2.button(t(":material/build: Close it"), key=f"gh_olv_{i}", width="stretch"):
                st.session_state["_gh_olv"] = None if _abierta == _id else _id
                st.rerun()
            if _abierta != _id:
                continue
            _ci = max(_dt.strptime(x["entrada"], timeclock.FMT) for x in xs)
            _sug = _ci + timedelta(hours=8)
            f1, f2 = st.columns(2)
            _dia = f1.date_input(t("Real end — day"), value=_sug.date(), min_value=_ci.date(), max_value=clock.today(grupo),
                                 key=f"gh_olvd_{i}", format="DD/MM/YYYY")
            _hora = f2.time_input(t("Real end — time"), value=_sug.time().replace(second=0, microsecond=0), key=f"gh_olvt_{i}")
            _mot = st.text_input(t("Why"), key=f"gh_olvm_{i}", placeholder=t("Left the company; the supervisor confirms 15:30"))
            if st.button(t(":material/check: Close it at that time"), key=f"gh_olvok_{i}", type="primary"):
                from core import correcciones
                ok, msg = correcciones.cerrar_olvidada_oficina(
                    grupo, _u, _nom, _dt.combine(_dia, _hora), str((st.session_state.get("auth") or {}).get("usuario", "")), _mot)
                (flash.exito if ok else flash.error)(msg)
                if ok:
                    st.session_state.pop("_gh_olv", None)
                st.rerun()


def jornadas_largas_section(grupo: str):
    """Las JORNADAS cerradas de más de 16 h (o que cruzan dos medianoches), con «Fix it» (v671, H27 del ciclo 2).

    Ciclo 2: campo000 tenía cerradas jornadas de 71.95 h, 50.08 h y 23.96 h —olvidos cerrados tarde, de antes de
    v621— que contaban noches y fin de semana como trabajados: 188 h en 30 días y $10,385 de coste en una obra, y
    nada lo señalaba. «Fix it» pone la salida REAL a la jornada y a sus entradas de obra, y deja las correcciones
    apuntadas y aprobadas por quien lo hizo (`correcciones.recortar_jornada_oficina`)."""
    from datetime import datetime as _dt
    try:
        _lg = timeclock.jornadas_largas(grupo)
    except Exception as e:
        logger.warning("jornadas_largas_section: %s", e)
        return
    if not _lg:
        return

    _fdh = _fecha_hora                    # «2026-10-23 06:23:27» → «23/10/2026 06:23»
    with st.container(border=True, key="cpx_gh_largas"):
        st.error(t(":material/error: **{n} closed workday(s) of more than {h} h** — a clock-out forgotten and closed "
                   "late, so nights or weekends count as work: they inflate the project and job costs, and payroll leaves those "
                   "people out until they are fixed. Put the real end:", n=len(_lg), h=f"{timeclock.JORNADA_MAX_H:g}"))
        _abierta = st.session_state.get("_gh_fix")
        # v743 · se cortaba en 10 sin manera de arreglar el resto (la familia de A8): «Show all (n)»
        for j in (_lg if st.session_state.get("_gh_largas_todas") else _lg[:10]):
            _id = f"{j['cuenta'] or j['usuario']}|{j['entrada']}"
            i = edicion.clave(_id)                # v771 · la hora puesta es de ESTA jornada: arreglada una, la siguiente la heredaba
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{maps.literal_md(j['nombre'])}** · {_fdh(j['entrada'])} → {_fdh(j['salida'])} · "
                        f"**{j['horas']:.2f} h**")
            if c2.button(t(":material/build: Fix it"), key=f"gh_fix_{i}", width="stretch"):
                st.session_state["_gh_fix"] = None if _abierta == _id else _id
                st.rerun()
            if _abierta != _id:
                continue
            _ci = _dt.strptime(j["entrada"], timeclock.FMT)
            _sug = _ci + timedelta(hours=8)
            f1, f2 = st.columns(2)
            _dia = f1.date_input(t("Real end — day"), value=_sug.date(), min_value=_ci.date(),
                                 max_value=_dt.strptime(j["salida"], timeclock.FMT).date(),
                                 key=f"gh_fixd_{i}", format="DD/MM/YYYY")
            _hora = f2.time_input(t("Real end — time"), value=_sug.time().replace(second=0, microsecond=0),
                                  key=f"gh_fixt_{i}")
            _mot = st.text_input(t("Why (optional)"), key=f"gh_fixm_{i}",
                                 placeholder=t("Forgot to clock out; left the site at 15:30"))
            if st.button(t(":material/check: Apply the real end"), key=f"gh_fixok_{i}", type="primary"):
                from core import correcciones
                ok, msg = correcciones.recortar_jornada_oficina(
                    grupo, j["cuenta"] or j["usuario"], j["nombre"], j["entrada"], j["salida"],
                    _dt.combine(_dia, _hora), str((st.session_state.get("auth") or {}).get("usuario", "")), _mot)
                (flash.exito if ok else flash.error)(msg)
                if ok:
                    st.session_state.pop("_gh_fix", None)
                st.rerun()
        if (len(_lg) > 10 and not st.session_state.get("_gh_largas_todas")
                and st.button(t("Show all ({n})", n=len(_lg)), key="gh_largas_todas")):
            st.session_state["_gh_largas_todas"] = True
            st.rerun()


def _ultimo_laborable(hoy, grupo=None):
    """El último día laborable ANTES de hoy (el viernes, un lunes; v785: ni festivo ni cierre): el día olvidado más probable."""
    return dias_empresa.anterior_laborable(grupo, hoy - timedelta(days=1))


def dia_olvidado_section(grupo: str):
    """«Add a missed day» (v677, H9 del ciclo 3): la oficina añade un día que alguien trabajó sin fichar NADA.

    Ciclo 3: «Did you forget…» es solo de hoy y aquí solo se recortaban jornadas largas (v671), así que un viernes sin
    fichar no existía para la nómina ni para el coste de la obra. Crea la jornada y su entrada de obra CERRADAS y la
    corrección aprobada con el motivo (`correcciones.anadir_dia_oficina`). La vista previa usa la MISMA regla que la
    escritura (`timeclock.problema_jornada`): sin pisar otra jornada, ni más de 16 h, ni lo que aún no ha pasado; y
    avisa si ese día ya está en una colilla."""
    from datetime import datetime as _dt
    from core import auth, correcciones, correcciones_ui, roster as _R, timeclock as _TC
    from core import ui_common as _ui
    with st.expander(t("Add a missed day"), icon=":material/more_time:", key="exp_gh_dia"):
        st.caption(t("Someone worked a day and clocked nothing, not even the workday. Add it here: it goes to their "
                     "hours, to payroll and to the project or job cost, and it stays in Planning → Time fixes as approved by you, "
                     "with the reason."))
        _g = st.session_state.get("_gh_dia_gen", 0)
        try:
            _us = [u for u in auth.list_users(grupo)
                   if str(u.get("Active", "SI")).strip().upper() in auth._ACTIVE_OK
                   and str(u.get("Role", "")).lower() in ("field", "administrator")]
        except Exception:
            _us = []
        _et = auth.etiqueta_usuarios(_us)
        _nom_de = {str(u.get("User", "")): str(u.get("Name") or u.get("User") or "") for u in _us}
        try:
            _proys = [p for p in P.list_projects(grupo=grupo, incluir_internos=True, incluir_trabajos=True)
                      if str(p.get("Status", "")) != "Archived"]
        except Exception:
            _proys = []
        _lbl_p = P.etiqueta_con_id(_proys)
        _nom_p = {str(p.get("ID", "")): str(p.get("Name", "")) for p in _proys}
        c1, c2 = st.columns(2)
        with c1:
            _usr = _ui.elegir(t("Person"), {(_et.get(k) or v): k for k, v in _nom_de.items()},
                              key=f"gh_dia_u_{_g}", vacio=t("— pick the person —"))
        with c2:
            _pid = _ui.elegir(t("Project or job"), {v: k for k, v in _lbl_p.items()}, key=f"gh_dia_p_{_g}",
                              vacio=t("— pick the project or job —"))
        _hoy = clock.today(grupo)
        d1, d2, d3 = st.columns(3)
        _dia = d1.date_input(t("Day"), value=_ultimo_laborable(_hoy, grupo), max_value=_hoy, key=f"gh_dia_d_{_g}",
                             format="DD/MM/YYYY")
        _hi = d2.time_input(t("Start"), value=_to_time_ini(_R.TURNO_DEFAULT[0]), key=f"gh_dia_i_{_g}", step=900)
        _hf = d3.time_input(t("End"), value=_to_time_ini(_R.TURNO_DEFAULT[1]), key=f"gh_dia_f_{_g}", step=900)
        _mot = st.text_input(t("Why"), key=f"gh_dia_m_{_g}",
                             placeholder=t("Didn't clock in on Friday; the supervisor confirms 07:00–15:30"))
        _ent, _sal = _dt.combine(_dia, _hi), _dt.combine(_dia, _hf)
        _no = ""
        if _usr:
            try:
                _no = _TC.problema_jornada(_TC._cached_records(), _usr, _nom_de.get(_usr, ""), grupo, _ent, _sal,
                                           con_obra=True)
            except Exception as e:
                logger.warning("dia_olvidado_section: %s", e)
        if _no:
            st.warning(_no)
        elif _usr:
            st.caption(t(":material/schedule: **{h} h** on {d} — the workday and the project or job, both closed.",
                         h=f"{(_sal - _ent).total_seconds() / 3600.0:.2f}", d=_fmt_fecha(_dia.isoformat())))
            _nom = correcciones.nomina_que_cubre(grupo, _usr, _dia)
            if _nom:
                st.warning(t(":material/receipt_long: That day is already in payslip **{x}**: these hours will show in "
                             "Finance → Payroll as clocked after their payslip, to settle there.", x=_nom))
        # ⚠️ v703 · H10 del ciclo 7: el 21/11 entró en C7, que empieza el 23/11, sin decir nada (8.5 h y $468 de coste
        # ANTES del inicio). El aviso de H17 del ciclo 6 (el parte), aquí: avisa, no bloquea.
        if _pid:
            from core.num import parse_date as _pd_ini
            _ini_o = _pd_ini(next((p.get("StartDate") for p in _proys if str(p.get("ID", "")) == str(_pid)), ""))
            if _ini_o and _dia < _ini_o:
                st.warning(t(":material/event: It starts on {s}: is the day right?",
                             s=_ini_o.strftime("%d/%m/%Y")))
        if st.button(t(":material/more_time: Add the day"), key=f"gh_dia_ok_{_g}", type="primary",
                     disabled=bool(_no or not _usr or not _pid or not str(_mot or "").strip())):
            ok, msg, _nom = correcciones.anadir_dia_oficina(
                grupo, _usr, _nom_de.get(_usr, ""), _ent, _sal, _nom_p.get(_pid, ""), _pid,
                str((st.session_state.get("auth") or {}).get("usuario", "")), _mot)
            if not ok:
                st.error(msg)
            else:
                flash.exito(msg)
                if _nom:
                    flash.aviso(t("That day is in payslip {x}: settle these hours in Finance → Payroll.", x=_nom))
                correcciones_ui.avisar_dia_anadido(_usr, _ent, _sal, _nom_p.get(_pid, ""), _mot)
                st.session_state["_gh_dia_gen"] = _g + 1
                st.rerun()


def _to_time_ini(hhmm):
    """«07:00» → time(7, 0) (el turno por defecto del tablero); 07:00 si no se lee."""
    from datetime import time as _time
    try:
        hh, mm = str(hhmm).split(":")[:2]
        return _time(int(hh), int(mm))
    except Exception:
        return _time(7, 0)


def render_group_hours(grupo: str):
    """⏱ Horas del grupo (v577, probada acción por acción).

    ⚠️ SIN cabecera propia: `home_ui._sub_header` ya pinta «Finanzas · X» encima."""
    from core import timeclock
    # ⚠️ import LOCAL, como el resto del módulo (patrón v342): `theme` no está a nivel de
    # módulo, y usarlo sin importar es un NameError que solo aparece al abrir la pantalla.
    from core import theme
    if not timeclock.is_configured():
        st.warning(t("The time clock needs Google Sheets configured."))
        return

    # ⚠️ `per` se compara abajo → la opción no se toca; se traduce el display. v577: el
    # SEGMENTADO del kit (`cpxseg_`), RECORDADO, y los rótulos dicen lo que cuentan.
    _PERH = {"Hoy": "Today", "Week": "Last 7 days", "Mes": "Last 30 days", "Todo": "All"}
    # v544 · Si se llega desde la tarjeta «Hours» del Home, abrir en el periodo que esa
    # tarjeta cuenta. Se escribe la clave ANTES de crear el radio (regla v111).
    _per_pend = st.session_state.pop("_gh_per_pending", None)
    if _per_pend in _PERH:
        st.session_state["cpxseg_gh_per"] = _per_pend
    per = st.radio(t("Period"), list(_PERH), format_func=lambda o: t(_PERH[o]),
                   horizontal=True, key="cpxseg_gh_per", label_visibility="collapsed",
                   persist_state="session")
    now = clock.now()
    if per == "Hoy":
        # lo que va de hoy (y nunca 0: `group_hours` lee 0 como «todo»)
        days = max((now - now.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds()
                   / 86400.0, 1e-6)
    else:
        # ⚠️ v577 · `group_hours` cuenta desde (hoy − days) INCLUIDO: con 7 eran OCHO días
        # naturales y con 30, treinta y uno. 6 y 29 son los 7 y 30 que dice el rótulo.
        days = {"Week": 6, "Mes": 29, "Todo": None}[per]
    data = timeclock.group_hours(grupo, days=days)

    # ⚠️ Dos logins distintos pueden compartir Nombre: sin el login se vuelven
    # indistinguibles. Se añade SOLO a los que colisionan.
    from collections import Counter as _Counter
    _nombres = _Counter((d.get("nombre") or d["usuario"]) for d in data)

    def _etiqueta(d):
        nom = d.get("nombre") or d["usuario"]
        return f"{nom} ({d['usuario']})" if _nombres[nom] > 1 else nom

    # ⚠️ v577 · la columna de la persona, con el ancho del nombre más largo: sin ancho,
    # la tabla la dejaba en ~57 px y «hjg,ujgjg» (51 px de texto + relleno) salía cortado
    # (medido en producción). ~8 px por carácter + el relleno, entre 90 y 220.
    _w_pers = int(min(220, max(90, 24 + 8 * max((len(_etiqueta(d)) for d in data), default=0))))

    # ── Totales del grupo ──
    tot_jorn = sum(d["general"] for d in data)
    tot_proy = sum(d["proyecto"] for d in data)
    tot_sina = sum(d["sin_asignar"] for d in data)
    tot_cost = sum(d["costo"] for d in data)
    # v425: el trabajo en oficina/almacén, que se paga y no se le carga a ningún cliente.
    tot_intn = sum(d.get("interno", 0.0) for d in data)
    tot_cint = sum(d.get("costo_interno", 0.0) for d in data)
    activos  = sum(1 for d in data if d["general"] or d["proyecto"] or d.get("interno"))
    pct_sina = (100 * tot_sina / tot_jorn) if tot_jorn > 0 else 0
    _dudoso  = [d for d in data if d["sin_asignar_indet"]]

    # ── Las cifras, ACTIVAS (v577; eran HTML): cada una lleva a lo que cuenta ──
    # ⚠️ v320: «Labour charged to jobs» es lo que se CARGA a las obras (horas imputadas ×
    # tarifa), no lo que se paga: llamarla «costo» a secas la confundía con el P&L.
    _K = [("pers", t("People"), str(activos), t("with hours in the period"), "tabla"),
          ("jorn", t("Workday"), _h1(tot_jorn), t("clocked shifts"), "general"),
          ("proy", t("On projects"), _h1(tot_proy), t("charged to projects and jobs"), "obras")]
    # v425: la tarjeta de estructura solo aparece si hay algo que contar.
    if tot_intn > 0:
        _K.append(("intn", t("On overhead"), _h1(tot_intn), t("office, warehouse"), "interno"))
    _K += [("sina", t("Unallocated"), "—" if _dudoso else _h1(tot_sina),
            t("cannot be worked out") if _dudoso else t("{p}% of the workday", p=f"{pct_sina:.0f}"),
            "sin_asignar"),
           ("cost", t("Labour charged to projects and jobs"), theme.dinero(tot_cost, 0),
            # v577 · el pie decía «+ $X interna», en español y sin `t()`
            t("+ {x} on overhead", x=theme.dinero(tot_cint, 0)) if tot_cint > 0
            else t("hours × each rate"), "costo")]
    if _dudoso or pct_sina > 25:
        st.markdown("<style>.st-key-cpxkpi_gh_sina button{border-left-color:#c0392b!important}"
                    ".st-key-cpxkpi_gh_sina button p:nth-child(2):not(:last-child)"
                    "{color:#c0392b!important}</style>", unsafe_allow_html=True)
    # ⚠️ v577 · UNA fila que parte sola, 3 por fila (2 en estrecho): con filas fijas de 3,
    # a ≤700 px cada una se partía por su cuenta y cinco cifras salían 2 / 1 / 2.
    st.markdown(theme.por_fila("cpx_gh_kpis", 3), unsafe_allow_html=True)
    with st.container(key="cpx_gh_kpis"):
        for _col, (_s, _l, _v, _pie, _ir) in zip(st.columns(len(_K)), _K):
            if _col.button(f"{_l}\n\n{_v}\n\n{_pie}", key=f"cpxkpi_gh_{_s}", width="stretch"):
                st.session_state["_gh_orden"] = _ir
                st.session_state["_gh_bajar_proy" if _ir == "obras" else "_gh_bajar_tabla"] = True
                st.rerun()

    # v671 · las jornadas cerradas imposibles, con su arreglo (H27 del ciclo 2), sea cual sea el periodo
    olvidadas_section(grupo)            # v774 · HOR-07: las que alguien dejó abiertas otro día
    jornadas_largas_section(grupo)
    dia_olvidado_section(grupo)         # v677 · H9 del ciclo 3: un día que no se fichó del todo

    if not data:
        # ⚠️ v577 · un periodo sin fichajes dejaba la pantalla EN BLANCO (sin cifras ni
        # salida): las cifras se quedan a 0 y se ofrece el periodo más amplio.
        st.info(t(":material/event_busy: No time entries in this period."))
        _ofrece = [o for o in ("Week", "Todo") if list(_PERH).index(o) > list(_PERH).index(per)]
        for _c, _o in zip(st.columns(max(len(_ofrece), 1)), _ofrece):
            if _c.button(t("See {p}", p=t(_PERH[_o]).lower()), key=f"gh_ver_{_o}"):
                st.session_state["_gh_per_pending"] = _o
                st.rerun()
        return

    # ⚠️ «En proyectos» puede salir MAYOR que «Jornada»: alguien fichó a una obra sin abrir
    # jornada (anterior a v150). Eso hace que «sin asignar» no sea fiable y es el hueco que
    # el resumen financiero llama «horas sin nómina»: se cobran y no se pagan.
    if _dudoso:
        # ⚠️ v766 · Codex AYL04: DÍA A DÍA. Con «Last 7 days», 4 h de jornada sin obra ayer tapaban 3 h de obra sin
        # jornada hoy (el periodo cuadraba) y salía «1 h unallocated». Ahora se marca por cada día con más obra que
        # jornada, y la cifra es ese exceso (no la diferencia del periodo, que podía ser negativa), con los días.
        from core.num import dmy as _dmy_gh, num as _num_gh
        _exc = sum(_num_gh(d["exceso_obra"]) if "exceso_obra" in d
                   else max(0.0, _num_gh(d.get("proyecto")) + _num_gh(d.get("interno")) - _num_gh(d.get("general")))
                   for d in _dudoso)

        def _dias_de(d):
            _ds = [_dmy_gh(x)[:5] for x in (d.get("dias_indet") or [])]
            return (" — " + ", ".join(_ds[:6]) + (" …" if len(_ds) > 6 else "")) if _ds else ""
        st.error(t(":material/error: **{d} h**: on some days people charged MORE hours to projects and jobs than "
                   "their workday ({n}). They clocked in without opening their workday, so those hours "
                   "**are charged to the client and appear in no payslip**. That is why "
                   "«unallocated» shows «—»: it cannot be worked out.",
                   d=f"+{_exc:.2f}", n="; ".join(_etiqueta(d) + _dias_de(d) for d in _dudoso)))
    elif tot_jorn > 0:
        # v425: con estructura, «sin asignar» ya no la incluye: el % dice lo que no se sabe.
        st.caption(t("**{p}%** of the company workday was travel and waiting (unallocated).",
                     p=f"{pct_sina:.0f}")
                   + ((" " + t("Another **{o}%** was **overhead** work (office/store): it is paid "
                               "and not charged to any project or job.", o=f"{100 * tot_intn / tot_jorn:.0f}"))
                      if tot_intn > 0 else "")
                   + " " + t("Labour charged = hours charged × each person rate; it does not "
                             "include statutory contributions (see Summary → Reconciliation)."))

    # ── Tabla por persona ── (v577 · ordenada por la cifra tocada; un toque abre la ficha)
    _campo = st.session_state.get("_gh_orden")
    if _campo not in ("general", "sin_asignar", "costo", "interno"):
        _campo = None                   # «tabla» y «obras» no ordenan
    datos = sorted(data, key=lambda d: -(d.get(_campo) or 0)) if _campo else list(data)
    with st.container(key="cpx_gh_tabla"):
        _bajar_a("cpx_gh_tabla", "_gh_bajar_tabla")
        filas = []
        for d in datos:
            _f = {"User": _etiqueta(d), "Shift (h)": d["general"], "On projects and jobs (h)": d["proyecto"]}
            # v425: la columna solo existe si el grupo tiene estructura.
            if tot_intn > 0:
                _f["On overhead (h)"] = d.get("interno", 0.0)
            _f.update({
                "Unassigned (h)": "—" if d["sin_asignar_indet"] else f"{d['sin_asignar']:.2f}",
                # v577 · con $ y céntimos (salía «40.0»), «—» si no tiene tarifa
                "Rate/h": tabla.celda(d["tarifa"], 2, "$") if d["tarifa"] else "—",
                "Labour cost": d["costo"] or 0,
            })
            filas.append(_f)
        _gen = st.session_state.get("_gh_tbl_gen", 0)
        _cc = {
            "User": st.column_config.TextColumn(t("Person"), pinned=True, width=_w_pers),
            "Shift (h)": st.column_config.NumberColumn(t("Shift (h)"), format="%.2f"),
            "On projects and jobs (h)": st.column_config.NumberColumn(t("On projects and jobs (h)"), format="%.2f"),
            "Unassigned (h)": tabla.derecha(t("Unassigned (h)")),
            "Rate/h": tabla.derecha(t("Rate/h")),
            "Labour cost": st.column_config.NumberColumn(t("Labour cost"), format="$%,.2f"),
        }
        # ⚠️ la columna solo existe con estructura (v425): su formato, solo entonces
        # (check_colcfg: ninguna configuración sin una fila que la respalde)
        if tot_intn > 0:
            _cc["On overhead (h)"] = st.column_config.NumberColumn(t("On overhead (h)"), format="%.2f")
        _hev = st.dataframe(
            pd.DataFrame(filas), width="stretch", hide_index=True,
            # v577 · un toque abre la ficha (antes: casilla + un botón aparte, sin `t()`)
            on_select="rerun", selection_mode="single-cell",
            key=edicion.de_filas(f"gh_tbl_{_gen}", [d["usuario"] for d in datos]),
            column_config=tabla.cfg(None, _cc))
        _ord_rot = {"general": t("Workday"), "sin_asignar": t("Unallocated"),
                    "costo": t("Labour charged to projects and jobs"), "interno": t("On overhead")}.get(_campo)
        st.caption((t("Sorted by «{c}», highest first.", c=_ord_rot) + " " if _ord_rot else "")
                   + t(":material/touch_app: Tap a person to open their record (rate, hours, payslips)."))
    _s = getattr(_hev, "selection", None)
    _hr = [c[0] for c in (getattr(_s, "cells", None) or [])] or list(getattr(_s, "rows", None) or [])
    if _hr and 0 <= _hr[0] < len(datos):
        # ⚠️ Otra generación de clave: soltar el estado del widget no llega al navegador
        # (trampa 31) y al volver la tabla reabriría la misma persona.
        st.session_state["_gh_tbl_gen"] = _gen + 1
        _hd = datos[_hr[0]]
        st.session_state["gp_fichasel"] = f"{_hd.get('nombre') or _hd['usuario']} ({_hd['usuario']})"
        _ir_a("planificacion", "👷 Usuarios")

    if _dudoso:
        st.caption(t("«—» under *unallocated*: on some day that person charged more hours to projects than their workday, so the figure is not reliable (they clocked in to the project without opening their workday)."))
    # ⚠️ v325: dos causas MUY distintas daban el mismo aviso. «Falta ponerle la tarifa» se
    # arregla en Usuarios; «esta persona ya no está dada de alta» NO.
    # ⚠️ v577 · la tarifa de un ADMINISTRADOR no se pone en Planning → Users (ahí solo
    # está el campo): la lleva el propietario. Decirle a cada uno dónde se arregla.
    try:
        from core import auth as _A
        _rol_de = {str(u.get("User", "")): str(u.get("Role", "")).lower()
                   for u in _A.list_users(grupo=grupo)}
    except Exception:
        _rol_de = {}
    _sin_tar_todos = [d for d in data
                      if d["proyecto"] > 0 and not d["tarifa"] and d.get("existe", True)]
    _sin_tar = [_etiqueta(d) for d in _sin_tar_todos
                if _rol_de.get(d["usuario"]) not in ("administrator", "owner")]
    _sin_tar_adm = [_etiqueta(d) for d in _sin_tar_todos
                    if _rol_de.get(d["usuario"]) in ("administrator", "owner")]
    _baja = [_etiqueta(d) for d in data
             if d["proyecto"] > 0 and not d["tarifa"] and not d.get("existe", True)]
    if _sin_tar:
        # v559 · «It is set in 🔧 Users», y Users vive en Planning (el mismo texto de Costs).
        st.warning(t(":material/warning: With no **hourly rate**, their cost comes out at $0: "
                     "**{x}**. The rate is set in each person's record, in Planning → Workers "
                     "(tap them in the table above).", x=", ".join(_sin_tar)))
    if _sin_tar_adm:
        st.warning(t(":material/warning: With no **hourly rate**, their cost comes out at $0: "
                     "**{x}**. They are administrators: the owner sets their rate, in "
                     "Administration → Users.", x=", ".join(_sin_tar_adm)))
    if _baja:
        st.info(t(":material/person_off: **{x}**: hours from someone **no longer on the books** "
                  "(account deleted). Their hours still count, but **there is nowhere to set a "
                  "rate**, so they add $0. To cost them you would have to recreate that account.",
                  x=", ".join(_baja)))

    # ── Reparto por OBRA ── (v577 · por ID: el ID es la identidad; un toque abre la obra)
    por, _nom_id = {}, {}
    for d in data:
        for _k, _h in (d.get("por_proyecto_id") or {}).items():
            por[_k] = por.get(_k, 0.0) + _h
            _nom_id[_k] = (d.get("nombres_proyecto") or {}).get(_k, _k)
    # ⚠️ Fuera las de 0.0 h: un fichaje de segundos redondea a 0.0 y solo hacía ruido.
    # v782 · B21 (AY06, AY18 de Codex): con dos decimales, como el resto de tablas de horas: con uno, la suma de las filas no daba la
    # tarjeta (17,1 y 17,0) y un minuto desaparecía
    por = {k: h for k, h in por.items() if round(h, 2) > 0}
    _rep = _Counter(_nom_id[k] for k in por)

    def _rot(k):
        """El nombre; con el ID detrás si otra obra se llama igual. v727 · un trabajo, siempre con su ID y «job»."""
        if P.es_trabajo(k):
            return f"{_nom_id[k]} ({k} · " + t("job") + ")"
        return f"{_nom_id[k]} ({k})" if _rep[_nom_id[k]] > 1 and not k.startswith("~") else _nom_id[k]

    _internos = set()
    if por:
        try:
            _internos = {str(x.get("ID", "")) for x in P.list_locations(grupo, incluir_cerradas=True)}
        except Exception:
            _internos = set()
        _fp = sorted(por.items(), key=lambda x: -x[1])
        _tot = sum(por.values()) or 1
        with st.container(key="cpx_gh_proy"):
            _bajar_a("cpx_gh_proy", "_gh_bajar_proy")
            st.markdown(t("**Company hours by project**"))
            _pg = st.session_state.get("_gh_ptbl_gen", 0)
            # v577 · una tabla (el nombre ENTERO, salía cortado a 190 px) y un toque abre la obra
            _pev = st.dataframe(pd.DataFrame([{
                "Proyecto": _rot(k), "Share": _pct_tabla(100 * h / _tot), "Horas": round(h, 2)}
                for k, h in _fp]), width="stretch", hide_index=True,
                on_select="rerun", selection_mode="single-cell", key=edicion.de_filas(f"gh_ptbl_{_pg}", [k for k, _h in _fp]),
                column_config=tabla.cfg(None, {
                    "Proyecto": st.column_config.TextColumn(t("Project"), pinned=True),
                    "Share": st.column_config.ProgressColumn(t("Share of the hours"), min_value=0,
                                                             max_value=100, format="%d%%"),
                    "Horas": st.column_config.NumberColumn(t("Hours"), format="%.2f h")}))
            st.caption(t("Tap a project to open it."))
        _ps = getattr(_pev, "selection", None)
        _pr = [c[0] for c in (getattr(_ps, "cells", None) or [])] or list(getattr(_ps, "rows", None) or [])
        if _pr and 0 <= _pr[0] < len(_fp):
            _k = _fp[_pr[0]][0]
            st.session_state["_gh_ptbl_gen"] = _pg + 1
            if not _k.startswith("~"):
                _gh_abrir_obra(_k, _internos)

    # ── Horas por PERSONA y OBRA (v216) ── v577 · un toque: la obra de esa columna, o la
    # ficha de la persona si se toca su nombre.
    _cols = [k for k, _ in sorted(por.items(), key=lambda x: -x[1])]
    if _cols:
        st.divider()
        st.markdown(t("**:material/search: Hours by person and project**"))
        _filas_m, _mat = [], []
        for d in datos:
            _pp = d.get("por_proyecto_id") or {}
            if not any(_pp.get(k) for k in _cols):
                continue
            _fila = {"Persona": _etiqueta(d)}
            for k in _cols:
                # ⚠️ v577 · TEXTO ya formateado y a la derecha: una columna con celdas
                # vacías se volvía texto (a la izquierda) y la de al lado, sin huecos,
                # número (a la derecha) — en producción, alineadas cada una a su aire.
                _fila[_rot(k)] = tabla.celda(_pp.get(k), 2) if _pp.get(k) else ""
            _mat.append(_fila)
            _filas_m.append(d)
        if _mat:
            _mg = st.session_state.get("_gh_mtbl_gen", 0)
            _mev = st.dataframe(pd.DataFrame(_mat), width="stretch", hide_index=True,
                                on_select="rerun", selection_mode="single-cell",
                                key=edicion.de_filas(f"gh_mtbl_{_mg}", [d["usuario"] for d in _filas_m]),
                                column_config=tabla.cfg(None, {
                                    "Persona": st.column_config.TextColumn(t("Person"), pinned=True,
                                                                           width=_w_pers),
                                    **{_rot(k): tabla.derecha(_rot(k)) for k in _cols}}))
            st.caption(t("Each cell: hours that person charged to that project in the period. "
                         "Tap a cell to open that project, or a name to open that person."))
            _ms = getattr(_mev, "selection", None)
            _mc = list(getattr(_ms, "cells", None) or [])
            if _mc and 0 <= _mc[0][0] < len(_filas_m):
                st.session_state["_gh_mtbl_gen"] = _mg + 1
                _fila_d, _col = _filas_m[_mc[0][0]], _mc[0][1]
                if _col == "Persona":
                    st.session_state["gp_fichasel"] = (
                        f"{_fila_d.get('nombre') or _fila_d['usuario']} ({_fila_d['usuario']})")
                    _ir_a("planificacion", "👷 Usuarios")
                else:
                    _k = next((k for k in _cols if _rot(k) == _col), "")
                    if _k and not _k.startswith("~"):
                        _gh_abrir_obra(_k, _internos)


# ─────────────────────────────────────────────────────────────────────────────
# LOCALIZACIONES INTERNAS (v423) — oficina, almacén, taller
#
# Sección PROPIA, no un filtro dentro de la cartera (decisión del usuario): así la
# cartera de obras queda limpia y ninguna vista futura tiene que acordarse de
# excluirlas. El cerrojo de datos es de v422 (`list_projects(incluir_internos=False)`);
# esto es su cara visible — sin ella, una localización se podría crear y NO habría
# forma de verla, que es media aplicación de la regla v340.
#
# ⚠️ Lo que esta pantalla NO tiene, y es deliberado: cronograma, curva S, avance,
# SPI, presupuesto, margen, cliente y facturación. Una localización no se le entrega
# a nadie ni se le cobra a nadie; ponerle esas piezas sería volver a meterla en el
# mundo de la obra por la puerta de atrás.
# ─────────────────────────────────────────────────────────────────────────────

def _loc_datos(grupo):
    """Lo que necesita la lista, en una pasada (todo de cachés ya calientes)."""
    from core import expenses as E          # ⚠️ import LOCAL: así lo hace este módulo
    locs = P.list_locations(grupo, incluir_cerradas=True)
    horas, costos, alarmas = {}, {}, {}
    # ⚠️ v767 · Codex AIL05: una lectura fallida dejaba «0 h / $0» sin decir nada. Se apunta y la lista lo dice.
    fallos = []
    try:
        horas = P.project_hours_bulk(grupo)          # v422: ya incluye las internas
    except Exception as e:
        logger.warning("projects_ui._loc_datos: horas de %s: %s", grupo, e)
        fallos.append("hours")
    try:
        costos = {str(f["id"]): f for f in E.group_expenses(grupo)["proyectos"]
                  if f.get("interno")}
    except Exception as e:
        logger.warning("projects_ui._loc_datos: costes de %s: %s", grupo, e)
        fallos.append("costs")
    st.session_state["_loc_fallos"] = fallos
    try:
        if alerts.is_configured():
            alarmas = alerts.open_counts_all()
    except Exception:
        pass
    return locs, horas, costos, alarmas


def _loc_personas(prj) -> list:
    return [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]


def _loc_archivada(p) -> bool:
    """v564 · Archivada ≠ cerrada: las dos salían «closed» y la archivada seguía en la lista
    aunque la ayuda del estado prometía que desaparecía (visto en el recorrido)."""
    return str(p.get("Status", "")) == P.ARCHIVADO or str(p.get("ManualStatus", "")) == P.ARCHIVADO


def _horas_txt(h) -> str:
    """Horas para LEER (v564): un decimal por debajo de 10 h (0,45 h no es «0 h»).
    v565 · y CERO es «0 h», no «0.0 h» (visto verificando v564)."""
    h = float(h or 0)
    if h == 0:
        return "0 h"
    if h < 0.1:                                  # v782 · B21 (AT13 de Codex): 0,02 h no es «0.0 h»
        return f"{max(h, 0.01):.2f} h"
    return f"{h:.1f} h" if h < 10 else f"{h:,.0f} h"


def _h1(h) -> str:
    """Las horas de una TARJETA de Finance → Hours: con un decimal, y con dos por debajo de 0,1 h (v782 · B21)."""
    h = float(h or 0)
    return f"{h:.2f} h" if 0 < abs(h) < 0.1 else f"{h:.1f} h"


def _loc_estado_lbl(p) -> str:
    if _loc_archivada(p):
        return t(":material/inventory_2: archived")
    if str(p.get("Status")) != P.INTERNO_ABIERTA:
        return t(":material/lock: closed")
    return t(":material/check_circle: open")


def _cartera_localizaciones(locs, grupo, horas, costos, alarmas):
    """Tarjeta-botón por localización (patrón v223): toda la info ANTES de abrir."""
    from core import theme
    if not locs:
        return
    # Abiertas primero, y dentro de cada grupo por gasto (donde más se va el dinero);
    # las archivadas (si se piden) al final.
    _ord = sorted(locs, key=lambda p: (_loc_archivada(p),
                                       str(p.get("Status")) != P.INTERNO_ABIERTA,
                                       -float((costos.get(str(p.get("ID")), {}) or {})
                                              .get("total", 0) or 0)))
    # ⚠️ v564 · con UNA sola, a todo el ancho (ocupaba media fila, como en Groupings v563),
    # y una por fila si no caben dos (por el ancho de la LISTA, `@container`).
    st.html("<style>.st-key-cpx_loc_cartas{container-type:inline-size;}"
            "@container (max-width:620px){.st-key-cpx_loc_cartas "
            "[data-testid='stHorizontalBlock']:not([data-testid='stColumn'] *)"
            ">[data-testid='stColumn']{flex:1 1 100% !important;}}</style>")
    _por_fila = 1 if len(_ord) == 1 else 2
    with st.container(key="cpx_loc_cartas"):
        for _i in range(0, len(_ord), _por_fila):
            _cols = st.columns(_por_fila, gap="medium")
            for _j, p in enumerate(_ord[_i:_i + _por_fila]):
                pid = str(p.get("ID", ""))
                _c = costos.get(pid, {}) or {}
                _h = float(horas.get(pid, 0.0) or 0.0)
                _al = int(alarmas.get(pid, 0) or 0)
                _tipo = str(p.get("Type", "")) or t("Internal")
                _ico = P.TIPO_ICONO.get(_tipo, ":material/business:")
                with _cols[_j].container(border=True, key=f"loccard_{pid}"):
                    st.markdown(f"**{_ico} {p.get('Name') or t('(no name)')}**")
                    _pie = [f"`{pid}`", _etq(_tipo)]
                    if str(p.get("Status")) != P.INTERNO_ABIERTA or _loc_archivada(p):
                        _pie.append(_loc_estado_lbl(p))
                    st.caption(" · ".join(_pie))
                    m1, m2, m3 = st.columns(3)
                    m1.markdown(f"**{_horas_txt(_h)}**  \n<small>{t('worked')}</small>",
                                unsafe_allow_html=True)
                    m2.markdown(f"**{theme.dinero(_c.get('total', 0), 0)}**  \n"
                                f"<small>{t('spent')}</small>", unsafe_allow_html=True)
                    m3.markdown(f"**{len(_loc_personas(p))}**  \n<small>{t('assigned')}</small>",
                                unsafe_allow_html=True)
                    if str(p.get("Location", "")).strip():
                        st.caption(f":material/place: {p.get('Location')}")
                    if _al:
                        st.markdown(":red[:material/notifications_active: "
                                    + t("{n} open alert(s)").replace("{n}", str(_al)) + "]")
                    if st.button(t("Open →"), key=f"locopen_{pid}", width="stretch"):
                        st.session_state["_loc_open"] = pid
                        st.rerun()


def _nueva_localizacion_form(grupo: str, abierto: bool = False):
    """Alta de una localización interna.

    ⚠️ Pide MUCHO menos que una obra, y eso es el punto: sin NS, sin fechas, sin
    presupuesto, sin cliente y sin margen. `create_project` con `activities=None` la
    deja sin cronograma, y `derive_estado` la marca «Abierta» por su tipo (v422).
    ⚠️ v564 · `abierto`: sin ninguna localización nace ABIERTO (es lo único que se puede
    hacer); la condición va en la clave, que si no conservaría su estado (v547).
    """
    with st.expander(t("New location"), icon=":material/add_circle:", expanded=abierto,
                     key=f"exp_loc_new_{abierto}"):
        campos = _field_users(grupo)
        # ⚠️ v564 · el alta se VACÍA al crear con otra generación de claves (trampa 31):
        # antes se borraban sus claves a mano —que no llega al navegador— y la dirección
        # buscada (`nlocloc_*`) ni se tocaba. Con la generación 0, las claves de siempre.
        _ng = st.session_state.get("_loc_new_gen", 0)
        _sf = f"_{_ng}" if _ng else ""

        # ⚠️ FUERA del form (el mapa necesita reruns) e INLINE, sin expander propio:
        # esto ya vive dentro de un expander y Streamlit no permite anidarlos (v210).
        from core import location_ui
        st.markdown(t("**:material/map: Where it is** — optional, drops the pin"))
        _kl = f"nlocloc{_sf}"
        _lat, _lng = location_ui.location_picker(_kl)
        _ubi = (st.session_state.get(f"{_kl}_addr")
                or st.session_state.get(f"{_kl}_q") or "").strip()
        if _ubi:
            st.caption(t(":material/place: It will be saved as: **{x}**").replace("{x}", _ubi))

        # Los asignados aquí son el «perfil de oficina» (v422): quien esté asignado de
        # forma permanente puede ficharla siempre. Fuera del form para poder avisar en
        # vivo de credenciales y contacto (misma razón que v127).
        # ⚠️ v564 · por su NOMBRE (salían los logins) y SIN «Select all»: un clic asignaba a
        # todo el campo y le mandaba el aviso a cada uno.
        asg = st.multiselect(t(":material/engineering: Who normally works here"),
                             campos, key=f"nloc_asg{_sf}", select_all=False,
                             format_func=lambda u: _etq_us(campos).get(u, u),
                             help=t("Being assigned here is what gives permanent access to clock in. Anyone coming for a single day is assigned from Planning, without touching this list."))
        if asg:
            _avisar_asignados(asg, grupo)

        with st.form(f"nloc_form{_sf}", enter_to_submit=False):
            nom = st.text_input(t("Name *"), key=f"nloc_nom{_sf}",
                                placeholder=t("Sydney office, Chullora store…"))
            c1, c2 = st.columns(2)
            tipo = c1.selectbox(t("Type *"), P.TIPOS_INTERNOS, key=f"nloc_tipo{_sf}",
                                format_func=_etq)
            # ⚠️ El NOMBRE de la localización sí es texto libre (es la cosa nueva que se
            # está creando); el responsable NO, porque es una persona que ya existe.
            resp = c2.multiselect(t("Person in charge"), _usuarios_de(grupo),
                                  format_func=lambda u: _etq_us(_usuarios_de(grupo)).get(u, u),
                                  key=f"nloc_resp{_sf}", select_all=False)
            instr = st.text_area(t(":material/push_pin: Instructions / notes"), key=f"nloc_ins{_sf}",
                                 placeholder=t("Hours, access, site rules…"))
            _guardar = st.form_submit_button(t(":material/save: Create location"),
                                             type="primary", width="stretch")
        if _guardar:
            if not nom.strip():
                st.error(t("The name is required."))
                return
            _ok, _res = P.create_project(
                grupo, nom.strip(), ubicacion=_ubi, ingeniero=";".join(resp),
                campo_asignados=asg, instrucciones=instr, tipo=tipo,
                lat="" if _lat is None else _lat,
                lng="" if _lng is None else _lng,
                creado_por=st.session_state.get("auth", {}).get("usuario", ""))
            if not _ok:
                st.error(t("It could not be created: {e}").replace("{e}", str(_res)))
                return
            if asg:
                _notificar_asignados(asg, {"ID": _res, "Name": nom.strip(),
                                           "Location": _ubi, "Group": grupo})
            st.session_state["_loc_new_gen"] = _ng + 1
            # v565 · una recién creada se abre en Team, no en la sección que se recordaba de
            # la anterior (salía en Pre-Start). Se ASIGNA: el selector no está en esta pasada.
            st.session_state["cpxseg_loc_sec"] = "👥 Equipo"
            flash.exito(t("Location created: {id} · {n}").replace("{id}", str(_res))
                        .replace("{n}", nom.strip()))
            st.session_state["_loc_open"] = _res
            st.rerun()


def _loc_equipo(pid, grupo):
    """Quién trabaja aquí y cuánto tiempo — el «seguimiento» que se pidió."""
    from core import expenses as E, theme
    st.markdown(t("#### :material/engineering: Who has worked here"))
    try:
        filas = E.labor_breakdown(pid, grupo) if E.is_configured() else {}
    except Exception as e:
        st.caption(t("The hours could not be read: {e}").replace("{e}", str(e)))
        return
    # ⚠️ La clave es `items` (no `personas`) y cada fila trae `usuario`, no el nombre:
    # comprobado ejecutándolo, no leyendo el nombre que parecía lógico (regla v135).
    _p = (filas or {}).get("items") or []
    if not _p:
        st.caption(t("Nobody has clocked in here yet."))
        return
    # El login se traduce a nombre con la regla de siempre: se desempata SOLO si el
    # nombre se repite (v319/v413), para que dos homónimos no salgan idénticos justo
    # en la tabla que dice quién trabajó aquí.
    try:
        _et = auth.etiqueta_usuarios(auth.list_users(grupo) or [])
    except Exception:
        _et = {}
    _df = pd.DataFrame([{"Persona": _et.get(str(r.get("usuario")), str(r.get("usuario"))),
                         "Horas": round(float(r.get("horas", 0)), 2),
                         "Rate/h": float(r.get("tarifa", 0)),
                         "Costo": float(r.get("costo", 0))} for r in _p])
    # ⚠️ v564 · CON etiqueta: una `NumberColumn` sin ella pisa la traducción de
    # `tabla.cfg` y la cabecera salía con la clave en español («Horas», «Costo»).
    st.dataframe(_df, width="stretch", hide_index=True,
                 column_config=tabla.cfg(None, {
                     "Horas": st.column_config.NumberColumn(t("Hours"), format="%.2f"),
                     "Rate/h": st.column_config.NumberColumn(t("Rate/h"), format="$%,.2f"),
                     "Costo": st.column_config.NumberColumn(t("Cost"), format="$%,.2f")}))
    st.caption(t("**{h}** · {c} — ⚠️ this is **overhead**: it is not charged to any project or job and "
                 "not invoiced to anyone.").replace("{h}", _horas_txt(filas.get("horas", 0)))
               .replace("{c}", theme.dinero(filas.get("total", 0))))
    if filas.get("sin_tarifa"):
        # v564 · por su nombre (salían los logins)
        st.warning(t(":material/warning: With no hourly rate, their work here counts as $0: {x}")
                   .replace("{x}", ", ".join(_et.get(str(u), str(u)) for u in filas["sin_tarifa"])))


def _loc_prestarts(pid, prj=None):
    """Historial de pre-starts de la localización (un almacén también tiene riesgos)."""
    st.markdown(t("#### :material/health_and_safety: Pre-Start"))
    # ⚠️ v565 · ARCHIVADA, el Pre-Start no la lista (`list_projects` oculta las archivadas):
    # el botón llevaba a una página sin ella elegida (visto verificando v564). Se dice por
    # qué y dónde se arregla, en vez de un botón que no cumple.
    if prj is not None and _loc_archivada(prj):
        st.caption(t(":material/inventory_2: Archived: it does not appear in the Pre-Start. "
                     "Reopen it in Data to use it."))
    # ⚠️ v564 · ACTIVO: decía «se hacen desde la sección Pre-Start, eligiendo esta
    # localización» sin llevar a ningún sitio. Lleva allí con ella ya elegida.
    elif st.button(t(":material/health_and_safety: Do today's Pre-Start here →"),
                   key=f"loc_ir_ps_{pid}", type="tertiary"):
        st.session_state["_ps_proy_pending"] = str(pid)
        _ir_a("herramientas", "🦺 Pre-Start")
    from core import prestart
    try:
        # ⚠️ `list_prestarts(pid)` — un solo argumento. `list_for` no existe.
        regs = prestart.list_prestarts(pid) if prestart.is_configured() else []
    except Exception as e:
        st.caption(t("The history could not be read: {e}").replace("{e}", str(e)))
        return
    if not regs:
        st.caption(t("No pre-starts recorded at this location yet."))
        return
    # v743 · se cortaba en 10 sin manera de ver el resto (la familia de A8): «Show all (n)»
    _tk = f"_loc_ps_todas_{pid}"
    for r in (regs if st.session_state.get(_tk) else regs[:10]):
        d = prestart.leer(r)
        # ⚠️ `near_miss` es un BOOL, no la cadena "YES": compararlo con "YES" daba
        # SIEMPRE False y habría pintado en verde un pre-start con incidente — en la
        # única pantalla donde ese semáforo sirve para algo.
        _mal = bool(d.get("near_miss")) or int(d.get("n_no", 0) or 0) > 0
        # v564 · «asistente(s)» en español → inglés, y la fecha en DD/MM/YYYY
        _pie = [str(d.get("facilitador", "")) or "—",
                t("{n} attendee(s)").replace("{n}", str(len(d.get("asistentes", []))))]
        if int(d.get("n_no", 0) or 0):
            _pie.append(":red[" + t("{n} control(s) answered NO").replace("{n}", str(d["n_no"])) + "]")
        if d.get("near_miss"):
            _pie.append(":red[" + t("near miss") + "]")
        st.markdown(f"{'🔴' if _mal else '🟢'} **{_fmt_fecha(d.get('fecha', ''))}** "
                    f"{d.get('hora', '')} · " + " · ".join(_pie))
    if len(regs) > 10 and not st.session_state.get(_tk) and st.button(
            t("Show all ({n})", n=len(regs)), key=f"loc_ps_todas_{pid}"):
        st.session_state[_tk] = True
        st.rerun()


def _detalle_localizacion(pid: str, grupo: str):
    prj = P.get_project(pid)
    if not prj:
        st.warning(t("The location was not found."))
        st.session_state.pop("_loc_open", None)
        return
    # ⚠️ Cerrojo de aislamiento (v351): esta vista trae el objeto por ID GLOBAL, igual
    # que el detalle de proyecto, factura, nómina y activo. Sin esto, editar la URL
    # abriría la oficina de otra empresa cliente.
    if not tenant.exigir(prj, t("This location")):
        return
    if not P.es_interno(prj):
        st.warning(t("That ID is not an internal location."))
        st.session_state.pop("_loc_open", None)
        return

    if st.button(t(":material/arrow_back: Back to locations"), key="loc_back"):
        st.session_state.pop("_loc_open", None)
        st.rerun()

    _tipo = str(prj.get("Type", "")) or t("Internal")
    with st.container(border=True):
        st.markdown(f"### {P.TIPO_ICONO.get(_tipo, ':material/business:')} "
                    f"{prj.get('Name') or t('(no name)')}")
        # v564 · «archived» distinto de «closed», y «Person in charge» en vez de «resp.»
        _c = [f"`{pid}`", _etq(_tipo), _loc_estado_lbl(prj)]
        if str(prj.get("HeadInstallers", "")).strip():
            _c.append(t("Person in charge: {x}").replace("{x}", P.head_installers_label(prj, grupo)))
        st.caption(" · ".join(_c))
        if str(prj.get("Location", "")).strip():
            st.markdown(":material/place: " + maps.maps_link_md(prj.get("Location")))
    if str(prj.get("Instructions", "")).strip():
        st.info(prj.get("Instructions"))

    # v564 · la sección se RECUERDA (al volver a abrirla empezaba siempre en Team)
    _sec = st.segmented_control(
        t("Section"), ["👥 Equipo", "💰 Gastos", "🦺 Pre-Start", "📎 Archivos", "✏️ Datos"],
        format_func=lambda o: {"👥 Equipo": t(":material/groups: Team"),
                               "💰 Gastos": t(":material/payments: Expenses"),
                               "🦺 Pre-Start": t(":material/health_and_safety: Pre-Start"),
                               "📎 Archivos": t(":material/folder: Files"),
                               "✏️ Datos": t(":material/edit: Data")}.get(o, o),
        default="👥 Equipo", key="cpxseg_loc_sec", label_visibility="collapsed",
        persist_state="session")
    _sec = _sec or "👥 Equipo"

    if _sec == "👥 Equipo":
        a, b = st.columns([3, 2])
        with a:
            _loc_equipo(pid, grupo)
        with b:
            st.markdown(t("#### :material/badge: Permanently assigned"))
            _ppl = _loc_personas(prj)
            if _ppl:
                _nm = _etq_us(_ppl)                       # v564 · nombres, no logins
                for u in _ppl:
                    st.markdown(f"· {_nm.get(u, u)}")
                st.caption(t("They can always clock in here. For a single day, assign it from Planning."))
            else:
                st.caption(t("Nobody permanently assigned. Only those who have it set for today in Planning will be able to clock in."))
            _alerts_section(pid, grupo, project_name=prj.get("Name"))
    elif _sec == "💰 Gastos":
        render_expenses(pid, grupo, can_delete=True, key_prefix="loc", ver_costos=True)
    elif _sec == "🦺 Pre-Start":
        _loc_prestarts(pid, prj)
    elif _sec == "📎 Archivos":
        _archivos_section(pid)
    else:
        _editar_localizacion(pid, grupo, prj)


def _editar_localizacion(pid, grupo, prj):
    campos = _field_users(grupo)
    _actuales = _loc_personas(prj)
    # Fuera del form: para avisar en vivo de contacto/credenciales al asignar (v149).
    # ⚠️ v564 · por su NOMBRE y sin «Select all» (asignaría y avisaría a todo el campo)
    _opc = sorted(set(campos) | set(_actuales) | set(st.session_state.get(f"eloc_asg_{pid}") or []))
    _nm_opc = _etq_us(_opc)
    edicion.seguir(f"eloc_asg_{pid}", _actuales, edicion.mezclar_lista)              # v771 · PRA-05, como en una obra
    _asg = st.multiselect(t(":material/engineering: Who normally works here"),
                          _opc, key=f"eloc_asg_{pid}",
                          format_func=lambda u: _nm_opc.get(u, u), select_all=False)
    _nuevos = [u for u in _asg if u not in _actuales]
    if _nuevos:
        _avisar_asignados(_nuevos, grupo, exclude_pid=pid)

    # ⚠️ v564 · la dirección y el pin se podían poner SOLO al crearla: Data no los
    # ofrecía. Mismo buscador que la ficha de una obra (fuera del form: necesita reruns).
    from core import location_ui
    # Abierto si aún no tiene pin; la condición va en la clave (v547: con clave, Streamlit
    # solo respeta `expanded` la primera vez).
    _sin_pin = location_ui.to_float(prj.get("Lat")) is None
    with st.expander(t("Where it is (map pin)"), icon=":material/map:",
                     expanded=_sin_pin, key=f"exp_eloc_ubic_{pid}_{_sin_pin}"):
        _plat, _plng = location_ui.location_picker(
            f"elocloc_{pid}", lat=location_ui.to_float(prj.get("Lat")),
            lng=location_ui.to_float(prj.get("Lng")), direccion=str(prj.get("Location", "")))
    # Solo la dirección CONFIRMADA por el buscador (`_addr`), nunca la caja a medias (v419).
    _ubic = (str(st.session_state.get(f"elocloc_{pid}_addr") or "").strip()
             or str(prj.get("Location", "") or ""))

    with st.form(f"eloc_form_{pid}", enter_to_submit=False):
        edicion.seguir(f"eloc_nom_{pid}", str(prj.get("Name", "")))
        nom = st.text_input(t("Name *"), key=f"eloc_nom_{pid}")
        c1, c2 = st.columns(2)
        _tp = str(prj.get("Type", "")) or P.TIPOS_INTERNOS[0]
        # ⚠️ La pertenencia se pregunta con `es_interno`, la definición ÚNICA, no
        # comparando contra la lista aquí — el guardián de v422 lo exige, y con razón:
        # así solo hay un sitio donde cambiar qué cuenta como interno.
        edicion.seguir(f"eloc_tipo_{pid}", _tp if P.es_interno(_tp) else P.TIPOS_INTERNOS[0], opciones=P.TIPOS_INTERNOS)
        tipo = c1.selectbox(t("Type *"), P.TIPOS_INTERNOS, key=f"eloc_tipo_{pid}", format_func=_etq)
        # ⚠️ De LISTA como todo lo demás. Aquí NO se filtra por «campo»: una oficina
        # o un almacén los suele llevar alguien de administración.
        _us_loc = _usuarios_de(grupo)
        _us_loc = [u for u in P.head_installers(prj) if u not in _us_loc] + list(_us_loc)      # v777 · PRA-15: el guardado se conserva
        _resp0 = P.head_installers(prj)
        edicion.seguir(f"eloc_resp_{pid}", _resp0, edicion.mezclar_lista, _us_loc)
        resp = c2.multiselect(t("Person in charge"), _us_loc,
                              format_func=lambda u: _etq_us(_us_loc).get(u, u),
                              key=f"eloc_resp_{pid}", select_all=False)
        # ⚠️ «Cerrada» es el estado propio de una localización (v422): no tiene avance,
        # así que «En pausa»/«Completado» no significan nada aquí.
        _est_act = str(prj.get("ManualStatus", "")) or ""
        _opts = ["", P.INTERNO_CERRADA, P.ARCHIVADO]
        _opts, _est_i = ui.opciones_con_actual(_opts, _est_act)    # v487: se conserva
        # v564 · la ayuda dice lo que pasa DE VERDAD (antes prometía que la archivada
        # desaparecía de la lista, y no desaparecía)
        edicion.seguir(f"eloc_est_{pid}", _opts[_est_i], opciones=_opts)
        est = st.selectbox(t("Status"), _opts,
                           format_func=lambda v: {"": t("Open"),
                                                  P.INTERNO_CERRADA: t("Closed"),
                                                  P.ARCHIVADO: t("Archived")}.get(v, v),
                           key=f"eloc_est_{pid}",
                           help=t("Closed = no longer used, but it stays in the list with its history. Archived = it leaves the list; «Show archived» brings it back."))
        edicion.seguir(f"eloc_ins_{pid}", str(prj.get("Instructions", "")))
        instr = st.text_area(t(":material/push_pin: Instructions / notes"), key=f"eloc_ins_{pid}")
        _guardar = st.form_submit_button(t(":material/save: Save"), type="primary",
                                         width="stretch")
    if _guardar:
        if not nom.strip():
            st.error(t("The name is required."))
            return
        _bajas = [u for u in _actuales if u not in _asg]
        _camb = edicion.cambiado(                                       # v771 · solo lo que cambió
            dict(prj, HeadInstallers=";".join(resp) if set(resp) == set(_resp0) else prj.get("HeadInstallers", "")), {
                "Name": nom.strip(), "Type": tipo,
                "HeadInstallers": ";".join(resp), "Instructions": instr,
                "ManualStatus": est,
                "Status": P.derive_estado(0, est, tipo),
                "Location": _ubic,
                "Lat": "" if _plat is None else _plat,
                "Lng": "" if _plng is None else _plng,
            })
        if not _camb and not _nuevos and not _bajas:
            flash.info(t("No changes to save."))
            st.rerun()
        _ok, _msg = P.update_project(pid, _camb, **({"sobre": {"FieldAssigned": P.altas_bajas(_nuevos, _bajas)}}
                                                    if _nuevos or _bajas else {}))
        if not _ok:
            st.error(_msg)
            return
        if _nuevos:
            _notificar_asignados(_nuevos, {"ID": pid, "Name": nom.strip(),
                                           "Location": _ubic, "Group": grupo})
        flash.exito(t("Location updated."))
        st.rerun()


def _loc_kpis(vis, horas, costos):
    """Las 3 tarjetas de la lista, ACTIVAS (v564, «elementos activos»): tocar una enseña
    su desglose por localización, con datos que ya están calculados (0 lecturas nuevas).
    Antes eran 4 tarjetas pasivas, y la de «Locations» decía «0 · of 1»: el recuento va
    ahora en la cabecera de la lista."""
    from core import theme
    _h = sum(float(horas.get(str(p.get("ID")), 0) or 0) for p in vis)
    _g = sum(float((costos.get(str(p.get("ID")), {}) or {}).get("total", 0) or 0) for p in vis)
    _n = len({u for p in vis for u in _loc_personas(p)})
    k1, k2, k3 = st.columns(3)
    _sel = st.session_state.get("_loc_kpi")
    for _col, slug, lbl, val, pie in (
            # v565 · pies que CABEN (medidos en producción, Source Sans 12 px): «assigned on a
            # regular basis» medía 136 px en un hueco de 115 y salía «…»; «not charged to any
            # job», 113 en 113.
            (k1, "horas", t("Hours worked"), _horas_txt(_h), t("not on any project")),
            (k2, "gasto", t("Overhead spend"), theme.dinero(_g, 0), t("never invoiced")),
            (k3, "gente", t("People"), str(_n), t("assigned here"))):
        if _col.button(f"{lbl}\n\n{val}\n\n{pie}", key=f"cpxkpi_loc_{slug}", width="stretch"):
            st.session_state["_loc_kpi"] = None if _sel == slug else slug
            st.rerun()
    if _sel not in ("horas", "gasto", "gente"):
        return
    _filas = []
    for p in vis:
        pid = str(p.get("ID", ""))
        nom = str(p.get("Name") or pid)
        if _sel == "horas":
            _v = float(horas.get(pid, 0) or 0)
            _filas.append((_v, f"{nom}: **{_horas_txt(_v)}**"))
        elif _sel == "gasto":
            _v = float((costos.get(pid, {}) or {}).get("total", 0) or 0)
            _filas.append((_v, f"{nom}: **{theme.dinero(_v, 0)}**"))
        else:
            _ppl = _loc_personas(p)
            _nm = _etq_us(_ppl)
            _filas.append((len(_ppl), f"{nom}: " + (", ".join(_nm.get(u, u) for u in _ppl)
                                                     or t("nobody"))))
    with st.container(border=True, key="loc_kpi_detalle"):
        for _v, txt in sorted(_filas, key=lambda x: -x[0]):
            st.markdown(f"· {txt}")


def render_localizaciones(grupo: str):
    """🏢 Localizaciones internas: oficina, almacén, taller.

    ⚠️ SIN título propio: `home_ui._sub_header` ya pinta «Proyectos · Localizaciones».
    Repetirlo ha pasado cuatro veces (v212, v291, v314, v319).
    """
    _abierta = st.session_state.get("_loc_open")
    if _abierta:
        _detalle_localizacion(str(_abierta), grupo)
        return

    locs, horas, costos, alarmas = _loc_datos(grupo)
    # ⚠️ v564 · la ARCHIVADA sale de la lista (la ayuda del estado lo prometía y no
    # pasaba) y vuelve con «Show archived»: sin eso no habría forma de recuperarla.
    _arch = [p for p in locs if _loc_archivada(p)]
    _vis = [p for p in locs if not _loc_archivada(p)]
    _ver_arch = False
    if _arch:
        _ver_arch = st.toggle(t("Show archived ({n})").replace("{n}", str(len(_arch))),
                              key="loc_ver_arch")

    # v564 · sin ninguna: ni 4 tarjetas a 0 que no dicen nada, ni el alta plegada
    if not _vis and not _ver_arch:
        st.info(t(":material/info: No locations yet. Create the office or the store below so the team can clock in, do their pre-start and charge costs to it."))
        _nueva_localizacion_form(grupo, abierto=True)
        return

    if st.session_state.get("_loc_fallos"):
        # v767 · AIL05: lo que no se pudo leer, a la vista (las cifras de abajo saldrían a 0)
        st.warning(t(":material/sync_problem: The {x} could not be read right now, so the figures below may show 0. "
                     "Try again in a minute.",
                     x=t("hours and costs") if len(st.session_state["_loc_fallos"]) > 1
                     else {"hours": t("hours"), "costs": t("costs")}.get(st.session_state["_loc_fallos"][0], "")))
    if _vis:
        _loc_kpis(_vis, horas, costos)
    st.caption(t("Offices, stores and workshops: this is where people clock in, do the pre-start and charge admin costs. **They have no schedule and no progress, and their cost is never charged to a project or job or invoiced to a client.**"))
    _abiertas = sum(1 for p in _vis if str(p.get("Status")) == P.INTERNO_ABIERTA)
    _cerradas = len(_vis) - _abiertas
    # v782 · B16 (AI26 de Codex): el total cuenta las que se ven («1 · 1 open · 1 archived» con dos en la lista)
    _cab = t("**Locations — {n}** · {a} open").replace("{n}", str(len(_vis) + (len(_arch) if _ver_arch else 0))).replace("{a}", str(_abiertas))
    if _cerradas:
        _cab += " · " + t("{c} closed").replace("{c}", str(_cerradas))
    # v565 · con «Show archived», la cabecera las cuenta: decía «0 · 0 open» enseñando una
    if _ver_arch and _arch:
        _cab += " · " + t("{n} archived").replace("{n}", str(len(_arch)))
    st.markdown(_cab)
    _cartera_localizaciones(_vis + (_arch if _ver_arch else []), grupo, horas, costos, alarmas)
    _nueva_localizacion_form(grupo)
