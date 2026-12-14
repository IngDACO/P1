"""v753 · #29 del tracker (D11, maqueta M1 aprobada el 14/12/2026): los DIBUJOS de «Where is it measured?» del Survey
(la pantalla, en `donde_se_mide_ui`).

BSR, FS y LengthTemplate se teclean sin que la pantalla diga dónde se miden, y FS se confundía (decía «Front safety
distance»). La elegida sale DIBUJADA con los valores de la obra (los que haya tecleados y los del plano):
  · BSR y LengthTemplate: la planta del hueco (de pared a pared; de la línea de las plomadas a la punta de la
    plantilla), con la otra en gris;
  · FS: el detalle de la puerta de rellano (el marco y el sill como UNA pieza, medida desde la misma línea que TSW;
    si FS es mayor que TSW, sobresale del hueco FS − TSW).
No están a escala: las cotas llevan el valor.

SVG sin <marker>/<defs> (flechas con <polygon>, rayado con líneas: svglib y Streamlit) y sin choques (`svg_geom`,
verif_v753). Aparte de la pantalla, como `rail_cut.py` / `rail_cut_ui.py`: el SVG lleva atributos («x="190" y="32"»)
que las redes de idioma de las pantallas leerían como palabras (trampa 61).
"""
from core import texto_svg
from core.i18n import t
from core.num import medida

MEDIDAS = ("BSR", "FS", "LengthTemplate")

_AZUL, _VERDE, _NARANJA = "#2e6da4", "#3d8b5a", "#c56a12"
_TINTA, _GRIS, _MURO = "#1f2937", "#6b7280", "#9aa3ae"


def _n(v) -> str:
    """Una cota: 1840 o 1840.5 (sin «.0»)."""
    f = medida(v)
    return f"{f:.0f}" if abs(f - round(f)) < 0.05 else f"{f:.1f}"


def _cota(sigla: str, v) -> str:
    """«BSR 1840» (o la sigla sola si no hay valor): sigla y número, datos que no se traducen."""
    return f"{sigla} {_n(v)}" if medida(v) > 0 else sigla


def _rayado(x0, y0, x1, y1, paso=8.0, color=_MURO) -> str:
    """El rayado de un muro: líneas a 45° recortadas al rectángulo (sin <pattern>: svglib y Streamlit)."""
    out = [f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="#f3f4f6" stroke="{color}" '
           f'stroke-width="0.8"/>']
    k = x0 + y0 + paso
    while k < x1 + y1:
        xa, xb = max(x0, k - y1), min(x1, k - y0)
        if xb - xa > 0.5:
            out.append(f'<line x1="{xa:.1f}" y1="{k - xa:.1f}" x2="{xb:.1f}" y2="{k - xb:.1f}" stroke="{color}" '
                       f'stroke-width="0.6"/>')
        k += paso
    return "".join(out)


def _flecha(x1, y1, x2, y2, color, ancho=1.3) -> str:
    """Una cota con punta en los dos extremos (horizontal o vertical)."""
    out = [f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{ancho}"/>']
    if y1 == y2:
        for x, s in ((x1, 1), (x2, -1)):
            out.append(f'<polygon points="{x},{y1} {x + 7 * s},{y1 - 3.5} {x + 7 * s},{y1 + 3.5}" fill="{color}"/>')
    else:
        for y, s in ((y1, 1), (y2, -1)):
            out.append(f'<polygon points="{x1},{y} {x1 - 3.5},{y + 7 * s} {x1 + 3.5},{y + 7 * s}" fill="{color}"/>')
    return "".join(out)


def _texto(x, y, s, tam=10.0, color=_TINTA, negrita=False, ancla="start", fondo=False) -> str:
    """Un rótulo (escapado). `fondo`: un cuadro blanco debajo, para leerse sobre un rayado."""
    esc = texto_svg.cabe(s, 440, tam, negrita)
    out = ""
    if fondo:
        w = texto_svg.ancho(s, tam, negrita)
        x0 = x - w / 2 if ancla == "middle" else (x - w if ancla == "end" else x)
        out = (f'<rect x="{x0 - 3:.1f}" y="{y - tam * 0.85:.1f}" width="{w + 6:.1f}" height="{tam * 1.15:.1f}" '
               f'fill="#ffffff" fill-opacity="1"/>')
    peso = ' font-weight="bold"' if negrita else ""
    return (out + f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam:g}" fill="{color}"{peso} '
                  f'text-anchor="{ancla}">{esc}</text>')


def _svg(ancho, alto, cuerpo) -> str:
    return (f'<svg viewBox="0 0 {ancho} {alto}" xmlns="http://www.w3.org/2000/svg" style="width:100%;'
            f'max-width:{int(ancho * 1.2)}px;font-family:Arial,Helvetica,sans-serif;display:block;margin:0 auto">'
            f'<rect x="0" y="0" width="{ancho}" height="{alto}" fill="#ffffff"/>{cuerpo}</svg>')


def svg_planta(foco: str, bsr=0, tksw=0, lt=0, obra: str = "") -> str:
    """La planta del hueco: BSR de pared a pared (arriba) y la plantilla de plomadas con su LengthTemplate. `foco` =
    «BSR» o «LengthTemplate»: esa va en color y la otra en gris claro."""
    W, H = 460, 400
    X0, X1, Y0, Y1 = 110, 350, 60, 330          # las caras de los muros (dentro del hueco)
    PU, PI = 190, 270                            # el hueco de la puerta en el muro frontal
    fb = foco == "BSR"
    c_b = _AZUL if fb else "#b9c7d6"
    c_l = _VERDE if not fb else "#b7d3c1"
    p = [_rayado(X0 - 10, Y0 - 10, X1 + 10, Y0), _rayado(X0 - 10, Y0, X0, Y1 + 10), _rayado(X1, Y0, X1 + 10, Y1 + 10),
         _rayado(X0, Y1, PU, Y1 + 10), _rayado(PI, Y1, X1, Y1 + 10),
         f'<rect x="{X0}" y="{Y0}" width="{X1 - X0}" height="{Y1 - Y0}" fill="none" stroke="{_TINTA}" '
         f'stroke-width="1.6"/>']
    # BSR: de cara a cara de los muros, arriba
    et = _cota("BSR", bsr)
    w = texto_svg.ancho(et, 12, True)
    cx = (X0 + X1) / 2
    p += [f'<line x1="{X0}" y1="26" x2="{X0}" y2="44" stroke="{c_b}" stroke-width="1"/>',
          f'<line x1="{X1}" y1="26" x2="{X1}" y2="44" stroke="{c_b}" stroke-width="1"/>',
          _flecha(X0, 34, cx - w / 2 - 6, 34, c_b), _flecha(cx + w / 2 + 6, 34, X1, 34, c_b),
          _texto(cx, 38, et, 12, c_b, True, "middle"),
          _texto(cx, 82, t("Back wall"), 9.5, _GRIS, ancla="middle"),
          f'<line x1="{X0}" y1="108" x2="{X1}" y2="108" stroke="{c_b}" stroke-width="1.1" stroke-dasharray="5,3"/>',
          _texto(cx, 102, t("wall face to wall face"), 9.5, c_b, ancla="middle")]
    # el eje de los rieles de la cabina (del plano)
    yr = 168
    p += [f'<line x1="{X0 + 14}" y1="{yr}" x2="{X1 - 14}" y2="{yr}" stroke="{_GRIS}" stroke-width="0.9" '
          f'stroke-dasharray="9,3,2,3"/>',
          f'<rect x="{X0}" y="{yr - 7}" width="14" height="14" fill="#d5dbe3" stroke="{_GRIS}" stroke-width="0.8"/>',
          f'<rect x="{X1 - 14}" y="{yr - 7}" width="14" height="14" fill="#d5dbe3" stroke="{_GRIS}" '
          f'stroke-width="0.8"/>',
          _texto(cx, yr - 11, t("Rail axis · TKSW {v} (drawing)", v=_n(tksw)) if medida(tksw) > 0
                 else t("Rail axis (TKSW on the drawing)"), 9, _GRIS, ancla="middle")]
    # la plantilla de plomadas: la línea de los dos plomos y la punta, LengthTemplate hacia el muro frontal
    yp, yt, xa, xb = 200, 290, 150, 310
    p += [f'<line x1="{xa}" y1="{yp}" x2="{xb}" y2="{yp}" stroke="{c_l}" stroke-width="1.2"/>',
          f'<line x1="{xa}" y1="{yp}" x2="{cx}" y2="{yt}" stroke="{c_l}" stroke-width="1"/>',
          f'<line x1="{xb}" y1="{yp}" x2="{cx}" y2="{yt}" stroke="{c_l}" stroke-width="1"/>',
          f'<circle cx="{xa}" cy="{yp}" r="4" fill="{c_l}"/>', f'<circle cx="{xb}" cy="{yp}" r="4" fill="{c_l}"/>',
          f'<circle cx="{cx}" cy="{yt}" r="3.5" fill="{c_l}"/>',
          _texto(xa, yp - 9, t("plumb"), 9, c_l, ancla="middle"), _texto(xb, yp - 9, t("plumb"), 9, c_l, ancla="middle"),
          _flecha(cx, yp + 5, cx, yt - 5, c_l),
          _texto(cx, yt + 18, _cota("LT", lt), 11, c_l, not fb, "middle")]
    p += [_texto(cx, Y1 + 28, t("Landing door · front wall"), 9.5, _GRIS, ancla="middle"),
          _texto(18, H - 14, t("Plan view · not to scale") + (f" · {obra}" if obra else ""), 8.5, _GRIS)]
    return _svg(W, H, "".join(p))


def svg_puerta(fs=0, tsw=0, obra: str = "") -> str:
    """El detalle de la puerta de rellano: el marco y su sill como UNA pieza, medida desde la misma línea que TSW;
    si FS es mayor que TSW, la pieza sale del hueco FS − TSW por la apertura."""
    W, H = 460, 310
    YR, YM, YF = 70, 140, 230                   # la línea de TSW, la cara del muro frontal y su otra cara
    PU, PI, A, B = 190, 270, 176, 284           # la apertura y el marco (su borde de fuera)
    f, s = medida(fs), medida(tsw)
    hay = f > 0 and s > 0
    fpx = max(28.0, min(148.0, (YM - YR) * f / s)) if hay else 92.0
    yb = YR + fpx                               # donde acaba la pieza
    sale = (f > s) if hay else True
    p = [_texto(26, 40, t("Shaft"), 10, _GRIS),
         f'<rect x="190" y="32" width="100" height="26" fill="#eef1f5" stroke="{_MURO}" stroke-width="0.8"/>',
         _texto(240, 49, t("Car sill"), 10, _GRIS, ancla="middle"),
         f'<line x1="26" y1="{YR}" x2="440" y2="{YR}" stroke="{_GRIS}" stroke-width="1" stroke-dasharray="5,3"/>',
         _texto(440, YR - 6, t("Landing sill edge"), 9, _GRIS, ancla="end"),
         _rayado(26, YM, PU, YF), _rayado(PI, YM, 440, YF),
         _texto(70, 190, t("Front wall"), 10, _TINTA, ancla="middle", fondo=True)]
    # la pieza: el sill arriba y el marco a los lados, una sola unidad
    p += [f'<rect x="{A}" y="{YR}" width="{B - A}" height="{fpx:.1f}" fill="#fdf1e2" fill-opacity="1" '
          f'stroke="{_NARANJA}" stroke-width="1.6"/>',
          f'<rect x="{PU}" y="{YR + 18}" width="{PI - PU}" height="{fpx - 18 + 0.8:.1f}" fill="#ffffff" '
          f'fill-opacity="1"/>',
          f'<line x1="{PU}" y1="{YR + 18}" x2="{PI}" y2="{YR + 18}" stroke="{_NARANJA}" stroke-width="1.2"/>',
          f'<line x1="{PU}" y1="{YR + 18}" x2="{PU}" y2="{yb:.1f}" stroke="{_NARANJA}" stroke-width="1.2"/>',
          f'<line x1="{PI}" y1="{YR + 18}" x2="{PI}" y2="{yb:.1f}" stroke="{_NARANJA}" stroke-width="1.2"/>',
          _texto(230, YR + 13, t("Landing sill"), 9, _NARANJA, ancla="middle")]
    if fpx - 18 >= 34:
        p += [_texto(230, YR + 36, t("Frame + sill"), 10, _NARANJA, True, "middle"),
              _texto(230, YR + 49, t("one unit"), 9, _NARANJA, ancla="middle")]
    # TSW (del plano), a la izquierda; FS, a la derecha
    p += [_flecha(110, YR + 3, 110, YM - 3, "#4b5563"),
          _texto(118, 101, _cota("TSW", s), 11, "#4b5563", True),
          _texto(118, 114, t("(drawing)"), 9, _GRIS),
          f'<line x1="{B}" y1="{yb:.1f}" x2="412" y2="{yb:.1f}" stroke="{_NARANJA}" stroke-width="0.8"/>',
          _flecha(404, YR + 3, 404, round(yb - 3, 1), _NARANJA),
          # a media cota y nunca más abajo que TSW: con una FS corta, su línea de abajo cruzaba el rótulo
          _texto(396, min(101.0, YR + fpx / 2 + 4), _cota("FS", f), 12, _NARANJA, True,
                 "end")]
    if sale:
        et = (t("Sticks out {v} (FS − TSW)", v=_n(f - s)) if hay else t("Sticks out FS − TSW"))
        p += [_texto(230, 258, et, 10, _NARANJA, True, "middle"),
              f'<line x1="208" y1="248" x2="{A + 4}" y2="{yb + 2:.1f}" stroke="{_NARANJA}" stroke-width="0.9"/>',
              f'<line x1="252" y1="248" x2="{B - 4}" y2="{yb + 2:.1f}" stroke="{_NARANJA}" stroke-width="0.9"/>']
    else:
        p.append(_texto(230, 258, t("Does not stick out of the shaft"), 10, _GRIS, ancla="middle"))
    p += [_texto(26, 282, t("Landing"), 10, _GRIS),
          _texto(18, H - 10, t("Detail at the landing door · not to scale") + (f" · {obra}" if obra else ""),
                 8.5, _GRIS)]
    return _svg(W, H, "".join(p))


def nota(foco: str, v: dict) -> str:
    """La línea de abajo del dibujo, con los valores de la obra (o qué falta para tenerla)."""
    if foco == "BSR":
        bsr, bs = medida(v.get("BSR")), medida(v.get("BS"))
        if bsr <= 0 or bs <= 0:
            return t("Type BSR to compare it with the drawing's BS.")
        dif = bsr - bs
        if abs(dif) < 0.05:
            return t("Drawing BS {a} → measured {b}: the same as designed.", a=_n(bs), b=_n(bsr))
        return (t("Drawing BS {a} → measured {b} ({c} mm): narrower than designed.", a=_n(bs), b=_n(bsr),
                  c=f"−{_n(-dif)}") if dif < 0 else
                t("Drawing BS {a} → measured {b} (+{c} mm): wider than designed.", a=_n(bs), b=_n(bsr), c=_n(dif)))
    if foco == "FS":
        fs, tsw = medida(v.get("FS")), medida(v.get("TSW"))
        if fs <= 0 or tsw <= 0:
            return t("Type FS (and TSW, from the drawing) to see whether the frame sticks out of the shaft.")
        if fs > tsw:
            return t("TSW {a} → FS {b}: the frame sticks out of the shaft {c} mm, in the opening (FS − TSW).",
                     a=_n(tsw), b=_n(fs), c=_n(fs - tsw))
        return t("TSW {a} → FS {b}: FS is not bigger than TSW, so the frame does not stick out of the shaft.",
                 a=_n(tsw), b=_n(fs))
    lt = medida(v.get("LengthTemplate"))
    if lt <= 0:
        return t("Type LengthTemplate to see it on the drawing.")
    return t("LengthTemplate {a}: the tip of the template is {a} mm from the plumb line, toward the front wall.",
             a=_n(lt))


def svg_de(foco: str, v: dict, obra: str = "") -> str:
    if foco == "FS":
        return svg_puerta(v.get("FS"), v.get("TSW"), obra)
    return svg_planta(foco, v.get("BSR"), v.get("TKSW"), v.get("LengthTemplate"), obra)
