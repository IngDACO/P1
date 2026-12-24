# -*- coding: utf-8 -*-
"""El Home de la oficina, «Operations» (v713 · diseño visual, parte 2).

Lo eligió el usuario el 30/11/2026 sobre una maqueta con los datos reales de cliente1 (`C:\\CopeX\\diseno\\home_operaciones`):
de la imagen «Operations» que mandó, lo que le propuse aplicar; y del diseño del 24/11, lo que le gustaba —el mapa donde se
ve el ESTADO de cada obra, el cuadro de lo que requiere atención y el de los próximos 7 días—. Luego, «Today's crew» cruzado
con el fichaje, el Pre-Start y las credenciales. Él decidió que la tabla y el mapa llevan una caja al lado.

Cada cifra sale de la función de SU pantalla (lo nuevo es el orden y la forma) y cada cosa que se ve se PULSA y lleva a
donde se resuelve ([[feedback-elementos-activos]]):
  1. la cabecera (empresa y fecha);
  2. seis cifras: obras activas, avance medio, fichados ahora, horas de 7 días, en obra hoy, libres hoy;
  3. el resumen del día en una franja: los 10 indicadores como píldoras + «Assistant's read» (que se rellena AL FINAL);
  4. Projects (tabla: avance, retraso, lo siguiente del plan)  |  Needs you today (una fila por tipo, con su verbo);
  5. el mapa (el estado EN el pin: días de retraso, ✓, +N)     |  Next 7 days (del plan, por día);
  6. Today's crew (por obra y por persona)                     |  Cash & billing.

⚠️ Sustituye al Home de v303-v712 (KPIs + mapa | Projects | agenda, con la banda «Company control centre» y el resumen
en un desplegable): `home_ui.render_home` llama a `render`.
"""
import html
import logging
import re
from datetime import timedelta

import streamlit as st

from core import clock
from core import dias_empresa
from core import theme as T
from core.fallos import LecturaFallida
from core.i18n import t
from core.num import dmy, num as _num
from core.num import pct as _pct          # v731 · el avance nunca se lee «0%» con algo hecho ni «100%» sin acabar

logger = logging.getLogger(__name__)

# Los tintes de siempre del resumen y de la lista de obras (v326: el texto sobre su tinte pasa WCAG, verif_v333)
ROJO_BG, ROJO_TX = "#fdecec", T.ROJO
AMBAR_BG, AMBAR_TX = "#fff4e0", T.AMBAR_TXT
VERDE_BG, VERDE_TX = "#e8f5ee", T.VERDE
GRIS_BG, GRIS_TX = "#f4f6f9", T.GRIS_SUAVE
DIAS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
FILAS_OBRAS = 8         # filas de la tabla Projects (el resto, «View all»)
FILAS_ACCIONES = 6      # filas de «Needs you today» antes de «Show all»
FILAS_PROX = 9          # filas de «Next 7 days» antes de «+N more»
MAX_SIN_NADIE = 8       # obras atrasadas sin nadie que se nombran en Today's crew
# ⚠️ v715 · lo que se toca, al menos 36 px de alto (v326; IDENTIDAD_VISUAL.md § 8): en v713 las píldoras del resumen
# medían 30 px y las de personas, obras y verbos 28; se tocan con el dedo, en obra
ALTO_TOQUE = 36
# v736 · En la TABLETA, las tres parejas del Home a partes iguales (la opción A de la maqueta del 08/12,
# `C:\CopeX\diseno\home_tableta`, elegida por el usuario): con 1,55 : 1, a 768 «Needs you today» medía 256 px (títulos
# en 2 líneas) y quedaba un hueco bajo Projects. Va por el ancho de la FILA (contenedor `opsrow`), medido en producción:
# 578 px a 641 de pantalla, 693 a 768, 825 a 900, 949 a 1024 y 1205 a 1280. Hasta `_FILA_IGUAL_PX`, a medias (a 900,
# 396 | 396: «Needs you today» con 367 px de contenido y los títulos en una línea); a 1024, 1,55 : 1 (todo cabe).
# Y solo con la pantalla por ENCIMA de `_APILA_ST_PX`: hasta ahí Streamlit APILA las columnas (medido: a 640, una
# fila de 618 px apilada; a 641, de 578 en dos), y de 578 a 618 el ancho de la fila no lo distingue. Sin el corte, la
# regla le ganaba al apilado: en el móvil, la tabla de obras a 144 px (medido con un estilo temporal).
_FILA_IGUAL_PX = 880
_APILA_ST_PX = 640
_PAREJAS = ("ops_jobs", "ops_necesita", "ops_mapa", "ops_proximos", "ops_equipo", "ops_cash_caja")
_FILA_PAR = ('[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] :is('
             + ",".join(".st-key-" + k for k in _PAREJAS) + "))")
# v737 · El nombre de la obra en la tabla, ENTERO: hasta `_NOMBRE_LINEAS` líneas con interlineado `_NOMBRE_LH`
# (era una sola línea con «…»; medido con v736: cortados 6 de 8 a 1024 y 7 de 8 a 768). Dos líneas de FS_MD
# (2 × 13 × 1,25 = 32,5 px) caben en el alto del botón (ALTO_TOQUE, 36): la fila sigue de 39 px. Solo un nombre que
# pide TRES crece (a 52 px): a 641 de pantalla, los dos de 35 caracteres en 97 px (desde ~700 caben en dos). El botón,
# arriba (`vertical-align:top`): en la línea base, con dos líneas su caja ganaba el descendente y la fila pasaba a 43
# (medido a 375).
# v774 · Visto al medir v770: a 796 de ventana CON el menú abierto la fila mide 422 y las dos cajas iban a 195 cada una («View all
# 16 projec / ts»). Por debajo de esto, una debajo de otra; la tableta sin menú (641 → 577) sigue en dos columnas (v736).
_APILA_FILA_PX = 560
_NOMBRE_LINEAS = 3
_NOMBRE_LH = 1.25
_ATRIB_PX = 11


def _esc(s) -> str:
    return html.escape(str(s or ""))


def _ir(sec, sub=None, **estado):
    """A una sección (y sub-pestaña) con lo que pida la pantalla de destino; sin una obra abierta de antes."""
    from core import home_ui, projects_ui as PU
    st.session_state.pop("_admin_open_proj", None)
    # ⚠️ v781 · INI-08: y sin el filtro ni la ficha que quedaran de antes. «View all 13 projects» enseñaba las 2 de «Overdue», y «Overdue
    # invoices» abría la factura cobrada que se había dejado abierta. Al VOLVER a la cartera sus filtros se recuerdan (v558); aquí se
    # ha tocado «ver todas».
    if sub:
        for k in home_ui._claves_abiertas(sec, sub):
            home_ui._cerrar(k)
    if (sec, sub) == ("proyectos", "📊 Proyectos"):
        estado.setdefault("_cart_pending", {})
    for k, v in estado.items():
        st.session_state[k] = v
    PU._ir_a(sec, sub)


def _abrir_obra(pid):
    """La obra, por el camino de siempre del Home («See the full project», `_prjsel_pending`: también deja `&p=`)."""
    from core import projects_ui as PU
    st.session_state["_prjsel_pending"] = str(pid)
    PU._ir_a("proyectos", "📊 Proyectos")


# ⚠️ Los tamaños, de la escala de `theme` (verif_v333); los colores, del kit. Todo acotado a las claves `ops*`.
# Por partes: las cifras sin caja, con un separador (en el móvil, de 3 en 3, y el dinero de 2 en 2: Streamlit las
# pondría una por línea); el resumen en una franja; las cajas blancas; la tabla de obras, una fila por obra también
# en el móvil (sin «Next step» por debajo de 520 px); Needs you today y Next 7 days, filas que se pulsan (la frase y,
# debajo, el detalle); Today's crew, la obra y debajo una píldora por persona. ⚠️ El markdown de Streamlit lleva −1rem
# de margen abajo (medido en la maqueta): sin el margen de `.ops-sub` y del título de la cuadrilla, lo de debajo los
# tapa. Sin comentarios DENTRO del CSS: las redes de idioma (verif_v448/v449) los leen como texto de pantalla.
_CSS = f"""<style>
.ops-head .tit{{font-size:{T.FS_H3}px;font-weight:800;color:{T.MARINO};line-height:1.2}}
.ops-head .sub{{font-size:{T.FS_MD}px;color:{T.GRIS_TXT};margin-top:2px}}
.st-key-ops_top{{border-bottom:1px solid {T.BORDE};padding-bottom:6px}}

.st-key-ops_cifras [data-testid="stColumn"]:not(:last-child),
.st-key-ops_cash [data-testid="stColumn"]:not(:last-child){{border-right:1px solid {T.BORDE}}}
[class*="st-key-opsk_"] button,[class*="st-key-opsc_"] button{{background:transparent!important;border:0!important;
  box-shadow:none!important;justify-content:flex-start!important;text-align:left!important;padding:2px 8px!important;
  min-height:{ALTO_TOQUE}px!important;width:100%!important}}
[class*="st-key-opsk_"] button p,[class*="st-key-opsc_"] button p{{margin:0!important;text-align:left!important}}
[class*="st-key-opsk_"] button p:first-child{{font-size:{T.FS_H2}px!important;font-weight:800!important;
  color:{T.TXT}!important;line-height:1.2!important}}
[class*="st-key-opsc_"] button p:first-child{{font-size:{T.FS_H3}px!important;font-weight:800!important;
  color:{T.TXT}!important;line-height:1.2!important}}
[class*="st-key-opsk_"] button p:last-child{{font-size:{T.FS_MD}px!important;color:{T.GRIS_TXT}!important;
  white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important}}
[class*="st-key-opsc_"] button p:nth-child(2){{font-size:{T.FS_MD}px!important;font-weight:600!important;
  color:{T.TXT}!important}}
[class*="st-key-opsc_"] button p:nth-child(3){{font-size:{T.FS_SM}px!important;color:{T.GRIS_TXT}!important;
  line-height:1.3!important}}
[class*="st-key-opsk_"] button:hover p:first-child,[class*="st-key-opsc_"] button:hover p:first-child{{
  color:{T.AZUL}!important}}
.st-key-ops_cifras,.st-key-ops_cash{{container-type:inline-size}}
@container (max-width:700px){{
 .st-key-ops_cifras [data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important;row-gap:.4rem!important}}
 .st-key-ops_cifras [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{{flex:0 1 calc(33.3% - 1rem)!important;
   min-width:calc(33.3% - 1rem)!important;width:calc(33.3% - 1rem)!important;border-right:0!important}}
 [class*="st-key-opsk_"] button p:first-child{{font-size:{T.FS_H3}px!important}}
 .st-key-ops_cash [data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important;row-gap:.4rem!important}}
 .st-key-ops_cash [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{{flex:0 1 calc(50% - 1rem)!important;
   min-width:calc(50% - 1rem)!important;width:calc(50% - 1rem)!important;border-right:0!important}}
}}
[class*="st-key-opsk_"] button>div,[class*="st-key-opsc_"] button>div{{justify-content:flex-start!important;
  width:100%!important}}

.st-key-ops_resumen{{background:#fff;border:1px solid {T.BORDE};border-radius:10px;padding:8px 12px}}
.st-key-ops_pildoras{{gap:6px!important}}
[class*="st-key-opsr_"] button{{min-height:{ALTO_TOQUE}px!important;padding:1px 10px!important;border-radius:8px!important}}
[class*="st-key-opsr_"] button p{{font-size:{T.FS_SM}px!important;font-weight:600!important}}

.st-key-ops_jobs,.st-key-ops_mapa,.st-key-ops_cash_caja,.st-key-ops_necesita,.st-key-ops_proximos{{
  background:#fff;border:1px solid {T.BORDE};border-radius:10px;padding:10px 14px}}
.st-key-ops_equipo,.st-key-ops_tabla,.st-key-ops_necesita,.st-key-ops_proximos{{gap:0!important}}
.ops-h{{font-size:{T.FS_XL}px;font-weight:800;color:{T.TXT};margin:0 0 6px}}
.ops-hrow{{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:2px 12px;margin:2px 0 6px}}
.ops-hrow .ops-h{{margin:0}}
.ops-hrow .ops-cap:empty{{display:none}}
.ops-cap{{font-size:{T.FS_SM}px;color:{T.GRIS_TXT};text-align:right}}
.ops-colh{{font-size:{T.FS_SM}px;font-weight:700;color:{T.GRIS_TXT}}}
.ops-sub{{font-size:{T.FS_XS}px;font-weight:700;color:{T.GRIS_TXT};text-transform:uppercase;letter-spacing:.05em;
  padding:12px 0 2px;margin-bottom:1rem}}
.ops-day{{font-size:{T.FS_XS}px;font-weight:700;color:{T.GRIS_TXT};text-transform:uppercase;letter-spacing:.05em;
  padding:10px 0 2px;margin-bottom:.6rem}}
.ops-day.today{{color:{T.AZUL}}}
.ops-ok{{font-size:{T.FS_SM}px;color:{T.VERDE};padding:8px 2px 6px}}
.st-key-exp_ops_equipo details{{background:#fff;border-radius:10px!important}}
.st-key-exp_ops_equipo summary p{{font-size:{T.FS_LG}px!important}}

.st-key-ops_tabla{{container-type:inline-size}}
.st-key-ops_tabla [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap!important;gap:.6rem!important;
  border-bottom:1px solid {T.PISTA};padding:1px 0}}
.st-key-ops_tabla [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{{min-width:0!important}}
@container (max-width:520px){{.st-key-ops_tabla [data-testid="stColumn"]:nth-child(4){{display:none!important}}}}
.ops-end2,.ops-colh-end{{display:none}}
@container (max-width:520px){{.st-key-ops_tabla .ops-end2{{display:block!important;color:{T.GRIS_TXT}!important;margin-top:1px}}
 .st-key-ops_tabla .ops-colh-end{{display:inline!important}}}}
{_FILA_PAR}{{container:opsrow/inline-size}}
@media (min-width:{_APILA_ST_PX + 1}px){{@container opsrow (max-width:{_FILA_IGUAL_PX}px){{
 {_FILA_PAR} > [data-testid="stColumn"]{{flex:1 1 0%!important;width:auto!important;min-width:0!important}}
}}}}
@container opsrow (max-width:{_APILA_FILA_PX}px){{{_FILA_PAR} > [data-testid="stColumn"]{{flex:1 1 100%!important}}}}
[class*="st-key-opsp_"] button{{justify-content:flex-start!important;padding:0!important;min-height:{ALTO_TOQUE}px!important}}
[class*="st-key-opsp_"] button p{{font-size:{T.FS_MD}px!important;font-weight:700!important;color:{T.TXT}!important}}
[class*="st-key-opsp_"] button:hover p{{color:{T.AZUL}!important}}
.st-key-ops_tabla [class*="st-key-opsp_"] button{{vertical-align:top!important}}
.st-key-ops_tabla [class*="st-key-opsp_"] button p{{white-space:normal!important;display:-webkit-box!important;-webkit-box-orient:vertical!important;
 -webkit-line-clamp:{_NOMBRE_LINEAS}!important;overflow:hidden!important;line-height:{_NOMBRE_LH}!important;
 overflow-wrap:anywhere!important;text-align:left!important}}

.st-key-ops_necesita [data-testid="stHorizontalBlock"]{{flex-wrap:nowrap!important;gap:.5rem!important}}
.st-key-ops_necesita [data-testid="stColumn"]{{min-width:0!important}}
[class*="st-key-opsn_t_"] button,[class*="st-key-opsx_"] button{{justify-content:flex-start!important;
  text-align:left!important;width:100%!important;padding:5px 2px!important;min-height:{ALTO_TOQUE}px!important}}
[class*="st-key-opsx_"] button{{border-bottom:1px solid {T.PISTA}!important;border-radius:0!important}}
[class*="st-key-opsn_t_"] button>div,[class*="st-key-opsx_"] button>div,
[class*="st-key-opsn_t_"] button [data-testid="stMarkdownContainer"],
[class*="st-key-opsx_"] button [data-testid="stMarkdownContainer"]{{
  justify-content:flex-start!important;text-align:left!important;width:100%!important;min-width:0!important}}
[class*="st-key-opsn_t_"] button p,[class*="st-key-opsx_"] button p{{margin:0!important;text-align:left!important}}
[class*="st-key-opsn_t_"] button p:first-child{{font-size:{T.FS_BASE}px!important;color:{T.TXT}!important;
  line-height:1.35!important}}
[class*="st-key-opsx_"] button p:first-child{{font-size:{T.FS_MD}px!important;color:{T.TXT}!important;
  line-height:1.35!important}}
[class*="st-key-opsn_t_"] button p:nth-child(2){{font-size:{T.FS_SM}px!important;color:{T.GRIS_TXT}!important;
  white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;line-height:1.35!important;
  padding-left:24px}}
[class*="st-key-opsn_t_"] button:hover p:first-child,[class*="st-key-opsx_"] button:hover p:first-child{{
  color:{T.AZUL}!important}}
[class*="st-key-opsn_t_"] button:hover,[class*="st-key-opsx_"] button:hover{{background:{T.FONDO_SUAVE}!important}}
[class*="st-key-opsn_v_"] button{{min-height:{ALTO_TOQUE}px!important;padding:2px 8px!important;border-radius:8px!important}}
[class*="st-key-opsn_v_"] button p{{font-size:{T.FS_SM}px!important;font-weight:700!important;white-space:nowrap!important}}

[class*="st-key-opsw_g_"],.st-key-opsw_none,.st-key-opsw_lib{{gap:6px!important;flex-wrap:wrap!important;
  padding:2px 0 8px 14px;border-bottom:1px solid {T.PISTA}}}
[class*="st-key-opsw_p_"] button,[class*="st-key-opsw_s_"] button,[class*="st-key-opsw_l_"] button{{
  min-height:{ALTO_TOQUE}px!important;padding:1px 10px!important;border-radius:14px!important;background:#f6f8fb!important;
  border-color:{T.BORDE}!important}}
[class*="st-key-opsw_p_"] button p,[class*="st-key-opsw_s_"] button p,[class*="st-key-opsw_l_"] button p{{
  font-size:{T.FS_SM}px!important}}
[class*="st-key-opsw_j_"] button{{justify-content:flex-start!important;padding:6px 2px!important;
  min-height:{ALTO_TOQUE}px!important}}
[class*="st-key-opsw_j_"] button>div{{justify-content:flex-start!important;width:100%!important}}
[class*="st-key-opsw_j_"] button p{{font-size:{T.FS_MD}px!important}}
</style>"""


def _titulo(texto, cap="", cap_title=""):
    """El título de una caja con su nota a la derecha, en HTML: con columnas, en el móvil la nota bajaba bajo el mapa."""
    st.markdown(f"<div class='ops-hrow'><span class='ops-h'>{_esc(texto)}</span>"
                f"<span class='ops-cap' title='{_esc(cap_title)}'>{_esc(cap)}</span></div>", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# 1 · La cabecera
# ─────────────────────────────────────────────────────────────────────────────
def _cabecera(grupo, eq=None):
    """⚠️ v716 · UNA fila: el NOMBRE DEL CLIENTE, grande, y la fecha | las seis cifras. Decisión del usuario: «el panel de
    Operations ocupa mucho espacio y casi no se ve el nombre del cliente» (medido: la cabecera 30 px con «Operations» a
    26 px y el cliente en gris a 14; las cifras, otra fila de 63 px debajo). Es lo que el admin quiere ver al entrar (v303)."""
    from core import auth_ui
    ahora = clock.now()
    with st.container(key="ops_top"):
        c1, c2 = st.columns([1.3, 6], vertical_alignment="center", gap="small")
        c1.html(f"<div class='ops-head'><div class='tit'>{T.icono('business', T.AZUL, '22px')} "
                f"{_esc(auth_ui._empresa(grupo))}</div><div class='sub'>{_esc(t(DIAS[ahora.weekday()]))} "
                f"{ahora.strftime('%d/%m/%Y')}</div></div>")
        if eq is not None:
            with c2:
                _cifras(grupo, eq)


# ─────────────────────────────────────────────────────────────────────────────
# 2 · La cuadrilla de hoy, del tablero (la usan las cifras, el mapa y Today's crew)
# ─────────────────────────────────────────────────────────────────────────────
def _iniciales(nombre) -> str:
    ws = str(nombre or "").replace(",", " ").split()
    return "".join(w[0] for w in ws[:2]).upper() or "?"


def equipo_hoy(grupo) -> dict:
    """Lo que dice HOY el tablero, por OBRA (lo que leía la agenda de Home de v199-v712): quién está en cada una (con su
    franja), y con NOMBRE quién está libre, de descanso o de baja. `finde`: sábado o domingo sin nada puesto (v390)."""
    from core import auth
    from core import projects as P
    from core import roster as R
    hoy = clock.today()
    dia, lunes = R.DIAS_TODOS[hoy.weekday()], R.lunes_de(hoy)
    out = {"dia": dia, "lunes": lunes, "hoy": hoy, "obras": [], "asig": 0, "off": 0, "leave": 0, "libres": 0,
           "staff": 0, "finde": False, "cerrado": "", "libres_l": [], "off_l": [], "leave_l": []}
    try:
        sem, tidx = R.get_semana(grupo, lunes), R.trabajos_idx(grupo)
    except Exception as e:
        logger.warning("operaciones_ui.equipo_hoy: %s", e)
        sem, tidx = {}, {}
    # v785 · un festivo o un cierre sin nadie en obra es un fin de semana más (salía «10 free» el día de Navidad)
    out["cerrado"] = str(dias_empresa.de_dia(grupo, hoy).get("Name", ""))
    if ((dia in R.DIAS_EXTRA and not R.dia_tiene_datos(sem, dia))
            or (out["cerrado"] and not any(a not in R.ESTADOS for u in sem for a in R.celda_asigs(sem, u, dia)))):
        out["finde"] = True
        return out
    staff = [u for u in auth.list_users(grupo) if str(u.get("Role", "")).lower() == "field"]
    out["staff"] = len(staff)
    try:
        # v422: el nombre por ID, con las internas (el almacén asignado hoy también tiene nombre)
        pmap = {str(p.get("ID", "")): str(p.get("Name", ""))
                for p in P.list_projects(grupo, incluir_archivados=True, incluir_internos=True,
                                         incluir_trabajos=True)}      # v726 · y el de un trabajo
    except Exception:
        pmap = {}
    por = {}
    from core import presencia
    foto = presencia.Foto(grupo)
    for u in staff:
        nombre = u.get("Name") or u["User"]
        items = R.celda_items(sem, u["User"], dia)          # v277: varias por día, con franja
        # v787 · la regla de todas las pantallas (`presencia`): quien estaba en «Training» salía aquí como libre
        x_p = foto.de(u["User"], hoy, {"asigs": [i["asig"] for i in items], "nota": R.celda(sem, u["User"], dia).get("nota", "")})
        if x_p["que"] == presencia.OBRA:
            out["asig"] += 1
        elif x_p["que"] == presencia.FUERA and x_p["estado"] == "LEAVE":
            out["leave"] += 1
            out["leave_l"].append(nombre)
        elif x_p["que"] in (presencia.FUERA, presencia.CERRADO):
            out["off"] += 1
            out["off_l"].append(nombre)
        else:
            out["libres"] += 1
            out["libres_l"].append(nombre)
        for it in items:
            a = it["asig"]
            if a in R.ESTADOS:
                continue
            pid = R.proyecto_de(a, tidx)
            x = por.setdefault(pid or R.etiqueta_de(a, tidx),
                               {"pid": pid, "nombre": pmap.get(pid) or R.etiqueta_de(a, tidx),
                                "color": R.color_de(a, tidx), "gente": [], "personas": []})
            if nombre not in x["gente"]:
                x["gente"].append(nombre)
            x["personas"].append({"usuario": u["User"], "nombre": nombre, "ini": it.get("ini", ""),
                                  "fin": it.get("fin", "")})
    out["obras"] = sorted(por.values(), key=lambda x: (-len(x["gente"]), x["nombre"]))
    return out


def _al_tablero(eq, vista="📋 Tablero"):
    _ir("planificacion", "🎛 Panel", ros_lunes=eq["lunes"].isoformat(), cpxseg_vista=vista)


def _dia_de(eq, usuario):
    """A SU día en el tablero (Planning → Panel → «View the day», v387), y la vista baja hasta él (v710)."""
    st.session_state["ros_lunes"] = eq["lunes"].isoformat()
    st.session_state["cpxseg_vista"] = "📋 Tablero"
    st.session_state["_dia_abierto"] = {"u": usuario, "d": eq["dia"], "wk": eq["lunes"].isoformat()}
    st.session_state["_ros_dia_bajar"] = True
    _ir("planificacion", "🎛 Panel")


# ─────────────────────────────────────────────────────────────────────────────
# 3 · Las seis cifras
# ─────────────────────────────────────────────────────────────────────────────
def cifras(grupo, eq) -> list:
    """[{slug, valor, etq, ir}] · cada una con la cuenta de su pantalla, y a ella."""
    from core import projects_ui as PU
    from core import timeclock as TC
    out = []
    try:
        k = PU._kpis(grupo)
        out += [{"slug": "activas", "valor": str(k["activos"]), "etq": t("Active projects"),
                 "ir": lambda: _ir("proyectos", "📊 Proyectos")},
                {"slug": "avance", "valor": f"{_pct(k.get('avg_x', k['avg']))}%",   # v731 · `_pct`
                 "etq": t("Average progress"),
                 "ir": lambda: _ir("proyectos", "📊 Proyectos")}]
    except Exception as e:
        logger.warning("operaciones_ui.cifras kpis: %s", e)
    try:
        # v727 · E3: los trabajos (JOB-####) abiertos —por programar, programados, en curso y hechos sin cerrar—, a
        # Projects → Jobs. Las obras de arriba no los cuentan (T5).
        from core import jobs as J
        _abiertos = [j for j in J.list_jobs(grupo) if J.estado(j) in J.ABIERTOS]
        out.append({"slug": "jobs", "valor": str(len(_abiertos)), "etq": t("Open jobs"),
                     "ir": lambda: _ir("proyectos", "🧰 Trabajos", _jobs_f="", _job_open=None)})
    except Exception as e:
        logger.warning("operaciones_ui.cifras trabajos: %s", e)
    try:
        _ab = {x["usuario"] or x["nombre"] for x in TC.open_now(grupo) if x["tipo"] == TC.TIPO_GENERAL}
        out.append({"slug": "fichados", "valor": str(len(_ab)), "etq": t("Clocked in now"),
                    "ir": lambda: _ir("fichaje")})
    except Exception as e:
        logger.warning("operaciones_ui.cifras fichados: %s", e)
    try:
        # la MISMA cuenta que Finance → Hours → «Last 7 days» (7 días con hoy, v577), a donde lleva
        _h = sum(_num(r.get("general")) for r in TC.group_hours(grupo, days=6))
        out.append({"slug": "horas", "valor": f"{_h:.0f} h", "etq": t("Hours, last 7 days"),
                    "ir": lambda: _ir("finanzas", "⏱ Horas", _gh_per_pending="Week")})
    except Exception as e:
        logger.warning("operaciones_ui.cifras horas: %s", e)
    if not eq["finde"]:
        out += [{"slug": "asig", "valor": str(eq["asig"]), "etq": t("Assigned today"),
                 "ir": lambda: _al_tablero(eq)},
                {"slug": "libres", "valor": str(eq["libres"]), "etq": t("Free today"),
                 "ir": lambda: _al_tablero(eq)}]           # v725 · la vista «Free» se fue: los huecos, en la semana
    return out


def _cifras(grupo, eq):
    items = cifras(grupo, eq)
    with st.container(key="ops_cifras"):
        for col, x in zip(st.columns(len(items) or 1), items):
            if col.button(f"{x['valor']}\n\n{x['etq']}", key=f"opsk_{x['slug']}", width="stretch",
                          help=t("Go there")):
                x["ir"]()


# ─────────────────────────────────────────────────────────────────────────────
# 4 · El resumen del día, en una franja (los indicadores de `_resumen_del_dia`, v199-v712)
# ─────────────────────────────────────────────────────────────────────────────
def indicadores(grupo, d) -> list:
    """Los 10 indicadores del resumen del día, de `admin_digest.group_digest` (`d`): primero los urgentes de siempre.
    Cada uno: {slug, icono, etq, urgente, n, detalle (los «cuáles», al pasar el ratón)}."""
    from core import admin_digest
    from core import projects_ui as PU

    def _cred():
        _c = d.get("cred_venc", [])[:15]
        # ⚠️ v561 · el nombre (no el login) y el plazo dicho («expired 11 d ago», no «-11d»)
        return ", ".join(f"{c['tipo']} · {_n} ({admin_digest.plazo_credencial(c['dias'])})"
                         for c, _n in zip(_c, PU._nombres_de([c["usuario"] for c in _c], grupo)))

    _al = sum(a["n"] for a in d["alarmas"])
    _f = PU._fmt_fecha
    return [
        {"slug": "retrasos", "icono": ":material/error:", "etq": t("Behind"), "urgente": True, "n": len(d["retrasos"]),
         "detalle": lambda: ", ".join(f"{r['nombre']} ({r['dias']}d)" for r in d["retrasos"][:15])},
        {"slug": "vencidos", "icono": ":material/block:", "etq": t("Overdue"), "urgente": True,
         "n": len(d["vencidos"]),
         "detalle": lambda: ", ".join(f"{v['nombre']} ({_f(v['fin'])})" for v in d["vencidos"][:15])},
        {"slug": "porvencer", "icono": ":material/event:", "etq": t("Due soon"), "urgente": False,
         "n": len(d["por_vencer"]),
         "detalle": lambda: ", ".join(f"{v['nombre']} ({v['dias']}d)" for v in d["por_vencer"][:15])},
        {"slug": "sinasig", "icono": ":material/engineering:", "etq": t("Unassigned"), "urgente": False,
         "n": len(d["sin_asignar"]), "detalle": lambda: ", ".join(s["nombre"] for s in d["sin_asignar"][:15])},
        {"slug": "cred", "icono": ":material/badge:", "etq": t("Credentials"), "urgente": False,
         "n": len(d.get("cred_venc", [])), "detalle": _cred},
        {"slug": "alarmas", "icono": ":material/notifications:", "etq": t("Alarms"), "urgente": True, "n": _al,
         "detalle": lambda: ", ".join(f"{a['nombre']} ({a['n']})" for a in d["alarmas"][:15])},
        {"slug": "near", "icono": ":material/health_and_safety:", "etq": t("Near miss"), "urgente": False,
         "n": len(d["near_miss"]),
         "detalle": lambda: ", ".join(f"{n['proyecto']} ({_f(n['fecha'])})" for n in d["near_miss"][:15])},
        {"slug": "sincont", "icono": ":material/contact_page:", "etq": t("No contact"), "urgente": False,
         "n": len(d["campo_sin_contacto"]),
         "detalle": lambda: ", ".join(PU._nombres_de(d["campo_sin_contacto"][:15], grupo))},
        {"slug": "sobrep", "icono": ":material/payments:", "etq": t("Over budget"), "urgente": False,
         "n": len(d.get("sobre_presupuesto", [])),
         "detalle": lambda: t("{n} project(s) over budget", n=len(d.get("sobre_presupuesto", [])))},
        # v646 · los partes que su autor no revisó en 2 días (se confirman en la obra → Status)
        {"slug": "partes", "icono": ":material/rate_review:", "etq": t("Logs to review"), "urgente": False,
         "n": len(d.get("partes_por_revisar", [])),
         "detalle": lambda: ", ".join(f"{x['nombre']} · {x['autor']} ({x['dias']}d)"
                                      for x in d.get("partes_por_revisar", [])[:15])},
    ]


def ir_indicador(slug, d, etq):
    """A la lista de lo que se tocó (v558): «Behind» es un filtro de la cartera; vencidas, por vencer, sin gente, alarmas
    y partes, la cartera con ESAS obras; contacto y credenciales, Users; sobre presupuesto, Expenses.
    ⚠️ Los destinos son IDs de `home_ui._SUBSECCIONES` (con su emoji), no lo que dice el menú (v303)."""
    if slug in ("sincont", "cred"):
        _ir("planificacion", "👷 Usuarios")
    elif slug == "sobrep":
        _ir("finanzas", "💰 Gastos")
    elif slug == "retrasos":
        _ir("proyectos", "📊 Proyectos", _cart_pending={"filtro": "🔴 Retraso"})
    else:
        _lst = {"vencidos": d["vencidos"], "porvencer": d["por_vencer"], "sinasig": d["sin_asignar"],
                "alarmas": d["alarmas"], "partes": d.get("partes_por_revisar", []),
                "near": d["near_miss"]}.get(slug) or []            # v781 · INI-09: caía en la cartera entera
        if _lst:
            _ir("proyectos", "📊 Proyectos",
                _cart_pending={"solo": {"motivo": etq, "ids": list(dict.fromkeys(str(x.get("id", "")) for x in _lst))}})
        else:
            _ir("proyectos", "📊 Proyectos")


def _resumen(grupo, d):
    """La franja. Devuelve el SITIO de «Assistant's read», que `render` rellena al final (v647: la primera vez del día
    el modelo tarda unos segundos, y así lo demás ya se ve mientras tanto)."""
    if not d:
        return None
    inds = indicadores(grupo, d)
    urg = sum(x["n"] for x in inds if x["urgente"])
    tot = sum(x["n"] for x in inds)
    css = ["<style>"]
    for x in inds:
        # ⚠️ v326: el estado en reposo, GRIS_SUAVE sobre #f4f6f9 (4.5:1); con 2.26:1 no se leía al sol
        bg, fg = ((ROJO_BG, ROJO_TX) if x["urgente"] else (AMBAR_BG, AMBAR_TX)) if x["n"] else (GRIS_BG, GRIS_TX)
        css.append(f".st-key-opsr_{x['slug']} button{{background:{bg}!important;color:{fg}!important;"
                   f"border-color:{bg}!important}}")
    css.append("</style>")
    st.markdown("".join(css), unsafe_allow_html=True)
    with st.container(key="ops_resumen"):
        c1, c2 = st.columns([4, 1.25], vertical_alignment="center")
        # ⚠️ v544 · «pending» no lleva plural en inglés
        if tot == 0:
            c1.markdown(t("**:material/notifications: Today's summary** — :green[all in order]"))
        elif urg:
            c1.markdown(t("**:material/notifications: Today's summary** — :red[**{u} urgent**] · {n} pending",
                          u=urg, n=tot))
        else:
            c1.markdown(t("**:material/notifications: Today's summary** — :orange[{n} pending]", n=tot))
        lectura = c2.popover(t(":material/forum: Assistant's read"), width="stretch", key="ops_lectura")
        with st.container(horizontal=True, gap="small", key="ops_pildoras"):
            for x in inds:
                _det = ""
                if x["n"]:
                    try:
                        _det = x["detalle"]()
                    except Exception as e:
                        logger.warning("operaciones_ui.resumen %s: %s", x["slug"], e)
                if st.button(f"{x['icono']} {x['etq']} {x['n']}", key=f"opsr_{x['slug']}", width="content",
                             help=(_det + " — " + t("go to the list and sort it out")) if _det else
                             t("Nothing pending here.")):
                    ir_indicador(x["slug"], d, x["etq"])
    return lectura


# ─────────────────────────────────────────────────────────────────────────────
# 5 · Projects (tabla)
# ─────────────────────────────────────────────────────────────────────────────
def _plan(pid):
    from core import projects as P
    try:
        return P.project_schedule(pid)
    except Exception as e:
        logger.warning("operaciones_ui.plan %s: %s", pid, e)
        return None


def siguiente(ps) -> dict:
    """Lo siguiente de la obra, de su plan (`projects_ui._diagnostico`: lo mismo que dice Status): lo que debía empezar
    (en rojo), si no el próximo hito, si no lo que está en curso. {texto, tono, actividad?}."""
    from core import projects_ui as PU
    try:
        if not (ps and ps["sched"].get("activities")):
            return {"texto": t("No plan yet"), "tono": "gris"}
        d = PU._diagnostico(ps)
    except Exception as e:
        logger.warning("operaciones_ui.siguiente: %s", e)
        return {"texto": "—", "tono": "gris"}
    if d["paradas"]:
        return {"texto": t("{a} should have started", a=d["paradas"][0]["nombre"]), "tono": "rojo",
                "actividad": d["paradas"][0]["nombre"], "n": len(d["paradas"])}
    if d.get("hoy_empieza"):                       # v772 · INI-02: antes que la siguiente (y nunca «Last steps» con una por empezar)
        return {"texto": t("{a} starts today", a=d["hoy_empieza"][0]), "tono": ""}
    if d["proximo"]:
        x = d["proximo"]
        return {"texto": f"{x['nombre']} · {x['fecha'].strftime('%d/%m')}", "tono": ""}
    if d["en_curso"]:
        x = d["en_curso"][0]
        return {"texto": f"{x['nombre']} · {_pct(x['avance'])}%", "tono": ""}     # v731 · era `int()`
    return {"texto": t("Last steps"), "tono": "verde"}


def obras(grupo) -> list:
    """Las obras ACTIVAS (`P.es_activa`, v667: la misma definición que la cifra «Active jobs»; una en pausa no está),
    con su avance, retraso o adelanto (enteros, v544), alarmas abiertas, fin, ubicación, plan y lo siguiente."""
    from core import alerts
    from core import projects as P
    try:
        proys = [p for p in P.list_projects(grupo) if P.es_activa(p)]
        delays, aheads = P.delays_of_group(grupo), P.aheads_of_group(grupo)
        alarmas = alerts.open_counts_all() if alerts.is_configured() else {}
    except Exception as e:
        logger.warning("operaciones_ui.obras: %s", e)
        return []
    out = []
    for p in proys:
        pid = str(p.get("ID", ""))
        ps = _plan(pid)
        # v716 · la fecha de fin PREVISTA, la misma «Projected finish» de la ficha (del plan que ya se lee: 0 lecturas)
        _prev = ((ps or {}).get("proj") or {}).get("fecha_cadena")
        out.append({"pid": pid, "nombre": str(p.get("Name", "")), "ps": ps, "prev": _prev,
                    "avance": max(0, min(100, int(P._num(p.get("Progress"))))),
                    "av_x": P._num(p.get("Progress")),      # v731 · el de verdad, para el número (`_pct`)
                    "retraso": int(round(delays.get(pid, 0) or 0)), "adelanto": int(round(aheads.get(pid, 0) or 0)),
                    "alarmas": int(alarmas.get(pid, 0) or 0), "fin": str(p.get("EndDateEst", "")),
                    "lat": p.get("Lat"), "lng": p.get("Lng"), "ubic": str(p.get("Location", "")),
                    "sig": siguiente(ps)})
    return out


_ORDENES = {"urg": "By urgency", "av": "By progress", "fin": "By end date"}


def ordenar(filas, modo):
    if modo == "av":
        return sorted(filas, key=lambda f: f["avance"])
    if modo == "fin":           # v716 · por la fecha que se ve: la prevista si la hay, si no la del plan
        return sorted(filas, key=lambda f: (f["prev"].isoformat()[:10] if f.get("prev") else (f["fin"] or "9999")))
    # urgencia: primero más retraso, luego más alarmas, luego menos avance (el orden de la lista de v203)
    return sorted(filas, key=lambda f: (-f["retraso"], -f["alarmas"], f["avance"]))


def estado(f) -> tuple:
    """(color, lo que va DENTRO del pin, la palabra) · v697: «2d» no puede decir lo mismo adelantada que retrasada."""
    if f["retraso"]:
        return ROJO_TX, str(f["retraso"]), t("{n}d behind", n=f["retraso"])
    if f["adelanto"]:
        return VERDE_TX, f"+{f['adelanto']}", t("{n}d ahead", n=f["adelanto"])
    return VERDE_TX, "✓", t("on time")


def _pildora(f) -> str:
    _c, _d, tx = estado(f)
    bg, fg = (ROJO_BG, ROJO_TX) if f["retraso"] else (VERDE_BG, VERDE_TX)
    return (f"<span style='font-size:{T.FS_SM}px;font-weight:700;padding:2px 8px;border-radius:6px;background:{bg};"
            f"color:{fg};white-space:nowrap'>{_esc(tx)}</span>")


def _barra(f) -> str:
    col = ROJO_TX if f["retraso"] else VERDE_TX
    return ("<div style='display:flex;align-items:center;gap:8px'>"
            f"<div style='flex:1;height:6px;border-radius:3px;background:{T.PISTA};min-width:30px'>"
            f"<div style='width:{f['avance']}%;height:6px;border-radius:3px;background:{col}'></div></div>"
            f"<span style='font-size:{T.FS_SM}px;color:{T.TXT};min-width:30px;text-align:right'>{_pct(f.get('av_x', f['avance']))}%</span>"
            "</div>")


def _fin_html(f, clase="") -> str:
    """⚠️ v716 · «Finish»: el fin del plan y, si la previsión es otra, «plan → previsto» (en rojo si se va más tarde).
    Sustituye a «Next step», que repetía lo de otras cajas (medido con las 16 obras de cliente1: 8 «should have started»
    = Needs you today, 4 hitos = Next 7 days). Era lo único de la obra que no se veía en el Home.
    v736 · `clase`: la misma fecha, DEBAJO de la barra de avance (`ops-end2`), para cuando la tabla mide menos de 520 px
    y la 4ª columna se esconde (la tableta con las parejas a medias, el móvil y ~900 px de pantalla). Medido con un
    estilo temporal en producción: «21/10 → 13/01» cabe en la columna del avance (92 px a 768, 99 a 375) y la fila
    sigue en 39 px."""
    from core.num import parse_date
    plan, prev = parse_date(f["fin"]), f.get("prev")
    if prev and plan and prev.strftime("%Y%m%d") != plan.strftime("%Y%m%d"):
        tarde = prev.strftime("%Y%m%d") > plan.strftime("%Y%m%d")
        col = ROJO_TX if tarde else VERDE_TX
        html = f"{plan.strftime('%d/%m')} → <b style='color:{col}'>{prev.strftime('%d/%m')}</b>"
    else:
        x = plan or prev
        html = x.strftime("%d/%m") if x else "—"
    _tit = t("Planned end {p} · forecast {f}", p=dmy(plan) if plan else "—",
             f=prev.strftime("%d/%m/%Y") if prev else "—")
    _cl = f" class='{_esc(clase)}'" if clase else ""
    return (f"<div{_cl} style='font-size:{T.FS_SM}px;color:{T.TXT};white-space:nowrap;overflow:hidden;"
            f"text-overflow:ellipsis' title='{_esc(_tit)}'>{html}</div>")


def _tabla_obras(filas):
    with st.container(key="ops_jobs"):
        h1, h2, h3 = st.columns([2.2, 1.6, 1.3], vertical_alignment="center")
        h1.markdown(f"<p class='ops-h'>{_esc(t('Projects'))}</p>", unsafe_allow_html=True)
        if h2.button(t("View all {n} projects", n=len(filas)), key="ops_ver_todas", type="tertiary"):
            _ir("proyectos", "📊 Proyectos")
        modo = h3.selectbox(t("Order"), list(_ORDENES), format_func=lambda o: t(_ORDENES[o]), key="ops_orden",
                            label_visibility="collapsed")
        if not filas:
            st.info(t("There are no active projects right now."))
            return
        with st.container(key="ops_tabla"):
            _sp = [2.3, 1.6, 1.05, 2.1]
            for j, (col, tx) in enumerate(zip(st.columns(_sp, vertical_alignment="center"),
                                              (t("Project"), t("Progress"), t("Schedule"), t("Finish")))):
                # v736 · estrecha, la cabecera del avance dice también «· Finish» (la fecha va debajo de la barra)
                _mas = f"<span class='ops-colh-end'> · {_esc(t('Finish'))}</span>" if j == 1 else ""
                col.markdown(f"<span class='ops-colh'>{_esc(tx)}{_mas}</span>", unsafe_allow_html=True)
            for i, f in enumerate(ordenar(filas, modo)[:FILAS_OBRAS]):
                c1, c2, c3, c4 = st.columns(_sp, vertical_alignment="center")
                # v716 · lo siguiente del plan (la antigua «Next step»), en la ayuda: no se pierde
                # v737 · sin `wrap=False`: el nombre parte línea (hasta `_NOMBRE_LINEAS`, por el CSS), no se corta
                if c1.button(f["nombre"], key=f"opsp_{i}", type="tertiary",
                             help=t("{s} — open the project", s=f["sig"]["texto"])):
                    _abrir_obra(f["pid"])
                c2.markdown(_barra(f) + _fin_html(f, "ops-end2"), unsafe_allow_html=True)
                c3.markdown(_pildora(f), unsafe_allow_html=True)
                c4.markdown(_fin_html(f), unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# 6 · El mapa: el estado EN el pin
# ─────────────────────────────────────────────────────────────────────────────
def corto(nombre) -> str:
    """«Bondi Junction Tower — Lift 2» → «Bondi Junction L2»: lo justo para leerlo sobre el mapa o en una píldora."""
    s = str(nombre or "").strip()
    base = " ".join(re.split(r"\s+[—–-]\s+", s)[0].split()[:2])
    m = re.search(r"\bLift\s+([A-Za-z0-9]{1,2})\b", s)
    return f"{base} L{m.group(1)}" if m else base


def _pin_html(f, ini, mas=0, izq=False) -> str:
    """El círculo EN el punto (con los días dentro) y, al lado, el nombre corto y las iniciales de quién está hoy.
    `izq`: el nombre a la izquierda, cuando a la derecha hay otro pin que lo taparía."""
    col, dentro, _w = estado(f)
    _mas = f" <span style='color:{T.GRIS_TXT}'>+{mas}</span>" if mas else ""
    badge = (f"<span style='font-size:{T.FS_XS}px;font-weight:700;color:#fff;background:{T.AZUL_OSC};"
             f"padding:0 5px;border-radius:8px'>{_esc(ini)}</span>") if ini else ""
    _lado = "right:25px;flex-direction:row-reverse" if izq else "left:25px"
    return ("<div style=\"position:relative;width:22px;height:22px;font-family:'Source Sans Pro',sans-serif\">"
            f"<span style='position:absolute;left:0;top:0;min-width:22px;height:22px;box-sizing:border-box;"
            f"padding:0 3px;border-radius:11px;background:{col};border:2px solid #fff;"
            f"box-shadow:0 0 0 1px rgba(0,0,0,.35);color:#fff;font-size:{T.FS_XS}px;font-weight:800;line-height:18px;"
            f"text-align:center'>{_esc(dentro)}</span>"
            f"<span class='ops-lbl' style='position:absolute;top:2px;{_lado};display:flex;gap:3px;align-items:center;"
            f"white-space:nowrap'><span style='font-size:{T.FS_XS}px;font-weight:700;color:{T.TXT};"
            f"background:rgba(255,255,255,.9);padding:0 4px;border-radius:4px'>{_esc(corto(f['nombre']))}{_mas}"
            f"</span>{badge}</span></div>")


def sitios(pins) -> list:
    """Obras en el MISMO sitio (≈300 m: un edificio con varios ascensores) = UN pin, con la peor delante
    («Bondi Junction L2 +1»); si no, se pisan y la de debajo no se lee."""
    out = []
    for p in sorted(pins, key=lambda r: (-r["retraso"], r["adelanto"])):
        for s in out:
            if abs(s[0]["plat"] - p["plat"]) < 0.005 and abs(s[0]["plng"] - p["plng"]) < 0.005:
                s.append(p)
                break
        else:
            out.append([p])
    return out


def _clic_pin(pins_sitio, clk):
    """El clic del mapa → la obra (o, con varias en el sitio, la cartera con ESAS). ⚠️ `st_folium` devuelve el ÚLTIMO
    clic en CADA pasada (trampa 34): se descarta el repetido, y la generación de la clave sube al ir, para que al volver
    el mapa nazca sin clic y el mismo pin se pueda abrir otra vez (v544)."""
    if not clk:
        st.session_state.pop("_ops_map_click", None)
        return
    cc = (round(float(clk["lat"]), 6), round(float(clk["lng"]), 6))
    if st.session_state.get("_ops_map_click") == cc:
        return
    st.session_state["_ops_map_click"] = cc
    b = min(pins_sitio, key=lambda r: (r["plat"] - cc[0]) ** 2 + (r["plng"] - cc[1]) ** 2)
    if abs(b["plat"] - cc[0]) < 1e-3 and abs(b["plng"] - cc[1]) < 1e-3 and b["pid"]:
        st.session_state["_ops_map_gen"] = st.session_state.get("_ops_map_gen", 0) + 1
        st.session_state.pop("_ops_map_click", None)
        if len(b["juntos"]) > 1:
            _ir("proyectos", "📊 Proyectos", _cart_pending={"solo": {"motivo": t("Same site"), "ids": b["juntos"]}})
        else:
            _abrir_obra(b["pid"])


def _mapa(filas, eq):
    from core import location_ui
    gente = {o["pid"]: o["gente"] for o in eq.get("obras", []) if o.get("pid")}
    pins, sin = [], []
    for f in filas:
        # v193: coordenadas guardadas; las obras viejas sin fijar, por su Ubicación de texto
        lat, lng = location_ui.to_float(f["lat"]), location_ui.to_float(f["lng"])
        if lat is None or lng is None:
            c = location_ui.geocode(f["ubic"]) if f["ubic"] else None
            if c:
                lat, lng = c
        if lat is not None and lng is not None:
            pins.append({**f, "plat": lat, "plng": lng})
        else:
            sin.append(f["nombre"])
    with st.container(key="ops_mapa"):
        _cap = t("{a} mapped", a=len(pins)) + (" · " + t("{b} without location", b=len(sin)) if sin else "")
        _titulo(t("Projects and crew today"), _cap, ", ".join(sin))
        if not pins:
            st.info(t("None of the running projects has a location yet. Set it by editing the project → "
                      ":material/map: Location on the map."))
            return
        try:
            import folium
            from streamlit_folium import st_folium
            m = folium.Map(location=[sum(p["plat"] for p in pins) / len(pins),
                                     sum(p["plng"] for p in pins) / len(pins)], zoom_start=11)
            # en un mapa estrecho (el móvil), solo los círculos: los nombres se pisarían
            # v737 · la atribución a `_ATRIB_PX` (salía a 16 px, Leaflet la trae a 12): en el mapa de 243 px (641 de pantalla,
            # a medias desde v736) ocupaba 2 líneas y 45 px; a 11, una línea de 15 px y 215 de ancho (medido). Se queda: la
            # pide la licencia de OpenStreetMap
            m.get_root().header.add_child(folium.Element(
                "<style>@media (max-width:480px){.ops-lbl{display:none!important}}"
                f".leaflet-control-attribution{{font-size:{_ATRIB_PX}px!important}}</style>"))
            if len(pins) > 1:
                m.fit_bounds([[min(p["plat"] for p in pins), min(p["plng"] for p in pins)],
                              [max(p["plat"] for p in pins), max(p["plng"] for p in pins)]], padding=(30, 30))
            ss = sitios(pins)
            for s in sorted(ss, key=lambda s: s[0]["retraso"]):        # los atrasados ENCIMA
                p = s[0]
                # ¿otro pin justo a la derecha (lo que ocupa una etiqueta, ≈0,06° a este zoom)? → el nombre, a la izquierda
                _izq = any(q is not s and abs(q[0]["plat"] - p["plat"]) < 0.012
                           and 0 < q[0]["plng"] - p["plng"] < 0.06 for q in ss)
                _g = list(dict.fromkeys(g for x in s for g in gente.get(x["pid"], [])))
                _tip = " | ".join(f"{x['nombre']} — {estado(x)[2]} · {x['sig']['texto']}" for x in s) + (
                    f" | {t('Today')}: {', '.join(_g)}" if _g else "")
                # v710 · `title`: el nombre ACCESIBLE del pin (con solo el tooltip, un lector de pantalla oía «botón»)
                folium.Marker([p["plat"], p["plng"]], tooltip=_tip, title=p["nombre"],
                              z_index_offset=p["retraso"] * 10,
                              icon=folium.DivIcon(html=_pin_html(p, " ".join(_iniciales(g) for g in _g), len(s) - 1,
                                                                 _izq),
                                                  icon_size=(22, 22), icon_anchor=(11, 11),
                                                  class_name="empty")).add_to(m)
            # v307: `use_container_width` (el defecto de st_folium es 500 px fijos)
            out = st_folium(m, key=f"ops_map_{st.session_state.get('_ops_map_gen', 0)}", height=340,
                            use_container_width=True, returned_objects=["last_object_clicked"])
            _clic_pin([dict(s[0], juntos=[x["pid"] for x in s]) for s in ss], (out or {}).get("last_object_clicked"))
        except Exception as e:
            logger.warning("operaciones_ui.mapa: %s", e)
            import pandas as pd
            st.map(pd.DataFrame([{"lat": p["plat"], "lon": p["plng"]} for p in pins]), latitude="lat",
                   longitude="lon", color=T.ROJO, size=80)
        _p = (f"display:inline-block;min-width:18px;height:18px;line-height:18px;border-radius:9px;color:#fff;"
              f"font-size:{T.FS_XS}px;font-weight:800;text-align:center;padding:0 3px;vertical-align:middle")
        st.markdown(
            f"<div style='font-size:{T.FS_SM}px;color:{T.GRIS_TXT};display:flex;flex-wrap:wrap;gap:4px 12px;"
            "align-items:center;padding-bottom:8px'>"
            f"<span><span style='{_p};background:{ROJO_TX}'>12</span> {_esc(t('days behind'))}</span>"
            f"<span><span style='{_p};background:{VERDE_TX}'>✓</span> {_esc(t('on time'))}</span>"
            f"<span><span style='{_p};background:{VERDE_TX}'>+3</span> {_esc(t('days ahead'))}</span>"
            f"<span><span style='{_p};background:{T.AZUL_OSC};border-radius:8px'>HU</span> "
            f"{_esc(t('crew there today'))}</span>"
            f"<span>· {_esc(t('tap a pin to open the project'))}</span></div>", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# 7 · Cash & billing
# ─────────────────────────────────────────────────────────────────────────────
def dinero(grupo, filas) -> list:
    """[{slug, valor, etq, pie, ir}] · facturas vencidas, lo ganado sin facturar (`por_certificar`), cotizaciones a
    seguir y presupuestos en riesgo (pasados, o que lo estarán a este ritmo). ⚠️ El dinero, con `theme.dinero` (v309)."""
    out = []
    try:
        from core import invoices as I
        fs = [f for f in I.list_facturas(grupo) if str(f.get("Status", "")).lower() != "anulada"]
        pend = sum(_num(f.get("Total")) - _num(f.get("Collected")) for f in fs)
        venc = [f for f in fs if I.estado_cobro(f) == "vencida"]
        vv = sum(_num(f.get("Total")) - _num(f.get("Collected")) for f in venc)
        out.append({"slug": "vencido", "valor": T.dinero(vv, 0), "etq": t("Overdue invoices"),
                    "pie": t("{n} invoice(s) · {p} to collect", n=len(venc), p=T.dinero(pend, 0)),
                    "ir": lambda: _ir("finanzas", "🧾 Facturas")})
    except Exception as e:
        logger.warning("operaciones_ui.dinero facturas: %s", e)
    try:
        # ⚠️ v773 · INI-03: la MISMA lista a la que lleva (Summary → «Earned, not invoiced»), con las terminadas, en pausa y
        # archivadas: sumaba solo las activas, así que al acabar la obra su dinero desaparecía del Home ($40,000 aquí y
        # $200,000 allí). Incluye los trabajos aislados hechos (v727).
        from core import finance as F
        _sf = F.sin_facturar_ids(grupo)
        _cert, _n = round(sum(v for _p, _nom, v in _sf), 2), len(_sf)
        out.append({"slug": "facturar", "valor": T.dinero(_cert, 0), "etq": t("Work to bill"),
                    "pie": t("done and not invoiced · {n}", n=_n),
                    # v727 · a la lista que lo suma (Summary → «Earned, not invoiced»): obras y trabajos, cada uno con
                    # su factura preparada; en Invoices no se veía qué faltaba
                    "ir": lambda: _ir("finanzas", "📊 Resumen", _pnl_ind="sinfac")})
    except Exception as e:
        logger.warning("operaciones_ui.dinero por facturar: %s", e)
    try:
        from core import quotes as Q
        r = Q.resumen(grupo)
        pe = r.get("por_estado") or {}
        n = int(pe.get(Q.ENVIADA, 0)) + int(pe.get(Q.VENCIDA, 0))
        out.append({"slug": "cotiz", "valor": str(n), "etq": t("Quotes to follow up"),
                    "pie": t("{m} waiting for an answer", m=T.dinero(r.get("en_calle", 0), 0)),
                    "ir": lambda: _ir("finanzas", "📄 Cotizaciones")})
    except Exception as e:
        logger.warning("operaciones_ui.dinero cotizaciones: %s", e)
    try:
        from core import expenses as E
        _act = {f["pid"] for f in filas}
        _r = [x for x in E.group_expenses(grupo)["proyectos"]
              if str(x.get("id")) in _act and not x.get("interno") and (x.get("over") or x.get("over_proj"))]
        out.append({"slug": "riesgo", "valor": str(len(_r)), "etq": t("Budgets at risk"),
                    "pie": t("over, or will be at this rate"),
                    "ir": lambda: _ir("finanzas", "💰 Gastos")})
    except Exception as e:
        logger.warning("operaciones_ui.dinero presupuestos: %s", e)
    return out


def _cash(grupo, filas):
    items = dinero(grupo, filas)
    with st.container(key="ops_cash_caja"):
        st.markdown(f"<p class='ops-h'>{_esc(t('Cash & billing'))}</p>", unsafe_allow_html=True)
        with st.container(key="ops_cash"):
            for col, x in zip(st.columns(len(items) or 1), items):
                if col.button(f"{x['valor']}\n\n{x['etq']}\n\n{x['pie']}", key=f"opsc_{x['slug']}", width="stretch",
                              help=t("Go there")):
                    x["ir"]()


# ─────────────────────────────────────────────────────────────────────────────
# 8 · Today's crew: el tablero × el fichaje × el Pre-Start × las credenciales × el plan
# ─────────────────────────────────────────────────────────────────────────────
def fichaje_hoy(grupo, hoy=None) -> dict:
    """El fichaje de HOY del grupo, de una lectura: las sesiones abiertas, quién está en la jornada sin obra, quién está
    en una obra (y en cuál) y quién fichó hoy aunque ya cerrase (la hoja guarda la hora local del grupo). Solo lee.

    ⚠️ v740 · lo usan «Today's crew» del Home y Planning → Day route: el mismo dato y la MISMA regla (`estado_hoy`),
    para que las dos pantallas no digan cosas distintas de la misma persona a la misma hora."""
    from core import timeclock as TC
    hoy = hoy or clock.today()
    try:
        abiertos = TC.open_now(grupo)
    except Exception:
        abiertos = []
    try:
        hoy_s = hoy.isoformat()
        fichados = {str(r.get("User", "")) for r in TC._cached_records()
                    if str(r.get("Group", "")).strip() == str(grupo) and str(r.get("Clock In", "")).startswith(hoy_s)}
    except Exception:
        fichados = set()
    return {"abiertos": abiertos, "jornada": {x["usuario"] for x in abiertos if x["tipo"] == TC.TIPO_GENERAL},
            "en_obra": {x["usuario"]: x for x in abiertos if x["tipo"] != TC.TIPO_GENERAL}, "fichados": fichados}


def estado_hoy(u, pid, ini, hm, f) -> tuple:
    """(texto, tono) de una persona planificada HOY en la obra `pid` desde la hora `ini` («HH:MM»), a la hora `hm`, con
    el fichaje `f` de `fichaje_hoy`. La regla de «Today's crew» (v713), también la de Day route (v740)."""
    en_obra = f["en_obra"]
    if u in en_obra and str(en_obra[u].get("proyecto_id", "")) == str(pid):
        return t("in since {h}", h=str(en_obra[u]["clock_in"])[11:16]), "verde"
    if u in en_obra:
        return t("clocked in at {j}", j=corto(en_obra[u].get("proyecto", ""))), "ambar"
    if u in f["jornada"]:
        return t("on the clock, no project"), "ambar"
    if hm < ini:
        return t("starts {h}", h=ini), "gris"
    if u in f["fichados"]:
        return t("clocked today"), "verde"
    return t("not clocked in"), "rojo"


def crew(grupo, eq, filas) -> dict:
    """Por obra de hoy: quién está, si ya fichó y dónde, si la obra tiene su Pre-Start, si alguien va con una credencial
    vencida o está el día entero en dos obras; y las obras ATRASADAS sin nadie hoy. Solo lee."""
    hoy, hm = clock.today(), clock.now().strftime("%H:%M")
    fich = fichaje_hoy(grupo, hoy)
    abiertos = fich["abiertos"]
    cred = {}
    try:
        from core import admin_digest
        from core import credentials as CR
        for c in CR.expiring(grupo):
            cred.setdefault(str(c["usuario"]), c)        # la más urgente primero (`expiring` ordena)
        plazo = admin_digest.plazo_credencial
    except Exception:
        plazo = str
    try:
        from core import prestart as PS
        _ps = PS.hecho_hoy
    except Exception:
        _ps = None
    fila = {f["pid"]: f for f in filas}
    # ¿dónde más está hoy cada persona? (dos obras el día ENTERO = doble turno; con franjas, va de una a otra)
    donde = {}
    for o in eq["obras"]:
        for p in o.get("personas", []):
            donde.setdefault(p["usuario"], []).append((o["pid"], o["nombre"], bool(p.get("ini") or p.get("fin"))))

    def _persona(p, pid):
        u, ini = p["usuario"], (p.get("ini") or "07:00")
        con_franja = bool(p.get("ini") or p.get("fin"))
        est, tono = estado_hoy(u, pid, ini, hm, fich)
        c = cred.get(u)
        otras = [x for x in donde.get(u, []) if x[0] != pid]
        doble = ""
        if otras:
            doble = (t("also all day on {j}", j=corto(otras[0][1]))
                     if not con_franja and any(not x[2] for x in otras) else t("also on {j}", j=corto(otras[0][1])))
        return {"usuario": u, "nombre": p["nombre"], "estado": est, "tono": tono,
                "franja": f"{ini}–{p.get('fin') or '15:30'}" if con_franja else "",
                "aviso": f"{c['tipo']} {plazo(c['dias'])}" if c else "", "aviso_rojo": bool(c and c["dias"] < 0),
                "doble": doble, "doble_aviso": bool(otras) and not con_franja}

    obras_hoy = []
    for o in eq["obras"]:
        obras_hoy.append({**o, "fila": fila.get(o["pid"]) or {},
                          "personas": [_persona(p, o["pid"]) for p in o.get("personas", [])],
                          "prestart": (_ps(o["pid"], grupo) if (_ps and o["pid"]) else None)})
    con_gente = {o["pid"] for o in eq["obras"] if o["pid"]}
    sin_nadie = sorted([f for f in filas if f["retraso"] and f["pid"] not in con_gente], key=lambda f: -f["retraso"])
    return {"obras": obras_hoy, "sin_nadie": sin_nadie, "n_in": len({x["usuario"] for x in abiertos})}


_COLOR = {"verde": "green", "ambar": "orange", "rojo": "red", "gris": "gray"}


def _equipo(grupo, eq, filas):
    """⚠️ v716 · Today's crew, DESPLEGABLE (decisión del usuario: abierta medía 542 px). Cerrada, su línea dice lo esencial
    —en obra, fichados, libres— y cuántas personas hay que mirar (doble turno o credencial). Con clave (trampa 35)."""
    c = None
    if eq["finde"]:
        _res = t("the company does not work today: {n}", n=_esc(eq["cerrado"])) if eq.get("cerrado") else t("nothing planned today")
    elif not eq["staff"]:
        _res = t("no field staff")
    else:
        c = crew(grupo, eq, filas)
        _res = t("{a} assigned · {i} clocked in now · {l} free", a=eq["asig"], i=c["n_in"], l=eq["libres"])
        _mirar = {p["usuario"] for o in c["obras"] for p in o["personas"] if p["aviso"] or p["doble_aviso"]}
        if _mirar:
            _res += " · :orange[:material/warning: " + t("{n} to check", n=len(_mirar)) + "]"
    _tit = t("Today's crew")
    with st.expander(f"**{_tit}** · {_res}", key="exp_ops_equipo"):
        _equipo_dentro(grupo, eq, filas, c)


def _equipo_dentro(grupo, eq, filas, c=None):
    from core import projects_ui as PU
    with st.container(key="ops_equipo"):
        if eq.get("cerrado") and eq["finde"]:
            st.caption(t("The company does not work today: {n}.", n=_esc(eq["cerrado"])))
        elif eq["finde"]:
            # ⚠️ v711 · el día ENTERO («Today is Sunday», no «Today is sun»)
            st.caption(t("Today is {d} and nothing is planned. The normal week is Monday to Friday; the weekend is added "
                         "from the Board when it is needed.", d=t(DIAS[eq["hoy"].weekday()])))
        elif not eq["staff"]:
            st.caption(t("There is no field staff in this company."))
        else:
            c = c or crew(grupo, eq, filas)
            # el borde de cada obra, con el color de su trabajo en el tablero (el lenguaje visual de la agenda, v199)
            st.markdown("<style>" + "".join(f".st-key-opsw_j_{i} button{{border-left:4px solid {o['color']}!important;"
                                            "padding-left:10px!important}" for i, o in enumerate(c["obras"]))
                        + "</style>", unsafe_allow_html=True)
            for i, o in enumerate(c["obras"]):
                f = o["fila"]
                _est = ""
                if f:
                    _est = (f" · :red[{t('{n}d behind', n=f['retraso'])}]" if f["retraso"] else
                            f" · :green[{t('{n}d ahead', n=f['adelanto'])}]" if f["adelanto"] else
                            f" · :green[{t('on time')}]")
                _pre = ""
                if o["prestart"] is True:
                    _pre = " · :green[:material/task_alt: " + t("Pre-Start done") + "]"
                elif o["prestart"] is False:
                    _pre = " · :orange[:material/assignment_late: " + t("no Pre-Start yet") + "]"
                if st.button(f"**{o['nombre']}**{_est}{_pre}", key=f"opsw_j_{i}", type="tertiary", width="stretch",
                             help=t("Open the project")):
                    if o["pid"]:
                        _abrir_obra(o["pid"])
                    else:
                        _al_tablero(eq)
                with st.container(horizontal=True, gap="small", key=f"opsw_g_{i}"):
                    for k, p in enumerate(o["personas"]):
                        _l = f"**{p['nombre']}** · :{_COLOR[p['tono']]}[● {p['estado']}]"
                        if p["franja"]:
                            _l += f" · {p['franja']}"
                        if p["doble"]:
                            _l += (f" · :orange[:material/call_split: {p['doble']}]" if p["doble_aviso"]
                                   else f" · {p['doble']}")
                        if p["aviso"]:
                            _l += (" · :red[:material/warning: " if p["aviso_rojo"] else
                                   " · :orange[:material/warning: ") + p["aviso"] + "]"
                        if st.button(_l, key=f"opsw_p_{i}_{k}", width="content",
                                     help=t("Open {n}'s day on the board", n=p["nombre"])):
                            _dia_de(eq, p["usuario"])
            if not c["obras"]:
                st.caption(t("Nobody is assigned today."))
            # las atrasadas sin nadie hoy → «Plan it» (v666: Planning → Assign con ESA obra; es un callback, sin rerun)
            if c["sin_nadie"]:
                st.markdown(f"<div class='ops-sub'>{_esc(t('Behind and nobody on it today'))} · "
                            f"{len(c['sin_nadie'])}</div>", unsafe_allow_html=True)
                with st.container(horizontal=True, gap="small", key="opsw_none"):
                    for k, f in enumerate(c["sin_nadie"][:MAX_SIN_NADIE]):
                        st.button(f":red[{t('{n}d', n=f['retraso'])}] {corto(f['nombre'])}", key=f"opsw_s_{k}",
                                  width="content", help=t("Plan it: Planning → Assign, with this project"),
                                  on_click=PU._planificar_obra, args=(f["pid"],))
                    if len(c["sin_nadie"]) > MAX_SIN_NADIE:
                        st.caption(t("+{n} more", n=len(c["sin_nadie"]) - MAX_SIN_NADIE))
            # libres, de descanso y de baja: con NOMBRE
            if eq["libres_l"]:
                st.markdown(f"<div class='ops-sub'>{_esc(t('Free today'))} · {len(eq['libres_l'])}</div>",
                            unsafe_allow_html=True)
                with st.container(horizontal=True, gap="small", key="opsw_lib"):
                    for k, n in enumerate(eq["libres_l"]):
                        if st.button(n, key=f"opsw_l_{k}", width="content", help=t("See who is free on the board")):
                            _al_tablero(eq)                     # v725 · sin vista «Free»: la semana
            _fuera = [t("{n} (off)", n=n) for n in eq["off_l"]] + [t("{n} (on leave)", n=n) for n in eq["leave_l"]]
            if _fuera:
                st.caption(t("Not working today: {l}", l=", ".join(_fuera)))
        if st.button(t(":material/calendar_view_week: Open today's board"), key="ops_tablero", type="primary",
                     width="stretch"):
            _al_tablero(eq)


# ─────────────────────────────────────────────────────────────────────────────
# 9 · Needs you today: la frase, el detalle debajo y un botón que dice qué hacer
# ─────────────────────────────────────────────────────────────────────────────
_TONOS = {"rojo": (ROJO_BG, ROJO_TX), "ambar": (AMBAR_BG, AMBAR_TX),
          "gris": (GRIS_BG, GRIS_TX)}          # v756 · lo de prioridad BAJA (credenciales a 31-60 días)


def _pl(n, uno, varios) -> str:
    return t(uno, n=n) if n == 1 else t(varios, n=n)


def necesita(grupo, filas, d) -> tuple:
    """`revisar` sin lo que no se pudo mirar: (filas, lo que está a cero)."""
    return revisar(grupo, filas, d)[:2]


def revisar(grupo, filas, d) -> tuple:
    """Lo que te necesita, UNA fila por tipo y primero lo rojo → (filas, lo que está a cero, para «All clear», lo que NO
    se pudo mirar). ⚠️ v769 · INI-07: con las lecturas caídas el Home decía «Nothing needs you right now» y «✓ All clear:
    field alarms · credentials…»: afirmaba haber mirado. `d=None` = el resumen de la empresa no se pudo leer.
    Cada fila: {slug, icono, frase, detalle, verbo, tono, ir, irs, casos, abrir}. `ir`: con uno, a ese; con varios, la
    cartera con ESAS obras (como los indicadores, v558) o la pantalla donde se resuelven. ⚠️ v733 · la fila ya no lleva
    a otra pantalla: se DESPLIEGA en el Home y cada caso trae su acción (`necesita_ui`, decisión del usuario sobre la
    maqueta del 07/12/2026). `casos`: lo que enseña cada caso (una lista, o una función si hay que leerlos: solo al
    desplegar); `irs`: el «Open … ›» de cada uno; `abrir`: el texto de ese enlace con uno y con varios."""
    from core import admin_digest
    nom = {f["pid"]: f["nombre"] for f in filas}
    out, limpio, sin_ver = [], [], []
    _sin_d = d is None
    d = d or {}
    _obra = (t("Open the project"), t("Open in Projects"))

    def _tipo(slug, icono, frase, verbo, tono, items, ir_varios=None, vacio=None, extra="", casos=None, abrir=_obra,
              cuenta=None, fallo=False):
        """`items`: [(texto, pid o None, ir de ESE)]; `frase(n)`; `vacio`: su nombre en «All clear»; `casos`: el
        objeto de cada item, en su orden (o una función que los lee); `cuenta`: lo que cuenta la frase, si no son
        los items (las alarmas: una fila por OBRA, la frase cuenta ALARMAS)."""
        if not items:
            if vacio:
                (sin_ver if fallo else limpio).append(vacio)
            return
        n = len(items)
        fr = frase(n if cuenta is None else cuenta)
        ir = items[0][2]
        if n > 1:
            _pids = list(dict.fromkeys(p for _x, p, _i in items if p))
            if ir_varios is not None:
                ir = ir_varios
            elif _pids:
                def ir(ids=tuple(_pids), m=fr):
                    _ir("proyectos", "📊 Proyectos", _cart_pending={"solo": {"motivo": m, "ids": list(ids)}})
        _det = " · ".join(x for x, _p, _i in items[:2]) + (" " + t("and {n} more", n=n - 2) if n > 2 else "")
        out.append({"slug": slug, "icono": icono, "frase": fr + extra, "detalle": _det, "verbo": verbo,
                    "tono": tono, "ir": ir, "irs": [i for _x, _p, i in items],
                    "casos": casos if casos is not None else [None] * n, "abrir": abrir})

    # ── lo rojo ──
    # v733 · cada ALARMA es un caso (la fila las cuenta por obra, como la campana): se leen al desplegar
    _al_ids = {str(a["id"]) for a in d.get("alarmas", [])}

    def _alarmas():
        from core import alerts as AL
        return sorted((r for r in AL._alarmas_visibles() if str(r.get("ProjectID", "")) in _al_ids
                       and str(r.get("Status", "")) == "abierta" and AL.es_alarma(r)
                       and str(r.get("Group", "") or grupo) == str(grupo)),
                      key=lambda r: str(r.get("Date", "")))
    _tipo("alarmas", ":red[:material/notifications:]",
          lambda n: _pl(n, "{n} field alarm open", "{n} field alarms open"), t("Resolve"), "rojo",
          [(t("{j} · {n} open", j=a["nombre"], n=a["n"]), a["id"], lambda p=a["id"]: _abrir_obra(p))
           for a in d.get("alarmas", [])], vacio=t("field alarms"), casos=_alarmas, fallo=_sin_d,
          # v733 · la frase cuenta ALARMAS: «1 field alarm open» con 2 en la obra, y al desplegarla salían 2
          cuenta=sum(int(a.get("n") or 0) for a in d.get("alarmas", [])) or None)
    _pe, _pec, _mal = [], [], False
    try:
        from core import orders as O
        for o in O.atrasadas(grupo):
            pid = str(o.get("ProjectID", ""))
            _w = str(o.get("Description", "") or o.get("Supplier", "") or o.get("ID", ""))
            _pe.append((t("{w} · {j} · {n} d late", w=_w, j=nom.get(pid, pid), n=o["dias"]), pid,
                        lambda p=pid: _abrir_obra(p)))
            _pec.append(dict(o, _obra=nom.get(pid, pid)))
    except Exception as e:
        logger.warning("operaciones_ui.necesita pedidos: %s", e)
        _mal = True
    _tipo("pedidos", ":red[:material/local_shipping:]", lambda n: _pl(n, "{n} delivery late", "{n} deliveries late"),
          t("Chase"), "rojo", _pe, vacio=t("late deliveries"), casos=_pec, fallo=_mal)
    _pa = [f for f in filas if f["sig"].get("tono") == "rojo"]
    _tipo("paradas", ":red[:material/pending_actions:]",
          lambda n: _pl(n, "{n} activity should have started", "{n} activities should have started"),
          t("See"), "rojo",
          [(f"{f['sig'].get('actividad', '')} ({corto(f['nombre'])})", f["pid"], lambda p=f["pid"]: _abrir_obra(p))
           for f in _pa], casos=_pa,
          # v772 · INI-15: la frase cuenta ACTIVIDADES; con 3 paradas en una obra decía 1
          cuenta=sum(int(f["sig"].get("n") or 1) for f in _pa) or None)
    _tipo("vencidos", ":red[:material/block:]",
          lambda n: _pl(n, "{n} project past its end date", "{n} projects past their end date"),
          t("New date"), "rojo",
          [(f"{corto(x['nombre'])} ({x['fin'][8:10]}/{x['fin'][5:7]})", x["id"], lambda p=x["id"]: _abrir_obra(p))
           for x in d.get("vencidos", [])], casos=list(d.get("vencidos", [])))
    # ── lo ámbar ──
    _nm_l = list(d.get("near_miss", []))
    _tipo("near_miss", ":orange[:material/health_and_safety:]",
          lambda n: _pl(n, "{n} near miss reported", "{n} near misses reported"), t("Read"), "ambar",
          # ⚠️ v781 · INI-10: por su ID. Se buscaba por el NOMBRE: con dos «Darling Park — North», el near miss de una abría la otra
          [(f"{corto(x['proyecto'])} · {dmy(x['fecha'])}", x["id"], lambda p=x["id"]: _abrir_obra(p)) for x in _nm_l],
          vacio=t("near misses"), casos=_nm_l, fallo=_sin_d)
    try:
        _nm = admin_digest.nombres_usuarios()
    except Exception:
        _nm = {}
    _cr, _crc = [], []
    for c in d.get("cred_venc", []):
        _n = _nm.get(str(c["usuario"]), str(c["usuario"]))
        _cr.append((f"{c['tipo']} · {_n} ({admin_digest.plazo_credencial(c['dias'])})", None,
                    lambda u=c["usuario"], n=_n: _ir("planificacion", "👷 Usuarios", gp_fichasel=f"{n} ({u})")))
        _crc.append(dict(c, nombre=_n))
    # v756 · #16 del tracker: «Important» (vencida o ≤ 30 d) en ámbar, y «Low» (de 31 d a 2 meses) en gris, aparte
    _tipo("credenciales", ":orange[:material/badge:]",
          lambda n: _pl(n, "{n} credential to renew", "{n} credentials to renew"), t("Renew"), "ambar", _cr,
          ir_varios=lambda: _ir("planificacion", "👷 Usuarios"), vacio=t("credentials"), casos=_crc, fallo=_sin_d,
          abrir=(t("Open Workers"), t("Open Workers")), extra=" · " + t("Important"))
    _cb, _cbc = [], []
    for c in d.get("cred_pronto", []):
        _n = _nm.get(str(c["usuario"]), str(c["usuario"]))
        _cb.append((f"{c['tipo']} · {_n} ({admin_digest.plazo_credencial(c['dias'])})", None,
                    lambda u=c["usuario"], n=_n: _ir("planificacion", "👷 Usuarios", gp_fichasel=f"{n} ({u})")))
        _cbc.append(dict(c, nombre=_n))
    _tipo("vencen_pronto", ":gray[:material/badge:]",
          lambda n: _pl(n, "{n} credential expiring within 2 months", "{n} credentials expiring within 2 months"),
          t("Renew"), "gris", _cb, ir_varios=lambda: _ir("planificacion", "👷 Usuarios"), casos=_cbc,
          abrir=(t("Open Workers"), t("Open Workers")), extra=" · " + t("Low"))
    _au, _auc, _mal = [], [], False
    try:
        from core import ausencias as AU
        _auc = list(AU.pendientes(grupo))
        _au = [(f"{r.get('Name') or r.get('User', '')} · {AU.nombre_tipo(r.get('Type', ''))}", None,
                lambda: _ir("planificacion", "🌴 Ausencias")) for r in _auc]
    except Exception as e:
        logger.warning("operaciones_ui.necesita ausencias: %s", e)
        _mal = True
    _tipo("ausencias", ":orange[:material/event_busy:]",
          lambda n: _pl(n, "{n} absence to approve", "{n} absences to approve"), t("Decide"), "ambar", _au,
          ir_varios=lambda: _ir("planificacion", "🌴 Ausencias"), vacio=t("absences"), casos=_auc, fallo=_mal,
          abrir=(t("Open Absences"), t("Open Absences")))
    _co, _coc, _mal = [], [], False
    try:
        from core import correcciones as CO
        _coc = list(CO.pendientes(grupo))
        _co = [(" · ".join(x for x in (str(r.get('Name') or r.get('User', '')), str(r.get('Project', '')).strip()) if x), None,
                lambda: _ir("planificacion", "⏱ Correcciones")) for r in _coc]
    except Exception as e:
        logger.warning("operaciones_ui.necesita correcciones: %s", e)
        _mal = True
    _tipo("correcciones", ":orange[:material/schedule_send:]",
          lambda n: _pl(n, "{n} time fix to review", "{n} time fixes to review"), t("Decide"), "ambar", _co,
          ir_varios=lambda: _ir("planificacion", "⏱ Correcciones"), vacio=t("time fixes"), casos=_coc, fallo=_mal,
          abrir=(t("Open Time fixes"), t("Open Time fixes")))
    _pts = list(d.get("partes_por_revisar", []))
    _tipo("partes", ":orange[:material/rate_review:]",
          lambda n: _pl(n, "{n} daily log to confirm", "{n} daily logs to confirm"), t("Confirm"), "ambar",
          [(f"{corto(x['nombre'])} · {x['autor']} · {x['dias']} d", x["id"], lambda p=x["id"]: _abrir_obra(p))
           for x in _pts], casos=_pts)
    _fs, _fsc, _tot = [], [], 0.0
    try:
        from core import invoices as I
        for f in I.list_facturas(grupo):
            if str(f.get("Status", "")).lower() == "anulada" or I.estado_cobro(f) != "vencida":
                continue
            _m = _num(f.get("Total")) - _num(f.get("Collected"))
            _tot += _m
            _fs.append((t("No. {n} · {c} · {m}", n=f.get("Number", ""), c=f.get("ClientName", ""), m=T.dinero(_m, 0)),
                        None, lambda: _ir("finanzas", "🧾 Facturas")))
            _fsc.append(dict(f, _debe=_m))
    except Exception as e:
        logger.warning("operaciones_ui.necesita facturas: %s", e)
    _tipo("facturas", ":orange[:material/receipt:]", lambda n: _pl(n, "{n} invoice overdue", "{n} invoices overdue"),
          t("Collect"), "ambar", _fs, ir_varios=lambda: _ir("finanzas", "🧾 Facturas"),
          extra=(" · " + T.dinero(_tot, 0)) if _fs else "", casos=_fsc,
          abrir=(t("Open Invoices"), t("Open Invoices")))
    _sa = list(d.get("sin_asignar", []))
    _tipo("sin_asignar", ":orange[:material/engineering:]",
          lambda n: _pl(n, "{n} project with no field staff", "{n} projects with no field staff"), t("Assign"), "ambar",
          [(corto(x["nombre"]), x["id"], lambda p=x["id"]: _abrir_obra(p)) for x in _sa], casos=_sa)
    # v747 · D1 (R02–R05 de Codex): las tareas de To-do «For Office» de todas las obras, la que vence antes primero; en
    # rojo si alguna ya pasó su fecha. Se marcan aquí (`necesita_ui`); una → su obra en To-do.
    try:
        from core import tareas as TA
        from core.maps import literal_md
        _hoy = clock.today(grupo)
        _tac = list(TA.para_oficina(grupo))
        _ta = [(f"{literal_md(str(r.get('Text', ''))[:60])} · {corto(nom.get(str(r.get('ProjectID', '')), '') or str(r.get('ProjectID', '')))}",
                str(r.get("ProjectID", "")), lambda p=str(r.get("ProjectID", "")): abrir_tareas(p)) for r in _tac]
        _tarde = any(TA.dias_tarde(r, _hoy) for r in _tac)
        _tipo("tareas", ":red[:material/checklist:]" if _tarde else ":orange[:material/checklist:]",
              lambda n: _pl(n, "{n} To-do task for the office", "{n} To-do tasks for the office"), t("Tick off"),
              "rojo" if _tarde else "ambar", _ta, vacio=t("office tasks"), casos=_tac,
              abrir=(t("Open its To-do"), t("Open in Projects")))
    except Exception as e:
        logger.warning("operaciones_ui.necesita tareas: %s", e)
        sin_ver.append(t("office tasks"))
    # v727 · E3: los TRABAJOS (JOB-####) que esperan a la oficina: hechos por el campo (a cerrar; el aislado, también a
    # facturar) y por programar. Uno → su ficha; varios → Projects → Jobs con ESE filtro.
    try:
        from core import finance as F
        from core import jobs as J
        _js = J.list_jobs(grupo)
        _hechos = [j for j in _js if J.estado(j) == J.HECHO]
        _aisl = any(not str(j.get("ParentID", "")).strip() for j in _hechos)

        def _det_job(j):
            _pr = F.precio_trabajo(j) if not str(j.get("ParentID", "")).strip() else 0.0
            return corto(j.get("Name", "")) + (f" · {T.dinero(_pr, 0)}" if _pr > 0 else "")

        _tipo("jobs_hechos", ":violet[:material/handyman:]",
              (lambda n: _pl(n, "{n} job done — to close and invoice", "{n} jobs done — to close and invoice"))
              if _aisl else (lambda n: _pl(n, "{n} job done — to close", "{n} jobs done — to close")),
              t("Close"), "ambar",
              [(_det_job(j), None, lambda jid=str(j.get("ID", "")): _ir("proyectos", "🧰 Trabajos", _job_open=jid))
               for j in _hechos], ir_varios=lambda: _ir("proyectos", "🧰 Trabajos", _jobs_f="done", _job_open=None),
              casos=_hechos, abrir=(t("Open the job"), t("Open Jobs")))
        _prog = [j for j in _js if J.estado(j) == J.POR_PROGRAMAR]
        _tipo("jobs_programar", ":orange[:material/handyman:]",
              lambda n: _pl(n, "{n} job to schedule", "{n} jobs to schedule"), t("Schedule"), "ambar",
              [(corto(j.get("Name", "")), None,
                lambda jid=str(j.get("ID", "")): _ir("proyectos", "🧰 Trabajos", _job_open=jid)) for j in _prog],
              ir_varios=lambda: _ir("proyectos", "🧰 Trabajos", _jobs_f="toschedule", _job_open=None),
              casos=_prog, abrir=(t("Open the job"), t("Open Jobs")))
    except Exception as e:
        logger.warning("operaciones_ui.necesita trabajos: %s", e)
    # v722 · WhatsApp (etapa 2): lo que el asistente propuso y espera un Confirm (E2), y las preguntas del constructor
    # sin respuesta de la cuadrilla en más de las horas de obra de los ajustes (E4). Cada una lleva a SU obra → WhatsApp.
    try:
        from core import whatsapp as WA
        _wac = list(WA.esperan(grupo))
        _wa = [(f"{corto(nom.get(str(p.get('ProjectID', '')), '') or t('no project yet'))} · "
                f"{WA.detalle(p).get('who') or p.get('Sender', '')}: {str(p.get('Summary', ''))[:60]}",
                str(p.get("ProjectID", "") or "") or None, lambda p=p: abrir_whatsapp(p.get("ProjectID")))
               for p in _wac]
        _wsp = (t("Open in WhatsApp"), t("Open WhatsApp"))
        _tipo("whatsapp", ":green[:material/forum:]",
              lambda n: _pl(n, "{n} WhatsApp proposal to confirm", "{n} WhatsApp proposals to confirm"), t("Confirm"),
              "ambar", _wa, ir_varios=lambda: _ir("proyectos", "💬 WhatsApp", cpxseg_wa_sec="inbox"),
              vacio=t("WhatsApp"), casos=_wac, abrir=_wsp)
        _src = list(WA.sin_respuesta(grupo))
        _sr = [(f"{corto(nom.get(str(p.get('ProjectID', '')), '') or t('no project yet'))} · {p.get('Sender', '')} · "
                f"{p['horas']} h", str(p.get("ProjectID", "") or "") or None,
                lambda p=p: abrir_whatsapp(p.get("ProjectID"))) for p in _src]
        _tipo("preguntas", ":red[:material/help:]",
              lambda n: _pl(n, "{n} builder question with no answer", "{n} builder questions with no answer"),
              t("See"), "rojo", _sr, ir_varios=lambda: _ir("proyectos", "💬 WhatsApp", cpxseg_wa_sec="inbox"),
              casos=_src, abrir=_wsp)
    except Exception as e:
        logger.warning("operaciones_ui.necesita whatsapp: %s", e)
        if t("WhatsApp") not in limpio:
            sin_ver.append(t("WhatsApp"))
    # lo rojo primero y lo de prioridad baja (gris, v756) al final (orden estable: lo de antes conserva el suyo)
    out.sort(key=lambda x: {"rojo": 0, "gris": 2}.get(x["tono"], 1))
    return out, limpio, sin_ver


def abrir_tareas(pid):
    """v747 · La obra, en su pestaña To-do (como `abrir_whatsapp`)."""
    st.session_state["_prj_sec_pending"] = "✅ Tareas"
    _abrir_obra(pid)


def abrir_whatsapp(pid):
    """La obra, en su pestaña WhatsApp; sin obra, Projects → WhatsApp → «No job yet»."""
    if pid:
        st.session_state["_prj_sec_pending"] = "💬 WhatsApp"
        _abrir_obra(pid)
    else:
        _ir("proyectos", "💬 WhatsApp", cpxseg_wa_sec="inbox")


def _necesita(grupo, filas, d, eq=None):
    """v733 · «Needs you today» se RESUELVE en el Home (decisión del usuario sobre la maqueta del 07/12/2026): cada fila
    se despliega con sus casos y la acción de su pantalla (`core/necesita_ui`). `eq`: quién está hoy en cada obra."""
    from core import necesita_ui
    necesita_ui.render(grupo, filas, d, eq)


# ─────────────────────────────────────────────────────────────────────────────
# 10 · Next 7 days: lo que arranca, lo que debe acabar, lo que llega y la obra que se entrega
# ─────────────────────────────────────────────────────────────────────────────
_ICONO_EV = {"wa": ":green[:material/forum:]", "obra": ":red[:material/sports_score:]", "entrega": ":orange[:material/local_shipping:]",
             "ini": ":blue[:material/play_circle:]", "fin": ":green[:material/flag:]",
             "job": ":green[:material/handyman:]",                  # v727 · un trabajo (JOB-####)
             "closed": ":violet[:material/event_busy:]"}            # v785 · festivo, cierre o día libre de todos


def proximos(grupo, filas) -> list:
    """Del PLAN de cada obra activa (las fechas de `project_schedule`, de lunes a viernes: D1 de v698), de sus pedidos
    pendientes con fecha y de su fecha de fin. Una actividad empezada no «arranca»: se dice cuándo debe acabar."""
    from core.num import parse_date
    hoy = clock.today()
    lim = hoy + timedelta(days=7)
    ev = []
    for f in filas:
        ps = f.get("ps") or {}
        acts = (ps.get("sched") or {}).get("activities") or []
        av = ps.get("avances") or []
        for i, a in enumerate(acts):
            pct = float(av[i]) if i < len(av) else 0.0
            fi, ff = a.get("fecha_inicio"), a.get("fecha_fin")
            if pct <= 0 and fi and hoy <= fi <= lim:
                ev.append({"fecha": fi, "tipo": "ini", "texto": t("{a} starts", a=a["nombre"]),
                           "pid": f["pid"], "obra": f["nombre"]})
            elif 0 < pct < 100 and ff and hoy <= ff <= lim:
                ev.append({"fecha": ff, "tipo": "fin",
                           "texto": t("{a} should finish · {p}% done", a=a["nombre"], p=_pct(pct)),
                           "pid": f["pid"], "obra": f["nombre"]})
        fin = parse_date(f["fin"])
        if fin and hoy <= fin <= lim:
            ev.append({"fecha": fin, "tipo": "obra", "texto": t("The project is due to finish"),
                       "pid": f["pid"], "obra": f["nombre"]})
    try:
        from core import orders as O
        act = {f["pid"]: f["nombre"] for f in filas}
        for o in O.list_group(grupo, O.PENDIENTE):
            pid = str(o.get("ProjectID", ""))
            fe = parse_date(o.get("ExpectedDate"))
            if pid in act and fe and hoy <= fe <= lim:
                _w = str(o.get("Description", "") or o.get("Supplier", "") or o.get("ID", ""))
                ev.append({"fecha": fe, "tipo": "entrega", "texto": t("Delivery due: {w}", w=_w),
                           "pid": pid, "obra": act[pid]})
    except Exception as e:
        logger.warning("operaciones_ui.proximos pedidos: %s", e)
    # v722 · los compromisos con fecha que salieron de WhatsApp (E2: «el viernes reduzco las cajas»)
    try:
        from core import whatsapp as WA
        act = {f["pid"]: f["nombre"] for f in filas}
        for p in WA.compromisos(grupo, hoy, lim):
            pid = str(p.get("ProjectID", "") or "")
            ev.append({"fecha": p["fecha"], "tipo": "wa", "pid": pid, "obra": act.get(pid, "") or t("no project yet"),
                       "texto": t("{who}: {what} (WhatsApp)", who=p.get("Sender", ""), what=p.get("Summary", ""))})
    except Exception as e:
        logger.warning("operaciones_ui.proximos whatsapp: %s", e)
    # v727 · E3: los TRABAJOS: el que está programado y empieza, y el que debe terminar (su fin estimado). Se dice con su
    # tipo («Scaffolding should finish») y, detrás, su obra (el de una obra) o su nombre (el aislado).
    try:
        from core import jobs as J
        from core import projects as P
        _nom = {str(p.get("ID", "")): str(p.get("Name", ""))
                for p in P.list_projects(grupo=grupo, incluir_archivados=True)}
        for j in J.list_jobs(grupo):
            _e = J.estado(j)
            if _e not in (J.PROGRAMADO, J.EN_CURSO):
                continue
            jid, par = str(j.get("ID", "")), str(j.get("ParentID", "")).strip()
            _q = str(j.get("Type", "") or "").strip() or str(j.get("Name", ""))
            _ob = _nom.get(par, "") if par else str(j.get("Name", ""))
            fi, ff = parse_date(j.get("StartDate")), parse_date(j.get("EndDateEst"))
            if _e == J.PROGRAMADO and fi and hoy <= fi <= lim:
                ev.append({"fecha": fi, "tipo": "job", "texto": t("{a} starts", a=_q), "pid": jid,
                           "obra": _ob or jid})
            elif ff and hoy <= ff <= lim and ff != fi:
                ev.append({"fecha": ff, "tipo": "job", "texto": t("{a} should finish", a=_q), "pid": jid,
                           "obra": _ob or jid})
    except Exception as e:
        logger.warning("operaciones_ui.proximos trabajos: %s", e)
    # v785 · los días en que la empresa no trabaja: el cierre, el día que empieza (o hoy, si ya está en él)
    try:
        for r in dias_empresa.list_group(grupo, hoy, lim):
            a, b = parse_date(r.get("From")), parse_date(r.get("To"))
            ev.append({"fecha": max(a, hoy), "tipo": "closed", "pid": "", "obra": dias_empresa.nombre_clase(r.get("Kind")),
                       "texto": str(r.get("Name", "")) + (t(" (until {d})", d=b.strftime("%d/%m")) if b and b > a else "")})
    except LecturaFallida:
        raise
    except Exception as e:
        logger.warning("operaciones_ui.proximos dias de la empresa: %s", e)
    _o = {"closed": -1, "job": 0, "obra": 1, "entrega": 2, "ini": 3, "fin": 4, "wa": 5}
    return sorted(ev, key=lambda e: (e["fecha"], _o[e["tipo"]], e["obra"]))


def dia_corto(f, hoy) -> str:
    if f == hoy:
        return t("Today")
    if f == hoy + timedelta(days=1):
        return t("Tomorrow")
    return f"{t(DIAS[f.weekday()])[:3]} {f.strftime('%d/%m')}"


def _proximos(grupo, filas):
    """Por DÍA (hoy primero), una línea por cosa: «▶ Car Assembly starts · C6 L6»."""
    ev = proximos(grupo, filas)
    hoy = clock.today()
    with st.container(key="ops_proximos"):
        _titulo(t("Next 7 days"), t("{n} until {d}", n=len(ev), d=dia_corto(hoy + timedelta(days=7), hoy)))
        if not ev:
            st.caption(t("Nothing in the plan starts or should finish in the next 7 days."))
            return
        todos = st.session_state.get("_ops_prox_todos", False)
        dia = None
        for i, e in enumerate(ev if todos else ev[:FILAS_PROX]):
            if e["fecha"] != dia:
                dia = e["fecha"]
                st.markdown(f"<div class='ops-day{' today' if dia == hoy else ''}'>{_esc(dia_corto(dia, hoy))}"
                            f" · {sum(1 for x in ev if x['fecha'] == dia)}</div>", unsafe_allow_html=True)
            _es_job = e["tipo"] == "job"
            if st.button(f"{_ICONO_EV[e['tipo']]} {e['texto']} · **{corto(e['obra'])}**", key=f"opsx_{i}",
                         type="tertiary", wrap=False, width="stretch",
                         help=f"{e['obra']} — " + (t("Open the job {j}", j=e["pid"]) if _es_job
                                                   else t("Open Absences") if e["tipo"] == "closed" else t("Open the project"))):
                if e["tipo"] == "closed":
                    _ir("planificacion", "🌴 Ausencias")
                elif e["tipo"] == "wa":
                    abrir_whatsapp(e["pid"])
                elif _es_job:
                    _ir("proyectos", "🧰 Trabajos", _job_open=e["pid"])
                else:
                    _abrir_obra(e["pid"])
        if len(ev) > FILAS_PROX:
            if st.button(t("Show fewer") if todos else t("+{n} more, to {d}", n=len(ev) - FILAS_PROX,
                                                         d=ev[-1]["fecha"].strftime("%d/%m")),
                         key="ops_prox_btn", type="tertiary"):
                st.session_state["_ops_prox_todos"] = not todos
                st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# El Home: tres filas de dos (lo que aprieta arriba; cada fila alinea sus dos cajas)
# ─────────────────────────────────────────────────────────────────────────────
def render(grupo):
    from core import admin_digest
    from core import projects as P
    from core import projects_ui as PU
    st.html(_CSS)                     # `st.html` con solo estilo no ocupa sitio
    if not P.is_configured():
        _cabecera(grupo)
        st.info(t("Google Sheets is not configured."))
        return
    eq = equipo_hoy(grupo)
    _cabecera(grupo, eq)              # v716 · el cliente y la fecha | las seis cifras, en UNA fila
    try:
        d = admin_digest.group_digest(grupo)
    except Exception as e:
        logger.warning("operaciones_ui.render digest: %s", e)
        d = None
    lectura = _resumen(grupo, d)
    filas = obras(grupo)
    a1, a2 = st.columns([1.55, 1], gap="medium")
    with a1:
        _tabla_obras(filas)
    with a2:
        _necesita(grupo, filas, d, eq)
    b1, b2 = st.columns([1.55, 1], gap="medium")
    with b1:
        _mapa(filas, eq)
    with b2:
        _proximos(grupo, filas)
    c1, c2 = st.columns([1.55, 1], gap="medium")
    with c1:
        _equipo(grupo, eq, filas)
    with c2:
        _cash(grupo, filas)
    # v647 · la lectura de la IA, AL FINAL y en su sitio de arriba
    if lectura is not None:
        with lectura:
            PU.lectura_ia(grupo)
