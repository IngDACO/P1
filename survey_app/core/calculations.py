"""
Cálculos geométricos del survey:
  - calculate_limits(): límites laterales, frontales, Omega/Z, restricción FB atrás
  - apply_offsets(): ajusta la matriz survey con los offsets calculados
  - analyze_matrix(): cuenta violaciones, MIN/MAX/DIF por columna
  - validate_inputs(): validación previa de parámetros (opcional)
"""


def validate_inputs(p: dict) -> list:
    """
    Devuelve una lista de strings con problemas encontrados en los parámetros.
    Lista vacía = todo bien.  El llamador decide si avisar o detener.
    """
    # ⚠️ v589 · En el idioma BASE y por `t()`: salían en ESPAÑOL en producción («BKS debe
    # ser > 0 (actual: 0.0)», siete así y uno en inglés). Un f-string fuera de `t()` no lo ve
    # ninguna red de traducción (trampa 30): se arma DENTRO, con sus huecos.
    from core.i18n import t

    def _mm(x):
        # v590 · «(now 0)» y «FS (120)», no «0.0» / «120.0»: son milímetros enteros casi siempre.
        try:
            return f"{float(x):g}"
        except (TypeError, ValueError):
            return "—"
    issues = []
    # ⚠️ v775 · SUR-01: también BS, BT, TSW, FS y SG. Con BT a 0 (no se leyó del plano) el límite de la apertura sube 450 mm y el
    # informe decía «no landing door opening needs to be cut» con tres cortes por hacer; con BS a 0, «0 values out of limit»
    required_positive = ["BKS", "TKSW", "TS", "TK", "SF1", "SF2", "RAIL", "BS", "BT", "TSW", "FS", "SG"]
    for k in required_positive:
        v = p.get(k)
        if v is None or float(v) <= 0:
            v = _mm(v)
            issues.append(t("{k} must be greater than 0 (now {v}).", k=k, v=v))
    # el sitio del lado Omega sale de SG − TG/2: sin él no hay recorrido hacia ese lado (LIMIT_OB)
    try:
        _sg, _tg = float(p.get("SG") or 0), float(p.get("TG") or 0)
        if _sg > 0 and _sg - _tg / 2 <= 0:
            issues.append(t("SG ({sg}) and TG ({tg}) do not fit together: SG − TG/2 must be greater than 0.", sg=_mm(_sg), tg=_mm(_tg)))
    except (TypeError, ValueError):
        pass
    # BSR debería estar definido (puede igualar BS)
    if p.get("BSR") is None or float(p.get("BSR", 0)) <= 0:
        issues.append(t("BSR (the shaft width measured on site) must be greater than 0."))
    # FS debería ser ≥ TSW para que tenga sentido la lógica de pared
    fs, tsw = p.get("FS"), p.get("TSW")
    if fs is not None and tsw is not None and float(fs) < float(tsw):
        fs, tsw = _mm(fs), _mm(tsw)
        issues.append(t("FS ({fs}) is smaller than TSW ({tsw}): there is no front safety clearance.",
                        fs=fs, tsw=tsw))
    # ⚠️ v681 · H4 del ciclo 4: «Limiting stop» admitía 20 con 12 paradas y el optimizador ignoraba entonces el muro EN
    # SILENCIO (`0 <= wall_stop_idx < len(modified)`): el resultado salía como si no hubiera muro.
    if p.get("WALL_LIMITING") and p.get("WALL_STOP") is not None and p.get("NS"):
        try:
            _s, _n = int(float(p["WALL_STOP"])), int(float(p["NS"]))
        except (TypeError, ValueError):
            _s, _n = 0, 0
        if _n and not 1 <= _s <= _n:
            issues.append(t("The limiting stop ({s}) does not exist: the survey has {n} stops.", s=_s, n=_n))
    return issues


def avisos_parametros(p: dict) -> list:
    """Lo que conviene MIRAR antes de calcular y no lo impide (v775): FRAME a 0, que puede ser verdad, y un ancho de hueco que no
    cuadra con sus partes (`suma_ancho`: la señal de una cota mal leída, SUR-02)."""
    from core.i18n import t
    out = []
    try:
        if float(p.get("FRAME") or 0) <= 0:
            out.append(t("FRAME is 0: if this door has a frame, enter it (it lowers the limit of OR and OL)."))
    except (TypeError, ValueError):
        pass
    _s = suma_ancho(p, p.get("RAIL"))
    if _s:
        out.append(_s)
    return out


def suma_ancho(p: dict, rail=None) -> str:
    """El aviso de que BS ≠ SF1 + BKS + 2 × RAIL + SF2, o "" si cuadra o falta alguna. Sin el riel, si lo que queda para los dos no
    es un riel posible.

    ⚠️ v775 · SUR-02: en los 43 planos completos de la oficina cuadra SIEMPRE, al milímetro. Un SF2 = 60 leído 601 se veía aquí, y
    solo lo decía la plomada, después de calcular y con el correo enviado."""
    from core.i18n import t
    try:
        bs, bks, s1, s2 = (float(p.get(k) or 0) for k in ("BS", "BKS", "SF1", "SF2"))
        r = float(rail or 0)
    except (TypeError, ValueError):
        return ""
    if min(bs, bks, s1, s2) <= 0:
        return ""
    queda = bs - bks - s1 - s2
    if (abs(queda - 2 * r) <= 2.0) if r > 0 else 60 <= queda <= 300:
        return ""
    _n = lambda x: f"{x:g}"                                                  # noqa: E731
    if r > 0:
        return t("The shaft width does not add up: BS {bs} is not SF1 {a} + BKS {b} + 2 × RAIL {r} + SF2 {c} = {s}. Check them on "
                 "the drawing.", bs=_n(bs), a=_n(s1), b=_n(bks), r=_n(r), c=_n(s2), s=_n(s1 + bks + 2 * r + s2))
    return t("The shaft width does not add up: BS {bs} leaves {q} mm for the two rails beside SF1 {a} + BKS {b} + SF2 {c}. Check "
             "them on the drawing.", bs=_n(bs), q=_n(round(queda, 2)), a=_n(s1), b=_n(bks), c=_n(s2))


def niveles_sin_medir(filas, cols) -> list:
    """Los niveles (1…NS) con sus seis medidas a 0 o vacías.

    ⚠️ v685 · Una matriz SIN RELLENAR —la que deja «Duplicate for the next lift», o un Survey nuevo— se calculaba igual:
    el chip decía «Matrix: 12 levels» en verde, salía el correo interno y se pagaban las dos interpretaciones de un
    resultado sin una sola medida (visto cerrando el ciclo 4). Un nivel con las seis a 0 no se midió: ninguna pared toca
    la línea del riel."""
    out = []
    for i, fila in enumerate(filas or [], start=1):
        _vals = []
        for c in cols:
            try:
                _v = float(fila.get(c) if isinstance(fila, dict) else fila[c])
            except (TypeError, ValueError, KeyError, IndexError):
                _v = 0.0
            _vals.append(0.0 if _v != _v else _v)          # NaN (celda vacía) = sin medir
        if all(abs(_v) < 1e-9 for _v in _vals):
            out.append(i)
    return out


# Ninguna pared está sobre la línea del riel (WR, WL) ni el riel contra la pared frontal (FR, FL): a 0 es una medida
# que falta. OR/OL sí pueden ser 0 (la apertura enrasada).
SIN_CERO = ("WR", "WL", "FR", "FL")


def celdas_a_cero(filas, cols) -> list:
    """[(nivel, [columnas])] de los niveles medidos A MEDIAS: alguna de WR, WL, FR o FL a 0 (o vacía) en un nivel que no
    está entero sin medir (de esos se ocupa `niveles_sin_medir`).

    ⚠️ v685 · Lo destapó romper_v685: con dos niveles a 0 y el resto medido, el optimizador tardó 13,8 s y dio 18.755
    «soluciones óptimas», y el informe de gestión no terminaba (el guardián pasó de los 5 min de su tope). Basta UNA
    medida olvidada: el desfase que «corrige» ese 0 es de cientos de mm."""
    _sin = set(niveles_sin_medir(filas, cols))
    out = []
    for i, fila in enumerate(filas or [], start=1):
        if i in _sin:
            continue
        _c0 = []
        for c in cols:
            if c not in SIN_CERO:
                # ⚠️ v775 · SUR-03: OR y OL sí pueden ser 0, pero no estar VACÍAS (NaN): «NaN > límite» es falso y ese corte
                # desaparecía sin aviso (29 mm en una prueba)
                _x = fila.get(c) if isinstance(fila, dict) else fila[c]
                try:
                    _vacia = _x is None or float(_x) != float(_x)
                except (TypeError, ValueError):
                    _vacia = True
                if _vacia:
                    _c0.append(c)
                continue
            try:
                _v = float(fila.get(c) if isinstance(fila, dict) else fila[c])
            except (TypeError, ValueError, KeyError, IndexError):
                _v = 0.0
            if _v != _v or abs(_v) < 1e-9:
                _c0.append(c)
        if _c0:
            out.append((i, _c0))
    return out


RAREZA_MM = 150.0


def medidas_raras(filas, cols) -> list:
    """`[(nivel, columna, valor, mediana)]` de las medidas que se apartan más de `RAREZA_MM` de la mediana de su columna (v775 ·
    SUR-16): una errata («81.5» por «815») daba 3.690 «soluciones óptimas» y un informe de miles de tablas, sin un aviso."""
    from statistics import median
    out = []
    for c in cols:
        vs = []
        for i, f in enumerate(filas or [], start=1):
            try:
                v = float(f.get(c) if isinstance(f, dict) else f[c])
            except (TypeError, ValueError, KeyError, IndexError):
                continue
            if v == v:
                vs.append((i, v))
        if len(vs) < 3:
            continue
        m = median(v for _i, v in vs)
        out += [(i, c, v, m) for i, v in vs if abs(v - m) > RAREZA_MM]
    return sorted(out)


def aviso_raras(df, cols) -> list:
    """Lo de `medidas_raras`, dicho (no impide calcular)."""
    from core.i18n import t
    try:
        r = medidas_raras(df.to_dict("records") if hasattr(df, "to_dict") else list(df or []), cols)
    except Exception:
        return []
    if not r:
        return []
    return [t("Check these measurements, they are far from the rest of their column: {l}.",
              l=" · ".join("%s %d = %g (%s %g)" % (c, i, v, t("the others, about"), m) for i, c, v, m in r[:6]))]


def _tramos(nums) -> str:
    """[1, 2, 3, 5, 7, 8] → «1–3, 5, 7–8»."""
    _t, _ini, _ant = [], None, None
    for n in list(nums) + [None]:
        if _ini is None:
            _ini = _ant = n
        elif n is not None and n == _ant + 1:
            _ant = n
        else:
            _t.append(str(_ini) if _ini == _ant else "%d–%d" % (_ini, _ant))
            _ini = _ant = n
    return ", ".join(_t)


def aviso_matriz(df, cols) -> list:
    """El aviso de los niveles sin medir (o nada), en la forma de `validate_inputs`: el Survey lo suma a los de los
    parámetros, ANTES de calcular (y de mandar el correo o pagar las interpretaciones)."""
    from core.i18n import t
    try:
        _filas = df.to_dict("records") if hasattr(df, "to_dict") else list(df or [])
    except Exception:
        return []
    _sin = niveles_sin_medir(_filas, cols)
    out = []
    if len(_sin) == 1:
        out.append(t("Level {n} has no measurements yet (its six values are 0): enter them before calculating.", n=_sin[0]))
    elif _sin:
        out.append(t("{k} levels have no measurements yet ({lista}): enter them before calculating.",
                     k=len(_sin), lista=_tramos(_sin)))
    _med = celdas_a_cero(_filas, cols)
    if len(_med) == 1:
        _n, _cs = _med[0]
        out.append(t("Level {n}: {cols} empty or at 0 — enter it before calculating (only OR and OL can be 0).",
                     n=_n, cols=", ".join(_cs)))
    elif _med:
        out.append(t("Measurements empty or at 0 ({lista}): enter them before calculating (only OR and OL can be 0).",
                     lista=" · ".join("%d: %s" % (n, ", ".join(cs)) for n, cs in _med)))
    return out


def calculate_limits(p: dict) -> dict:
    """
    Calcula todos los límites y valores derivados.
    p = diccionario con todos los parámetros del proyecto.
    """
    c = {}

    c["LIMIT_WR"] = p["SF2"] + (p["RAIL"] / 2)
    c["LIMIT_FR"] = p["TKSW"] - 150
    c["LIMIT_WL"] = p["SF1"] + (p["RAIL"] / 2)
    c["LIMIT_FL"] = p["TKSW"] - 150

    # ── LIMIT OR / LIMIT OL — basados en geometría de cabina ────────
    # Base común = (BKS/2) + (RAIL/2) - (BT/2) - FRAME
    # Lado offset L → LIMIT OR = base + OFFSET_CABIN  /  LIMIT OL = base - OFFSET_CABIN
    # Lado offset R → LIMIT OR = base - OFFSET_CABIN  /  LIMIT OL = base + OFFSET_CABIN
    _base_or_ol = (p["BKS"] / 2) + (p["RAIL"] / 2) - (p["BT"] / 2) - p["FRAME"]
    if p.get("OFFSET_SIDE", "R") == "L":
        c["LIMIT_OR"] = _base_or_ol + p["OFFSET_CABIN"]
        c["LIMIT_OL"] = _base_or_ol - p["OFFSET_CABIN"]
    else:  # R
        c["LIMIT_OR"] = _base_or_ol - p["OFFSET_CABIN"]
        c["LIMIT_OL"] = _base_or_ol + p["OFFSET_CABIN"]

    # ── LIMIT OB y LIMIT ZB ──────────────────────────────────────
    # OB está del lado del Omega.
    # Z siempre está del lado OPUESTO al Omega.
    # LIMIT ZB depende del lado donde está el Z:
    #   Z del lado R (Omega=L) → LIMIT ZB = SF2 × 0.3
    #   Z del lado L (Omega=R) → LIMIT ZB = SF1 × 0.3
    limit_ob_raw = (p["SG"] - (p["TG"] / 2)) * 0.3

    if p["OMEGA_SIDE"] == "R":
        # Omega en R  →  Z en L  →  LIMIT ZB usa SF1
        limit_zb_raw     = p["SF1"] * 0.3
        c["LIMIT_OB"]    = c["LIMIT_OR"]   # Omega lado R
        c["LIMIT_ZB"]    = c["LIMIT_OL"]   # Z lado L
        c["LIMIT_R"]     = limit_ob_raw
        c["LIMIT_L"]     = limit_zb_raw
        c["Z_SIDE"]      = "L"
    else:
        # Omega en L  →  Z en R  →  LIMIT ZB usa SF2
        limit_zb_raw     = p["SF2"] * 0.3
        c["LIMIT_OB"]    = c["LIMIT_OL"]   # Omega lado L
        c["LIMIT_ZB"]    = c["LIMIT_OR"]   # Z lado R
        c["LIMIT_R"]     = limit_zb_raw
        c["LIMIT_L"]     = limit_ob_raw
        c["Z_SIDE"]      = "R"

    c["LIMIT_OB_RAW"] = limit_ob_raw
    c["LIMIT_ZB_RAW"] = limit_zb_raw

    # ── Offsets ──────────────────────────────────────────────────
    c["Offset_FR"] = c["LIMIT_FR"] - p["FRT"]
    c["Offset_FL"] = c["LIMIT_FL"] - p["FLT"]
    c["Offset_WR"] = c["LIMIT_WR"] - p["WRT"] + ((p["BSR"] - p["BS"]) / 2)
    c["Offset_WL"] = c["LIMIT_WL"] - p["WLT"] + ((p["BSR"] - p["BS"]) / 2)
    # OR y OL reciben el mismo offset lateral que WR y WL
    c["Offset_OR"] = c["Offset_WR"]
    c["Offset_OL"] = c["Offset_WL"]

    # ── Restricción FB hacia atrás ────────────────────────────────
    # BC_CALC = espacio libre detrás de la cabina (fondo del hueco)
    #   TS      = profundidad total del hueco
    #   TKSW    = pared frontal → eje de rieles
    #   TK/2    = eje de rieles → fondo de cabina
    #   25      = holgura mínima de seguridad
    c["BC_CALC"]    = p["TS"] - p["TKSW"] - (p["TK"] / 2) - 25
    # DIF_TSW_FS: cuánto supera FS al valor de plano TSW
    dif_tsw_fs      = p.get("FS", 0.0) - p.get("TSW", 0.0)
    c["DIF_TSW_FS"] = dif_tsw_fs
    # Máximo desplazamiento FB hacia atrás permitido.
    # Si DIF_TSW_FS > BC_CALC, la cabina ya consumió todo el espacio trasero
    # disponible (FS está más adelante de lo que cabe), → no se puede mover más atrás.
    if dif_tsw_fs > c["BC_CALC"] or c["BC_CALC"] <= 0:
        c["FB_MAX_BACK"] = 0.0
    else:
        c["FB_MAX_BACK"] = float(c["BC_CALC"])

    # ── Dimensiones de cabina ────────────────────────────────────
    c["CS"]   = p["TK"] + p["TKA"]
    c["TL"]   = c["CS"] + p["TKS"] + p["TSW"]
    c["TLBC"] = c["TL"] + c["BC_CALC"]

    return c


def apply_offsets(survey: list, offsets: dict) -> list:
    """
    Ajusta la matriz SURVEY aplicando los offsets.
    WR → Offset_WR (suma)         OR → Offset_OR  (resta)
    FR → Offset_FR (suma)         FL → Offset_FL  (suma)
    WL → Offset_WL (suma)         OL → Offset_OL  (resta)
    """
    return [{
        "WR": row["WR"] + offsets["Offset_WR"],
        "FR": row["FR"] + offsets["Offset_FR"],
        "OR": row["OR"] - offsets["Offset_OR"],
        "WL": row["WL"] + offsets["Offset_WL"],
        "FL": row["FL"] + offsets["Offset_FL"],
        "OL": row["OL"] - offsets["Offset_OL"],
    } for row in survey]


def analyze_matrix(survey: list, limits: dict, wall_limiting: bool = True, params: dict = None) -> dict:
    """
    Analiza la matriz ajustada contra los límites.
    Retorna off-counts, mínimos, máximos y diferencias por columna.

    Convención de signos:
      WR, FR, WL, FL → DIF = LIMIT − MIN  (positivo = bajo límite = requiere corrección)
      OR, OL         → DIF = MAX − LIMIT  (positivo = supera límite = requiere corte)

    MAX_OFF_RL define el rango de barrido del optimizador. Incluye:
      - DIF_WR y DIF_WL siempre
      - DIF_OR y DIF_OL solo cuando wall_limiting=True (porque solo en Caso 1
        cuentan como violación; en Caso 2 son informativos)
      - ⚠️ v775 · SUR-08: y, con el controlador en el marco (`params`), lo que hace falta desplazar para que la última parada entre
        en su límite reducido (−70). El optimizador lo cuenta como fuera en los dos casos, y el radio no lo sabía: con lo demás
        en su sitio ni se probaba, y el informe mandaba cortar 8 mm cuando bastaba desplazar 8.
    """
    from core import limites as LM
    cols    = ["WR", "FR", "OR", "WL", "FL", "OL"]
    lim_map = {
        "WR": limits["LIMIT_WR"],
        "FR": limits["LIMIT_FR"],
        "OR": limits["LIMIT_OR"],
        "WL": limits["LIMIT_WL"],
        "FL": limits["LIMIT_FL"],
        "OL": limits["LIMIT_OL"],
    }

    result = {}
    for col in cols:
        values  = [row[col] for row in survey]
        lim     = lim_map[col]
        min_val = min(values)
        max_val = max(values)
        result[f"MIN_{col}"] = min_val
        result[f"MAX_{col}"] = max_val
        if col in ("OR", "OL"):
            # OR/OL: fuera de límite = v > lim (supera límite → requiere corte)
            # DIF = MAX − LIMIT: positivo = el máximo supera el límite
            result[f"{col}_OFF_COUNT"] = len(LM.resumen_columna(values, col, lim, params)["pisos"])
            result[f"DIF_{col}"]       = max_val - lim
        else:
            # WR, FR, WL, FL: fuera de límite = v < lim (bajo el mínimo requerido)
            # DIF = LIMIT − MIN: positivo = el peor valor está bajo el límite
            result[f"{col}_OFF_COUNT"] = sum(1 for v in values if LM.fuera(v, lim, col))
            result[f"DIF_{col}"]       = lim - min_val

    # ── MAX_OFF_RL: rango del barrido lateral ────────────────────
    # En Caso 1 (wall_limiting=True): OR/OL cuentan como OFF → DIF_OR/OL aportan
    # En Caso 2 (wall_limiting=False): OR/OL no cuentan → solo WR/WL definen el rango
    base_rl = [result["DIF_WR"], result["DIF_WL"]]
    if wall_limiting:
        base_rl += [max(0.0, result["DIF_OR"]), max(0.0, result["DIF_OL"])]
    # lo del controlador, con su signo (RL > 0 baja OR; RL < 0 baja OL), para probar también ese valor justo
    result["DIF_CTRL_RL"] = 0.0
    for _c, _s in (("OR", 1.0), ("OL", -1.0)):
        if survey and LM.con_controlador(_c, len(survey) - 1, len(survey), params):
            _pasa = survey[-1][_c] - LM.efectivo(lim_map[_c], _c, len(survey) - 1, len(survey), params)
            if _pasa > LM.EPS:
                result["DIF_CTRL_RL"] = _s * _pasa
                base_rl.append(_pasa)
    result["MAX_OFF_RL"] = max(base_rl)
    result["MAX_OFF_FB"] = max(result["DIF_FR"], result["DIF_FL"])

    return result
