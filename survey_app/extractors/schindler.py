"""
Extractor de parámetros para planos Schindler (CAD PDF).

Casos especiales manejados:
  1. Números pegados después:    BS=19981272     → BS=1998
  2. Números pegados antes:      110TKSW=965     → TKSW=965
  3. Parámetros pegados:         TKSW=965TS=1750 → ambos separados
  4. Sin '=' valor en línea sig: BKF2\n936       → BKF2=936
  5. Valor ANTES del label:      170BKF2 30BKF1  → BKF2=170, BKF1=30
  6. Elementos PDF separados:    SF1=51 | 1175   → SF1=51  (visitor_text separa por posición XY)
"""
from pypdf import PdfReader
import logging
import hashlib
import re

logger = logging.getLogger(__name__)

# ── Parámetros a buscar (de mayor a menor longitud) ──────────────
PARAMS = sorted([
    "TKSW", "BKS", "TKA", "TKS", "TSW", "BGS", "BKF1", "BKF2",
    "BS", "BT", "BK", "TK", "TS", "SF1", "SF2", "SG", "TG",
], key=len, reverse=True)
PARAMS = list(dict.fromkeys(PARAMS))

# ── Rangos válidos (mm) ──────────────────────────────────────────
VALID_RANGES = {
    "BS":   (500,  5000),
    "BT":   (200,  3000),       # v775 · un montacargas: 2100, 2200 y 2400 en tres planos, que salían 210, 220 y 240
    "BK":   (500,  3000),
    "BKS":  (500,  3000),
    "TK":   (500,  3000),
    "TKA":  (50,   500),
    "TKS":  (5,    150),   # umbral cabina → umbral rellano: típico 20-80 mm
    "TSW":  (50,   500),
    "TKSW": (500,  3000),
    "TS":   (500,  5000),
    "SF1":  (20,   800),
    "SF2":  (20,   800),
    "SG":   (20,   800),
    "TG":   (50,   500),
    "BGS":  (500,  3000),
    "BKF1": (20,   1200),
    "BKF2": (20,   1200),
}

# v753 · Las descripciones de las siglas (eran `PARAM_DESCRIPTIONS`, en español en una pantalla inglesa y con BT
# «ancho del contrapeso») viven SOLO en `core/glosario.py`: el (?) del Survey, el de las otras 4 herramientas, el
# asistente y el PDF leen de allí.


def _in_range(param: str, value: float) -> bool:
    lo, hi = VALID_RANGES.get(param, (0, 99999))
    return lo <= value <= hi


# ── Extracción posicional con visitor_text ───────────────────────
_CHAR_W  = 8.0   # ancho estimado por carácter (pts) — conservador
_GAP_TH  = 50.0  # gap horizontal mínimo (pts) para insertar espacio separador
_Y_TOL   = 20.0  # tolerancia vertical (pts) para agrupar en misma línea


def _page_text_positional(page) -> str:
    """
    Extrae el texto de una página usando visitor_text para obtener
    posiciones XY de cada elemento.

    Agrupa elementos por línea (misma Y ± _Y_TOL) y dentro de cada línea
    inserta un espacio entre elementos cuyo gap horizontal supera _GAP_TH.
    Esto evita que anotaciones CAD distantes se concatenen con los valores
    de los parámetros (ej. SF1=51 + 1175 → "SF1=51 1175" en lugar de
    "SF1=511175").

    Si el visitor falla, cae silenciosamente a extract_text() convencional.
    """
    elements: list[tuple[float, float, str]] = []   # (y, x, text)

    def _visitor(text, cm, tm, fontdict, fontSize):
        if not text:
            return
        t = text.replace('\n', '').replace('\r', '')
        if not t:
            return
        x = float(tm[4])
        y = float(tm[5])
        elements.append((y, x, t))

    try:
        page.extract_text(visitor_text=_visitor)
    except Exception:
        return page.extract_text() or ""

    if not elements:
        return page.extract_text() or ""

    return _agrupar_posicional(elements)


def _agrupar_posicional(elements: list) -> str:
    """v751 · La agrupación de `_page_text_positional`, aparte para que la use también `_page_texts_una_pasada`.
    `elements` = [(y, x, texto)] tal como los recoge el visitor. MISMO código que antes (solo se movió)."""
    # Ordenar: Y descendente (arriba primero), X ascendente (izquierda primero)
    elements.sort(key=lambda e: (-round(e[0] / _Y_TOL) * _Y_TOL, e[1]))

    # Agrupar por Y (tolerancia _Y_TOL)
    lines: list[list[tuple[float, str]]] = []   # cada línea: [(x, text), ...]
    cur_y: float | None = None
    cur_line: list[tuple[float, str]] = []

    for y, x, txt in elements:
        if cur_y is None or abs(y - cur_y) > _Y_TOL:
            if cur_line:
                lines.append(cur_line)
            cur_line = [(x, txt)]
            cur_y = y
        else:
            cur_line.append((x, txt))
    if cur_line:
        lines.append(cur_line)

    # Construir texto: elementos de la misma línea se unen;
    # si el gap entre el final estimado de uno y el inicio del siguiente
    # supera _GAP_TH, se inserta un espacio.
    result_lines: list[str] = []
    for line in lines:
        line.sort(key=lambda e: e[0])   # de izquierda a derecha
        out = ""
        prev_x_end: float | None = None
        prev_len = 0
        for x, txt in line:
            if prev_x_end is not None:
                gap = x - prev_x_end
                # ⚠️ v775 · SUR-02: dos NÚMEROS seguidos no se pegan, estén a la distancia que estén («SF1=51» y una cota «1175»
                # a 40 pt salía SF1 = 511). Medido en 21 planos reales (12.842 parejas): cada número viene escrito de una vez,
                # nunca en trozos. Solo si van de UNA en una cifra (un PDF letra a letra) decide la distancia, como antes.
                if gap > _GAP_TH or (out[-1:].isdigit() and txt[:1].isdigit() and max(len(txt), prev_len) > 1):
                    out += " "
            out += txt
            prev_len = len(txt)
            prev_x_end = x + len(txt) * _CHAR_W
        if out.strip():
            result_lines.append(out)

    return "\n".join(result_lines)


def _page_texts_una_pasada(page) -> tuple:
    """v751 · D5 del tracker: `(texto_posicional, texto_plano)` de una página con UNA sola lectura de su contenido.

    Hasta v750 `page_texts` leía cada página DOS veces: `_page_text_positional` (extract_text con el visitor) y
    `extract_text()` para el texto plano. Pero la llamada con el visitor YA devuelve el texto plano: se aprovecha.
    ⚠️ Decidido por el usuario (14/12): «no quiero perder calidad, la lectura total y correcta de los planos es
    fundamental». Por eso esta función reproduce EXACTAMENTE lo de antes, también cuando falla (la misma caída a
    `extract_text()`), y antes de usarla se comparó carácter por carácter con las dos pasadas en los 451 PDF de
    planos reales de la oficina (`guardianes/sueltos/corpus_una_pasada.py`)."""
    elements: list = []

    def _visitor(text, cm, tm, fontdict, fontSize):
        if not text:
            return
        tt = text.replace('\n', '').replace('\r', '')
        if not tt:
            return
        elements.append((float(tm[5]), float(tm[4]), tt))

    try:
        plano = page.extract_text(visitor_text=_visitor) or ""
    except Exception:
        # Igual que antes: las dos pasadas caían a `extract_text()` (y a "" si también fallaba)
        try:
            plano = page.extract_text() or ""
        except Exception:
            plano = ""
        return plano, plano
    if not elements:
        return plano, plano
    return _agrupar_posicional(elements), plano


# v775 · SUR-14: estas siglas son también las de una norma o una nota («REBAR TO BS 4449», «STAGE TS 1200»): solo con su «=»
# (o el valor pegado delante). En los 43 planos completos de la oficina, siempre van con él.
_CON_IGUAL = ("BS", "BT", "BK", "TK", "TS", "SG", "TG")
_PP = '|'.join(re.escape(p) for p in PARAMS)
# «BS=2225», «110TKSW=965»; no la de otra sigla («HSG=1308») ni el total de un hueco doble («TOTAL BS=4600»)
_CON_VALOR = re.compile(r'(?<![A-Za-z])(' + _PP + r')\s*=\s*(\d+(?:\.\d+)?)')


def _recorta(param, crudo):
    """El valor de un número con otro pegado detrás («BS=19981272» → 1998): sus 4, 3 o 2 primeras cifras, lo primero que quepa."""
    for n in (4, 3, 2):
        if len(crudo) > n and crudo[:n].isdigit() and _in_range(param, float(crudo[:n])):
            return float(crudo[:n])
    return None


def _con_igual(textos) -> dict:
    """{sigla: [números escritos detrás de su «=», en orden]} de TODO el plano (v775)."""
    out = {}
    for tx in textos:
        tx = re.sub(r'\bTOTAL\s+BS\s*=', 'TOTAL =', tx.replace('\r\n', '\n').replace('\r', '\n'))
        for k, v in _CON_VALOR.findall(tx):
            out.setdefault(k, []).append(v)
    return out


def _cabinas(textos) -> list:
    """`[{SF1, SF2[, BKS]}]`, una por ascensor de izquierda a derecha, si el corte del plano tiene DOS O MÁS y no son iguales (v775
    · SUR-13); si no, []. «SF1=266 62 BKS=1490 62 SF2=345 SF1=345 62 BKS=1490 62 SF2=266»: el hueco doble con las cabinas en
    espejo (5 de los 43 planos completos de la oficina). Se daban las del primero, con «All 17 dimensions read»."""
    for tx in textos:
        for ln in tx.split('\n'):
            v = [(k, float(x)) for k, x in _CON_VALOR.findall(ln) if k in ("SF1", "SF2", "BKS") and _in_range(k, float(x))]
            s1, s2, b = ([x for k, x in v if k == q] for q in ("SF1", "SF2", "BKS"))
            if len(s1) >= 2 and len(s1) == len(s2):
                c = [{"SF1": x, "SF2": y, **({"BKS": b[i]} if len(b) == len(s1) else {})} for i, (x, y) in enumerate(zip(s1, s2))]
                return c if any(x != c[0] for x in c) else []
    return []


def leer_detalle(paginas) -> dict:
    """Lo leído de `[(posicional, plano)]`, y cómo de seguro es (v775): `{valores, dudosas, distintas, cabinas}`.

    ⚠️ SUR-02: a una cota se le pegaba el número de al lado o el de la línea siguiente (SF2 = 60 → 601: en 1 de los 43 planos
    completos de la oficina, dicho «leído» con su ✓). La misma cota sale varias veces en el plano, por el texto posicional y por
    el plano: si un número EMPIEZA por otro que también está («601» y «60»), el corto es el bueno, porque pegar solo añade cifras.
    - `dudosas` {sigla: número tal como está escrito}: salió de recortar uno que no cabe, sin otra lectura que lo confirme.
    - `distintas` {sigla: [valores]}: el plano la escribe con valores distintos (otro ascensor, otra entrada)."""
    textos = [t for par in paginas for t in par if t]
    valores, dudosas, distintas = {p: None for p in PARAMS}, {}, {}
    for k, crudos in _con_igual(textos).items():
        unicos = list(dict.fromkeys(crudos))
        limpios = [x for x in unicos if not any(x != y and x.startswith(y) and "." not in x[len(y):][:1] and _in_range(k, float(y))
                                                for y in unicos)]
        bien = [x for x in limpios if _in_range(k, float(x))]
        if bien:
            valores[k] = float(bien[0])
            if len(bien) > 1:
                distintas[k] = [float(x) for x in bien]
        elif limpios:
            v = _recorta(k, limpios[0])
            if v is not None:
                valores[k] = v
                dudosas[k] = limpios[0]
    # lo que no va con «=»: página a página, como siempre
    for pos, plano in paginas:
        for tx in (pos, plano):
            if tx and any(v is None for v in valores.values()):
                _extract_from_text(tx, valores)
    return {"valores": valores, "dudosas": dudosas, "distintas": distintas, "cabinas": _cabinas(textos)}


def leer_textos(paginas) -> dict:
    return leer_detalle(paginas)["valores"]


def extract_detalle(pdf_file) -> dict:
    """`leer_detalle` de un PDF (vacío si no se puede leer)."""
    try:
        return leer_detalle(page_texts(pdf_file))
    except Exception as e:
        logger.warning("Schindler extractor: %s", e)
        return {"valores": {p: None for p in PARAMS}, "dudosas": {}, "distintas": {}, "cabinas": []}


def _extract_from_text(text: str, found: dict) -> None:
    """Extrae parámetros del texto y actualiza `found` in-place."""

    # ── Paso 1: Normalizar saltos de línea ─────────────────────────
    # CRLF (Windows) y CR sueltos → LF. ⚠️ v775 · SUR-02: aquí se unían «dígito, salto, dígito» («por seguridad»), y eso pegaba a
    # una cota el número de la línea siguiente (SF1=51 y debajo «8 x M12» → 518)
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    normalized = re.sub(r'  +', ' ', text)

    # ── Paso 2: Separar parámetros pegados ─────────────────────────
    param_pattern = '|'.join(re.escape(p) for p in PARAMS)
    # TKSW=965TS=1750 → TKSW=965 TS=1750
    normalized = re.sub(rf'(\d)({param_pattern})=', r'\1 \2=', normalized)
    # SG= 86SF1=179  → SG= 86 SF1=179
    normalized = re.sub(rf'(\d)(\s*)({param_pattern})\s*=', r'\1 \3=', normalized)

    # ── Paso 3: Regex PARAM=VALUE (texto normalizado) ──────────────
    pattern = re.compile(r'\b(' + param_pattern + r')\s*=\s*(\d+(?:\.\d+)?)')
    for m in pattern.finditer(normalized):
        k = m.group(1)
        if found.get(k) is not None:
            continue
        v = float(m.group(2))
        if _in_range(k, v):
            found[k] = v
        else:
            # Truncar para casos como BS=19981272 → 1998
            raw = m.group(2)
            for length in (4, 3, 2):
                if len(raw) > length:
                    candidate = float(raw[:length])
                    if _in_range(k, candidate):
                        found[k] = candidate
                        break

    # ── Paso 4: Búsqueda por líneas (texto original sin join) ──────
    # Cubre formatos que no siguen "PARAM=VALUE":
    #   A) Misma línea sin '=':     "BKF1 200"
    #   B/C) Label solo:            "BKF2\n936" o "170\nBKF2"
    #   D) Valor antes del label:   "170BKF2  30BKF1"  ← Schindler CAD
    lines = text.split('\n')
    for param in PARAMS:
        if found.get(param) is not None:
            continue
        for i, line in enumerate(lines):
            stripped = line.strip()

            # A) Valor DESPUÉS del label (con o sin '=')
            m = re.search(rf'\b{re.escape(param)}\s*{"=" if param in _CON_IGUAL else "=?"}\s*(\d+)', stripped)
            if m:
                v = float(m.group(1))
                if _in_range(param, v):
                    found[param] = v
                    break

            # D) Valor ANTES del label (sin '='): "170BKF2"
            # El \b final asegura que el label no está pegado a otra letra
            m = re.search(rf'(?<!\w)(\d+){"" if param in _CON_IGUAL else chr(92) + "s*"}{re.escape(param)}\b', stripped)
            if m:
                v = float(m.group(1))
                if _in_range(param, v):
                    found[param] = v
                    break

            # B/C) Label solo en su propia línea → número antes o después
            if stripped == param:
                candidates: list[float] = []
                if i > 0:
                    m2 = re.search(r'(\d+)\s*$', lines[i - 1].strip())
                    if m2:
                        v = float(m2.group(1))
                        if _in_range(param, v):
                            candidates.append(v)
                if i < len(lines) - 1:
                    m2 = re.fullmatch(r'\s*(\d+)\s*', lines[i + 1])
                    if m2:
                        v = float(m2.group(1))
                        if _in_range(param, v):
                            candidates.append(v)
                if candidates:
                    found[param] = max(candidates)
                    break


# ── Lectura de texto compartida (v136) ────────────────────────────────
# Los 6 extractores necesitan el MISMO texto del plano. Antes cada uno abria su
# propio PdfReader y reextraia todas las paginas: el plano completo costaba
# ~230 s. Aqui se lee una vez y se cachea por contenido del archivo.
_TEXTS_CACHE: dict = {}
_TEXTS_MAX = 4          # planos en memoria (el texto pesa poco; el PDF no se guarda)


def _pdf_key(pdf_file):
    """Huella del PDF por contenido. None si no se puede calcular."""
    try:
        if hasattr(pdf_file, "seek"):
            pdf_file.seek(0)
        data = pdf_file.read()
        if hasattr(pdf_file, "seek"):
            pdf_file.seek(0)
        return hashlib.md5(data).hexdigest() if data else None
    except Exception:
        return None


def page_texts(pdf_file) -> list:
    """[(texto_posicional, texto_plano)] por pagina. Cacheado por contenido.

    El texto plano se calcula aqui tambien porque varios extractores lo usan
    como segunda fuente, y era otra pasada completa sobre el PDF.
    """
    key = _pdf_key(pdf_file)
    if key and key in _TEXTS_CACHE:
        return _TEXTS_CACHE[key]
    out = []
    try:
        if hasattr(pdf_file, "seek"):
            pdf_file.seek(0)
        for page in PdfReader(pdf_file).pages:
            # ⚠️ v751 · D5 del tracker: UNA lectura por página (eran dos: la posicional y `extract_text()`), la mitad
            # de tiempo (×1,92). Antes de usarla, las 6393 páginas de los 451 planos de la oficina salieron carácter
            # por carácter IGUALES (`guardianes/sueltos/corpus_una_pasada.py`, 14/12/2026): lo leído no cambia.
            try:
                out.append(_page_texts_una_pasada(page))
                continue
            except Exception:
                pass
            # si la pasada única fallara entera (no pasó en ninguna de las 6393), las dos de antes, tal cual
            try:
                pos = _page_text_positional(page)
            except Exception:
                pos = ""
            try:
                plano = page.extract_text() or ""
            except Exception:
                plano = ""
            out.append((pos, plano))
    except Exception as e:
        logger.warning("page_texts: %s", e)
        return out
    if key:
        if len(_TEXTS_CACHE) >= _TEXTS_MAX:
            _TEXTS_CACHE.pop(next(iter(_TEXTS_CACHE)), None)
        _TEXTS_CACHE[key] = out
    return out


def extract_from_pdf(pdf_file) -> dict:
    """
    Extrae parámetros del PDF Schindler.  Estrategia de dos pasadas:

    Pasada 1 — visitor_text (texto posicional):
      Reconstruye el texto respetando posiciones XY. Evita que anotaciones
      CAD distantes se concatenen con valores de parámetros
      (ej. SF1=51 + anotación 1175 → "SF1=51 1175" en lugar de "SF1=511175").

    Pasada 2 — extract_text() convencional (fallback para None restantes):
      Algunos valores (BKF1, BKF2) aparecen como cotas ANTES del label en
      el plano ("170BKF2") en una línea que extract_text() reconstruye
      correctamente pero que el visitor separa por posición.  Como `found`
      no sobreescribe valores ya hallados, SF1/TKS encontrados en la pasada 1
      no se ven afectados por las concatenaciones del texto plano.
    """
    return extract_detalle(pdf_file)["valores"]


# Número de paradas: "NUMBER OF STOPS 6" (el número va justo después del rótulo)
_NS_RE = re.compile(r"NUMBER\s+OF\s+STOPS\s+(\d{1,2})\b")


def extract_number_of_stops(pdf_file):
    """Número de paradas (NUMBER OF STOPS) leído del plano, o None."""
    try:
        for pos, plano in page_texts(pdf_file):
            for src in (pos, plano):
                m = _NS_RE.search(src.upper())
                if m:
                    return int(m.group(1))
    except Exception as e:
        logger.warning("extract_number_of_stops: %s", e)
    return None


# Modelo / línea de producto Schindler (p.ej. "ES1_R2"), del cajetín del plano.
# ⚠️ El valor de la fila "PRODUCT CLUSTER" de la tabla MAIN DATA sale pegado a notas en
# la extracción del CAD (no fiable); "PRODUCT LINE:" sí aparece limpio en cada página.
_PLINE_RE = re.compile(r"PRODUCT\s*LINE\s*[:\-]?\s*([A-Z0-9][A-Z0-9_\-/\.]{1,24})")


def extract_product_line(pdf_file) -> str:
    """Línea de producto / modelo Schindler (ej. 'ES1_R2') del cajetín del plano, o None.

    Se lee de la extracción POSICIONAL (donde el valor va junto al label). Se exige que
    el valor tenga un dígito o '_' para no confundirlo con el label 'PRODUCT LINE: REV…'
    del recuadro de título."""
    try:
        for pos, _plano in page_texts(pdf_file):
            m = _PLINE_RE.search(pos.upper())
            if m:
                val = m.group(1).strip(" .:-")
                if val and re.search(r"[0-9_]", val):
                    return val
    except Exception as e:
        logger.warning("extract_product_line: %s", e)
    return None


# Código de riel tipo T75-3/B (con tolerancia a espacios que mete el CAD)
_RAIL_CODE = re.compile(r"T\s?\d{2,3}\s?-?\s?\d?\s?/?\s?[A-Z]", re.IGNORECASE)


def extract_car_guide_rail(pdf_file) -> str:
    """Devuelve el código del riel de CABINA (ej. 'T75-3/B') leído del plano, o None.

    El código está en la MISMA fila que la etiqueta 'CAR GUIDE RAIL' (extracción
    posicional). Se excluye la fila de 'COUNTERWEIGHT GUIDE RAIL'.
    """
    try:
        for pos, _plano in page_texts(pdf_file):
            for line in pos.split("\n"):
                U = line.upper()
                if "CAR GUIDE RAIL" in U and "COUNTERWEIGHT" not in U:
                    after = U.split("CAR GUIDE RAIL", 1)[1]
                    m = _RAIL_CODE.search(after)
                    if m:
                        return m.group(0).replace(" ", "")
    except Exception as e:
        logger.warning("extract_car_guide_rail: %s", e)
    return None


_HQ_RE  = re.compile(r"\bHQ\s*=\s*(\d+(?:\.\d+)?)")
# valor con tolerancia tipo "85 -20/0" → nominal 85
# ⚠️ v762 · A11 (Codex AR05/AR06/ARL02): el nominal con decimales y el menos tipográfico. «435.5 -5/0» daba HKP 5 (el
# 5 de detrás del punto) y «70 −5/0» daba 2 (del «−20/0» del HGP): el corte salía de una cota que el plano no dice.
# El nominal no empieza a mitad de un número, y lo separa de la tolerancia un signo o un espacio («72 / 72» no casa).
_VAL_TOL = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)(?:\s*[-+\u2212\u2013]\s*|\s+)\d+(?:\.\d+)?\s*/\s*[-+\u2212\u2013]?\s*\d*(?:\.\d+)?")


# ── v738 · Belting caso II: HSG, HSS2, HP, la tolerancia del HGP y el HQ en metros ──────────────────────────────────
# Medido en 5 planos Schindler del PC (F3 y S2600; el de Chatswood no está): «HSG=1100», «HSG= 2610», «HSS2=167 3251»
# (el 3251 es otra cota), «HQ= 18940»; en la hoja de datos el recorrido va en METROS justo antes de la velocidad
# («18.940  m 1.00 m/s»; en el de Chatswood, según el spec, «101,325 m»): sin «HQ=» (el de Manly), sale de ahí.
_HSG_RE = re.compile(r"\bHSG\s*=\s*(\d+(?:\.\d+)?)")
_HSS2_RE = re.compile(r"\bHSS2\s*=\s*(\d+(?:\.\d+)?)")
_HP_RE = re.compile(r"\bHP\s*=\s*(\d+(?:\.\d+)?)")
_HQ_M_RE = re.compile(r"(?<![\d.,])(\d{1,3}[.,]\d{3})\s*m\s+\d+(?:[.,]\d+)?\s*m/s")
# Un valor con su tolerancia: «85 -20/0», «250 −30/0», «70 -10/+10» → (nominal, menos, más). «72 / 72» (HPH) no casa.
_TOL_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[-−–](\d+(?:\.\d+)?)\s*/\s*\+?(\d+(?:\.\d+)?)")
# Sin tolerancia (un S5500: «HKP/HGP 70 85», la tabla con «85» solo y «HGP=85» suelto): dos números JUSTO detrás
_DOS_NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)(?![\d./])")
_HGP_RE = re.compile(r"\bHGP\s*=\s*(\d+(?:\.\d+)?)")


def hq_de_texto(txt: str):
    """HQ en mm: «HQ= 18940»; si no está, el recorrido en metros de la hoja de datos («18.940  m 1.00 m/s»)."""
    m = _HQ_RE.search(txt or "")
    if m:
        return float(m.group(1))
    m = _HQ_M_RE.search(txt or "")
    if m:
        return round(float(m.group(1).replace(",", ".")) * 1000.0, 1)
    return None


def hgp_de_fila(linea: str):
    """`(HGP, tolerancia de menos)` de la fila «HKP/HGP [mm] 70 -5/0 85 -20/0»: el 2º valor (el 1º es el HKP de la
    cabina); un valor solo, ese. `(None, None)` sin valores (hay planos donde la fila sale vacía: van en el texto plano)."""
    resto = (linea or "").upper().split("HKP/HGP", 1)[-1]
    tol = _TOL_RE.findall(resto)
    if tol:
        nom, menos, _mas = tol[1] if len(tol) >= 2 else tol[0]
        return float(nom), float(menos)
    vals = _VAL_TOL.findall(resto)                    # lo de antes de v738 (sin la tolerancia)
    if vals:
        return float(vals[1] if len(vals) >= 2 else vals[0]), None
    m = _DOS_NUM_RE.match(resto)                      # «70 85»: sin tolerancia en el plano (un S5500)
    if m:
        return float(m.group(2)), None
    return None, None


def hgp_de_tabla(plano: str):
    """`(HGP, tolerancia de menos)` de la tabla de buffers en el texto PLANO: la fila del contrapeso va entre la línea
    «Car buffer» y la de «Counterweight buffer» («85 -20/0 | 72 / 72 | 8 | 167»), con su HGP primero (medido en los 5
    planos: la fila «HKP/HGP» salía vacía en 2). `(None, None)` si la tabla no está."""
    lineas = (plano or "").split("\n")
    i = next((j for j, x in enumerate(lineas) if x.strip().lower() == "car buffer"), None)
    k = next((j for j, x in enumerate(lineas) if x.strip().lower() == "counterweight buffer"), None)
    if i is None or k is None or k <= i:
        return None, None
    for x in lineas[i + 1:k]:
        m = _TOL_RE.search(x)
        if m:
            return float(m.group(1)), float(m.group(2))
    # sin tolerancia (un S5500: «Car buffer | 85 | 72 / 72 | 8 | 390»): la primera línea que sea un número solo
    for x in lineas[i + 1:k]:
        if re.fullmatch(r"\d+(?:\.\d+)?", x.strip()):
            return float(x.strip()), None
    return None, None


def hp_de_tabla(pos: str, plano: str):
    """HP —el buffer del contrapeso del todo extendido— de la tabla de buffers: «HP= …» si lo trae (S5500); si no, la
    columna «(HP) [mm]», que pone el de la cabina y el del contrapeso EN ESE ORDEN: «(HP) [mm] 80  80» en el texto
    posicional (→ el último), o la línea que sigue a los modelos en el plano («80 80», o pegados, «8080» / «575575» →
    la mitad, solo si las dos mitades son iguales: si no, no se sabe dónde parte y va a mano). Medido en 7 planos."""
    m = _HP_RE.search(pos or "") or _HP_RE.search(plano or "")
    if m:
        return float(m.group(1))
    for x in (pos or "").split("\n"):
        # solo los números que van JUSTO detrás («(HP) [mm] 80  80 Fully extended Overall Height HSG=1817»: el 1817 es
        # el HSG de al lado, medido en un S5500); con «[mm]» o sin él («(HP) 80  80», otro S5500)
        m = re.search(r"\(HP\)\s*(?:\[MM\])?((?:\s*\d+(?:\.\d+)?)+)(?![\d.])", x.upper())
        if m:
            return float(m.group(1).split()[-1])
    lineas = [x.strip() for x in (plano or "").split("\n")]
    k = next((j for j, x in enumerate(lineas) if x.lower() == "counterweight buffer"), None)
    if k is None:
        return None
    for j in range(k + 1, min(len(lineas), k + 6)):
        if re.fullmatch(r"\d+(?:\.\d+)?(\s+\d+(?:\.\d+)?)+", lineas[j]):
            return float(lineas[j].split()[-1])
        if re.fullmatch(r"\d+", lineas[j]) and len(lineas[j]) % 2 == 0 and len(lineas[j]) >= 4:
            mitad = len(lineas[j]) // 2
            if lineas[j][:mitad] == lineas[j][mitad:]:
                return float(lineas[j][:mitad])
    return None


def extract_belting(pdf_file) -> dict:
    """Datos para el belting. Devuelve {'HQ', 'HGP', 'HGP_TOL', 'HSG', 'HSS2', 'HP'} (mm o None).
    HQ del texto 'HQ= 14045' (o, sin él, en metros de la hoja de datos). HGP = 2º valor de la fila 'HKP/HGP [mm]' (el 1º
    es HKP), o la fila del contrapeso de la tabla de buffers. v738: lo del caso II (HSG, HSS2, HP y la tolerancia)."""
    out = {"HQ": None, "HGP": None, "HGP_TOL": None, "HSG": None, "HSS2": None, "HP": None}
    try:
        _hq_m = None
        for txt, _plano in page_texts(pdf_file):
            if out["HQ"] is None:
                m = _HQ_RE.search(txt) or _HQ_RE.search(_plano)
                if m:
                    out["HQ"] = float(m.group(1))
                elif _hq_m is None:
                    _hq_m = hq_de_texto(txt) or hq_de_texto(_plano)
            if out["HGP"] is None:
                for line in txt.split("\n"):
                    if "HKP/HGP" in line.upper():
                        out["HGP"], out["HGP_TOL"] = hgp_de_fila(line)
                        break
                if out["HGP"] is None:
                    out["HGP"], out["HGP_TOL"] = hgp_de_tabla(_plano)
                if out["HGP"] is None:                # «HGP=85» suelto en el alzado (un S5500)
                    m = _HGP_RE.search(txt) or _HGP_RE.search(_plano)
                    if m:
                        out["HGP"] = float(m.group(1))
            elif out["HGP_TOL"] is None:
                _h, _t = hgp_de_tabla(_plano)
                if _h == out["HGP"]:
                    out["HGP_TOL"] = _t
            for k, rx in (("HSG", _HSG_RE), ("HSS2", _HSS2_RE)):
                if out[k] is None:
                    m = rx.search(txt) or rx.search(_plano)
                    if m:
                        out[k] = float(m.group(1))
            if out["HP"] is None:
                out["HP"] = hp_de_tabla(txt, _plano)
            if all(v is not None for v in out.values()):
                break
        if out["HQ"] is None:
            out["HQ"] = _hq_m
    except Exception as e:
        logger.warning("extract_belting: %s", e)
    return out


_CW_LADO_RE = re.compile(r"SIDE\s*\(\s*(LEFT|RIGHT)\s*\)")


def extract_counterweight_side(pdf_file) -> dict:
    """v751 · D1 del tracker: el lado del contrapeso, «COUNTERWEIGHT LOCATION (LIFT HANDING) SIDE (LEFT)» → «L».
    Decidido por el usuario (14/12): es el lado OMEGA de la app, y el LEFT del plano es su L.

    Devuelve {'lado': 'L'|'R'|None, 'lados': ['L', 'R']…}. Solo mira las páginas que llevan la etiqueta (en los planos
    de tabla el valor va en otra línea: «… 400 V SIDE (LEFT) 2 5 7 …»). Un plano DUPLEX trae una página por ascensor,
    cada uno con su lado (LEFT en la 1ª y RIGHT en la 2ª): con los dos, `lado` = None (no se elige por la obra).
    Medido en los 451 planos de la oficina antes de usarlo (`guardianes/sueltos/corpus_lado_cw.py`): ningún
    «SIDE (LEFT/RIGHT)» fuera de una página con la etiqueta."""
    lados = []
    try:
        for txt, plano in page_texts(pdf_file):
            todo = (txt + "\n" + plano).upper()
            if "COUNTERWEIGHT LOCATION" not in todo:
                continue
            for v in _CW_LADO_RE.findall(todo):
                lado = "L" if v == "LEFT" else "R"
                if lado not in lados:
                    lados.append(lado)
    except Exception as e:
        logger.warning("extract_counterweight_side: %s", e)
    return {"lado": lados[0] if len(lados) == 1 else None, "lados": lados}


_LIFT_ETQ_RE = re.compile(r"LIFT\s*NUMBER\s*\(\s*S\s*\)", re.I)
# El nombre JUSTO detrás de la etiqueta: «Lift 2», «Lift 1A.1», «Lift E3», «Lift 2 (West)», «L12».
_LIFT_NOMBRE = r"(LIFT\s+[A-Z]?\d{1,7}[A-Z]?(?:\.\d{1,2})?(?:\s*\([A-Z]+\))?|L\d{1,3})"
_LIFT_TRAS_RE = re.compile(r"^\s*" + _LIFT_NOMBRE + r"(?![\w.])", re.I)
# La forma de TABLA: la etiqueta en una fila de cabeceras y el nombre al FINAL de cada fila de debajo
# («2400 630 1060 2100 Lift 2»).
_LIFT_FILA_RE = re.compile(r"^\s*(?:\d+\s+){2,}" + _LIFT_NOMBRE + r"\s*$", re.I)


def _lift_limpio(v: str) -> str:
    v = re.sub(r"\s+", " ", v).strip()
    return "Lift" + v[4:] if v.upper().startswith("LIFT") else v.upper()


def extract_lift_numbers(pdf_file) -> list:
    """v753 · #36/#40 del tracker: los ascensores que nombra el plano en «LIFT NUMBER (S)» → ['Lift 2'], o
    ['Lift 1B.1', 'Lift 1B.2'] en un DUPLEX; [] si no los nombra. Medido antes de usarlo en los 451 planos de la
    oficina: 28 traen la etiqueta, 27 dan nombre (23 uno, 4 dos; formas «Lift 2», «Lift 1A.1», «Lift E3», «L12»,
    «Lift 2 (West)») y el otro la lleva en una tabla sin valor; ninguno de los 424 sin etiqueta da un nombre."""
    nombres = []
    try:
        for txt, plano in page_texts(pdf_file):
            for bloque in (txt, plano):
                lineas = bloque.split("\n")
                for i, linea in enumerate(lineas):
                    m = _LIFT_ETQ_RE.search(linea)
                    if not m:
                        continue
                    hall = []
                    n = _LIFT_TRAS_RE.match(linea[m.end():])
                    if n:
                        hall.append(n.group(1))
                    else:
                        k = i + 1
                        while k < len(lineas) and _LIFT_FILA_RE.match(lineas[k]):
                            hall.append(_LIFT_FILA_RE.match(lineas[k]).group(1))
                            k += 1
                    for h in hall:
                        v = _lift_limpio(h)
                        if v not in nombres:
                            nombres.append(v)
    except Exception as e:
        logger.warning("extract_lift_numbers: %s", e)
    return nombres


def extract_hkp(pdf_file) -> dict:
    """Para el corte de buffers. Devuelve {'HKP': mm|None}.
    HKP = 1er valor de la fila 'HKP/HGP [mm]' (el 2º es HGP)."""
    out = {"HKP": None}
    try:
        for txt, _plano in page_texts(pdf_file):
            for line in txt.split("\n"):
                if "HKP/HGP" in line.upper():
                    vals = _VAL_TOL.findall(line.upper().split("HKP/HGP", 1)[1])
                    if not vals:                      # v738 · «HKP/HGP 70 85», sin tolerancia (un S5500)
                        m = _DOS_NUM_RE.match(line.upper().split("HKP/HGP", 1)[1])
                        vals = [m.group(1)] if m else []
                    if vals:
                        out["HKP"] = float(vals[0])   # HKP = 1º (HGP es el 2º)
                    break
            if out["HKP"] is not None:
                break
    except Exception as e:
        logger.warning("extract_hkp: %s", e)
    return out
