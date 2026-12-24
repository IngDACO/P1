"""
Ruta del día (v270): las obras en el mapa, ordenadas para ir a terreno.

- Técnico de campo (`render_mi_ruta`): SUS obras activas asignadas en el mapa,
  ordenadas de la más cercana a la más lejana, con un botón que abre la navegación
  paso a paso en Google Maps pasando por todas las paradas.
- Admin (`render_ruta_dia`): a dónde va HOY cada persona de la cuadrilla (según el
  roster), una parada por obra, para planear el día; desde v740, con el estado de cada
  persona (la regla de «Today's crew» del Home) en el pin y en la parada.

El ORDEN se calcula con una heurística "vecino más cercano" (pura Python, sin coste
ni API). La navegación real por carretera la hace **Google Maps por link** (URL de
direcciones), así que NO gasta la API de geocodificación/Directions.
"""
import html
import math

from core.i18n import t
import urllib.parse
import streamlit as st
from core import dias_empresa
from core import tabla
from core import theme as T


# ── Geometría / orden ────────────────────────────────────────────
def _haversine(a, b) -> float:
    """Distancia aproximada en km entre (lat, lon) a y (lat, lon) b."""
    R = 6371.0
    la1, lo1 = math.radians(a[0]), math.radians(a[1])
    la2, lo2 = math.radians(b[0]), math.radians(b[1])
    dla, dlo = la2 - la1, lo2 - lo1
    h = math.sin(dla / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlo / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def ordenar_ruta(paradas: list, inicio=None) -> list:
    """Ordena paradas [{lat, lon, ini?}]: primero las que tienen HORA (`ini` «HH:MM»), por ella; las demás, por vecino más cercano
    (greedy) desde la última.

    ⚠️ v777 · PLA-12: iba solo por cercanía, desde la primera de la celda. Los trabajos se AÑADEN al final (v726), así que la entrega
    de las 07:00 salía la última, y el botón abría así la navegación.

    `inicio`=(lat,lon) opcional (p.ej. dónde arranca el técnico); si es None se
    empieza por la primera parada de la lista.
    """
    con = sorted((p for p in paradas if str(p.get("ini") or "").strip()), key=lambda p: str(p["ini"]).strip().zfill(5))
    rest = [p for p in paradas if not str(p.get("ini") or "").strip()]
    if con:
        return con + ordenar_ruta(rest, inicio=(con[-1]["lat"], con[-1]["lon"]))
    if not rest:
        return []
    ruta = []
    if inicio is not None:
        actual = tuple(inicio)
    else:
        primero = rest.pop(0)
        ruta.append(primero)
        actual = (primero["lat"], primero["lon"])
    while rest:
        j = min(range(len(rest)),
                key=lambda i: _haversine(actual, (rest[i]["lat"], rest[i]["lon"])))
        p = rest.pop(j)
        ruta.append(p)
        actual = (p["lat"], p["lon"])
    return ruta


def gmaps_dir_url(paradas: list, desde_actual: bool = True) -> str:
    """URL de Google Maps con navegación por todas las paradas EN ORDEN.

    Google traza la ruta real por carretera desde el link (no usa la API de
    Directions → gratis). Con `desde_actual` el trayecto arranca en la ubicación
    actual del teléfono; si no, arranca en la primera parada.
    """
    pts = [(p["lat"], p["lon"]) for p in paradas]
    if not pts:
        return ""
    q = {"api": "1", "travelmode": "driving"}
    if desde_actual:
        q["destination"] = f"{pts[-1][0]},{pts[-1][1]}"
        wpts = pts[:-1]
    else:
        q["origin"] = f"{pts[0][0]},{pts[0][1]}"
        q["destination"] = f"{pts[-1][0]},{pts[-1][1]}"
        wpts = pts[1:-1]
    if wpts:
        q["waypoints"] = "|".join(f"{la},{lo}" for la, lo in wpts)
    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(q, safe=",|")


MAX_PARADAS = 10            # las que coge un enlace de Google Maps: 9 intermedias y el destino (su documentación de «Maps URLs»)
MAX_NAVEGADOR = 3           # en el navegador del móvil, sin su aplicación: 3 intermedias


def tramos_gmaps(paradas: list, desde_actual: bool = True) -> list:
    """Los enlaces para pasar por TODAS las paradas en orden: uno, o varios si no caben (v777 · PLA-19: Google hacía las que cabían
    y la app decía «going through every site»). Dos seguidas en el mismo punto (dos ascensores de una torre) son una parada."""
    pts = []
    for p in paradas:
        if not pts or (p["lat"], p["lon"]) != (pts[-1]["lat"], pts[-1]["lon"]):
            pts.append(p)
    out, i = [], 0
    while i < len(pts):
        # sin el punto de partida del teléfono, el origen es una parada más (cabe una más)
        n = MAX_PARADAS + (0 if desde_actual else 1)
        trozo = pts[i:i + n]
        out.append(gmaps_dir_url(trozo, desde_actual=desde_actual))
        if i + n >= len(pts):
            break
        i += n if desde_actual else n - 1        # el siguiente arranca donde acabó este
    return out


def _botones_ruta(paradas, desde_actual, texto, icono, **kw) -> None:
    urls = [u for u in tramos_gmaps(paradas, desde_actual) if u]
    for i, u in enumerate(urls, 1):
        st.link_button(texto + (" · " + t("part {i} of {n}", i=i, n=len(urls)) if len(urls) > 1 else ""), u, icon=icono,
                       width="stretch", **kw)


# ── Coordenadas / mapa ───────────────────────────────────────────
def _coords_de(prj) -> tuple:
    """(lat, lon) de un proyecto: coords guardadas (precisas) o, de respaldo, el
    geocode de su texto de Ubicacion (proyectos viejos). None si no hay."""
    from core import location_ui
    lat = location_ui.to_float(prj.get("Lat"))
    lon = location_ui.to_float(prj.get("Lng"))
    if lat is None or lon is None:
        c = location_ui.geocode(str(prj.get("Location", "")))
        if c:
            lat, lon = c
    return (lat, lon) if (lat is not None and lon is not None) else None


def _badge(n, color="#2e6da4") -> str:
    return (f'<div style="background:{color};color:#fff;width:24px;height:24px;'
            f'border-radius:50%;border:2px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,.4);'
            f'display:flex;align-items:center;justify-content:center;'
            f'font:bold 12px sans-serif">{n}</div>')


def _folium_map(marcadores, ruta_coords=None, numerado=True, key="ruta_map",
                height=380) -> bool:
    """Dibuja el mapa. `marcadores`=[{lat,lon,label,popup,color?}]; `ruta_coords`=
    [[lat,lon],...] para la polilínea del recorrido (o None). Devuelve False si
    folium no está disponible (para caer a un respaldo)."""
    try:
        import folium
        from streamlit_folium import st_folium
    except Exception:
        return False
    lats = [m["lat"] for m in marcadores]
    lons = [m["lon"] for m in marcadores]
    fmap = folium.Map(location=[sum(lats) / len(lats), sum(lons) / len(lons)],
                      zoom_start=12)
    if ruta_coords and len(ruta_coords) >= 2:
        folium.PolyLine(ruta_coords, color="#2e6da4", weight=3, opacity=0.75,
                        dash_array="6,8").add_to(fmap)
    for i, mk in enumerate(marcadores, 1):
        if numerado:
            icon = folium.DivIcon(html=_badge(i, mk.get("color", "#2e6da4")),
                                  icon_size=(28, 28), icon_anchor=(14, 14))
        else:
            icon = folium.Icon(color="blue", icon="briefcase", prefix="fa")
        folium.Marker([mk["lat"], mk["lon"]], tooltip=mk.get("label", ""),
                      popup=mk.get("popup"), icon=icon,
                      title=str(mk.get("label", "") or ""),     # v710 · el nombre accesible del pin (HOM-02)
                      ).add_to(fmap)
    if len(marcadores) >= 2:
        fmap.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]])
    # ⚠️ `use_container_width=True` (v307). El defecto de `st_folium` es `width=500`
    # FIJO, así que dentro de un bloque ancho el iframe ocupa todo pero el mapa se
    # dibuja a 500 px y el resto queda en BLANCO. Medido en vivo: iframe 1110 px con
    # el `.leaflet-container` a 500 → 610 px de aire. Era el hueco de la Ruta del día.
    st_folium(fmap, key=key, height=height, returned_objects=[],
              use_container_width=True)
    return True


def _mapa_respaldo(marcadores):
    import pandas as pd
    st.map(pd.DataFrame([{"lat": m["lat"], "lon": m["lon"]} for m in marcadores]))


# ── Vista del CAMPO: mi ruta ─────────────────────────────────────
def obras_de_mi_dia(usuario, grupo, fecha) -> list:
    """Las obras del TABLERO de esa persona ese día, en su orden y sin repetir (v678, H13 del ciclo 3). Solo las de su
    grupo; las ausencias y los trabajos sin obra no son una parada."""
    from core import projects as P, roster as R
    out, vistos = [], set()
    for a in R.asignaciones_dia(grupo, usuario, fecha) or []:
        pid = str(a.get("proyecto_id") or "").strip()
        if not pid or a.get("es_estado") or pid in vistos:
            continue
        p = P.get_project(pid) or {}
        if p and str(p.get("Group", "")) == str(grupo):
            vistos.add(pid)
            out.append(dict(p, _ini=str(a.get("ini") or "")))          # v777 · PLA-12: a qué hora va, para el orden de la ruta
    return out


def render_mi_ruta(usuario, grupo):
    """Las obras del técnico, ordenadas, con navegación a Google Maps.

    v678 · H13 del ciclo 3: proponía pasar por TODAS sus obras asignadas (una acabada el 29/10, otra que no tenía en el
    tablero) en vez de por las de su día. Ahora, las de su tablero del día que elija (hoy, por defecto), como la «Day
    route» de la oficina; «All my active sites» deja ver las de siempre."""
    from core import clock, projects as P
    _INACTIVOS = ("Completed", "Cancelled", "Archived")
    _hoy = clock.today(grupo)
    # ⚠️ v683 · F1 (visto ensayando el ciclo 3): en sábado o domingo abría en ESE día («Nothing is planned for you on
    # Sat 21/11»), cuando la ruta de la oficina y su tablero ya saltan al lunes (H3, v676). La misma regla: si ese día
    # no tiene obras en su tablero, el lunes.
    _ini = _hoy
    if not dias_empresa.es_laborable(grupo, _hoy):          # v785 · un festivo o un cierre, como el fin de semana
        try:
            if not obras_de_mi_dia(usuario, grupo, _hoy):
                _ini = dias_empresa.siguiente_laborable(grupo, _hoy)
        except Exception:
            pass
    c1, c2 = st.columns([1.3, 2], vertical_alignment="bottom")
    _dia = c1.date_input(t("Day"), value=_ini, key=f"miruta_dia_{_ini.isoformat()}", format="DD/MM/YYYY")
    _todas = c2.toggle(t("All my active sites"), key="miruta_todas",
                       help=t("Every active site you are assigned to, not only the ones on your board that day."))
    try:
        if _todas:
            proys = [p for p in P.list_projects_for_field(usuario, grupo=grupo)
                     if str(p.get("Status", "")) not in _INACTIVOS]
        else:
            proys = obras_de_mi_dia(usuario, grupo, _dia)
    except Exception:
        proys = []
    if not proys:
        if _todas:
            st.caption(t("You have no active sites assigned."))
        else:
            from core.num import dmy as _dmy
            _dd = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[_dia.weekday()]
            # ⚠️ v683 · F2: en su día de vacaciones decía «Nothing is planned for you», sin decir que está de vacaciones
            # (la nota del tablero lo dice: «Annual leave · AUS-0007»)
            _fuera = ""
            try:
                from core import roster as _R
                _fuera = next((str(a.get("nota") or a.get("etiqueta") or "") for a in
                               _R.asignaciones_dia(grupo, usuario, _dia) or [] if a.get("es_estado")), "")
            except Exception:
                _fuera = ""
            _fuera = _fuera or str(dias_empresa.libra(grupo, usuario, _dia).get("Name", ""))        # v785
            if _fuera:
                st.info(t(":material/beach_access: You are off on {d}: {x}. Pick another day, or see all your sites.",
                          d=f"{t(_dd)} {_dmy(_dia)}", x=_fuera))
            else:
                st.info(t(":material/event_busy: Nothing is planned for you on {d}. Pick another day, or see all your sites.",
                          d=f"{t(_dd)} {_dmy(_dia)}"))
        return

    paradas, sin_ubic = [], []
    for p in proys:
        c = _coords_de(p)
        if c:
            paradas.append({"lat": c[0], "lon": c[1], "ini": str(p.get("_ini") or ""),
                            "nombre": str(p.get("Name", "")),
                            "cliente": str(p.get("Client", "")),
                            "ubic": str(p.get("Location", ""))})
        else:
            sin_ubic.append(str(p.get("Name", "")))

    if not paradas:
        st.info(t("None of your sites has a map location yet. Ask your administrator to set it on the project."))
        return

    ruta = ordenar_ruta(paradas)
    marcs = [{"lat": p["lat"], "lon": p["lon"], "label": f"{i}. {p['nombre']}",
              "popup": f"{i}. {p['nombre']}"
                       + (f" · {p['cliente']}" if p["cliente"] else "")}
             for i, p in enumerate(ruta, 1)]
    coords = [[p["lat"], p["lon"]] for p in ruta]
    if not _folium_map(marcs, ruta_coords=coords, numerado=True,
                       key=f"miruta_{usuario}"):
        _mapa_respaldo(marcs)

    # v777 · PLA-12: decía «(nearest to farthest)» y la primera no se elegía por cercanía a nada
    st.markdown(t("**Suggested order** (by start time):") if any(p["ini"] for p in ruta) else
                t("**Suggested order** (after the first one, always the nearest):"))
    for i, p in enumerate(ruta, 1):
        extra = (f" · {p['ini']}" if p["ini"] else "") + (f" · {p['cliente']}" if p["cliente"] else "")
        dirtxt = f" — {p['ubic']}" if p["ubic"] else ""
        st.markdown(f"{i}. **{p['nombre']}**{extra}{dirtxt}")

    _botones_ruta(ruta, True, t("Open the route in Google Maps"), ":material/navigation:")
    st.caption(t("Turn-by-turn navigation opens in Google Maps from your current location, going through every site in this order."))
    if len(ruta) > MAX_NAVEGADOR + 1:
        st.caption(t(":material/info: Open it in the Google Maps app: in the phone's browser it only takes {n} stops on the way.",
                     n=MAX_NAVEGADOR))
    if sin_ubic:
        st.caption(t(":orange[:material/warning:] No location (they are left out of the route)") + ": "
                   + ", ".join(sin_ubic))


# ── Vista del ADMIN: ruta del día de la cuadrilla ────────────────
# v740 · diseño visual, parte 6 («D1 dejala plegada / D2 si»). Medido en producción con v739: el mapa cortaba 2 de las
# 3 paradas (`fit_bounds` sin margen), dejaba 224 px en blanco debajo a 1024, el estado de cada persona solo estaba en la
# tabla y con OTRA regla que «Today's crew» del Home, en el móvil elegir el día ocupaba 282 px y las cifras iban de una
# en una, «No plan» no decía quién y el doble turno no se avisaba. Ahora: la barra del día en una fila, cuatro cifras
# que cambian con el día (hoy o pasado: Planned · On site · Not there · Free; futuro: Planned · Sites · No location ·
# Free), el mapa con el ESTADO en el pin y, al lado, las paradas en orden con cada persona y su estado (la regla del
# Home, `operaciones_ui.estado_hoy`), «Free» con nombre, y la tabla de antes plegada debajo.
_TONO = {"verde": T.VERDE, "ambar": T.AMBAR, "rojo": T.ROJO, "gris": T.GRIS_SUAVE, "azul": T.AZUL_OSC}
_MD = {"verde": "green", "ambar": "orange", "rojo": "red", "gris": "gray", "azul": "blue"}
_EMOJI = {"verde": "🟢", "ambar": "🟠", "rojo": "🔴", "gris": "⚪", "azul": "🗓️"}
_PEOR = ("rojo", "ambar", "gris", "verde", "azul")      # el color de una parada: el de la peor persona
_MAX_INI = 4                                            # iniciales en el pin; las demás, «+N»


def _esc(s) -> str:
    return html.escape(str(s or ""))


# v741 · la barra del día se compacta y el bloque mapa | paradas se APILA por el ancho del PROPIO bloque, no de la
# pantalla: Streamlit apila columnas solo con la pantalla ≤640 px, y con el menú lateral abierto el contenido mide 650 px
# a 1024 y 394 a 768 (medido en producción con v740: la caja de paradas a 244 y 141 px de ancho y 752 y 2369 de alto,
# «Today» partido en dos líneas a 768). La barra compacta sigue también con la pantalla ≤640: de 583 a 640 el bloque mide
# más de 560 y Streamlit ya apila sus columnas. El apilado del bloque lo cubre el contenedor en toda pantalla (el
# contenido nunca es más ancho que ella). Probado en vivo con un estilo temporal (13/12): a 768 la página de 3106 a 1801 px.
_BARRA_COMPACTA_PX = 560
_APILA_RUTA_PX = 820
_BARRA_COMPACTA = (
    '.st-key-rt_bar [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:6px!important}'
    '.st-key-rt_bar [data-testid="stColumn"]{min-width:0!important}'
    '.st-key-rt_bar [data-testid="stColumn"]:nth-child(1),'
    '.st-key-rt_bar [data-testid="stColumn"]:nth-child(3){flex:0 0 44px!important}'
    '.st-key-rt_bar [data-testid="stColumn"]:nth-child(2){flex:1 1 auto!important}'
    '.st-key-rt_bar [data-testid="stColumn"]:nth-child(4){flex:0 0 72px!important}'
    '.st-key-rt_bar [data-testid="stColumn"]:nth-child(5){display:none!important}')
# la fila mapa | paradas, por su columna DIRECTA (dentro de `rt_main` hay otras filas: las de cada parada)
_FILA_RUTA = '.st-key-rt_main [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-rt_stops)'
_APILA_RUTA = (
    f'{_FILA_RUTA}{{flex-wrap:wrap!important;row-gap:1rem!important}}'
    f'{_FILA_RUTA} > [data-testid="stColumn"]{{flex:1 1 100%!important;width:100%!important;min-width:100%!important}}'
    f'{_FILA_RUTA} > [data-testid="stColumn"]:has(.st-key-rt_stops){{order:-1}}')

_CSS = f"""<style>
.st-key-rt_bar{{container:rtbar/inline-size}}
.st-key-rt_bar [data-testid="stHorizontalBlock"]{{align-items:center;max-width:760px}}
.st-key-rt_bar [data-testid="stColumn"]:nth-child(5) [data-testid="stMarkdownContainer"]{{margin-bottom:0!important}}
@media (max-width:640px){{{_BARRA_COMPACTA}}}
@container rtbar (max-width:{_BARRA_COMPACTA_PX}px){{{_BARRA_COMPACTA}}}
.st-key-rt_main{{container:rtmain/inline-size}}
@container rtmain (max-width:{_APILA_RUTA_PX}px){{{_APILA_RUTA}}}
.st-key-rt_kpis{{container-type:inline-size}}
@container (max-width:600px){{
 .st-key-rt_kpis [data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important}}
 .st-key-rt_kpis [data-testid="stColumn"]{{flex:1 1 calc(50% - .5rem)!important;min-width:calc(50% - .5rem)!important}}
}}
@media (max-width:640px){{
 .st-key-rt_kpis [data-testid="stHorizontalBlock"]{{flex-wrap:wrap!important;gap:8px!important}}
 .st-key-rt_kpis [data-testid="stColumn"]{{min-width:calc(50% - 4px)!important;flex:1 1 calc(50% - 4px)!important}}
}}
.st-key-rt_stops{{background:#fff;border:1px solid {T.BORDE};border-radius:10px;padding:12px 14px 14px}}
.rt-h{{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin:0 0 6px}}
.rt-h b{{font-size:{T.FS_XL}px;color:{T.TXT}}}
.rt-h span{{font-size:{T.FS_SM}px;color:{T.GRIS_TXT};white-space:nowrap}}
.rt-addr{{font-size:{T.FS_SM}px;color:{T.GRIS_TXT};margin:-4px 0 4px 30px}}
.rt-sub{{font-size:{T.FS_XS}px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:{T.GRIS_TXT};
  margin:10px 0 4px}}
[class*="st-key-rt_s_"]{{border-left:4px solid var(--rt-c,{T.BORDE});padding:4px 0 6px 10px;
  border-bottom:1px solid {T.BORDE}}}
[class*="st-key-rt_s_"] [data-testid="stHorizontalBlock"]:not([class*="st-key-rt_g_"]){{align-items:center;
  flex-wrap:nowrap!important}}
[class*="st-key-rt_g_"]{{flex-wrap:wrap!important}}
[class*="st-key-rt_s_"] [data-testid="stColumn"]:nth-child(2){{flex:0 0 78px!important;min-width:78px!important}}
[class*="st-key-rt_s_"] [data-testid="stColumn"]:nth-child(1){{min-width:0!important}}
[class*="st-key-rt_g_"] button,.st-key-rt_free button{{min-height:32px!important;padding:2px 10px!important;
  border-radius:14px!important}}
[class*="st-key-rt_g_"] button p,.st-key-rt_free button p{{font-size:{T.FS_SM}px!important}}
[class*="st-key-rd_prj_"] button{{padding:0!important;min-height:30px!important;justify-content:flex-start!important}}
[class*="st-key-rd_prj_"] button p{{font-size:{T.FS_LG}px!important;color:{T.TXT}!important;text-align:left!important}}
[class*="st-key-rd_prj_"] button:hover p{{color:{T.AZUL}!important}}
[class*="st-key-rd_prj_"] button::before{{content:var(--rt-n,"");display:inline-block;flex:0 0 auto;min-width:22px;
  height:22px;line-height:22px;border-radius:11px;background:var(--rt-c,{T.GRIS_TXT});color:#fff;
  font-size:{T.FS_XS}px;font-weight:800;text-align:center;margin-right:8px}}
.rt-legend{{font-size:{T.FS_SM}px;color:{T.GRIS_TXT};display:flex;flex-wrap:wrap;gap:4px 12px;padding:4px 0 8px}}
.rt-legend i{{display:inline-block;width:10px;height:10px;border-radius:5px;margin-right:4px;vertical-align:middle}}
</style>"""


def _estado_dia(usr, nom, pid, ini, fecha, hoy, hm, fich, real) -> tuple:
    """(texto, tono) de una persona planificada en la obra `pid` el día `fecha`. HOY, la regla de «Today's crew» del
    Home (`operaciones_ui.estado_hoy`: una sola regla para las dos pantallas, v740); un día PASADO, lo que fichó ese
    día; un día FUTURO, «planned» (nadie ha podido fichar todavía, v554)."""
    from core import operaciones_ui as OP
    if fecha > hoy:
        return t("planned"), "azul"
    if fecha == hoy:
        return OP.estado_hoy(usr, pid, ini or "07:00", hm, fich)
    _f = real.get(usr) or real.get(nom) or []
    if pid in {str(x.get("pid", "")) for x in _f if x.get("pid")}:
        return t("clocked in here"), "verde"
    if _f:
        return t("clocked in at {j}", j=OP.corto(_f[0].get("nombre", ""))), "ambar"
    return t("did not clock in"), "rojo"


def _hay_obra(grupo, fecha) -> bool:
    """¿El tablero manda a alguien a trabajar ese día? (Las ausencias que deja un cierre no son un plan.)"""
    from core import roster as R
    sem, dk = R.get_semana(grupo, R.lunes_de(fecha)), R.DIAS_TODOS[fecha.weekday()]
    return any(a not in R.ESTADOS for u in sem for a in R.celda_asigs(sem, u, dk))


def dia_de_ruta(grupo, fecha) -> dict:
    """Lo que dice el tablero de la cuadrilla el día `fecha`, por OBRA, con el estado de cada persona. Solo lee.

    {today, hm, n (gente de campo activa), sitios {pid: {pid, nombre, dir, lat, lon, tono, personas}}, sin_coord (pids
    sin pin), free [{usuario, nombre}] (libres), fuera (de descanso o de baja), otros (en algo que no es una obra), gente (con obra),
    dentro, no_en, en_otra (conjuntos de usuarios para las cifras), filas (la tabla «Who goes where»)}."""
    from core import auth, roster, projects as P
    from core import clock
    hoy, hm = clock.today(grupo), clock.now(grupo).strftime("%H:%M")
    try:
        campos = [u for u in auth.list_users(grupo)
                  if str(u.get("Role", "")) == "field"
                  and str(u.get("Active", "SI")).strip().upper() in auth._ACTIVE_OK]
    except Exception:
        campos = []
    _et = auth.etiqueta_usuarios(auth.list_users(grupo)) if campos else {}        # v777 · PLA-20: con dos «Mei Chen», cuál
    # El fichaje: HOY, el de «Today's crew» (las sesiones abiertas y quién fichó hoy); un día PASADO, dónde fichó cada
    # uno (el dato de «Cumplimiento» del Panel, v307); un día futuro, nada que leer.
    from core import timeclock
    fich, real = None, {}
    if fecha == hoy:
        from core import operaciones_ui as OP
        fich = OP.fichaje_hoy(grupo, hoy)
    elif fecha < hoy:
        try:
            real = timeclock.proyectos_por_usuario_dia(grupo, fecha)
        except Exception:
            real = {}
    sitios, filas, libres, fuera, otros = {}, [], [], [], []
    from core import presencia
    foto = presencia.Foto(grupo)
    sin_coord = []                   # obras SIN pin, por ID (la cifra «No location» de un día futuro)
    for u in campos:
        usr = str(u.get("User", ""))
        _nom_f = str(u.get("Name", "") or usr)               # el del fichaje (las filas viejas van por nombre)
        nom = _et.get(usr) or _nom_f
        try:
            aa = roster.asignaciones_dia(grupo, usr, fecha) or []   # v274: varias por día
        except Exception:
            aa = []
        # v787 · la regla de todas las pantallas (`presencia`): libra con la empresa, está de vacaciones o está libre
        _p = foto.de(usr, fecha, {"asigs": [a.get("asig") for a in aa], "nota": aa[0].get("nota", "") if aa else ""})
        if _p["que"] in (presencia.CERRADO, presencia.FUERA):
            fuera.append(t("{n} (on leave)", n=nom) if _p["estado"] == "LEAVE" else t("{n} (off)", n=nom))
            continue
        if not aa:
            libres.append({"usuario": usr, "nombre": nom})
            continue
        for a in aa:
            pid = str(a.get("proyecto_id") or "").strip()
            if a.get("es_estado"):
                if str(a.get("asig") or "") not in presencia.MARCAS:       # con obra puesta un día de vacaciones, va a la obra (v787)
                    fuera.append(f"{nom} ({str(a.get('etiqueta') or a.get('asig')).lower()})")
                continue
            if not pid:
                otros.append(f"{nom} — {a.get('etiqueta') or a.get('asig')}")
                continue
            prj = P.get_project(pid)
            if not prj:
                otros.append(f"{nom} — ({t('site not found')})")
                continue
            obra = str(prj.get("Name", ""))
            franja = roster.franja_label(a.get("ini"), a.get("fin"))
            _estado, _tono = _estado_dia(usr, _nom_f, pid, a.get("ini") or "", fecha, hoy, hm, fich, real)
            c = _coords_de(prj)
            # ⚠️ Una obra SIN pin no se cae (v307): sale en su parada con «Set pin» y en la tabla.
            if not c and pid not in sin_coord:
                sin_coord.append(pid)
            s = sitios.setdefault(pid, {"pid": pid, "nombre": obra, "dir": str(prj.get("Location", "")),
                                        "lat": c[0] if c else None, "lon": c[1] if c else None, "personas": []})
            s["personas"].append({"usuario": usr, "nombre": nom, "estado": _estado, "tono": _tono, "franja": franja})
            if str(a.get("ini") or "").strip():              # v777 · PLA-12: la hora de la primera persona que llega
                s["ini"] = min((x for x in (s.get("ini"), str(a["ini"]).strip().zfill(5)) if x))
            filas.append({"Persona": nom,
                          "Horario": franja or t("full day"),
                          t("Site"): obra, t("Status"): f"{_EMOJI[_tono]} {_estado}",
                          t("Address"): str(prj.get("Location", "")) or "—"})
    # dos obras el día ENTERO = doble turno (con franjas, va de una a otra: eso no se avisa; la regla del Home)
    _donde = {}
    for s in sitios.values():
        for p in s["personas"]:
            _donde.setdefault(p["usuario"], []).append((s["pid"], p["franja"]))
    _tonos = {}
    for s in sitios.values():
        for p in s["personas"]:
            _otras = [x for x in _donde[p["usuario"]] if x[0] != s["pid"]]
            p["doble"] = bool(_otras) and not p["franja"] and any(not x[1] for x in _otras)
            _tonos.setdefault(p["usuario"], set()).add(p["tono"])
        s["tono"] = min((p["tono"] for p in s["personas"]), key=_PEOR.index)
    _no_en = {u for u, ts in _tonos.items() if "verde" not in ts and ts & {"rojo", "ambar"}}
    return {"today": hoy, "hm": hm, "n": len(campos), "sitios": sitios, "sin_coord": sin_coord, "free": libres,
            "fuera": fuera, "otros": otros, "gente": set(_tonos), "filas": filas,
            "dentro": {u for u, ts in _tonos.items() if "verde" in ts}, "no_en": _no_en,
            "en_otra": {u for u in _no_en if "ambar" in _tonos[u]}}


def _pin_parada(n, tono, nombre, inis) -> str:
    """El pin de una parada, como el del mapa del Home (v713): el número EN el punto, del color de cómo va su gente, y
    al lado el nombre corto y las iniciales (en un mapa estrecho, solo el punto)."""
    from core import operaciones_ui as OP
    badge = (f"<span style='font-size:{T.FS_XS}px;font-weight:700;color:#fff;background:{T.AZUL_OSC};"
             f"padding:0 5px;border-radius:8px'>{_esc(inis)}</span>") if inis else ""
    return ("<div style=\"position:relative;width:22px;height:22px;font-family:'Source Sans Pro',sans-serif\">"
            f"<span style='position:absolute;left:0;top:0;min-width:22px;height:22px;box-sizing:border-box;"
            f"padding:0 3px;border-radius:11px;background:{_TONO[tono]};border:2px solid #fff;"
            f"box-shadow:0 0 0 1px rgba(0,0,0,.35);color:#fff;font-size:{T.FS_XS}px;font-weight:800;line-height:18px;"
            f"text-align:center'>{n}</span>"
            f"<span class='rt-lbl' style='position:absolute;top:2px;left:25px;display:flex;gap:3px;align-items:center;"
            f"white-space:nowrap'><span style='font-size:{T.FS_XS}px;font-weight:700;color:{T.TXT};"
            f"background:rgba(255,255,255,.9);padding:0 4px;border-radius:4px'>{_esc(OP.corto(nombre))}</span>{badge}"
            "</span></div>")


def _clic_parada(ruta, clk):
    """Tocar un pin abre su obra. ⚠️ `st_folium` devuelve el ÚLTIMO clic en CADA pasada (trampa 34): se descarta el
    repetido, y la generación de la clave sube al ir, para que al volver el mapa nazca sin clic (como el Home, v544)."""
    if not clk:
        st.session_state.pop("_rd_map_click", None)
        return
    cc = (round(float(clk["lat"]), 6), round(float(clk["lng"]), 6))
    if st.session_state.get("_rd_map_click") == cc:
        return
    st.session_state["_rd_map_click"] = cc
    b = min(ruta, key=lambda s: (s["lat"] - cc[0]) ** 2 + (s["lon"] - cc[1]) ** 2)
    if abs(b["lat"] - cc[0]) < 1e-3 and abs(b["lon"] - cc[1]) < 1e-3:
        st.session_state["_rd_map_gen"] = st.session_state.get("_rd_map_gen", 0) + 1
        st.session_state.pop("_rd_map_click", None)
        _abrir_obra(b["pid"])


def _mapa_dia(ruta, height) -> bool:
    """Las paradas en el mapa, con el estado en el pin y TODAS dentro (margen de 40 px: sin él, `fit_bounds` dejaba 2 de
    3 en el borde, medido con v739). False si folium no está (para caer al respaldo)."""
    try:
        import folium
        from streamlit_folium import st_folium
    except Exception:
        return False
    from core import operaciones_ui as OP
    lats, lons = [s["lat"] for s in ruta], [s["lon"] for s in ruta]
    m = folium.Map(location=[sum(lats) / len(lats), sum(lons) / len(lons)], zoom_start=13)
    # la atribución a 11 px, como la del Home (v737): a 16 ocupaba dos líneas en un mapa estrecho
    m.get_root().header.add_child(folium.Element(
        "<style>@media (max-width:480px){.rt-lbl{display:none!important}}"
        f".leaflet-control-attribution{{font-size:{OP._ATRIB_PX}px!important}}</style>"))
    if len(ruta) >= 2:
        folium.PolyLine([[s["lat"], s["lon"]] for s in ruta], color=T.AZUL, weight=3, opacity=0.6,
                        dash_array="6,8").add_to(m)
        m.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]], padding=(40, 40))
    for i, s in enumerate(ruta, 1):
        _gente = list(dict.fromkeys(p["nombre"] for p in s["personas"]))
        _inis = " ".join(OP._iniciales(g) for g in _gente[:_MAX_INI]) + (
            f" +{len(_gente) - _MAX_INI}" if len(_gente) > _MAX_INI else "")
        _tip = f"{i}. {s['nombre']} — " + ", ".join(f"{p['nombre']} ({p['estado']})" for p in s["personas"])
        # v710 · `title`: el nombre ACCESIBLE del pin
        folium.Marker([s["lat"], s["lon"]], tooltip=_tip, title=s["nombre"],
                      icon=folium.DivIcon(html=_pin_parada(i, s["tono"], s["nombre"], _inis),
                                          icon_size=(22, 22), icon_anchor=(11, 11), class_name="empty")).add_to(m)
    # v307: `use_container_width` (el defecto de st_folium es 500 px fijos)
    out = st_folium(m, key=f"rutadia_map_{st.session_state.get('_rd_map_gen', 0)}", height=height,
                    use_container_width=True, returned_objects=["last_object_clicked"])
    _clic_parada(ruta, (out or {}).get("last_object_clicked"))
    return True


def _leyenda(futuro):
    _it = ([("azul", t("planned"))] if futuro else
           [("verde", t("in on site")), ("gris", t("starts later")), ("ambar", t("somewhere else")),
            ("rojo", t("not clocked in"))])
    st.markdown("<div class='rt-legend'>" + "".join(f"<span><i style='background:{_TONO[k]}'></i>{_esc(v)}</span>"
                                                     for k, v in _it)
                + f"<span>· {_esc(t('tap a pin to open the project'))}</span></div>", unsafe_allow_html=True)


def render_ruta_dia(grupo):
    """A dónde va cada persona de campo el día que se mira (según el tablero) y cómo va: las paradas en orden en el
    mapa y en una lista, con el estado de cada persona (v740)."""
    from core import roster
    from core import clock

    # ⚠️ v314: SIN cabecera propia. `home_ui._sub_header` ya pinta "Planificación ·
    # Ruta del día" justo encima.
    from datetime import timedelta as _td

    st.html(_CSS)                     # `st.html` con solo estilo no ocupa sitio
    _hoy = clock.today(grupo)
    # ⚠️ v554 · El día que se miraba se RECUERDA (`_rd_dia`, que no es de ningún widget).
    # Streamlit borra el valor de un widget que una pasada no pinta, así que ir al Panel
    # desde un KPI y volver con «←» devolvía la pantalla a HOY (visto en producción: del
    # martes 13 a viernes 9). Se escribe ANTES de crear el `date_input` (regla v111) y
    # el widget va SIN `value`: con los dos, Streamlit apunta en el log «created with a
    # default value but also had its value set via the Session State API» (v537).
    if "rutadia_fecha" not in st.session_state:
        _ini = st.session_state.get("_rd_dia")
        if not _ini:
            _ini = _hoy
            # v676 · en sábado o domingo sin nada planificado ese día, el LUNES (H3 del ciclo 3: decía «Nothing is
            # planned for this Sunday» justo cuando se mira a dónde va la cuadrilla mañana)
            if not dias_empresa.es_laborable(grupo, _hoy):                    # v785 · y en un festivo o un cierre
                try:
                    if not _hay_obra(grupo, _hoy):
                        _ini = dias_empresa.siguiente_laborable(grupo, _hoy)
                except Exception:
                    pass
        st.session_state["rutadia_fecha"] = _ini
    # Salto de día pendiente: se aplica ANTES de instanciar el date_input, porque
    # escribir la clave de un widget YA creado es un error (regla v111).
    _salto = st.session_state.pop("_rd_salto", 0)
    if _salto == "today":
        st.session_state["rutadia_fecha"] = _hoy
    elif _salto:
        st.session_state["rutadia_fecha"] = st.session_state["rutadia_fecha"] + _td(days=_salto)

    _DIAS_L = [t("Monday"), t("Tuesday"), t("Wednesday"), t("Thursday"), t("Friday"),
               t("Saturday"), t("Sunday")]
    # Los meses estaban en espanol mientras los dias ya iban por `t()`: la linea
    # salia MEZCLADA ("Tuesday 1 of septiembre"), que se lee peor que cualquiera de
    # los dos idiomas entero.
    _MES_L = ["", t("January"), t("February"), t("March"), t("April"), t("May"),
              t("June"), t("July"), t("August"), t("September"), t("October"),
              t("November"), t("December")]
    # v740 · la barra del día en UNA fila, como la de Planning (◀ fecha ▶ · Today · el día en letras): en el móvil
    # ocupaba 282 px (la fecha, ◀ en su fila, ▶ en otra y el día en letras en otra). En el móvil, sin las letras.
    with st.container(key="rt_bar"):
        b1, b2, b3, b4, b5 = st.columns([0.45, 1.3, 0.45, 0.8, 2.2], gap="xxsmall", vertical_alignment="center")
        if b1.button(":material/chevron_left:", key="rd_prev", width="stretch", help=t("Previous day")):
            st.session_state["_rd_salto"] = -1
            st.rerun()
        fecha = b2.date_input(t("Day"), key="rutadia_fecha", format="DD/MM/YYYY", label_visibility="collapsed")
        st.session_state["_rd_dia"] = fecha
        if b3.button(":material/chevron_right:", key="rd_next", width="stretch", help=t("Next day")):
            st.session_state["_rd_salto"] = 1
            st.rerun()
        if b4.button(t("Today"), key="rd_today", width="stretch", disabled=(fecha == _hoy), help=t("Back to today")):
            st.session_state["_rd_salto"] = "today"
            st.rerun()
        # v554 · «Friday 9 of October» era el «9 de octubre» calcado: en inglés, «Friday 9
        # October». Va por plantilla para que el español pueda poner su «de».
        _fecha_txt = (t("{weekday} {day} {month}").replace("{weekday}", _DIAS_L[fecha.weekday()])
                      .replace("{day}", str(fecha.day)).replace("{month}", _MES_L[fecha.month]))
        b5.markdown(f"<div style='color:{T.GRIS_TXT};font-size:{T.FS_BASE}px;white-space:nowrap'>"
                    f"{_esc(_fecha_txt)}</div>", unsafe_allow_html=True)
    # ⚠️ v390: el fin de semana ya se puede planificar, así que aquí solo se corta
    # si REALMENTE no hay nada ese día — antes se cortaba por ser sábado y eso
    # ocultaría una ruta que alguien acaba de planificar. (El corte sigue haciendo
    # falta: sin él, un sábado normal saldría con todo el mundo «sin plan» y sin
    # que nada dijera por qué.)
    _cer = dias_empresa.de_dia(grupo, fecha)
    if _cer and not _hay_obra(grupo, fecha):                 # v785 · festivo o cierre: nadie va a obra, y se dice por qué
        st.info(t(":material/event_busy: {n}: the company does not work that day.", n=_esc(str(_cer.get("Name", "")))))
        return
    if fecha.weekday() > 4:
        from core import roster as _R
        try:
            _hay = _R.dia_tiene_datos(_R.get_semana(grupo, _R.lunes_de(fecha)),
                                      _R.DIAS_TODOS[fecha.weekday()])
        except Exception:
            _hay = []
        if not _hay:
            # v554 · por `t()`, y sin el `.lower()` del español («this saturday»)
            st.info(t(":material/weekend: Nothing is planned for this {d}. The normal week "
                      "is Monday to Friday; the weekend is added from the Panel.")
                    .replace("{d}", _DIAS_L[fecha.weekday()]))
            return

    d = dia_de_ruta(grupo, fecha)
    if not d["n"]:
        st.info(t("There are no workers in this company."))
        return
    futuro, es_hoy = fecha > _hoy, fecha == _hoy
    _n_pers, n_plan = d["n"], len(d["gente"])

    def _al_panel():
        # v554 · el Panel, en la SEMANA del día que se mira (abría en la que tuviera
        # guardada: desde el martes 13, la del 05/10). `ros_lunes` no es de un widget.
        st.session_state["ros_lunes"] = roster.lunes_de(fecha).isoformat()
        _KPI_NAV("planificacion", "🎛 Panel")

    # ── Las cuatro cifras, ACTIVAS (v303), de dos en dos en el móvil ──
    with st.container(key="rt_kpis"):
        k1, k2, k3, k4 = st.columns(4)
        # v554 · «Planned» y no «On site»: es lo PLANIFICADO, y cuenta PERSONAS, no asignaciones.
        if k1.button(t(":material/engineering: Planned") + f"\n\n{n_plan}\n\n"
                     f"{t('of')} {_n_pers} {t('person') if _n_pers == 1 else t('people')}",
                     key="cpxkpi_rd_obra", width="stretch"):
            _al_panel()
        if futuro:
            # un día futuro: a cuántas obras se va y cuáles no tienen pin (v554: con UNA, a esa obra)
            if k2.button(f"{t(':material/location_on: Sites')}\n\n{len(d['sitios'])}\n\n"
                         + (t("to visit") if d["sitios"] else t("none that day")),
                         key="cpxkpi_rd_sitios", width="stretch"):
                if len(d["sitios"]) == 1:
                    _abrir_obra(next(iter(d["sitios"])))
                else:
                    _KPI_NAV("proyectos", "📊 Proyectos")
            if k3.button(t(":material/wrong_location: No location") + f"\n\n{len(d['sin_coord'])}\n\n"
                         + (t("set the pin") if d["sin_coord"] else t("all located")),
                         key="cpxkpi_rd_sinubic", width="stretch"):
                if len(d["sin_coord"]) == 1:
                    _abrir_obra(d["sin_coord"][0])
                else:
                    _KPI_NAV("proyectos", "📊 Proyectos")
        else:
            # hoy o un día pasado: quién está (o estuvo) en su obra y quién no; las dos, al fichaje
            _pie_dentro = t("of {n} planned", n=n_plan) + (" · " + t("now {h}", h=d["hm"]) if es_hoy else "")
            if k2.button(t(":material/where_to_vote: On site") + f"\n\n{len(d['dentro'])}\n\n{_pie_dentro}",
                         key="cpxkpi_rd_onsite", width="stretch", help=t("Who is clocked in: Timeclock")):
                _KPI_NAV("fichaje", None)
            _no, _otra = d["no_en"], d["en_otra"]
            _pie_no = (t("{a} elsewhere · {b} not in", a=len(_otra), b=len(_no) - len(_otra)) if _otra else
                       (t("not clocked in") if _no else t("nobody missing")))
            if k3.button(t(":material/person_alert: Not there") + f"\n\n{len(_no)}\n\n{_pie_no}",
                         key="cpxkpi_rd_away", width="stretch", help=t("Who is clocked in: Timeclock")):
                _KPI_NAV("fichaje", None)
        # «Free» (era «No plan»): CON NOMBRE, el primero y «+N» (v554: el pie no se corta a lo bruto)
        _libres = [x["nombre"] for x in d["free"]]
        _pie_libres = (_libres[0] + (f" +{len(_libres) - 1}" if len(_libres) > 1 else "")) if _libres \
            else t("all planned")
        if k4.button(t(":material/person_off: Free") + f"\n\n{len(_libres)}\n\n{_pie_libres}",
                     key="cpxkpi_rd_sinplan", width="stretch"):
            _al_panel()

    if not d["sitios"]:
        st.info(t("Nobody has a site assigned on {d}.", d=_fecha_txt))
    else:
        # ── El mapa y las paradas, lado a lado (v307); en el móvil, las paradas primero ──
        ruta = ordenar_ruta([s for s in d["sitios"].values() if s["lat"] is not None])
        orden = ruta + [s for s in d["sitios"].values() if s["lat"] is None]
        _np = len({p["usuario"] for s in orden for p in s["personas"]})
        # el mapa, tan alto como la caja de las paradas (medido en la maqueta: 64 px por obra y 32 por persona)
        alto = max(380, min(720, 64 * len(orden) + 32 * sum(len(s["personas"]) for s in orden) + 140))
        with st.container(key="rt_main"):
            cm, cs = st.columns([3, 2], gap="medium")
            with cm:
                if ruta:
                    if not _mapa_dia(ruta, alto):
                        _mapa_respaldo(ruta)
                    _leyenda(futuro)
                else:
                    st.info(t("None of these sites has a pin on the map yet: set it on each project."))
            with cs, st.container(key="rt_stops"):
                _h = (f"{len(orden)} {t('site') if len(orden) == 1 else t('sites')} · "
                      f"{_np} {t('person') if _np == 1 else t('people')}")
                st.markdown(f"<div class='rt-h'><b>{_esc(t('Stops in travel order'))}</b><span>{_esc(_h)}</span></div>",
                            unsafe_allow_html=True)
                # el número y el color de cada parada (el del pin), por variables que lee su CSS
                st.html("<style>" + "".join(
                    f'.st-key-rt_s_{i}{{--rt-c:{_TONO[s["tono"]] if s["lat"] is not None else T.GRIS_TXT};'
                    f'--rt-n:"{i if s["lat"] is not None else "?"}"}}' for i, s in enumerate(orden, 1)) + "</style>")
                for i, s in enumerate(orden, 1):
                    with st.container(key=f"rt_s_{i}"):
                        c1, c2 = st.columns([5, 1.3], gap="xxsmall", vertical_alignment="center")
                        # v554 · el nombre de la obra la ABRE (nada pasivo)
                        if c1.button(f"**{s['nombre']}**", key=f"rd_prj_{i}", type="tertiary",
                                     help=t("Open the project")):
                            _abrir_obra(s["pid"])
                        if s["lat"] is not None:
                            c2.link_button(t("Go"), gmaps_dir_url([s], desde_actual=True), icon=":material/navigation:",
                                           width="stretch", wrap=False, help=t("Directions to this site in Google Maps"))
                        elif c2.button(t("Set pin"), key=f"rt_pin_{i}", width="stretch", type="tertiary",
                                       help=t("Open the project to set its pin on the map")):
                            _abrir_obra(s["pid"])
                        st.markdown(f"<div class='rt-addr'>{_esc(s['dir'] or t('no address'))}</div>",
                                    unsafe_allow_html=True)
                        # cada persona con su estado (la regla del Home) → su día en el tablero
                        with st.container(horizontal=True, gap="small", key=f"rt_g_{i}"):
                            for k, p in enumerate(s["personas"]):
                                _l = f"**{p['nombre']}** · :{_MD[p['tono']]}[● {p['estado']}]"
                                if p["franja"]:
                                    _l += f" · {p['franja']}"
                                if p["doble"]:
                                    _l += " · :orange[:material/call_split: " + t("two sites") + "]"
                                if st.button(_l, key=f"rt_p_{i}_{k}", width="content",
                                             help=t("Open {n}'s day on the board", n=p["nombre"])):
                                    _dia_persona(p["usuario"], fecha)
                if len(ruta) > 1:
                    _botones_ruta(ruta, False, t("Open the full route in Google Maps"), ":material/route:", type="primary")

    # ── Debajo: quién está libre (con nombre → su día en el tablero, para asignarle) y quién no trabaja ──
    if d["free"]:
        _tl = t("Free today") if es_hoy else t("Free on {d}", d=_fecha_txt)
        st.markdown(f"<div class='rt-sub'>{_esc(_tl)} · {len(d['free'])}</div>", unsafe_allow_html=True)
        with st.container(horizontal=True, gap="small", key="rt_free"):
            for k, x in enumerate(d["free"]):
                if st.button(x["nombre"], key=f"rt_f_{k}", width="content",
                             help=t("Open {n}'s day on the board", n=x["nombre"])):
                    _dia_persona(x["usuario"], fecha)
    if d["fuera"]:
        st.caption(t("Not working today: {l}", l=", ".join(d["fuera"])) if es_hoy else
                   t("Not working on {d}: {l}", d=_fecha_txt, l=", ".join(d["fuera"])))
    if d["otros"]:
        st.caption(t(":material/info: Not on a site: {l}", l=" · ".join(d["otros"])))
    # D1 · la tabla de antes se queda, PLEGADA: lo dice todo la caja de las paradas (con clave, trampa 35)
    if d["filas"]:
        import pandas as pd
        with st.expander(f":material/table_rows: {t('Who goes where')}", key="exp_rd_table"):
            st.dataframe(pd.DataFrame(d["filas"]), hide_index=True,
                         width="stretch", column_config=tabla.cfg())
            st.caption(t(":material/info: 'Status' compares the plan against the actual clock-ins for that day."))


def _KPI_NAV(seccion, sub):
    """Salta a otra sección del admin. Import perezoso: `home_ui` importa este módulo,
    así que a nivel de módulo sería circular."""
    from core import home_ui
    home_ui.navegar(seccion, sub)


def _abrir_obra(pid):
    """Abre la ficha de esa obra en Proyectos (v554), por la misma vía que el Home y
    Contactos: `_prjsel_pending` lo recoge `projects_ui._panel_proyectos`."""
    st.session_state["_prjsel_pending"] = str(pid)
    _KPI_NAV("proyectos", "📊 Proyectos")


def _dia_persona(usuario, fecha):
    """A SU día en el tablero (Planning → Panel → «View the day», v387), en la semana del día que se mira, y la vista
    baja hasta él (v710): el mismo camino que «Today's crew» del Home (`operaciones_ui._dia_de`). v740."""
    from core import roster
    _lunes = roster.lunes_de(fecha).isoformat()
    st.session_state["ros_lunes"] = _lunes
    st.session_state["cpxseg_vista"] = "📋 Tablero"
    st.session_state["_dia_abierto"] = {"u": usuario, "d": roster.DIAS_TODOS[fecha.weekday()], "wk": _lunes}
    st.session_state["_ros_dia_bajar"] = True
    _KPI_NAV("planificacion", "🎛 Panel")
