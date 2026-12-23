"""
Selector de ubicación de un proyecto (v193): buscar dirección + clic en el mapa
para fijar el pin, guardando las COORDENADAS (Lat/Lng) en el proyecto. Así el mapa
de HOME solo lee coordenadas —preciso, sin geocodificar cada vez—.

Usa folium + streamlit-folium (sin API key, OpenStreetMap). Import perezoso: si la
librería no está, cae a entrada manual de coordenadas (la app no se rompe).

⚠️ El mapa necesita reruns para capturar el clic, así que este selector debe ir
FUERA de cualquier `st.form` (igual que el multiselect de asignados en el detalle).
"""
import logging
import time

import streamlit as st

from core import flash
from core.i18n import t

logger = logging.getLogger(__name__)

_SYDNEY = (-33.8688, 151.2093)   # centro por defecto si aún no hay pin


def to_float(v):
    """Texto/valor → float, o None si vacío/inválido. 0,0 se trata como 'sin ubicación'
    (no es un punto real para obras y evita pines en el golfo de Guinea)."""
    try:
        f = float(v)
        return f if (f or f == 0.0) and abs(f) > 1e-9 else None
    except Exception:
        return None


def _secret(*names):
    """Primer secret no vacío de la lista (o None). Tolerante a que no exista st.secrets."""
    try:
        for n in names:
            v = st.secrets.get(n)
            if v:
                return str(v).strip()
    except Exception:
        pass
    return None


def geocoder_activo() -> str:
    """Qué motor de geocodificación está en uso: 'google' (preciso) o 'osm' (aproximado)."""
    return "google" if _secret("GOOGLE_MAPS_API_KEY", "GOOGLE_GEOCODING_API_KEY") else "osm"


class SinServicio(Exception):
    """v777 · PLA-13: el geocoder no contestó (red, cuota…), que no es lo mismo que «esa dirección no existe»."""

    def __init__(self, parciales=()):
        super().__init__("geocoder")
        self.parciales = list(parciales)


_REINTENTO_S = 60           # tras un fallo, esa dirección no se vuelve a pedir en este rato (la ficha repinta sin parar)
_fallos = {}                # {(dirección, cuántos): (cuándo, lo que se pudo traer)}


def _google_geocode(d: str, key: str, pais: str) -> list:
    """Geocodificación con Google (precisa, con número de casa en AU). Si no contesta de verdad → `SinServicio`."""
    try:
        import requests
        r = requests.get(
            "https://maps.googleapis.com/maps/api/geocode/json",
            params={"address": d, "key": key, "region": (pais or "au").lower()},
            timeout=8)
        j = r.json()
        out = []
        if j.get("status") == "OK":
            for it in j.get("results", []):
                loc = it.get("geometry", {}).get("location", {})
                try:
                    out.append({"lat": float(loc["lat"]), "lon": float(loc["lng"]),
                                "label": str(it.get("formatted_address", "")).strip(),
                                "exacto": it.get("geometry", {}).get("location_type")
                                          in ("ROOFTOP", "RANGE_INTERPOLATED")})
                except Exception:
                    pass
        elif j.get("status") != "ZERO_RESULTS":
            logger.warning("geocoder: Google responde %s", j.get("status"))      # OVER_QUERY_LIMIT, REQUEST_DENIED…
            raise SinServicio()
        return out
    except SinServicio:
        raise
    except Exception as e:
        logger.warning("geocoder: Google no contesta: %s", type(e).__name__)
        raise SinServicio() from None


def _nominatim_geocode(d: str, limit: int, pais: str) -> list:
    """Respaldo gratuito (OpenStreetMap). Restringe el país para no caer en otra nación. Si no contesta → `SinServicio`."""
    try:
        import requests
        params = {"q": d, "format": "jsonv2", "limit": limit, "addressdetails": 1}
        if pais:
            params["countrycodes"] = pais.lower()   # evita "259 Cleveland St" en EE.UU.
        r = requests.get(
            "https://nominatim.openstreetmap.org/search", params=params,
            headers={"User-Agent": "COPEX-SurveyApp/1.0 (ingdaco)"}, timeout=8)
        out = []
        j = r.json()
        if isinstance(j, list):
            for it in j:
                try:
                    out.append({"lat": float(it["lat"]), "lon": float(it["lon"]),
                                "label": str(it.get("display_name", "")).strip(),
                                "exacto": it.get("addresstype") in
                                          ("building", "house", "amenity")})
                except Exception:
                    pass
        elif not isinstance(j, list):
            raise SinServicio()
        return out
    except SinServicio:
        raise
    except Exception as e:
        logger.warning("geocoder: OpenStreetMap no contesta: %s", type(e).__name__)
        raise SinServicio() from None


def geocode_candidates(direccion: str, limit: int = 6) -> list:
    """`_candidatos` (guardado un día); si el servicio no contesta, lo que se haya podido traer, que NO se guarda.

    ⚠️ v777 · PLA-13: un corte de red de un segundo guardaba «no existe» 24 horas, y para todas las empresas; y con la cuota de
    Google agotada, el punto aproximado de OpenStreetMap."""
    d = (direccion or "").strip()
    if not d:
        return []
    _k = (d, limit)
    _f = _fallos.get(_k)
    if _f and time.monotonic() - _f[0] < _REINTENTO_S:
        return list(_f[1])
    try:
        r = _candidatos(d, limit)
        _fallos.pop(_k, None)
        return r
    except SinServicio as e:
        if len(_fallos) > 500:
            _fallos.clear()
        _fallos[_k] = (time.monotonic(), e.parciales)
        return list(e.parciales)


def sin_servicio(direccion: str, limit: int = 6) -> bool:
    """¿La última búsqueda de esa dirección falló por el servicio? (para decir «no se pudo consultar», no «no existe»)."""
    _f = _fallos.get(((direccion or "").strip(), limit))
    return bool(_f) and time.monotonic() - _f[0] < _REINTENTO_S


def olvidar_fallo(direccion: str, limit: int = 6) -> None:
    """Quien pulsa «Search» otra vez quiere que se vuelva a intentar YA."""
    _fallos.pop(((direccion or "").strip(), limit), None)


@st.cache_data(ttl=86400, show_spinner=False)
def _candidatos(direccion: str, limit: int = 6) -> list:
    """Candidatos [{lat, lon, label, exacto}] para una dirección. Cacheado 1 día.

    Prioriza **Google Geocoding** si hay API key en secrets (`GOOGLE_MAPS_API_KEY`):
    es la única vía que ubica el NÚMERO de casa exacto en Australia. Si no hay key,
    cae a **Nominatim/OSM** restringido al país (gratis, pero a nivel de calle: OSM
    no tiene todos los números de casa de AU). El clic en el mapa queda como afine.
    """
    d = (direccion or "").strip()
    if not d:
        return []
    pais = _secret("GEO_PAIS", "GEO_COUNTRY") or "au"
    key = _secret("GOOGLE_MAPS_API_KEY", "GOOGLE_GEOCODING_API_KEY")
    if key:
        try:
            g = _google_geocode(d, key, pais)
        except SinServicio:
            try:
                _resp = _nominatim_geocode(d, limit, pais)
            except SinServicio:
                _resp = []
            raise SinServicio(_resp) from None                # lo del respaldo vale ahora, pero no se guarda un día
        if g:
            return g[:limit]
    return _nominatim_geocode(d, limit, pais)


def geocode(direccion: str):
    """(lat, lon) del mejor candidato, o None. Compat con `home_ui` (proyectos viejos)."""
    c = geocode_candidates(direccion, limit=1)
    return (c[0]["lat"], c[0]["lon"]) if c else None


def _al_dia(key, lat, lng, direccion) -> None:
    """v771 · PRA-06: el punto y la dirección buscados son de ESTA visita y de lo que hay guardado.

    Vivían en la sesión para siempre: una dirección buscada solo por mirar se guardaba días después, al cambiar el presupuesto; con
    dos resultados, al volver a la ficha el desplegable renacía en el primero y el pin saltaba solo a él; y quien ya tenía la
    ficha abierta volvía a escribir el pin que otra persona había corregido. Al entrar (su caja no estaba pintada: Streamlit
    borra el estado de lo que no pinta) o si lo guardado cambió, se vuelve a lo guardado.
    ⚠️ El último clic del mapa solo se olvida al entrar: `st_folium` lo devuelve en cada pasada (trampa 34), y olvidarlo con el
    mapa puesto lo aplicaría otra vez."""
    ss, base, kq = st.session_state, (lat, lng, str(direccion or "")), f"{key}_q"
    entra = kq not in ss
    if not entra and ss.get(f"{key}_base") == base:
        return
    _viejo = ss.get(f"{key}_base") or base
    _suyo = (ss.get(f"{key}_lat"), ss.get(f"{key}_lng"))
    pisado = not entra and _suyo != tuple(_viejo[:2]) and _suyo != (lat, lng)
    for k in ("cands", "qbusq", "applied", "candsel", "addr", "usar_g") + (("lastclick",) if entra else ()):
        ss.pop(f"{key}_{k}", None)
    ss[f"{key}_lat"], ss[f"{key}_lng"], ss[kq], ss[f"{key}_base"] = lat, lng, base[2], base
    if pisado:
        st.info(t(":material/sync_problem: Someone else changed this location while you had it open: it shows the saved one. "
                  "Search or tap the map again if you want another."))


def location_picker(key, lat=None, lng=None, direccion=""):
    """Buscar dirección + clic en el mapa. Devuelve (lat, lng) elegidos o (None, None).
    El punto vive en session_state (`{key}_lat/_lng`); inicializa con lat/lng del proyecto."""
    klat, klng, kclick = f"{key}_lat", f"{key}_lng", f"{key}_lastclick"
    _al_dia(key, lat, lng, direccion)
    slat, slng = st.session_state.get(klat), st.session_state.get(klng)

    st.caption(t(":material/place: Type the address and press **Search**: the app locates it on its own. If there are several matches, choose the right one. (Optional: click the map to fine-tune.)"))
    if geocoder_activo() == "google":
        st.caption(t("🎯 Accuracy: **Google** (exact street number)."))
    else:
        st.caption(t("≈ Approximate accuracy (OpenStreetMap). The Google API key is missing, so the exact street number cannot be located."))
    c1, c2 = st.columns([4, 1])
    # ⚠️ v558 · el icono por `icon=`: un `placeholder` NO interpreta `:material/…:` y
    # salía literal («:material/search: Search address…», visto en producción).
    q = c1.text_input(t("Search address"), key=f"{key}_q",             # su valor lo pone `_al_dia`
                      label_visibility="collapsed", icon=":material/search:",
                      placeholder=t("Search address…"))
    if c2.button(t("Search"), key=f"{key}_btn", width="stretch"):
        olvidar_fallo(q)
        _cands = geocode_candidates(q)
        st.session_state[f"{key}_cands"] = _cands
        st.session_state[f"{key}_qbusq"] = str(q or "").strip()      # v667 · lo que se ESCRIBIÓ
        st.session_state.pop(f"{key}_applied", None)     # reaplicar el mejor de esta búsqueda
        st.session_state.pop(f"{key}_candsel", None)
        # v777 · PLA-13: «no se pudo consultar» no es «no existe»; y lo del respaldo no lleva el número de la casa
        if sin_servicio(q):
            flash.aviso(t("The address service did not answer: try again in a moment, or click on the map.") if not _cands else
                        t("Google did not answer: these come from OpenStreetMap and can be off by some houses. Check the pin."))
        elif not _cands:
            # v558 · por flash: un `st.warning` justo antes del `st.rerun()` no se veía.
            flash.aviso(t("I could not find that address. Add city/state/country, or click on the map."))
        st.rerun()

    # Resultados de la última búsqueda: SIEMPRE se muestran como opciones (aunque sea uno,
    # que es el caso normal con Google). El mejor se aplica solo y se puede cambiar; la
    # dirección elegida queda en `{key}_addr` para reusarla como texto de Ubicación.
    _cands = st.session_state.get(f"{key}_cands") or []
    if _cands:
        _labels = [c["label"] for c in _cands]
        # v564 · con `t()` (salía en inglés con la app en español)
        _sel = st.selectbox(t(":material/place: Result ({n}) — confirm it or choose another:")
                            .replace("{n}", str(len(_cands))),
                            _labels, key=f"{key}_candsel")
        _c = _cands[_labels.index(_sel)]
        if st.session_state.get(f"{key}_applied") != _sel:
            st.session_state[f"{key}_applied"] = _sel
            st.session_state[klat], st.session_state[klng] = _c["lat"], _c["lon"]
            st.rerun()
        # ⚠️ v667 · El texto que se GUARDA es el que se escribió; Google solo pone el punto. Ciclo 1 (H10):
        # «1 Macquarie St, Sydney NSW 2000» se cambió por «Bennelong Apartments, 1, Macquarie Street, Quay
        # Quarter, …», que salía en la cabecera, los PDF y los avisos. La versión de Google, si se marca.
        _escrito = str(st.session_state.get(f"{key}_qbusq") or "").strip()
        _usar_g = False
        if _escrito and _escrito != _sel:
            from core.maps import literal_md as _lmd
            _usar_g = st.checkbox(t("Save the address as Google writes it: «{x}»", x=_lmd(_sel)),
                                  key=f"{key}_usar_g", value=False)
        st.session_state[f"{key}_addr"] = _sel if (_usar_g or not _escrito) else _escrito

    try:
        import folium
        from streamlit_folium import st_folium
    except Exception:
        st.info(t("The map is not available; enter the coordinates by hand (you can see them in Google Maps: right-click → coordinates)."))
        m1, m2 = st.columns(2)
        _la = m1.text_input(t("Lat"), value="" if slat is None else str(slat), key=f"{key}_mlat")
        _ln = m2.text_input(t("Lng"), value="" if slng is None else str(slng), key=f"{key}_mlng")
        return to_float(_la), to_float(_ln)

    center = [slat, slng] if slat is not None else list(_SYDNEY)
    m = folium.Map(location=center, zoom_start=17 if slat is not None else 11)
    if slat is not None:
        folium.Marker(center, tooltip=t("Project location"),
                      icon=folium.Icon(color="red")).add_to(m)
    # ⚠️ v558 · `use_container_width`: sin él `st_folium` mide 500 px FIJOS (su valor por
    # defecto) y en un móvil se sale de la pantalla (trampa 17). El Home y Day route ya lo
    # llevaban.
    out = st_folium(m, key=f"{key}_map", height=360, use_container_width=True,
                    returned_objects=["last_clicked"])

    clicked = (out or {}).get("last_clicked")
    if clicked:
        cc = (round(float(clicked["lat"]), 7), round(float(clicked["lng"]), 7))
        if st.session_state.get(kclick) != cc:      # solo un clic NUEVO mueve el pin
            st.session_state[kclick] = cc
            st.session_state[klat], st.session_state[klng] = cc
            st.rerun()

    slat, slng = st.session_state.get(klat), st.session_state.get(klng)
    if slat is not None:
        st.caption(t("Coordinates set: **{c}**").replace("{c}", f"{slat:.5f}, {slng:.5f}"))
    else:
        st.caption(t("_No location set yet._"))
    return slat, slng
