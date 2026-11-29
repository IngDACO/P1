"""
Ruta del día (v270): las obras en el mapa, ordenadas para ir a terreno.

- Técnico de campo (`render_mi_ruta`): SUS obras activas asignadas en el mapa,
  ordenadas de la más cercana a la más lejana, con un botón que abre la navegación
  paso a paso en Google Maps pasando por todas las paradas.
- Admin (`render_ruta_dia`): a dónde va HOY cada persona de la cuadrilla (según el
  roster), una parada por obra, para planear el día.

El ORDEN se calcula con una heurística "vecino más cercano" (pura Python, sin coste
ni API). La navegación real por carretera la hace **Google Maps por link** (URL de
direcciones), así que NO gasta la API de geocodificación/Directions.
"""
import math

from core.i18n import t
import urllib.parse
import streamlit as st
from core import tabla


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
    """Ordena paradas [{lat,lon,...}] por vecino más cercano (greedy).

    `inicio`=(lat,lon) opcional (p.ej. dónde arranca el técnico); si es None se
    empieza por la primera parada de la lista.
    """
    rest = list(paradas)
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
            out.append(p)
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
    if _hoy.weekday() >= 5:
        try:
            from core import roster as _R
            if not obras_de_mi_dia(usuario, grupo, _hoy):
                _ini = _R.semana_de_trabajo(_hoy)
        except Exception:
            pass
    c1, c2 = st.columns([1.3, 2], vertical_alignment="bottom")
    _dia = c1.date_input(t("Day"), value=_ini, key="miruta_dia", format="DD/MM/YYYY")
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
            paradas.append({"lat": c[0], "lon": c[1],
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

    st.markdown(t("**Suggested order** (nearest to farthest):"))
    for i, p in enumerate(ruta, 1):
        extra = f" · {p['cliente']}" if p["cliente"] else ""
        dirtxt = f" — {p['ubic']}" if p["ubic"] else ""
        st.markdown(f"{i}. **{p['nombre']}**{extra}{dirtxt}")

    url = gmaps_dir_url(ruta, desde_actual=True)
    if url:
        st.link_button(t("Open the route in Google Maps"), url,
                       icon=":material/navigation:", width="stretch")
        st.caption(t("Turn-by-turn navigation opens in Google Maps from your current location, going through every site in this order."))
    if sin_ubic:
        st.caption(t(":orange[:material/warning:] No location (they are left out of the route)") + ": "
                   + ", ".join(sin_ubic))


# ── Vista del ADMIN: ruta del día de la cuadrilla ────────────────
def render_ruta_dia(grupo):
    """A dónde va hoy cada persona de campo (según el roster), en un mapa + tabla."""
    from core import auth, roster, projects as P
    from core import clock

    # ⚠️ v314: SIN cabecera propia. `home_ui._sub_header` ya pinta "Planificación ·
    # Ruta del día" justo encima, así que este `#### Ruta del día de la cuadrilla`
    # repetía el título en la misma pantalla (mismo caso que el Panel en v291 y el
    # % de avance duplicado en v212). La explicación se va al `help` del selector:
    # gastaba una línea entera para decir lo que el título ya dice.
    from datetime import timedelta as _td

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
            if _hoy.weekday() >= 5:
                try:
                    from core import roster as _R
                    if not _R.dia_tiene_datos(_R.get_semana(grupo, _R.lunes_de(_hoy)), _R.DIAS_TODOS[_hoy.weekday()]):
                        _ini = _R.semana_de_trabajo(_hoy)
                except Exception:
                    pass
        st.session_state["rutadia_fecha"] = _ini
    # Salto de día pendiente: se aplica ANTES de instanciar el date_input, porque
    # escribir la clave de un widget YA creado es un error (regla v111).
    _salto = st.session_state.pop("_rd_salto", 0)
    if _salto:
        st.session_state["rutadia_fecha"] = st.session_state["rutadia_fecha"] + _td(days=_salto)

    # El `date_input` ocupaba los 1340 px de ancho para una fecha. Se acota y a su
    # lado van los saltos de día (esta pantalla se mira "hoy, y mañana qué").
    cf, cp, cn, cd = st.columns([1.6, 0.7, 0.7, 4])
    fecha = cf.date_input(t("Day"), key="rutadia_fecha", format="DD/MM/YYYY",
                          help=t("Where each field member is going according to the plan."))
    st.session_state["_rd_dia"] = fecha
    cp.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    cn.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if cp.button(":material/chevron_left:", key="rd_prev", width="stretch",
                 help=t("Previous day")):
        st.session_state["_rd_salto"] = -1
        st.rerun()
    if cn.button(":material/chevron_right:", key="rd_next", width="stretch",
                 help=t("Next day")):
        st.session_state["_rd_salto"] = 1
        st.rerun()
    _DIAS_L = [t("Monday"), t("Tuesday"), t("Wednesday"), t("Thursday"), t("Friday"),
               t("Saturday"), t("Sunday")]
    # Los meses estaban en espanol mientras los dias ya iban por `t()`: la linea
    # salia MEZCLADA ("Tuesday 1 of septiembre"), que se lee peor que cualquiera de
    # los dos idiomas entero.
    _MES_L = ["", t("January"), t("February"), t("March"), t("April"), t("May"),
              t("June"), t("July"), t("August"), t("September"), t("October"),
              t("November"), t("December")]
    # v554 · «Friday 9 of October» era el «9 de octubre» calcado: en inglés, «Friday 9
    # October». Va por plantilla para que el español pueda poner su «de».
    _fecha_txt = (t("{weekday} {day} {month}").replace("{weekday}", _DIAS_L[fecha.weekday()])
                  .replace("{day}", str(fecha.day)).replace("{month}", _MES_L[fecha.month]))
    with cd:
        st.markdown("<div style='height:30px'></div>", unsafe_allow_html=True)
        st.markdown(f":gray[{_fecha_txt}]")
    # ⚠️ v390: el fin de semana ya se puede planificar, así que aquí solo se corta
    # si REALMENTE no hay nada ese día — antes se cortaba por ser sábado y eso
    # ocultaría una ruta que alguien acaba de planificar. (El corte sigue haciendo
    # falta: sin él, un sábado normal saldría con todo el mundo «sin plan» y sin
    # que nada dijera por qué.)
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

    try:
        campos = [u for u in auth.list_users(grupo)
                  if str(u.get("Role", "")) == "field"
                  and str(u.get("Active", "SI")).strip().upper() in auth._ACTIVE_OK]
    except Exception:
        campos = []
    if not campos:
        st.info(t("There are no field users in the group."))
        return

    # ── Dónde ficharon DE VERDAD (v307) ──────────────────────────
    # El mismo dato que usa «Cumplimiento» en el Panel (v161/v293), ya cacheado: sin
    # esto la pantalla solo dice el PLAN, y la pregunta del admin a las 9 de la mañana
    # es si cada uno está donde debe. {clave_usuario: [{pid, nombre}]}
    from core import timeclock
    try:
        real = timeclock.proyectos_por_usuario_dia(grupo, fecha)
    except Exception:
        real = {}

    sitios = {}        # pid -> {nombre, lat, lon, personas:[], dir, pid}
    en_obra = []       # filas de la tabla
    sin_coord, sin_prj, sin_plan = [], [], []
    # v554 · PERSONAS con obra ese día (el KPI contaba filas: una persona en dos obras
    # contaba dos — «2 of 2 people» con otra sin plan) y las obras SIN pin, por ID.
    con_obra, pids_sin_coord = set(), []
    for u in campos:
        usr = str(u.get("User", ""))
        nom = str(u.get("Name", "") or usr)
        try:
            aa = roster.asignaciones_dia(grupo, usr, fecha)   # v274: varias por día
        except Exception:
            aa = []
        if not aa:
            sin_plan.append(nom)
            continue
        # lo FICHADO por esta persona ese día (la clave es el login; nombre de respaldo)
        _fich = real.get(usr) or real.get(nom) or []
        _fich_pids = {str(x.get("pid", "")) for x in _fich if x.get("pid")}
        _fich_noms = [str(x.get("nombre", "")) for x in _fich if x.get("nombre")]
        for a in aa:
            pid = str(a.get("proyecto_id", "")).strip()
            if not pid:
                sin_prj.append(f"{nom} — {a.get('etiqueta') or a.get('asig')}")
                continue
            prj = P.get_project(pid)
            if not prj:
                sin_prj.append(f"{nom} — ({t('site not found')})")
                continue
            obra = str(prj.get("Name", ""))
            con_obra.add(usr)
            # Plan vs real, con las MISMAS lecturas que el Panel. ⚠️ v554 · un día FUTURO
            # salía «⚠️ not clocked in» para todos (visto en producción el martes 13): ahí
            # nadie ha podido fichar todavía. Y HOY es «yet», como Compliance (v551).
            if fecha > _hoy:
                _estado = t("🗓️ planned")
            elif pid in _fich_pids:
                _estado = t("🟢 clocked in here")
            elif _fich_noms:
                _estado = t("🔴 clocked in at") + " " + ", ".join(_fich_noms[:2])
            elif fecha == _hoy:
                _estado = t("⚠️ not clocked in yet")
            else:
                _estado = t("⚠️ not clocked in")
            c = _coords_de(prj)
            if not c:
                sin_coord.append(f"{nom} → {obra}")
                if pid not in pids_sin_coord:
                    pids_sin_coord.append(pid)
            else:
                s = sitios.setdefault(pid, {"nombre": obra, "lat": c[0], "lon": c[1],
                                            "personas": [], "pid": pid,
                                            "dir": str(prj.get("Location", ""))})
                s["personas"].append(nom)
            # ⚠️ La fila entra AUNQUE la obra no tenga ubicación: antes se hacía
            # `continue` y esa persona desaparecía de la tabla — el KPI decía "1 sin
            # ubicación" y no había forma de ver de quién se trataba.
            en_obra.append({"Persona": nom,
                            "Horario": roster.franja_label(a.get("ini"), a.get("fin")) or t("full day"),
                            t("Site"): obra, t("Status"): _estado,
                            t("Address"): str(prj.get("Location", "")) or "—"})

    # ── KPIs ACTIVOS, con contexto (mismo criterio que HOME en v303) ──
    _n_pers = len(campos)
    _es_hoy = fecha == _hoy

    def _al_panel():
        # v554 · el Panel, en la SEMANA del día que se mira (abría en la que tuviera
        # guardada: desde el martes 13, la del 05/10). `ros_lunes` no es de un widget.
        st.session_state["ros_lunes"] = roster.lunes_de(fecha).isoformat()
        _KPI_NAV("planificacion", "🎛 Panel")

    k1, k2, k3, k4 = st.columns(4)
    # v554 · «Planned» y no «On site»: es lo PLANIFICADO (un día futuro nadie está en
    # obra), y cuenta PERSONAS, no asignaciones.
    if k1.button(t(":material/engineering: Planned") + f"\n\n{len(con_obra)}\n\n"
                 f"{t('of')} {_n_pers} {t('person') if _n_pers == 1 else t('people')}",
                 key="cpxkpi_rd_obra", width="stretch"):
        _al_panel()
    _pie_sitios = ((t("with people today") if _es_hoy else t("with people that day"))
                   if sitios else (t("none today") if _es_hoy else t("none that day")))
    if k2.button(f"{t(':material/location_on: Sites')}\n\n{len(sitios)}\n\n" + _pie_sitios,
                 key="cpxkpi_rd_sitios", width="stretch"):
        # v554 · con UNA obra, a esa obra; con varias, la cartera
        if len(sitios) == 1:
            _abrir_obra(next(iter(sitios)))
        else:
            _KPI_NAV("proyectos", "📊 Proyectos")
    # v554 · cuenta OBRAS sin pin (antes, filas persona→obra) y, con una, la abre:
    # el pie dice «set the pin» y el pin se pone en la obra, no en la cartera
    if k3.button(t(":material/wrong_location: No location") + f"\n\n{len(pids_sin_coord)}\n\n"
                 + (t("set the pin") if pids_sin_coord else t("all located")),
                 key="cpxkpi_rd_sinubic", width="stretch"):
        if len(pids_sin_coord) == 1:
            _abrir_obra(pids_sin_coord[0])
        else:
            _KPI_NAV("proyectos", "📊 Proyectos")
    # ⚠️ El pie NO se corta a lo bruto: `", ".join(nombres)[:18]` partía un nombre por
    # la mitad. Con una persona se dice quién es; con varias, cuántas.
    _sub_plan = (t("all planned") if not sin_plan
                 else (sin_plan[0] if len(sin_plan) == 1
                       else f"{len(sin_plan)} {t('people')}"))
    if k4.button(t(":material/help: No plan") + f"\n\n{len(sin_plan)}\n\n{_sub_plan}",
                 key="cpxkpi_rd_sinplan", width="stretch"):
        _al_panel()

    if not sitios:
        st.info(t("Nobody has a site with a location assigned for that day."))
    else:
        # ── Mapa + sitios, lado a lado (v307) ────────────────────
        # Antes el mapa iba a ancho completo (dibujándose a 500 px) y la mitad derecha
        # de la pantalla quedaba vacía. Además se ORDENAN las paradas y se ofrece la
        # navegación: `ordenar_ruta`/`gmaps_dir_url` existen desde v270 y esta vista,
        # que se llama «Ruta del día», no las usaba — solo las usaba el campo.
        ruta = ordenar_ruta(list(sitios.values()))
        col_map, col_side = st.columns([3, 2], gap="large")
        with col_map:
            marcs = [{"lat": s["lat"], "lon": s["lon"],
                      "label": f"{i}. {s['nombre']} ({len(s['personas'])})",
                      "popup": f"{i}. {s['nombre']} — " + ", ".join(s["personas"])}
                     for i, s in enumerate(ruta, 1)]
            if not _folium_map(marcs, ruta_coords=[[s["lat"], s["lon"]] for s in ruta],
                               numerado=True, key="rutadia_map", height=420):
                _mapa_respaldo(marcs)
        with col_side:
            # v554 · «Today's» solo si ES hoy (el 13/10 decía «Today's sites»)
            st.markdown(t("**Today's sites** — in travel order") if _es_hoy else
                        t("**Sites on {d}** — in travel order").replace("{d}", _fecha_txt))
            for i, s in enumerate(ruta, 1):
                with st.container(border=True, key=f"rdsitio_{i}"):
                    _n = len(s["personas"])
                    # v554 · el nombre de la obra la ABRE (nada pasivo)
                    if st.button(f"**{i}. {s['nombre']}**", key=f"rd_prj_{i}",
                                 type="tertiary", icon=":material/open_in_new:",
                                 help=t("Open the project")):
                        _abrir_obra(s["pid"])
                    st.markdown(
                        f":gray[{s['dir'] or t('no address')}]  \n"
                        f":material/group: {_n} "
                        + (t("person") if _n == 1 else t("people")) + " · "
                        + ", ".join(s["personas"]))
                    st.link_button(t("Directions"), gmaps_dir_url([s], desde_actual=True),
                                   icon=":material/navigation:",
                                   width="stretch")
            if len(ruta) > 1:
                st.link_button(t("Open the full route in Google Maps"),
                               gmaps_dir_url(ruta, desde_actual=False),
                               icon=":material/route:", width="stretch",
                               type="primary")

    if en_obra:
        import pandas as pd
        st.markdown(t("**Who goes where**"))
        st.dataframe(pd.DataFrame(en_obra), hide_index=True,
                     width="stretch", column_config=tabla.cfg())
        st.caption(t(":material/info: 'Status' compares the plan against the actual clock-ins for that day."))

    if sin_coord:
        st.caption(t(":orange[:material/warning:] Site with no map location (left out of "
                     "the route)") + ": " + " · ".join(sin_coord))
    if sin_prj:
        st.caption(t(":material/info: Assigned to a status/other (not a site)") + ": "
                   + " · ".join(sin_prj))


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
