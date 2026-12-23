"""
Corte de rieles (rail cutting).

Extrae LFKK y LFGK del PDF y calcula los cortes de riel para cada elevador
del shaft, en dos casos:

CASO 1 — el riel a cortar es el PRIMERO instalado (el de más abajo):
    A      = n2500·2500 + n5000·5000           (iguales para todos los elevadores)
    RC     = L + LFKK   (riel de cabina)
    RCW    = L + LFGK   (riel de contrapeso)
    CutRC  = RC − A     CutRCW = RCW − A        (L varía por elevador)

CASO 2 — el riel a cortar es el ÚLTIMO instalado (el de más arriba):
    El usuario llena RZ, RO, RF, RB por elevador. Dos sub-casos:
      penúltimo POR ENCIMA del FFL:  CutR* = LF − R*
      penúltimo POR DEBAJO del FFL:  CutR* = LF + R*
    (LFKK para RZ/RO ; LFGK para RF/RB)
"""

from core.i18n import d as _d
from core import ascensores, texto_svg
from core.num import cota, num             # v762 · A4
import logging
import re

logger = logging.getLogger(__name__)


# ── Extracción de LFKK / LFGK del PDF ────────────────────────
def extract_lf(pdf_file) -> dict:
    """Devuelve {'LFKK': float|None, 'LFGK': float|None} leídos del PDF."""
    result = {"LFKK": None, "LFGK": None}
    try:
        # Reusa la lectura cacheada: antes esto reparseaba el PDF entero (~71 s)
        from extractors.schindler import page_texts
        text = []
        for pos, plano in page_texts(pdf_file):
            text.append(pos or "")
            text.append(plano or "")
        full = "\n".join(text)
        for key in ("LFKK", "LFGK"):
            m = re.search(rf"{key}\s*[=:\s]\s*(-?\d{{1,3}}(?:,\d{{3}})+|-?\d+(?:[.,]\d+)?)", full, re.IGNORECASE)
            if m:
                result[key] = num(m.group(1), None)                     # v776 · HER-05: «1,150» es 1150
    except Exception as e:
        logger.warning("rail_cut: extracción LF falló: %s", e)
    return result


# ── CASO 1 ───────────────────────────────────────────────────
def compute_case1(lfkk: float, lfgk: float, n2500: int, n5000: int,
                  L_list: list) -> dict:
    """
    L_list: lista con L de cada elevador.
    Devuelve dict con A y, por elevador, RC/RCW/CutRC/CutRCW.
    """
    A = int(n2500) * 2500.0 + int(n5000) * 5000.0
    elevadores = []
    for L in L_list:
        L = float(L or 0)
        rc  = L + float(lfkk)
        rcw = L + float(lfgk)
        elevadores.append({
            "L": L, "RC": rc, "RCW": rcw,
            "CutRC": rc - A, "CutRCW": rcw - A,
        })
    return {"A": A, "elevadores": elevadores}


# ── CASO 2 ───────────────────────────────────────────────────
def compute_case2(lfkk: float, lfgk: float, rows: list, subcaso: str) -> list:
    """
    rows: lista por elevador con {'RZ','RO','RF','RB'}.
    subcaso: 'encima'  → CutR* = LF − R*
             'debajo'  → CutR* = LF + R*
    RZ/RO usan LFKK ; RF/RB usan LFGK.
    """
    sign = -1.0 if subcaso == "encima" else 1.0
    out = []
    for r in rows:
        rz = float(r.get("RZ", 0) or 0)
        ro = float(r.get("RO", 0) or 0)
        rf = float(r.get("RF", 0) or 0)
        rb = float(r.get("RB", 0) or 0)
        out.append({
            "CutRZ": float(lfkk) + sign * rz,
            "CutRO": float(lfkk) + sign * ro,
            "CutRF": float(lfgk) + sign * rf,
            "CutRB": float(lfgk) + sign * rb,
        })
    return out


# ══════════════════════════════════════════════════════════
#  Diagrama de cortes (v130)
# ══════════════════════════════════════════════════════════
def _mm(v) -> str:
    return cota(v)                         # v762 · A4: los decimales que tiene, hasta 2 (`num.cota`)


def _m1(v) -> str:
    """v597 · Lo MEDIDO y lo calculado (L, cortes), con UN decimal: como la tabla, el resumen
    guardado y el PDF. `_mm` queda para A (la pila instalada, múltiplo de 2500)."""
    return cota(v, 1)                      # v762 · A4: y el 2º decimal si lo hay


def _rotulo_ascensor(nombres, i: int, ancho: float) -> str:
    """v753 · #36/#40: el rótulo del ascensor `i` bajo sus barras: el nombre del plano («Lift 1B.2», escapado: es
    texto del PDF) o «Lift N», a 8.5 en negrita y, si no cabe en `ancho`, más pequeño (`texto_svg.ajustado`)."""
    txt = ascensores.rotulo(nombres, i, _d)                  # v771 · la regla, en un sitio
    fs, txt = texto_svg.ajustado(txt, ancho, 8.5, True)
    return f'font-size="{fs:g}" fill="#1f2937" font-weight="bold">{txt}'


def rail_cut_svg(res: dict, caso: int = 1, n2500: int = 0, n5000: int = 0,
                 proyecto: str = "", nombres=None) -> str:
    """Diagrama de los cortes de riel.

    Hasta v129 esta herramienta daba SOLO numeros para una operacion
    irreversible. Ahora se ve de donde sale el corte.

    CASO 1 — alzado real: la pila de rieles estandar instalados (A) frente a la
    longitud requerida por elevador (RC / RCW). Lo que sobresale es el corte.
    CASO 2 — barras comparativas de los cuatro cortes por elevador: ahi no hay
    pila que dibujar, los valores vienen medidos en obra.
    """
    elevs = (res or {}).get("elevadores") or []
    if not elevs:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'

    cab = ('<text x="18" y="26" font-size="11" fill="#1f2937" font-weight="bold">'
           f'{_d("RAIL CUTTING")}</text>')

    def _obra(VW) -> str:
        """v593 · El nombre de la obra, MEDIDO para que no pise el título (iba sin medir:
        uno largo se montaba encima de «RAIL CUTTING»)."""
        _libre = VW - 36 - texto_svg.ancho(_d("RAIL CUTTING"), 11, True) - 16
        return (f'<text x="{VW-18}" y="26" text-anchor="end" font-size="9" fill="#1f2937" '
                f'font-weight="bold">{texto_svg.cabe(proyecto, _libre, 9, True)}</text>')

    if caso == 1:
        A = float(res.get("A") or 0)
        req = []
        for e in elevs:
            req += [float(e["RC"]), float(e["RCW"])]
        vmax = max([A] + req) or 1.0

        n = len(elevs)
        paso = max(130, min(200, 640 // max(1, n)))
        VW = max(470, 100 + paso * n + 30)
        VH, TOP, ALTO = 366, 74, 196
        esc = ALTO / vmax
        base = TOP + ALTO
        p = [f'<svg viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" '
             f'style="width:100%;max-width:{VW}px;font-family:Arial,Helvetica,sans-serif;'
             f'display:block;margin:0 auto">',
             f'<rect x="0" y="0" width="{VW}" height="{VH}" fill="#ffffff"/>', cab,
             f'<text x="18" y="40" font-size="8" fill="#5b6472">'
             f'{_d("Case 1")} &#183; {_d("installed stack")} A = {_mm(A)} mm '
             f'({n2500}&#215;2500 + {n5000}&#215;5000) &#183; '
             f'{_d("cut = required &#8722; A")}</text>']
        if proyecto:
            p.append(_obra(VW))

        yA = base - A * esc
        p.append(f'<line x1="74" y1="{yA:.1f}" x2="{VW-24}" y2="{yA:.1f}" '
                 f'stroke="#1a3a5c" stroke-width="1.2" stroke-dasharray="9,3,2,3"/>')
        p.append(f'<text x="{VW-22}" y="{yA-4:.1f}" text-anchor="end" font-size="8.5" '
                 f'fill="#1a3a5c">A {_mm(A)}</text>')

        # Pila estándar A como UN bloque. ⚠️ La app tiene los CONTEOS (n2500/n5000),
        # NO el orden de los rieles, así que NO se inventa la secuencia de la pila
        # (antes se dibujaban los 5000 abajo y los 2500 arriba, un orden ficticio).
        if A > 0:
            p.append(f'<rect x="30" y="{yA:.1f}" width="36" height="{A*esc:.1f}" '
                     f'fill="#eef2f7" stroke="#8a94a6" stroke-width="1.1"/>')
            p.append(f'<text x="48" y="{(yA+base)/2:.1f}" text-anchor="middle" '
                     f'font-size="8" fill="#5b6472" font-weight="bold">A</text>')
            # ⚠️ v752 · #47 del tracker: «standard stack» (≈44 px) es más ancho que su barra de 36 y la cruzaba
            # (en los 4 cálculos reales). Va partido en líneas que quepan DENTRO de la barra; si la barra es tan
            # baja que no caben, en una línea debajo del suelo (ahí no hay nada: los RC empiezan en x = 100).
            _lineas, _cur = [], ""
            for _w in _d("standard stack").split():
                _prueba = (_cur + " " + _w).strip()
                if _cur and texto_svg.ancho(_prueba, 6.5) > 32:
                    _lineas.append(_cur)
                    _cur = _w
                else:
                    _cur = _prueba
            _lineas.append(_cur)
            _caben = (max(texto_svg.ancho(_l, 6.5) for _l in _lineas) <= 32
                      and A * esc / 2 >= 11 + 8 * (len(_lineas) - 1) + 3)
            if _caben:
                for _j, _l in enumerate(_lineas):
                    p.append(f'<text x="48" y="{(yA+base)/2+10+8*_j:.1f}" text-anchor="middle" '
                             f'font-size="6.5" fill="#667080">{_l}</text>')
            else:
                p.append(f'<text x="48" y="{base+14:.1f}" text-anchor="middle" '
                         f'font-size="6.5" fill="#667080">{_d("standard stack")}</text>')

        # Piso: donde se apoya el PRIMER riel — el que se corta en el Caso 1.
        p.append(f'<line x1="26" y1="{base:.1f}" x2="{VW-24}" y2="{base:.1f}" '
                 f'stroke="#1f2937" stroke-width="1.5"/>')

        for i, e in enumerate(elevs):
            cx = 100 + paso * i
            for j, (lbl, largo, corte) in enumerate(
                    (("RC", e["RC"], e["CutRC"]), ("RCW", e["RCW"], e["CutRCW"]))):
                x = cx + j * 48
                largo, corte = float(largo), float(corte)
                y0 = base - largo * esc
                # Columna requerida (RC/RCW), desde el PISO (base) hacia arriba.
                p.append(f'<rect x="{x:.1f}" y="{y0:.1f}" width="36" '
                         f'height="{largo*esc:.1f}" fill="#f7fafd" '
                         f'stroke="#1a3a5c" stroke-width="1.1"/>')
                if abs(corte) > 0.005:                    # v763 · a la centésima, como la cifra (era 0.05)
                    # ⚠️ El corte va en el PRIMER riel instalado (el de ABAJO), así
                    # que se marca AL PIE de la columna, no arriba. corte<0 = se
                    # recorta (rojo); corte>0 = falta y se añade al primer riel (verde).
                    h = min(abs(corte) * esc, largo * esc)
                    yc = base - h
                    stk, fll = (("#c0392b", "#fcebeb") if corte < 0
                                else ("#1e8449", "#e8f5e9"))
                    p.append(f'<rect x="{x:.1f}" y="{yc:.1f}" width="36" '
                             f'height="{h:.1f}" fill="{fll}" stroke="{stk}" '
                             f'stroke-width="1.0"/>')
                    # v593 · en una banda más baja que la cifra (650 mm sobre 20 m ≈ 6 px) el
                    # número se montaba sobre el suelo: va ENCIMA de la banda, dentro de la columna.
                    _yt = (yc + h / 2 + 3) if h >= 12 else (yc - 3)
                    p.append(f'<text x="{x+18:.1f}" y="{_yt:.1f}" '
                             f'text-anchor="middle" font-size="8.5" fill="{stk}" '
                             f'font-weight="bold">{_m1(corte)}</text>')
                p.append(f'<text x="{x+18:.1f}" y="{base+14:.1f}" text-anchor="middle" '
                         f'font-size="7.5" fill="#1f2937">{lbl}</text>')
            p.append(f'<text x="{cx+42:.1f}" y="{base+31:.1f}" text-anchor="middle" '      # v593 · era «Elev.»
                     f'{_rotulo_ascensor(nombres, i, paso - 10)}</text>')                  # v753 · el nombre del plano
            p.append(f'<text x="{cx+42:.1f}" y="{base+43:.1f}" text-anchor="middle" '
                     f'font-size="7.5" fill="#5b6472">L {_m1(e["L"])}</text>')

        # ⚠️ v534 · La leyenda en DOS líneas: en una sola, con 1 ascensor (470 de ancho),
        # la frase se salía del dibujo y perdía el final (visto en producción).
        _yl = VH - 34
        p.append(f'<rect x="18" y="{_yl}" width="9" height="9" fill="#fcebeb" '
                 f'stroke="#c0392b" stroke-width="0.7"/>')
        p.append(f'<rect x="150" y="{_yl}" width="9" height="9" fill="#e8f5e9" '
                 f'stroke="#1e8449" stroke-width="0.7"/>')
        # El corte va SIEMPRE en el 1er riel (el de abajo, primero instalado): la
        # leyenda lo dice y el color distingue recortar (rojo) de añadir (verde).
        p.append(f'<text x="32" y="{_yl+8}" font-size="8" fill="#5b6472">'
                 f'{_d("trims the 1st rail")}</text>')
        p.append(f'<text x="164" y="{_yl+8}" font-size="8" fill="#5b6472">'
                 f'{_d("adds to the 1st rail")}</text>')
        p.append(f'<text x="18" y="{VH-10}" font-size="8" fill="#5b6472">'
                 f'{_d("the cut goes on the BOTTOM rail")} '
                 f'({_d("same signed value as the table")})</text>')
        p.append("</svg>")
        return "".join(p)

    # ── CASO 2 — esquema de rieles (v178) ──
    # 4 rieles por elevador: cabina (RZ, RO) y contrapeso (RF, RB). Se marca el
    # ÚLTIMO riel instalado (el de ARRIBA) como el que se corta, con su valor.
    # ⚠️ El Caso 2 NO tiene longitudes (los valores se miden en obra): las alturas
    # de los rieles son ILUSTRATIVAS, uniformes, no a escala.
    rails = [("CutRZ", "RZ", "cabina"), ("CutRO", "RO", "cabina"),
             ("CutRF", "RF", "contra"), ("CutRB", "RB", "contra")]
    COL = {"cabina": "#1a3a5c", "contra": "#0e7490"}
    railW, gsmall, gpair, gelev, left = 26, 10, 22, 44, 44
    xs = [0, railW + gsmall, railW * 2 + gsmall + gpair, railW * 3 + gsmall * 2 + gpair]
    unit = xs[3] + railW
    n = len(elevs)
    VW = max(430, left + unit * n + gelev * max(0, n - 1) + 30)
    VH, TOP, H = 300, 96, 128
    base = TOP + H
    cutH = 44                 # v776 · HER-04: el riel de ARRIBA entero (era una franja de 15 en la punta, «lo que se quita»)
    p = [f'<svg viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" '
         f'style="width:100%;max-width:{VW}px;font-family:Arial,Helvetica,sans-serif;'
         f'display:block;margin:0 auto">',
         f'<rect x="0" y="0" width="{VW}" height="{VH}" fill="#ffffff"/>', cab,
         f'<text x="18" y="40" font-size="8" fill="#5b6472">'
         f'{_d("Case 2")} &#183; {_d("the LAST rail (the top one) is cut TO this length")} &#183; '
         f'{_d("illustrative heights, not to scale")}</text>',
         f'<line x1="26" y1="{base}" x2="{VW-24}" y2="{base}" '
         f'stroke="#1f2937" stroke-width="1.5"/>']
    if proyecto:
        p.append(_obra(VW))
    for i, e in enumerate(elevs):
        ex = left + i * (unit + gelev)
        # Encabezados de grupo
        p.append(f'<text x="{ex + (xs[0]+xs[1]+railW)/2:.1f}" y="{TOP-24:.0f}" '
                 f'text-anchor="middle" font-size="7.5" fill="#5b6472" '
                 f'font-weight="bold">{_d("Car")}</text>')
        p.append(f'<text x="{ex + (xs[2]+xs[3]+railW)/2:.1f}" y="{TOP-24:.0f}" '
                 f'text-anchor="middle" font-size="7.5" fill="#5b6472" '
                 f'font-weight="bold">{_d("Counterweight")}</text>')
        for j, (k, lbl, grp) in enumerate(rails):
            x = ex + xs[j]
            col = COL[grp]
            v = float(e.get(k) or 0)
            # Cuerpo del riel (altura ilustrativa)
            p.append(f'<rect x="{x:.1f}" y="{TOP}" width="{railW}" height="{H}" rx="3" '
                     f'fill="#f2f6fa" stroke="{col}" stroke-width="1.2"/>')
            # El último riel instalado, el de arriba: su LONGITUD es el número (v776 · HER-04)
            # en negativo no va ninguno (el penúltimo ya pasa del final): hueco y en rojo, no un riel que no existe
            _hay = v >= 0
            p.append(f'<rect x="{x:.1f}" y="{TOP}" width="{railW}" height="{cutH}" '
                     + (f'fill="{col}" fill-opacity="0.85"/>' if _hay else
                        'fill="#ffffff" stroke="#c0392b" stroke-width="1.0" stroke-dasharray="3,2"/>'))
            p.append(f'<line x1="{x-3:.1f}" y1="{TOP+cutH}" x2="{x+railW+3:.1f}" '
                     f'y2="{TOP+cutH}" stroke="#c0392b" stroke-width="1.0" '
                     f'stroke-dasharray="3,2"/>')
            # la cota de ese tramo, a su lado: de la junta con el penúltimo a la punta
            _xc = x + railW + 4
            p.append(f'<line x1="{_xc:.1f}" y1="{TOP}" x2="{_xc:.1f}" y2="{TOP+cutH}" stroke="{col}" stroke-width="1.0"/>')
            for _yc in (TOP, TOP + cutH):
                p.append(f'<line x1="{_xc-2.5:.1f}" y1="{_yc}" x2="{_xc+2.5:.1f}" y2="{_yc}" stroke="{col}" stroke-width="1.0"/>')
            # La medida, arriba del riel
            p.append(f'<text x="{x+railW/2:.1f}" y="{TOP-6:.0f}" text-anchor="middle" '
                     f'font-size="8.5" fill="{col if _hay else "#c0392b"}" font-weight="bold">{_m1(v)}</text>')
            # Etiqueta del riel al pie
            p.append(f'<text x="{x+railW/2:.1f}" y="{base+13:.0f}" text-anchor="middle" '
                     f'font-size="7.5" fill="#1f2937">{lbl}</text>')
        p.append(f'<text x="{ex+unit/2:.1f}" y="{base+30:.0f}" text-anchor="middle" '      # v593 · era «Elevator»
                 f'{_rotulo_ascensor(nombres, i, unit + gelev - 10)}</text>')             # v753 · el nombre del plano

    _cab, _con = COL["cabina"], COL["contra"]
    p.append(f'<rect x="18" y="{VH-26}" width="9" height="9" fill="{_cab}" '
             f'fill-opacity="0.85"/>')
    p.append(f'<text x="32" y="{VH-18}" font-size="8" fill="#5b6472">{_d("car")} (RZ, RO)</text>')
    p.append(f'<rect x="118" y="{VH-26}" width="9" height="9" fill="{_con}" '
             f'fill-opacity="0.85"/>')
    p.append(f'<text x="132" y="{VH-18}" font-size="8" fill="#5b6472">'
             f'{_d("counterweight")} (RF, RB) &#183; '
             f'{_d("mm = the length the TOP rail must have")}</text>')
    p.append("</svg>")
    return "".join(p)
