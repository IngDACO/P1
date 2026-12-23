"""
Datos del plano, guardados en el proyecto.

Antes cada herramienta pedía su propio PDF y lo reparseaba: el técnico de campo
subía el mismo plano cinco veces y esperaba entre 30 y 70 s cada vez. Desde
v137 el plano se lee **una sola vez al crear el proyecto** y sus valores quedan
en la columna `PlanoJSON`; las herramientas los leen sin tocar el PDF.

⚠️ `PlanoJSON` (lo que DICE el plano) es distinto de `ParamsJSON` (el survey,
que además incluye lo medido en obra: BSR, FS, FRAME, RAIL, OFFSET_CABIN). No
se mezclan: con solo el plano no se puede recalcular un survey.
"""
import json
import logging
from core import clock

from core.i18n import t
from core.num import cota
logger = logging.getLogger(__name__)

# Qué herramienta usa cada dato (para poder decir qué falta y a quién afecta)
USA = {
    "params":  "Survey · Plumb lines",
    "ns":      "Survey (paradas)",
    "rail":    "Survey (RAIL from the catalogue)",
    "hq":      "Belting",
    "hgp":     "Belting",
    "hgp_tol": "Belting (case II)",      # v738 · el caso II: la tolerancia del HGP, el foso y el buffer
    "hsg":     "Belting (case II)",
    "hss2":    "Belting (case II)",
    "hp":      "Belting (case II)",
    "hkp":     "Buffer cutting",
    "lfkk":    "Rail cutting",
    "lfgk":    "Rail cutting",
    "cw_lado": "Survey · Plumb lines (Omega side)",    # v751 · D1: el lado del contrapeso
}


def extraer_todo(pdf_file, progreso=None) -> dict:
    """Lee TODO lo que el plano puede dar, en una sola pasada de texto.

    `progreso(frac, texto)` es opcional (para la barra de la UI). Devuelve un
    dict con los valores + metadatos; nunca lanza.
    """
    from extractors.schindler import (extract_detalle, extract_number_of_stops,
                                      extract_car_guide_rail, extract_belting,
                                      extract_hkp, extract_product_line, PARAMS,
                                      extract_counterweight_side, extract_lift_numbers)
    from core.rail_cut import extract_lf

    out = {"params": {}, "ns": None, "rail": None, "modelo": None,
           "hq": None, "hgp": None, "hkp": None, "lfkk": None, "lfgk": None,
           "hgp_tol": None, "hsg": None, "hss2": None, "hp": None,          # v738 · Belting caso II
           "cw_lado": None, "cw_lados": [],                                   # v751 · D1: el lado del contrapeso
           "lifts": [],                                                       # v753 · #36/#40: LIFT NUMBER (S)
           "dudosas": {}, "distintas": {}, "cabinas": [], "cabina": None,     # v775 · lo que hay que mirar de lo leído
           "archivo": getattr(pdf_file, "name", ""), "leido": "", "faltan": []}

    pasos = [
        ("params",  t("Shaft parameters"),   lambda f: extract_detalle(f)),
        ("ns",      t("Number of stops"),      lambda f: extract_number_of_stops(f)),
        ("rail",    t("Rail code"),         lambda f: extract_car_guide_rail(f)),
        ("modelo",  t("Model (product line)"), lambda f: extract_product_line(f)),
        ("belting", t("Belting data"),       lambda f: extract_belting(f)),
        ("hkp",     "HKP (buffers)",          lambda f: extract_hkp(f)),
        ("lf",      t("LFKK / LFGK (rails)"),   lambda f: extract_lf(f)),
        ("cw",      t("Counterweight side"),    lambda f: extract_counterweight_side(f)),
        ("lifts",   t("Lift numbers"),          lambda f: extract_lift_numbers(f)),
    ]
    for i, (clave, etiqueta, fn) in enumerate(pasos):
        if progreso:
            try:
                progreso(i / len(pasos), etiqueta)
            except Exception:
                pass
        try:
            if hasattr(pdf_file, "seek"):
                pdf_file.seek(0)
            r = fn(pdf_file)
        except Exception as e:
            logger.warning("plan_data %s: %s", clave, e)
            continue
        if clave == "params":
            out["params"] = {k: v for k, v in ((r or {}).get("valores") or {}).items() if v is not None}
            for _k in ("dudosas", "distintas", "cabinas"):
                out[_k] = (r or {}).get(_k) or out[_k]
        elif clave == "belting":
            out["hq"] = (r or {}).get("HQ")
            out["hgp"] = (r or {}).get("HGP")
            # v738 · el caso II. ⚠️ No van a `faltan`: solo los pide el caso II, y un plano sin ellos no está «a medias»
            for _k in ("hgp_tol", "hsg", "hss2", "hp"):
                out[_k] = (r or {}).get(_k.upper())
        elif clave == "hkp":
            out["hkp"] = (r or {}).get("HKP")
        elif clave == "lf":
            out["lfkk"] = (r or {}).get("LFKK")
            out["lfgk"] = (r or {}).get("LFGK")
        elif clave == "cw":
            # ⚠️ No va a `faltan`: muchos planos no lo traen (20 de 221 en el corpus) y no les falta nada por eso
            out["cw_lado"] = (r or {}).get("lado")
            out["cw_lados"] = list((r or {}).get("lados") or [])
        elif clave == "lifts":
            # ⚠️ No va a `faltan`: solo 28 de los 451 planos de la oficina traen «LIFT NUMBER (S)»
            out["lifts"] = [str(x) for x in (r or [])]
        else:
            out[clave] = r
    if progreso:
        try:
            progreso(1.0, "Listo")
        except Exception:
            pass

    # ── RAIL: el plano da el CÓDIGO (p.ej. T75-3/B); el VALOR (altura del diente)
    # sale del catálogo de rieles. Sin este paso, RAIL quedaba en 0 al cargar el
    # plano desde el proyecto — solo el uploader directo del Survey lo resolvía.
    out["rail_altura"] = None
    out["rail_ancho"] = None
    if out.get("rail"):
        try:
            from core import rails
            if rails.is_configured():
                _info = rails.get_rail(out["rail"])
                if _info:
                    out["rail_altura"] = _info.get("altura")
                    out["rail_ancho"] = _info.get("ancho")
        except Exception as e:
            logger.warning("plan_data rail catálogo: %s", e)

    # Qué NO se pudo leer. Un valor ausente que nadie mira se convierte en un
    # cero silencioso aguas abajo, así que se deja explícito.
    faltan = [p for p in PARAMS if p not in out["params"]]
    # Código de riel leído pero sin altura en el catálogo → RAIL no se autocompleta.
    if out.get("rail") and out.get("rail_altura") in (None, "", 0, 0.0):
        faltan.append(f"RAIL ({t('code')} {out['rail']} "
                      + t("is not in the rail catalogue") + ")")
    for k in ("ns", "rail", "hq", "hgp", "hkp", "lfkk", "lfgk"):
        if out.get(k) in (None, ""):
            faltan.append(k.upper())
    out["faltan"] = faltan
    out["leido"] = clock.now().strftime("%Y-%m-%d %H:%M")
    out["n_params"] = len(out["params"])
    out["n_total"] = len(PARAMS)
    return out


_DATOS_SUELTOS = ("ns", "rail", "modelo", "hq", "hgp", "hkp", "lfkk", "lfgk")
_FALTA_RIEL = "RAIL ("      # el comienzo de la falta «RAIL (code T75-3/B is not in the rail catalogue)» de `extraer_todo`


def riel_sin_catalogo(datos: dict) -> str:
    """v754 · #9/D6 del tracker: el código del riel que dio el plano y que el catálogo NO tiene, mientras nadie haya
    puesto su altura para esta obra; «» si no pasa. (La misma condición que su falta en `extraer_todo`.)"""
    d = datos or {}
    if d.get("rail") and d.get("rail_altura") in (None, "", 0, 0.0):
        return str(d["rail"]).strip()
    return ""


def poner_altura_riel(datos: dict, altura, quien: str = "", fecha: str = "") -> dict:
    """v754 · D6: la altura del diente (RAIL) del riel de ESTA obra, escrita por la oficina porque el catálogo no lo
    tiene (solo lo edita el propietario). Se queda en la obra, con quién y cuándo (`rail_mano`), y deja de ser una
    falta. El catálogo no se toca: la campana del propietario lo avisa (`rieles_a_mano`) para que lo añada."""
    from core.num import medida
    d = dict(datos or {})
    a = medida(altura)
    if a <= 0 or not d.get("rail"):
        return d
    d["rail_altura"] = a
    d["rail_mano"] = {"altura": a, "por": str(quien or ""),
                      "fecha": str(fecha or clock.now().strftime("%Y-%m-%d %H:%M"))}
    d["faltan"] = [f for f in (d.get("faltan") or []) if not str(f).startswith(_FALTA_RIEL)]
    return d


def conservar_altura_riel(nuevo: dict, viejo: dict) -> dict:
    """v754 · D6: al subir OTRO plano a la obra, la altura escrita a mano se queda si el riel es el mismo y el catálogo
    sigue sin tenerlo («se queda en la obra»: si no, la oficina tendría que volver a escribirla)."""
    m = (viejo or {}).get("rail_mano") or {}
    r = riel_sin_catalogo(nuevo)
    if m and r and r == str((viejo or {}).get("rail") or "").strip():
        return poner_altura_riel(nuevo, m.get("altura"), m.get("por", ""), m.get("fecha", ""))
    return nuevo


def rieles_a_mano() -> list:
    """v754 · D6: los rieles que la oficina escribió a mano en alguna obra y que el catálogo SIGUE sin tener — la campana
    del propietario y su lista en Administration → Rails (al añadirlo al catálogo, se va solo).
    [{'rail', 'altura', 'obras': [(id, grupo)]}], en el orden de las obras."""
    from core import projects as P
    from core import rails
    out = {}
    for r in P.list_projects():
        s = str(r.get("DrawingJSON") or "")
        if '"rail_mano"' not in s:
            continue
        try:
            d = json.loads(s)
        except Exception:
            continue
        code = str(d.get("rail") or "").strip()
        m = d.get("rail_mano") or {}
        if not code or not m:
            continue
        try:
            if rails.get_rail(code):
                continue
        except Exception:
            continue
        e = out.setdefault(code, {"rail": code, "altura": m.get("altura"), "obras": []})
        e["obras"].append((str(r.get("ID", "")), str(r.get("Group", ""))))
    return list(out.values())


def calidad(datos: dict) -> str:
    """v710 · Cuánto se leyó del plano: «completo» (nada en `faltan`), «parcial» o «nada» (ni una cota ni un dato).

    ⚠️ Una sola regla para todas las pantallas que leen un plano. Validando los reportes de uso (27/11, P-06): un PDF
    del que no se leyó NADA decía «Drawing read — it feeds your 5 technical tools» y la obra se quedaba con 2 paradas
    que no venían de ningún sitio."""
    d = datos or {}
    if not (d.get("params") or {}) and all(d.get(k) in (None, "") for k in _DATOS_SUELTOS):
        return "nada"
    return "parcial" if d.get("faltan") else "completo"


def nombre_cabina(c: dict, i: int, n: int) -> str:
    """«1st from the left: SF1 266 · SF2 345»."""
    _q = t("left one") if i == 0 else t("right one") if i == n - 1 else t("number {k} from the left", k=i + 1)
    return "%s: %s" % (_q, " · ".join("%s %g" % (k, c[k]) for k in ("SF1", "BKS", "SF2") if k in c))


def elegir_cabina(datos: dict, i: int) -> dict:
    """Los datos del plano con las cotas del ascensor `i` del hueco doble, el de ESTA obra (v775 · SUR-13)."""
    d = dict(datos or {})
    cs = d.get("cabinas") or []
    if not 0 <= int(i) < len(cs):
        return d
    d["params"] = {**(d.get("params") or {}), **cs[int(i)]}
    d["cabina"] = int(i)
    return d


def dudas(datos: dict, usa=None) -> list:
    """Lo leído del plano que hay que MIRAR antes de usarlo, dicho (v775). `usa`: las siglas de la herramienta (None = todas).

    ⚠️ SUR-02/SUR-13: una cota con otro número pegado, o las del ascensor de al lado, iban con su ✓ y «All 17 dimensions read»."""
    from core.calculations import suma_ancho
    d = datos or {}
    p = d.get("params") or {}
    si = lambda k: usa is None or k in usa                                                         # noqa: E731
    out = []
    cs = d.get("cabinas") or []
    if cs and d.get("cabina") is None and any(si(k) for k in ("SF1", "SF2", "BKS")):
        out.append(t("This drawing has {n} lifts side by side that are not the same: {l}. The values below are the left one's: say "
                     "which one this is.", n=len(cs), l=" / ".join(nombre_cabina(c, i, len(cs)) for i, c in enumerate(cs))))
    for k, crudo in (d.get("dudosas") or {}).items():
        if si(k) and k in p:
            out.append(t("**{k}** is written «{x}» on the drawing and was read as {v}: check it.", k=k, x=str(crudo), v="%g" % p[k]))
    for k, vs in (d.get("distintas") or {}).items():
        if si(k) and not (cs and k in cs[0]):
            out.append(t("**{k}** has more than one value on the drawing ({l}): {v} was taken, check it is this lift's.", k=k,
                         l=" / ".join("%g" % v for v in vs), v="%g" % p.get(k, vs[0])))
    if all(si(k) for k in ("BS", "SF1", "SF2", "BKS")):
        _s = suma_ancho(p, d.get("rail_altura"))
        if _s:
            out.append(_s)
    return out


def aviso_lectura(datos: dict) -> tuple:
    """`(nivel, texto)` de lo que se leyó: nivel «exito», «aviso» o «error» (lo pinta cada pantalla a su manera)."""
    d = datos or {}
    c = calidad(d)
    n, tot = int(d.get("n_params") or len(d.get("params") or {})), int(d.get("n_total") or 17)
    _dud = "".join("\n\n- " + x for x in dudas(d))
    if c == "nada":
        return "error", t(":material/error: Nothing could be read from this drawing (0 of {t} dimensions). It may be a "
                          "scan or not a lift drawing: fill in the data by hand.", t=tot)
    if c == "parcial":
        from core.maps import literal_md          # el código del riel es texto del PDF: tal cual
        _ns = (" " + t("The **number of stops** is not on it: set it yourself.")) if d.get("ns") in (None, "") else ""
        _riel = riel_sin_catalogo(d)
        if n >= tot:
            # ⚠️ v754 · #9: con las 17 decía «Drawing **partly read** (17 of 17 dimensions)», que se contradice: las
            # cotas están todas; lo que falta es otra cosa (el riel fuera del catálogo, un dato suelto) y se dice cuál
            _txt = t(":material/warning: All {t} dimensions read.", t=tot)
            if _riel:
                _txt += " " + t("Rail **{r}** is not in the rail catalogue, so **RAIL** (its tooth height) is missing: "
                                "type it for this project below.", r=literal_md(_riel))
            _otros = [str(x) for x in (d.get("faltan") or [])
                      if not str(x).startswith(_FALTA_RIEL) and str(x) != "NS"]
            if _otros:
                _txt += " " + t("Not on the drawing either: {x} (the tools that use them will ask).",
                                x=", ".join(_otros))
            return "aviso", _txt + _ns + _dud
        _txt = t(":material/warning: Drawing **partly read** ({n} of {t} dimensions): what is missing is "
                 "marked below, fill it in by hand.", n=n, t=tot)
        if _riel:
            _txt += " " + t("Rail **{r}** is not in the rail catalogue: type its tooth height (RAIL) for this project "
                            "below.", r=literal_md(_riel))
        # v775 · SUR-14: con menos de la mitad, lo más probable es que no sea el plano de un ascensor
        if n < 8:
            _txt += " " + t("With so few, it may not be a lift drawing: check what was read.")
        return "aviso", _txt + _ns + _dud
    if _dud:
        return "aviso", t(":material/warning: Drawing read: check this before using it.") + _dud
    return "exito", t(":material/check_circle: Drawing read — it feeds your **5 technical tools**:")


def guardar(pid: str, datos: dict) -> tuple:
    """Escribe los datos del plano en el proyecto."""
    from core import projects as P
    return P.update_project(pid, {"DrawingJSON": json.dumps(datos or {},
                                                          ensure_ascii=False,
                                                          default=str)})


def del_proyecto(pid: str) -> dict:
    """Datos del plano guardados en el proyecto ({} si no hay)."""
    from core import projects as P
    # Busqueda por ID: un proyecto archivado tiene que seguir devolviendo su plano.
    # v422: y las internas, por ser resolución por identidad (aunque no tengan plano).
    for r in P.list_projects(incluir_archivados=True, incluir_internos=True):
        if str(r.get("ID", "")) == str(pid):
            try:
                return json.loads(r.get("DrawingJSON") or "{}")
            except Exception:
                return {}
    return {}


def _entero(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def ns_del_plano(prj: dict, datos: dict = None) -> int:
    """v730 · Las paradas que dice el plano (0 si no lo dice). `datos`: el plano ya leído; si no, el `DrawingJSON`
    de la propia fila (sin leer la hoja)."""
    if datos is None:
        try:
            datos = json.loads((prj or {}).get("DrawingJSON") or "{}")
        except Exception:
            datos = {}
    return _entero((datos or {}).get("ns"))


def ns_y_fuente(prj: dict, datos: dict = None) -> tuple:
    """v751 · #32 del tracker: `(paradas, fuente)` para el Survey — las del PLANO; si el plano no las trae, las de la
    OBRA; si tampoco, `(0, "")` (el Survey se queda en su 2). `fuente` = «drawing» o «project».
    PRJ-0034 y PRJ-0037: la obra dice 10, el plano no trae NUMBER OF STOPS y el Survey se quedaba en 2."""
    _pl = ns_del_plano(prj, datos)
    if 2 <= _pl <= 50:
        return _pl, "drawing"
    _ob = _entero((prj or {}).get("NS"))
    if prj and 2 <= _ob <= 50:
        return _ob, "project"
    return 0, ""


def ns_distinto(prj: dict, datos: dict = None):
    """v730 · B1 (A08 de Codex): `(paradas del plano, paradas de la obra)` si NO coinciden; si coinciden, o falta
    una de las dos, `None`. PRJ-0052 nació con 2 (la cotización) y su plano dice 4, sin que nada lo dijera: el NS
    de la obra es el que usan el parte (plantas) y el expediente. No se cambia solo: lo decide quien lo ve."""
    _pl, _ob = ns_del_plano(prj, datos), _entero((prj or {}).get("NS"))
    if _pl >= 2 and _ob >= 2 and _pl != _ob:
        return _pl, _ob
    return None


def por_herramienta(datos: dict) -> list:
    """Qué le da el plano a CADA una de las 5 herramientas técnicas (v175).

    Un solo plano alimenta las cinco: no hay unos valores "del survey" y otros
    "extra", son de igual importancia. Devuelve
    [{'tool': etiqueta, 'items': [(label, valor|None)], 'opcionales': {label}}] — valor None = no leído;
    `opcionales` (v739) = los que no son una falta si no se leyeron; `nota_opcional` (v751), lo que dice su chip gris
    (sin ella, «not read · case II only», la del Belting).
    """
    if not datos:
        return []
    p = datos.get("params", {}) or {}
    npar = len(p)
    ntot = datos.get("n_total") or npar

    def _v(k):
        x = datos.get(k)
        if x in (None, ""):
            return None
        if isinstance(x, float) and x.is_integer():
            return int(x)            # 2915.0 → 2915 (más legible)
        return x

    rail = datos.get("rail")
    ralt = datos.get("rail_altura")
    # v751 · D1: el lado del contrapeso (= Omega). Opcional: muchos planos no lo traen. Con los dos lados (un DUPLEX),
    # se dice así y no cuenta como leído para ESTE ascensor.
    _cwl = list(datos.get("cw_lados") or [])
    lado = ({"L": t("Left"), "R": t("Right")}.get(datos.get("cw_lado"))
            or (t("both (one per lift)") if len(_cwl) > 1 else None))
    _omega = t("Omega side (counterweight)")
    riel = (f"{rail} · RAIL {cota(ralt)}" if (rail and ralt) else (rail or None))       # v776 · HER-13: 88.9 salía 89
    _mano = " (" + t("typed by hand") + ")" if (ralt and datos.get("rail_mano")) else ""   # v754 · D6: no del catálogo
    riel = (riel + _mano) if (riel and ralt) else riel
    # v753 · #36/#40: los ascensores de «LIFT NUMBER (S)». Opcional: solo 28 de 451 planos lo traen
    _lifts = " · ".join(str(x) for x in (datos.get("lifts") or [])) or None
    _et_lifts = t("Lifts")
    par  = f"{npar}/{ntot}" if npar else None
    ralt_txt = (f"{cota(ralt)}{_mano}" if ralt else None)
    return [
        {"tool": t("Lift survey"),
         "items": [(t("Shaft parameters"), par), (t("No. of stops (NS)"), _v("ns")),
                   (t("Car guide rail"), riel), (_omega, lado)],      # v682 · decía «Riel» (ciclo 4)
         "opcionales": {_omega}, "nota_opcional": t("not on this drawing · set it by hand")},
        {"tool": t("Plumb lines"),
         "items": [(t("Shaft parameters"), par), (t("RAIL (tooth height)"), ralt_txt), (_omega, lado),
                   (_et_lifts, _lifts)],
         "opcionales": {_omega, _et_lifts}, "nota_opcional": t("not on this drawing · set it by hand")},   # v682 · «RAIL (altura)»
        {"tool": t("Rail cutting"),
         "items": [("LFKK", _v("lfkk")), ("LFGK", _v("lfgk")), (_et_lifts, _lifts)],
         "opcionales": {_et_lifts}, "nota_opcional": t("not on this drawing · set it by hand")},
        {"tool": t("Buffer cutting"),
         "items": [("HKP", _v("hkp")), ("HGP", _v("hgp"))]},          # v753 · el del contrapeso (v752, D2)
        {"tool": "Belting",          # v738 · y lo del caso II (el contrapeso arriba)
         "items": [("HQ", _v("hq")), ("HGP", _v("hgp")), ("HSG", _v("hsg")), ("HSS2", _v("hss2")),
                   ("HP", _v("hp")), (_et_lifts, _lifts)],
         # ⚠️ v739 · solo los pide el caso II y un plano leído antes de v738 no los trae: salían «⚠ missing» en
         # rojo justo encima de «The drawing gave everything the tools need» (no cuentan en `faltan`, v738)
         "opcionales": {"HSG", "HSS2", "HP", _et_lifts},
         "nota_opcional": {_et_lifts: t("not on this drawing · set it by hand")}},   # v753 · el resto, la de siempre
    ]


def resumen(datos: dict) -> str:
    """Línea legible de qué se leyó del plano."""
    if not datos:
        return t("No drawing data.")
    n, tot = datos.get("n_params", 0), datos.get("n_total", 0)
    partes = [f"{n}/{tot} {t('parameters')}"]
    for k, et in (("ns", "NS"), ("rail", t("rail")), ("hkp", "HKP"),
                  ("hq", "HQ"), ("lfkk", "LFKK")):
        if datos.get(k) not in (None, ""):
            partes.append(f"{et}={datos[k]}")
    return " · ".join(partes)
