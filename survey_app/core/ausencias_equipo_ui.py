# -*- coding: utf-8 -*-
"""Absences de la oficina: las cifras, el calendario del equipo y los saldos (v785, parte 7 del repaso visual).

`ausencias_ui.render_bandeja` monta la pantalla; aquí está lo que mira a TODA la gente a la vez:
- `cifras`: qué espera, quién falta hoy, con cuántos se cuenta, el próximo festivo y el próximo cierre. Cada una lleva a lo suyo.
- `calendario`: personas × días. Los festivos y los cierres, en bandas; las ausencias, en barras; arriba, cuántos de la cuadrilla
  quedan cada día. Tocar una barra la abre debajo, con «Change dates» y «Cancel it».
- `saldos`: lo que le queda a cada persona en su año de vacaciones.

⚠️ La barra lleva el ID de la ausencia, y la fila el login: dos personas pueden llamarse igual (`auth.etiqueta_usuarios`).
⚠️ Los comentarios del estilo van aquí y no dentro de la cadena, y las clases en inglés (trampa 61). El calendario no se dibuja con
el español de Vega: los días y los meses salen de `t()`, en un mapa que se le da hecho."""
import html
import json
from datetime import date, timedelta

import streamlit as st

from core import ausencias as AU
from core import cierres, clock
from core import condiciones as CD
from core import dias_empresa as DE
from core import pasada, presencia
from core import theme as T
from core.i18n import t
from core.maps import literal_md
from core.num import parse_date

DIAS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MESES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
GRIS_BARRA = "#7f8c8d"          # el día libre: ni aviso ni marca
MORADO = "#8e44ad"              # el día que paga la empresa (de la PALETA)
B_FINDE, B_FESTIVO, B_CIERRE, B_TRABAJA = "#f1f3f6", "#cfe3f5", "#e4dcf3", "#ffffff"
COLOR = {AU.VACACIONES: T.AZUL, AU.ENFERMEDAD: T.ROJO, AU.LIBRE: GRIS_BARRA, AU.EMPRESA: MORADO, AU.PENDIENTE: T.AMBAR}
FILA_PX = 26                    # el alto de una persona en el calendario
DIA_PX = 17                     # con menos ancho por día, dos cifras seguidas se pisan (v786, medido: «28» son 13 px)
POCA = 0.7                      # por debajo de esta parte de la cuadrilla, el número sale en rojo
_VISTOS = 7                     # los saldos de entrada; el resto, con un botón

# Las cifras son botones sin caja (como en Operations); la fila se parte por el ancho del BLOQUE, no de la pantalla (v741). En el
# móvil, cada solicitud lleva su texto a lo ancho y los dos botones uno al lado del otro. La barra de herramientas de la gráfica
# (descargar, ampliar) tapaba «2 weeks | 4 weeks».
CSS = f"""<style>
.st-key-aus_top{{container-type:inline-size}}
[class*="st-key-absk_"] button{{background:transparent!important;border:0!important;box-shadow:none!important;
  justify-content:flex-start!important;text-align:left!important;padding:2px 8px!important;width:100%!important;min-height:36px!important}}
[class*="st-key-absk_"] button>div{{justify-content:flex-start!important;width:100%!important}}
[class*="st-key-absk_"] button p{{margin:0!important;text-align:left!important}}
[class*="st-key-absk_"] button p:first-child{{font-size:{T.FS_H3}px!important;font-weight:800!important;color:{T.TXT}!important;
  line-height:1.25!important;white-space:nowrap!important}}
[class*="st-key-absk_"] button p:last-child{{font-size:{T.FS_MD}px!important;color:{T.GRIS_TXT}!important}}
[class*="st-key-absk_"] button:hover p:first-child{{color:{T.AZUL}!important}}
.st-key-aus_top [data-testid="stColumn"]:not(:nth-last-child(-n+2)){{border-right:1px solid {T.BORDE}}}
@container (max-width:860px){{
 .st-key-aus_top [data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important;row-gap:.5rem!important}}
 .st-key-aus_top [data-testid="stColumn"]{{flex:0 1 calc(33.3% - 1rem)!important;min-width:calc(33.3% - 1rem)!important;
   border-right:0!important}}
 .st-key-aus_top [data-testid="stColumn"]:last-child{{flex:1 1 100%!important}}
}}
@container (max-width:520px){{
 .st-key-aus_top [data-testid="stColumn"]{{flex:0 1 calc(50% - .5rem)!important;min-width:calc(50% - .5rem)!important}}
}}
.abs-hr{{padding-bottom:6px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:2px 10px}}
.abs-h{{font-size:{T.FS_XL}px;font-weight:700;color:{T.TXT}}}
.abs-cap{{font-size:{T.FS_MD}px;color:{T.GRIS_TXT}}}
.abs-r{{padding-bottom:14px;line-height:1.4;font-size:{T.FS_BASE}px;color:{T.TXT}}}
.abs-r small{{display:block;font-size:{T.FS_MD}px;color:{T.GRIS_TXT}}}
.abs-r small.w{{color:{T.AMBAR_TXT}}} .abs-r small.x{{color:{T.ROJO};font-weight:600}}
.abs-dot{{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}}
.abs-t{{width:100%;border-collapse:collapse;font-size:{T.FS_BASE}px}}
.abs-t th{{text-align:right;font-size:{T.FS_SM}px;font-weight:600;color:{T.GRIS_TXT};padding:4px 6px}}
.abs-t td,.abs-t th{{border:0!important}}
.abs-t td{{text-align:right;padding:6px;border-top:1px solid {T.BORDE}!important;white-space:nowrap}}
.abs-t td:first-child,.abs-t th:first-child{{text-align:left;padding-left:0;white-space:normal}}
.abs-t td.z{{color:{T.ROJO};font-weight:700}}
.abs-t td small{{display:block;font-size:{T.FS_SM}px;color:{T.GRIS_TXT};white-space:nowrap}}
.abs-d{{display:flex;gap:10px;font-size:{T.FS_BASE}px;align-items:baseline;color:{T.TXT}}}
.abs-d .f{{min-width:104px;font-weight:600}} .abs-d .n{{flex:1}}
.abs-l{{columns:2 260px;column-gap:26px;margin-bottom:14px}} .abs-l .abs-d{{break-inside:avoid}}
.abs-d .p{{color:{T.GRIS_TXT};font-size:{T.FS_MD}px;text-align:right}}
.abs-ley{{padding-bottom:12px;font-size:{T.FS_MD}px;color:{T.GRIS_TXT};display:flex;flex-wrap:wrap;gap:4px 14px}}
.st-key-aus_cal_bar{{justify-content:flex-end}}
.st-key-cpx_aus_cal [data-testid="stElementToolbar"]{{display:none!important}}
[data-testid="stLayoutWrapper"]+[data-testid="stLayoutWrapper"]>:is([class*="st-key-auspend_"],[class*="st-key-cpd_row_"]){{
  border-top:1px solid {T.BORDE}}}
[class*="st-key-auspend_"]{{padding-top:8px}}
[class*="st-key-cpd_row_"]{{padding:3px 0}}
[class*="st-key-cpd_line_"] [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap!important;gap:4px!important}}
[class*="st-key-cpd_line_"] [data-testid="stColumn"]{{min-width:0!important}}
[class*="st-key-cpd_line_"] [data-testid="stColumn"]:last-child{{flex:0 0 34px!important;width:34px!important}}
[class*="st-key-cpd_line_"] [data-testid="stMarkdownContainer"]{{margin-bottom:0!important}}
[class*="st-key-cpd_see_"] button{{min-height:30px!important;padding:0!important}}
[class*="st-key-cpd_line_"]{{position:relative}}
[class*="st-key-cpd_line_"] [data-testid="stElementContainer"]{{position:static!important}}
[class*="st-key-cpd_see_"] button::after{{content:"";position:absolute;inset:0}}
[class*="st-key-cpd_see_"] button:active{{transform:none!important}}
[class*="st-key-cpd_line_"]:has(button:hover) .abs-d .n{{color:{T.AZUL}}}
@media(max-width:640px){{
 [class*="st-key-auspend_"] [data-testid="stHorizontalBlock"]{{flex-direction:row!important;flex-wrap:wrap!important;gap:6px 10px}}
 [class*="st-key-auspend_"] [data-testid="stColumn"]{{flex:1 1 30%!important;min-width:0!important}}
 [class*="st-key-auspend_"] [data-testid="stColumn"]:nth-child(4){{flex:0 0 30px!important}}
 [class*="st-key-auspend_"] [data-testid="stColumn"]:first-child{{flex:1 1 100%!important}}
 .st-key-aus_cal_bar{{justify-content:flex-start}}
 [class*="st-key-aus_alta_who_"] button{{padding-left:10px;padding-right:10px}}
 .abs-d .f{{min-width:92px}}
}}
</style>"""


# ── Textos ───────────────────────────────────────────────────────
def dia(d) -> str:
    """«Fri 25/12», como en Next 7 days."""
    return f"{t(DIAS[d.weekday()])[:3]} {d:%d/%m}"


def rango(a, b) -> str:
    a, b = parse_date(a), parse_date(b)
    if not a or not b:
        return "—"
    return dia(a) if a == b else f"{dia(a)} → {dia(b)}"


def corto(a, b) -> str:
    """«29/12 → 08/01», para una cifra."""
    return dia(a) if a == b else f"{a:%d/%m} → {b:%d/%m}"


def titulo(texto, sub="", junto=False) -> None:
    """El título de un bloque y, a la derecha (o al lado, con `junto`), lo que lo acompaña."""
    st.markdown(f"<div class='abs-hr'{' style=\"justify-content:flex-start\"' if junto else ''}><span class='abs-h'>{html.escape(texto)}</span>"
                + (f"<span class='abs-cap'>{html.escape(sub)}</span>" if sub else "") + "</div>", unsafe_allow_html=True)


def fila(r, pie=()) -> str:
    """Una ausencia en una línea, para dentro de `.abs-r`: su color, quién, qué, cuándo y cuántos días; debajo, `pie` = `[(texto, clase)]`."""
    _esc, dias = html.escape, len(AU.dias_de(r)) or int(float(r.get("Days") or 0))
    return (f"<div class='abs-r'>{punto(COLOR.get(str(r.get('Type')), GRIS_BARRA))}<b>{_esc(str(r.get('Name')))}</b> · "
            f"{_esc(AU.nombre_tipo(r.get('Type')))} · {_esc(rango(r.get('From'), r.get('To')))} · "
            + (t("1 day") if dias == 1 else t("{n} days", n=dias))
            + "".join(f"<small class='{c}'>{_esc(x)}</small>" for x, c in pie if x) + "</div>")


def flecha(abierta) -> str:
    """El icono del botón que abre y cierra lo de debajo."""
    return ":material/expand_less:" if abierta else ":material/expand_more:"


def punto(color) -> str:
    return f"<span class='abs-dot' style='background:{color}'></span>"


# ── La gente ─────────────────────────────────────────────────────
def gente(grupo) -> list:
    """`[{usuario, nombre, campo, ficha}]`: quien trabaja hoy en la empresa, el campo primero. El nombre lleva el login si se repite."""
    def _calcula():
        from core import auth
        us = cierres.plantilla(grupo)
        et = auth.etiqueta_usuarios(us)
        g = [{"usuario": str(u["User"]), "nombre": et.get(str(u["User"])) or str(u["User"]), "campo": str(u.get("Role", "")) == "field",
              "ficha": u} for u in us]
        return sorted(g, key=lambda x: not x["campo"])
    return pasada.memo(("aus_gente", str(grupo)), _calcula)


def _dias_fuera(grupo) -> dict:
    """`{usuario: {día}}` de lo aprobado (lo que espera decisión todavía cuenta como que viene)."""
    return {u: set(v) for u, v in presencia.por_dia(grupo, AU.APROBADA).items()}      # v787 · la misma cuenta que el tablero


def disponibles(grupo, d, sin=()) -> tuple:
    """`(con cuántos de campo se cuenta ese día, de cuántos)`. `sin` = los que además faltarían (lo que se está a punto de añadir)."""
    fuera, n, total = _dias_fuera(grupo), 0, 0
    for g in gente(grupo):
        if not g["campo"] or not CD.en_plantilla(g["ficha"], d, True):
            continue
        total += 1
        n += not (d in fuera.get(g["usuario"], ()) or g["usuario"] in sin or DE.libra(grupo, g["usuario"], d))
    return n, total


# ── Las cifras ───────────────────────────────────────────────────
def cifras(grupo, pend, fuera_hoy, al_anadir) -> None:
    """Las cinco cifras y «Add time off». `al_anadir(modo)` abre la ventana."""
    hoy = clock.today(grupo)
    n, total = disponibles(grupo, hoy)
    fest = next(((d, x) for d, x in sorted(DE.festivos(grupo).items()) if d >= hoy), None)
    cier = next((r for r in DE.list_group(grupo, desde=hoy, clase=DE.CIERRE)), None)
    ver = st.session_state.get("_aus_kpi", "")
    trabaja = DE.es_laborable(grupo, hoy)
    items = [("wait", str(len(pend)), t("to approve"), t("See them")),
             ("today", str(len(fuera_hoy)), t("away today"), t("See who")),
             ("crew", t("{n} of {m}", n=n, m=total) if trabaja or n else "–", t("crew available"), t("See who")),
             ("holiday", dia(fest[0]) if fest else t("None loaded"), t("next public holiday"), t("See the company days")),
             ("shutdown", corto(*DE._rango(cier)) if cier else t("None"), t("next shutdown"),
              t("See the company days") if cier else t("Close the company some days"))]
    if pend:
        st.markdown(f"<style>.st-key-absk_wait button p:first-child{{color:{T.AMBAR_TXT}!important}}</style>", unsafe_allow_html=True)
    with st.container(key="aus_top"):
        cols = st.columns([1, 1, 1.15, 1.35, 1.45, 1.35], vertical_alignment="center")
        for col, (k, v, etq, ayuda) in zip(cols, items):
            if col.button(f"{v}\n\n{etq}", key=f"absk_{k}", width="stretch", help=ayuda):
                if k == "wait":
                    st.session_state["_bajar_cpx_aus_wait"] = True
                elif k in ("today", "crew"):
                    st.session_state["_aus_kpi"] = "" if ver == k else k
                elif k == "holiday" and not fest and DE.por_cargar(grupo):
                    al_anadir("festivos")
                elif k == "shutdown" and not cier:
                    al_anadir("empresa")
                else:
                    st.session_state["_bajar_cpx_aus_company"] = True
                st.rerun()
        if cols[-1].button(t(":material/add: Add time off"), type="primary", width="stretch", key="aus_add"):
            al_anadir("persona")
            st.rerun()
    if ver in ("today", "crew"):
        with st.container(border=True):
            _quien(grupo, ver, fuera_hoy, hoy)


def _quien(grupo, ver, fuera_hoy, hoy) -> None:
    if ver == "today":
        if not fuera_hoy:
            st.caption(t("Nobody is away today."))
        for r in fuera_hoy:
            st.markdown(f"**{literal_md(r.get('Name'))}** · {AU.nombre_tipo(r.get('Type'))} · {rango(r.get('From'), r.get('To'))}")
        return
    r = DE.de_dia(grupo, hoy)
    if r:
        st.caption(t("The company does not work today: {n}.", n=literal_md(r.get("Name"))))
    fuera = _dias_fuera(grupo)
    crew = [g for g in gente(grupo) if g["campo"]]
    si = [g["nombre"] for g in crew if hoy not in fuera.get(g["usuario"], ()) and not DE.libra(grupo, g["usuario"], hoy)]
    no = [g["nombre"] for g in crew if g["nombre"] not in si]
    if si:
        st.markdown(t(":material/check: Available: ") + literal_md(", ".join(si)))
    if no:
        st.markdown(t(":material/event_busy: Away: ") + literal_md(", ".join(no)))


# ── El calendario ────────────────────────────────────────────────
def _movil() -> bool:
    """¿Lo abre un teléfono? Solo decide con cuántas semanas EMPIEZA el calendario (2 en vez de 4)."""
    try:
        return "Mobi" in str(st.context.headers.get("User-Agent", ""))
    except Exception:
        return False


def datos_calendario(grupo, ini, dias) -> dict:
    """Lo que se dibuja, sin dibujar nada: `{orden, eje, etiquetas, fondo, trabajan, barras, disponibles}`."""
    from core import auth
    todos = gente(grupo)
    nom = {g["usuario"]: g["nombre"] for g in todos}
    fechas = [ini + timedelta(days=k) for k in range(dias)]
    fin = fechas[-1]
    vivas = [a for a in AU.list_group(grupo) if str(a.get("Status", "")) in AU.VIGENTES and not str(a.get("CompanyDay", "") or "").strip()
             and (parse_date(a.get("From")) or date.max) <= fin and (parse_date(a.get("To")) or date.min) >= ini]
    # quien ya no trabaja aquí pero tiene días en lo que se ve, también sale
    idos = [str(a.get("User", "")) for a in vivas if str(a.get("User", "")) not in nom]
    if idos:
        fichas = {str(u.get("User", "")): u for u in auth.list_users(grupo)}
        for u in dict.fromkeys(idos):
            nom[u] = str((fichas.get(u) or {}).get("Name") or u) + f" ({u})"
    fondo, trabajan, barras, disp = [], [], [], []
    for d in fechas:
        r = DE.de_dia(grupo, d)
        # el fin de semana dentro de un cierre sigue siendo fin de semana: nadie gasta un día en él
        que = ("holiday" if r and str(r.get("Kind")) == DE.FESTIVO else "weekend" if d.weekday() > 4 else "closed" if r else "")
        if que:
            fondo.append({"dia": d.isoformat(), "que": que, "txt": t("Weekend") if que == "weekend" else str(r.get("Name", ""))})
        if r and que != "weekend":                               # quien trabaja ese cierre, en blanco sobre la franja
            trabajan += [{"quien": u, "dia": d.isoformat(), "que": "works", "txt": t("{n}: works that day", n=nom[u])}
                         for u in DE.exceptos(r) if u in nom]
        if d.weekday() < 5:
            n, total = disponibles(grupo, d)
            disp.append({"dia": d.isoformat(), "n": "–" if r and not n else str(n), "bajo": bool(not r and n < POCA * total)})
    for a in vivas:
        u, esp = str(a.get("User", "")), str(a.get("Status", "")) == AU.PENDIENTE
        for d in AU.dias_de(a):
            if ini <= d <= fin:                                  # `dias_de` ya no trae los festivos; un cierre no tapa lo que ya tenía
                barras.append({"id": str(a.get("ID", "")), "quien": u, "dia": d.isoformat(),
                               "que": AU.PENDIENTE if esp else str(a.get("Type", "")), "nombre": nom[u],
                               "txt": f"{AU.nombre_tipo(a.get('Type'))} · {rango(a.get('From'), a.get('To'))} · "
                                      + (t("waiting for approval") if esp else t("approved"))})
    etiquetas = {}
    for i, d in enumerate(fechas):
        etiquetas[d.isoformat()] = [t(MESES[d.month - 1])[:3] if i == 0 or d.day == 1 else "", t(DIAS[d.weekday()])[0], f"{d:%d}"]
    return {"orden": list(nom), "nombres": nom, "eje": [d.isoformat() for d in fechas], "etiquetas": etiquetas, "fondo": fondo,
            "trabajan": trabajan, "barras": barras, "disponibles": disp}


def _por_semana(disponibles) -> list:
    """De cada semana, el día con MENOS gente, puesto en su miércoles: lo que cabe cuando un número por día no cabe."""
    sem = {}
    for d in disponibles:
        f = parse_date(d["dia"])
        sem.setdefault(f - timedelta(days=f.weekday()), []).append(d)
    out = []
    for lun, l in sem.items():
        m = min((d for d in l if d["n"].isdigit()), key=lambda d: int(d["n"]), default={"n": "–", "bajo": False})
        out.append({"dia": (lun + timedelta(days=2)).isoformat(), "n": m["n"], "bajo": any(d["bajo"] for d in l)})
    return out


def _solo_lunes(etiquetas) -> dict:
    """El eje estrecho: la fecha de cada lunes, con el mes cuando cambia de un lunes a otro."""
    out, mes = {}, 0
    for k, e in etiquetas.items():
        f = parse_date(k)
        if f.weekday():
            out[k] = ["", "", ""]
            continue
        out[k] = [t(MESES[f.month - 1])[:3] if f.month != mes else "", *e[1:]]
        mes = f.month
    return out


def grafica(x, movil=False):
    """La gráfica de esos datos. La clave de cada fila es el login; el nombre lo pone el eje. En el móvil la columna de los nombres se
    estrecha: con 13 px por día, los «10» de gente disponible salían pegados («101010»).
    v786 · y con cuatro semanas en el móvil quedan 8 px por día. `width` es el ancho de la gráfica YA pintada: decide el navegador, a cualquier
    tamaño de ventana. Estrecho: la fecha solo en los lunes, y de la gente, el día con menos de cada semana."""
    import altair as alt
    import pandas as pd
    ARRIBA = "·crew"                                            # ningún login lleva «·»
    orden = [ARRIBA] + x["orden"]
    nombres = {ARRIBA: t("Crew available"), **x["nombres"]}
    ESTRECHO = f"width < {DIA_PX * len(x['eje'])}"
    X = alt.X("dia:N", sort=x["eje"], scale=alt.Scale(domain=x["eje"], paddingInner=0.0),
              axis=alt.Axis(orient="top", title=None, labelAngle=0, labelExpr=f"({ESTRECHO} ? {json.dumps(_solo_lunes(x['etiquetas']))} : {json.dumps(x['etiquetas'])})[datum.value]", ticks=False,
                            domain=False, labelFontSize=T.FS_XS, labelPadding=30, labelColor=T.GRIS_TXT, labelOverlap=False,
                            labelFlush=False, labelBound=False))
    Y = alt.Y("quien:N", sort=orden, scale=alt.Scale(domain=orden),
              axis=alt.Axis(title=None, ticks=False, domain=False, labelFontSize=T.FS_MD, labelColor=T.TXT, labelLimit=88 if movil else 130,
                            labelPadding=4 if movil else 8, labelFlush=False,        # v786 · con él, la primera fila salía más baja que sus cifras
                            grid=False, labelExpr=f"{ESTRECHO} && datum.value === {json.dumps(ARRIBA)} ? {json.dumps(t('Crew, at least'))} : "
                                                  f"({json.dumps(nombres)})[datum.value]"))
    color = alt.Scale(domain=["weekend", "holiday", "closed", "works", *COLOR],
                      range=[B_FINDE, B_FESTIVO, B_CIERRE, B_TRABAJA, *COLOR.values()])
    toque = alt.selection_point(name="celda", fields=["id"], on="click")
    vacia = [{"id": "", "quien": "", "dia": "", "que": "", "nombre": "", "txt": ""}]
    capas = [
        alt.Chart(pd.DataFrame(x["fondo"] or [{"dia": "", "que": "", "txt": ""}])).mark_rect().encode(
            x=X, color=alt.Color("que:N", scale=color, legend=None), tooltip=[alt.Tooltip("txt:N", title=" ")]),
        alt.Chart(pd.DataFrame(x["trabajan"] or [{"quien": "", "dia": "", "que": "", "txt": ""}])).mark_rect().encode(
            x=X, y=Y, color=alt.Color("que:N", scale=color, legend=None), tooltip=[alt.Tooltip("txt:N", title=" ")]),
        alt.Chart(pd.DataFrame([{"quien": u} for u in x["orden"]] or [{"quien": ""}])).mark_rule(
            color=T.BORDE, yOffset=-FILA_PX / 2).encode(y=Y),
        alt.Chart(pd.DataFrame(x["barras"] or vacia)).mark_rect(height=alt.RelativeBandSize(0.68), cursor="pointer").encode(
            x=X, y=Y, color=alt.Color("que:N", scale=color, legend=None),
            # la tocada se queda entera y las demás se apagan: con trece filas no se sabía cuál se había abierto debajo
            opacity=alt.condition(toque, alt.value(1), alt.value(0.35)),
            tooltip=[alt.Tooltip("nombre:N", title=t("Who")), alt.Tooltip("txt:N", title=t("What"))]).add_params(toque)]
    for cifras, se_ve in ((x["disponibles"], f"{ESTRECHO} ? 0 : 1"), (_por_semana(x["disponibles"]), f"{ESTRECHO} ? 1 : 0")):
        capas.append(alt.Chart(pd.DataFrame([{**d, "quien": ARRIBA} for d in cifras] or [{"dia": "", "n": "", "bajo": False, "quien": ARRIBA}]))
                     .mark_text(fontSize=T.FS_XS if movil else T.FS_SM, fontWeight=600, opacity=alt.expr(se_ve)).encode(
            x=X, y=Y, text="n:N", color=alt.condition("datum.bajo", alt.value(T.ROJO), alt.value(T.GRIS_TXT))))
    return alt.layer(*capas).properties(height=FILA_PX * len(orden) + 46).configure_view(stroke=None)


def _elegida(ev) -> str:
    """El ID de la ausencia tocada en la gráfica, o ""."""
    try:
        s = (ev or {}).get("selection", {}).get("celda") or []
        return str(s[0].get("id") or "") if s else ""
    except Exception:
        return ""


def abrir_en(r) -> None:
    """A Planning → Absences, con esa ausencia abierta en su semana (v787: desde el tablero). Una solicitud, en su tarjeta de «To decide»,
    que es donde están «Approve» y «Reject». Quien llama relanza."""
    ss, aid = st.session_state, str(r.get("ID", ""))
    ss["_aus_cal_ini"], ss["_aus_cal_tocada"] = str(r.get("From", ""))[:10], ""
    if str(r.get("Status", "")) == AU.PENDIENTE:
        ss["_aus_detalle"], ss["_bajar_auspend"] = aid, aid
    else:
        ss["_aus_ver"] = aid
    ss["_admin_nav_pending"] = ("planificacion", "🌴 Ausencias")


def al_tablero(r) -> None:
    """A Planning → Panel, en la semana en que empieza esa ausencia (v787). Quien llama relanza."""
    from core import roster as R
    ss = st.session_state
    ss["ros_lunes"] = R.lunes_de(parse_date(r.get("From")) or clock.today(r.get("Group"))).isoformat()
    ss["cpxseg_vista"] = "📋 Tablero"
    ss["_admin_nav_pending"] = ("planificacion", "🎛 Panel")


def _mover(dias) -> None:
    ss = st.session_state
    ss.pop("_aus_ver", None)
    ss["_aus_cal_ini"] = "" if not dias else (_inicio(ss.get("_aus_cal_hoy")) + timedelta(days=dias)).isoformat()


def _inicio(hoy) -> date:
    """El lunes en el que empieza lo que se ve: el de esta semana, o donde lo haya dejado."""
    d = parse_date(st.session_state.get("_aus_cal_ini")) or hoy
    return d - timedelta(days=d.weekday())


def calendario(grupo, al_tocar) -> None:
    """`al_tocar(fila)` pinta la ausencia que se toca, debajo."""
    ss = st.session_state
    ss["_aus_cal_hoy"] = hoy = clock.today(grupo)
    if ss.get("aus_cal_sem") not in (2, 4):
        ss["aus_cal_sem"] = 2 if _movil() else 4
    with st.container(border=True, key="cpx_aus_cal"):
        c1, c2 = st.columns([1.7, 1.6], vertical_alignment="center")
        with c2.container(horizontal=True, key="aus_cal_bar", vertical_alignment="center"):
            semanas = int(ss["aus_cal_sem"])
            st.button(":material/chevron_left:", key="aus_cal_prev", help=t("Earlier"), on_click=_mover, args=(-7 * semanas,))
            st.button(t("Today"), key="aus_cal_now", on_click=_mover, args=(0,))
            st.button(":material/chevron_right:", key="aus_cal_next", help=t("Later"), on_click=_mover, args=(7 * semanas,))
            st.segmented_control(t("Weeks shown"), [2, 4], key="aus_cal_sem", required=True, label_visibility="collapsed",
                                 format_func=lambda n: t("{n} weeks", n=n))
        dias = 7 * int(ss["aus_cal_sem"])
        ini = _inicio(hoy)
        fin = ini + timedelta(days=dias - 1)
        with c1:
            titulo(t("Team calendar"), f"{ini:%d} {t(MESES[ini.month - 1])[:3]} – {fin:%d} {t(MESES[fin.month - 1])[:3]} {fin.year}", junto=True)
        x = datos_calendario(grupo, ini, dias)
        # la clave lleva lo que se ve (con otras fechas nace sin nada tocado) y una generación (tras cambiar o cancelar)
        ev = st.altair_chart(grafica(x, _movil()), width="stretch", on_select="rerun", selection_mode="celda",
                             key=f"aus_cal_{ini:%Y%m%d}_{dias}_{ss.get('_aus_cal_gen', 0)}")
        _id = _elegida(ev)
        if _id:
            ss.pop("_aus_ver", None)
        _id = _id or str(ss.get("_aus_ver") or "")          # v787 · la que se abrió desde el tablero, hasta que se toque otra
        r = next((a for a in AU.list_group(grupo) if str(a.get("ID", "")) == _id and str(a.get("Status", "")) in AU.VIGENTES), None)
        # lo que se abre va debajo de la gráfica, y con toda la plantilla caía fuera de la pantalla: la vista baja, una vez por toque
        if r and ss.get("_aus_cal_tocada") != _id:
            ss["_bajar_cpx_aus_calsel"] = True
        ss["_aus_cal_tocada"] = _id if r else ""
        if r:
            al_tocar(r)
        _leyenda(x)


def _leyenda(x) -> None:
    """Lo que hay a la vista, y siempre lo que se puede tocar."""
    hay = {b["que"] for b in x["barras"]} | {f["que"] for f in x["fondo"]}
    ley = [("holiday", t("Public holiday"), B_FESTIVO), ("closed", t("Company closed"), B_CIERRE),
           (AU.VACACIONES, AU.nombre_tipo(AU.VACACIONES), COLOR[AU.VACACIONES]),
           (AU.ENFERMEDAD, AU.nombre_tipo(AU.ENFERMEDAD), COLOR[AU.ENFERMEDAD]), (AU.LIBRE, AU.nombre_tipo(AU.LIBRE), COLOR[AU.LIBRE]),
           (AU.EMPRESA, AU.nombre_tipo(AU.EMPRESA), COLOR[AU.EMPRESA]), (AU.PENDIENTE, t("To approve"), COLOR[AU.PENDIENTE])]
    st.markdown("<div class='abs-ley'>" + "".join(f"<span>{punto(c)}{html.escape(n)}</span>" for k, n, c in ley
                                                  if k != AU.EMPRESA or k in hay)
                + (f"<span>{html.escape(t('Touch a bar to change or cancel it.'))}</span>" if x["barras"] else "") + "</div>",
                unsafe_allow_html=True)


# ── Los saldos ───────────────────────────────────────────────────
def _n(x) -> str:
    return f"{float(x):g}"


def _del_que_viene(grupo, usuario, v) -> str:
    """v786 · Lo reservado que cae en su año de vacaciones SIGUIENTE. Con ocho días de un cierre a caballo de los dos se leía «3», y parecía que
    la app se había comido cinco."""
    s = AU.saldo(grupo, usuario, AU.VACACIONES, ref=v["periodo"]["hasta"] + timedelta(days=1))
    n = s["usados"] + s["pendientes"]
    return f"<small>{html.escape(t('+ {n} next year', n=_n(n)))}</small>" if n else ""


def saldos(grupo) -> None:
    """Lo que le queda a cada uno en SU año de vacaciones, con lo ya reservado contado."""
    todos = gente(grupo)
    hoy = clock.today(grupo)
    with st.container(border=True, key="cpx_aus_bal"):
        titulo(t("Balances"), t("days left, with what is booked"))
        abierta = bool(st.session_state.get("_aus_saldos_todos"))
        filas = ""
        for g in todos if abierta else todos[:_VISTOS]:
            v = AU.saldo(grupo, g["usuario"], AU.VACACIONES)
            e = AU.saldo(grupo, g["usuario"], AU.ENFERMEDAD)
            casual = CD.es_casual(g["ficha"], hoy)
            _q = max(v["disponibles"], 0)
            _anu = (f"<td>{html.escape(t('casual'))}</td>" if casual and not v["usados"]
                    else f"<td class='{'z' if _q <= 0 else ''}'><b>{_n(_q)}</b></td>")
            filas += (f"<tr><td>{html.escape(g['nombre'])}</td>{_anu}<td>{_n(v['usados'] + v['pendientes'])}{_del_que_viene(grupo, g['usuario'], v)}</td>"
                      f"<td>{'–' if casual and not e['usados'] else _n(max(e['disponibles'], 0))}</td></tr>")
        st.markdown(f"<table class='abs-t'><tr><th>{html.escape(t('Person'))}</th><th>{html.escape(t('Annual left'))}</th>"
                    f"<th>{html.escape(t('Used + booked'))}</th><th>{html.escape(t('Sick left'))}</th></tr>{filas}</table>",
                    unsafe_allow_html=True)
        with st.container(horizontal=True, key="aus_bal_bar"):
            if len(todos) > _VISTOS and st.button(t("Show fewer") if abierta else t("See all {n}", n=len(todos)), key="aus_bal_all",
                                                  type="tertiary"):
                st.session_state["_aus_saldos_todos"] = not abierta
                st.rerun()
            if st.button(t(":material/tune: Days per year and casuals"), key="aus_bal_cond", type="tertiary",
                         help=t("They are set on each person's card: Workers → the person → Access. The owner sets the office's.")):
                st.session_state["_admin_nav_pending"] = ("planificacion", "👷 Usuarios")
                st.rerun()
