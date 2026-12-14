# -*- coding: utf-8 -*-
"""v752 · #47 del tracker: ¿algún TEXTO de un dibujo cruza una FORMA o a otro texto, o se sale del dibujo?

Hasta v751 los guardianes medían solo texto contra texto: el rótulo «standard stack» cruzaba su barra de 36 px en los
4 cálculos reales de Rails, la cifra del corte de Buffers caía sobre el rayado, y en Plumb y en la planta del Survey
había cifras atravesadas por su propia línea. Este módulo MIDE eso y sirve a los dos lados:
  · `choques(svg)` → la lista de choques legibles (vacía = nada se cruza). La usa `guardianes/svg_choques.py`, que
    además prueba con casos conocidos que la medida caza lo malo (trampa 12).
  · `colocar(parcial, candidatos, texto, …)` → el primer sitio de una lista donde un rótulo no toca nada de lo ya
    dibujado. Lo usan los dibujos cuyas formas cambian con los datos (las vistas 3D de Plumb, la planta del Survey).

Cómo mide:
  · la caja de cada `<text>` con `texto_svg.ancho` (Helvetica, la del PDF) y su alto por el tamaño de letra (de
    0,72·tam por encima de la línea base a 0,22·tam por debajo); girada si lleva `transform="rotate(a cx cy)"`;
  · los segmentos de `<line>`, los bordes de `<rect>` con trazo, los tramos M/L de `<path>`, los lados de `<polygon>`
    y `<polyline>`, y cada `<circle>` como un octógono;
  · el borde del `viewBox`.
Un trazo TAPADO no cuenta: si después de él y antes del texto se pinta un rectángulo o un polígono opaco (≥ 0,9) que
cubre la caja del texto (el «≈» de la cota de Buffers va sobre un cuadro blanco; «CAR» sobre la cara de arriba de la
cabina en la isométrica), el texto se lee limpio. Un `<g transform>` o un texto con un
`transform` que no sea `rotate` → `NoMedible`: mejor decirlo que dar un «0 choques» que no mide nada (trampa 30).
"""
import math
import re

from core import texto_svg

_ETIQ = re.compile(r"<text\b([^>]*)>(.*?)</text>|<(line|rect|path|polygon|polyline|circle)\b([^>]*?)/?>", re.S)
_ATR = re.compile(r'([\w:-]+)="([^"]*)"')
_ENT = {"&#183;": "·", "&#215;": "×", "&#8722;": "−", "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"'}
_ROT = re.compile(r"^\s*rotate\(\s*(-?[\d.]+)(?:[ ,]+(-?[\d.]+)[ ,]+(-?[\d.]+))?\s*\)\s*$")
_VB = re.compile(r'viewBox="\s*(-?[\d.]+)[ ,]+(-?[\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)')
_NUM = r"-?\d+(?:\.\d+)?"


class NoMedible(ValueError):
    """Un dibujo con algo que esta medida no sabe medir."""


def _txt(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    for a, b in _ENT.items():
        s = s.replace(a, b)
    return s


def _f(a, k, defecto=0.0):
    try:
        return float(str(a.get(k, defecto)).replace("px", ""))
    except ValueError:
        return defecto


def _girar(px, py, ang, cx, cy):
    r = math.radians(ang)
    dx, dy = px - cx, py - cy
    return cx + dx * math.cos(r) - dy * math.sin(r), cy + dx * math.sin(r) + dy * math.cos(r)


def caja_texto(x, y, texto, tam, negrita=False, ancla="start"):
    """La caja (x0, y0, x1, y1) de un texto con su línea base en (x, y)."""
    w = texto_svg.ancho(texto, tam, negrita)
    x0 = x - w / 2 if ancla == "middle" else (x - w if ancla == "end" else x)
    return (x0, y - 0.72 * tam, x0 + w, y + 0.22 * tam)


def _opaco(a) -> bool:
    """¿Tapa lo de debajo? Un relleno con opacidad ≥ 0,9 (la cara de arriba de la cabina en la isométrica, 0,95):
    lo que queda debajo se ve al 10 % o menos, no cruza el texto que va encima."""
    relleno = a.get("fill", "#000")
    return relleno not in ("none", "transparent") and min(_f(a, "fill-opacity", 1), _f(a, "opacity", 1)) >= 0.9


def _cubre(a) -> bool:
    """¿Un texto que quede DEBAJO se lee peor? Cualquier relleno con opacidad ≥ 0,2 (las losas translúcidas de la
    isométrica del hueco, 0,55, dejaban P1…P7 desvaídos)."""
    relleno = a.get("fill", "#000")
    return relleno not in ("none", "transparent") and min(_f(a, "fill-opacity", 1), _f(a, "opacity", 1)) >= 0.2


def _toca(pz, caja) -> bool:
    """¿La forma (rect o polígono) se superpone a la caja?"""
    if pz[0] == "rect":
        return _pisan(caja, pz[1])
    pts = pz[1]
    cx, cy = (caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2
    if _dentro_pol((cx, cy, cx, cy), pts):
        return True
    return any(_corta(s, caja) for s in _lados(pts, True))


def _borde_visible(a) -> bool:
    """¿Se ve el contorno? Con trazo, o con un relleno que no sea blanco (la punta de una flecha no lleva trazo y su
    borde es el cambio de color); un rectángulo blanco sin trazo sobre el fondo blanco no tiene borde."""
    if a.get("stroke") not in (None, "none", "transparent"):
        return True
    return a.get("fill", "#000").lower() not in ("none", "transparent", "#fff", "#ffffff", "white")


def _dentro_pol(caja, pts) -> bool:
    """¿La caja entera dentro del polígono (convexo o no: las 4 esquinas por par-impar)?"""
    def dentro(x, y):
        ok = False
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                ok = not ok
        return ok
    return all(dentro(x, y) for x, y in ((caja[0], caja[1]), (caja[2], caja[1]), (caja[2], caja[3]), (caja[0], caja[3])))


def _tapa(pz, caja) -> bool:
    """¿Esta pieza (rect o polígono opaco) cubre la caja entera?"""
    if pz[0] == "rect":
        return pz[2] and _dentro(caja, pz[1])
    if pz[0] == "poly":
        return pz[2] and _dentro_pol(caja, pz[1])
    return False


def _lados(pts, cerrar):
    out = list(zip(pts, pts[1:]))
    if cerrar and len(pts) > 2:
        out.append((pts[-1], pts[0]))
    return [(p[0], p[1], q[0], q[1]) for p, q in out]


def piezas(svg: str) -> list:
    """Las piezas del dibujo EN ORDEN de pintado: ('text', caja, texto, giro) · ('seg', (x1,y1,x2,y2), etiqueta) ·
    ('rect', caja, opaco, cubre) · ('poly', puntos, opaco, cubre). `giro` = (caja sin girar, ángulo, cx, cy) en un texto girado."""
    if re.search(r"<g\b[^>]*\btransform=", svg):
        raise NoMedible("a <g transform=…>: the positions inside it are not the drawing's")
    out = []
    for m in _ETIQ.finditer(svg):
        if m.group(1) is not None:
            tipo, a, contenido = "text", dict(_ATR.findall(m.group(1))), m.group(2)
        else:
            tipo, a, contenido = m.group(3), dict(_ATR.findall(m.group(4))), ""
        if tipo == "text":
            t = _txt(contenido)
            if not t.strip():
                continue
            tam = _f(a, "font-size", 10)
            caja = caja_texto(_f(a, "x"), _f(a, "y"), t, tam, a.get("font-weight") == "bold",
                              a.get("text-anchor", "start"))
            giro = None
            if a.get("transform"):
                g = _ROT.match(a["transform"])
                if not g:
                    raise NoMedible(f"«{t}» with transform={a['transform']!r}")
                ang, cx, cy = float(g.group(1)), float(g.group(2) or 0), float(g.group(3) or 0)
                giro = (caja, ang, cx, cy)
                esq = [_girar(px, py, ang, cx, cy) for px, py in
                       ((caja[0], caja[1]), (caja[2], caja[1]), (caja[2], caja[3]), (caja[0], caja[3]))]
                caja = (min(p[0] for p in esq), min(p[1] for p in esq), max(p[0] for p in esq), max(p[1] for p in esq))
            out.append(("text", caja, t, giro))
        elif tipo == "line":
            out.append(("seg", (_f(a, "x1"), _f(a, "y1"), _f(a, "x2"), _f(a, "y2")), "line"))
        elif tipo == "rect":
            x, y, w, h = _f(a, "x"), _f(a, "y"), _f(a, "width"), _f(a, "height")
            out.append(("rect", (x, y, x + w, y + h), _opaco(a), _cubre(a)))
            if _borde_visible(a):
                for s in _lados([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True):
                    out.append(("seg", s, "rect edge"))
        elif tipo == "path":
            d = a.get("d", "")
            if re.search(r"[^MLZmlz\d\s,.\-eE]", d) or re.search(r"[mlz]", d):
                raise NoMedible(f"a <path> with commands this measure does not read: {d[:40]!r}")
            for trozo in re.split(r"[Zz]", d):
                pts = [(float(px), float(py)) for px, py in re.findall(rf"[ML]\s*({_NUM})[ ,]\s*({_NUM})", trozo)]
                for s in _lados(pts, False):
                    out.append(("seg", s, "path"))
        elif tipo in ("polygon", "polyline"):
            nums = [float(v) for v in re.findall(_NUM, a.get("points", ""))]
            pts = list(zip(nums[0::2], nums[1::2]))
            if tipo == "polygon" and len(pts) > 2:
                out.append(("poly", pts, _opaco(a), _cubre(a)))
            if tipo == "polyline" or _borde_visible(a):
                for s in _lados(pts, tipo == "polygon"):
                    out.append(("seg", s, tipo))
        elif tipo == "circle":
            cx, cy, r = _f(a, "cx"), _f(a, "cy"), _f(a, "r")
            pts = [(cx + r * math.cos(k * math.pi / 4), cy + r * math.sin(k * math.pi / 4)) for k in range(8)]
            for s in _lados(pts, True):
                out.append(("seg", s, "circle"))
    return out


def _corta(seg, caja, holgura=0.5) -> bool:
    """¿El segmento entra en la caja (encogida `holgura` px)? Liang–Barsky."""
    x1, y1, x2, y2 = seg
    bx0, by0, bx1, by1 = caja[0] + holgura, caja[1] + holgura, caja[2] - holgura, caja[3] - holgura
    if bx0 >= bx1 or by0 >= by1:
        return False
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - bx0), (dx, bx1 - x1), (-dy, y1 - by0), (dy, by1 - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def _dentro(a, b) -> bool:
    return a[0] >= b[0] - 0.01 and a[1] >= b[1] - 0.01 and a[2] <= b[2] + 0.01 and a[3] <= b[3] + 0.01


def _cruza(seg, caja, giro) -> bool:
    """¿El trazo entra en el texto? Uno girado se mide en SU marco (la caja que lo envuelve daría choques falsos)."""
    if not giro:
        return _corta(seg, caja)
    c0, ang, cx, cy = giro
    p = _girar(seg[0], seg[1], -ang, cx, cy)
    q = _girar(seg[2], seg[3], -ang, cx, cy)
    return _corta((p[0], p[1], q[0], q[1]), c0)


def _pisan(a, b) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > 0.5 and min(a[3], b[3]) - max(a[1], b[1]) > 0.5


def vista(svg: str):
    """(x, y, ancho, alto) del `viewBox`, o None."""
    m = _VB.search(svg)
    return tuple(float(g) for g in m.groups()) if m else None


def _fuera(caja, vb) -> bool:
    vx, vy, vw, vh = vb
    return caja[0] < vx - 0.5 or caja[2] > vx + vw + 0.5 or caja[1] < vy - 0.5 or caja[3] > vy + vh + 0.5


def choques(svg: str) -> list:
    """Los choques del dibujo (vacía = nada se cruza). Lanza `NoMedible` si hay algo que no sabe medir."""
    ps = piezas(svg)
    out = []
    vb = vista(svg)
    for i, pz in enumerate(ps):
        if pz[0] != "text":
            continue
        _, caja, txt, giro = pz
        if vb and _fuera(caja, vb):
            out.append(f"«{txt}» is outside the drawing ({tuple(round(v, 1) for v in caja)} in {vb[2]:g}×{vb[3]:g})")
        # Un trazo pintado ANTES puede estar tapado; uno pintado DESPUÉS va encima del texto: choca siempre
        for j in range(len(ps)):
            tj, cj, ej = ps[j][:3]
            if j == i or tj != "seg" or not _cruza(cj, caja, giro):
                continue
            if j < i and any(_tapa(ps[k], caja) for k in range(j + 1, i)):
                continue
            out.append(f"«{txt}» crosses a line ({ej} {tuple(round(v, 1) for v in cj)})")
        for j in range(i + 1, len(ps)):
            if ps[j][0] == "text" and _pisan(caja, ps[j][1]):
                out.append(f"«{txt}» and «{ps[j][2]}» overlap")
            elif ps[j][0] in ("rect", "poly") and ps[j][3] and _toca(ps[j], caja):
                out.append(f"«{txt}» is under a shape painted after it ({ps[j][0]})")
                break
    return out


def libre(parcial: str, caja, margen: float = 1.0) -> bool:
    """¿La caja de un rótulo NUEVO queda libre de todo lo ya dibujado en `parcial` (trazos, textos y el borde)?
    `margen` = el aire mínimo que se le deja alrededor."""
    c = (caja[0] - margen, caja[1] - margen, caja[2] + margen, caja[3] + margen)
    vb = vista(parcial)
    if vb and _fuera(caja, vb):
        return False
    for pz in piezas(parcial):
        if pz[0] == "seg" and _corta(pz[1], c, holgura=0):
            return False
        if pz[0] == "text" and _pisan(c, pz[1]):
            return False
    return True


def colocar(parcial, candidatos, texto, tam, negrita=False, ancla="middle", margen=1.0):
    """El primer (x, y) de `candidatos` (línea base, con `ancla`) donde el rótulo no toca nada de `parcial` (el SVG
    dibujado hasta ahora, con su `<svg viewBox>`); si ninguno está libre, el PRIMERO (el sitio de siempre)."""
    if isinstance(parcial, (list, tuple)):
        parcial = "".join(parcial)
    for x, y in candidatos:
        if libre(parcial, caja_texto(x, y, texto, tam, negrita, ancla), margen):
            return x, y
    return candidatos[0]


def _base(cx, cy, tam):
    """Centro de la caja → (x, línea base) con `text-anchor="middle"`."""
    return cx, cy + 0.25 * tam


def junto_a_linea(x1, y1, x2, y2, texto, tam, negrita=False, t=0.5, lado=1, hueco=2.5):
    """(x, línea base) de un rótulo `middle` al lado del segmento, en la fracción `t`, sin tocarlo: la caja se aparta
    por la normal lo justo, (w/2)·|nx| + (h/2)·|ny| + `hueco`. `lado` = 1 la normal que SUBE en pantalla, −1 la otra."""
    w, h = texto_svg.ancho(texto, tam, negrita), 0.94 * tam
    L = math.hypot(x2 - x1, y2 - y1) or 1.0
    nx, ny = -(y2 - y1) / L, (x2 - x1) / L
    if (ny > 0) == (lado > 0):
        nx, ny = -nx, -ny
    d = (w / 2) * abs(nx) + (h / 2) * abs(ny) + hueco
    return _base(x1 + (x2 - x1) * t + nx * d, y1 + (y2 - y1) * t + ny * d, tam)


def a_lo_largo(x1, y1, x2, y2, texto, tam, negrita=False, lados=(1, -1), ts=(0.5, 0.4, 0.6, 0.3, 0.7),
               huecos=(2.5, 7, 14, 22)):
    """Sitios para el valor de una línea, del mejor (en medio, del lado preferido) al peor."""
    return [junto_a_linea(x1, y1, x2, y2, texto, tam, negrita, t, lado, hu)
            for hu in huecos for t in ts for lado in lados]


def alrededor(px, py, texto, tam, negrita=False, r=6.0, orden=("der", "izq", "abajo", "arriba"), pasos=(1.0, 2.0)):
    """Sitios para el rótulo de un PUNTO (un plomo, P): a cada lado a `r` px del punto, luego en diagonal, luego
    más lejos (`pasos` = los múltiplos de `r`). Todos con `text-anchor="middle"`."""
    w, h = texto_svg.ancho(texto, tam, negrita), 0.94 * tam
    out = []
    for k in pasos:
        dx, dy = r * k + w / 2, r * k + h / 2
        lados = {"der": (dx, 0), "izq": (-dx, 0), "abajo": (0, dy), "arriba": (0, -dy),
                 "der-arriba": (dx, -dy), "izq-arriba": (-dx, -dy), "der-abajo": (dx, dy), "izq-abajo": (-dx, dy)}
        resto = [o for o in lados if o not in orden]
        out += [_base(px + lados[o][0], py + lados[o][1], tam) for o in list(orden) + resto]
    return out


def poner(p: list, rotulos: list) -> None:
    """Pinta AL FINAL los rótulos que dependen de dónde caen las formas: cada uno en su primer sitio libre de todo lo
    ya pintado (incluidos los rótulos anteriores de la lista). `rotulos` = [(candidatos, texto_svg, tam, negrita,
    atributos)]: `texto_svg` va ya escapado; `atributos`, el resto del `<text>` (fill, letter-spacing…)."""
    for candidatos, texto, tam, negrita, attrs in rotulos:
        x, y = colocar(p, candidatos, _txt(texto), tam, negrita)
        grueso = ' font-weight="bold"' if negrita else ""
        p.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" font-size="{tam:g}"{grueso} {attrs}>{texto}</text>')


def poner_bloque(p: list, anclas: list, lineas: list, interlinea: float) -> None:
    """Un rótulo de VARIAS líneas que van juntas («P» y «template»): en la primera ancla donde TODAS quedan libres.
    `anclas` = [(x, y de la línea base de la primera, "start" | "end" | "middle")]; `lineas` = [(texto_svg, tam, negrita,
    atributos)]. Si ninguna está libre, la primera (el sitio de siempre)."""
    parcial = "".join(p)
    elegida = anclas[0]
    for x, y, ancla in anclas:
        if all(libre(parcial, caja_texto(x, y + i * interlinea, _txt(tx), tam, neg, ancla))
               for i, (tx, tam, neg, _a) in enumerate(lineas)):
            elegida = (x, y, ancla)
            break
    x, y, ancla = elegida
    for i, (tx, tam, neg, attrs) in enumerate(lineas):
        grueso = ' font-weight="bold"' if neg else ""
        p.append(f'<text x="{x:.1f}" y="{y + i * interlinea:.1f}" text-anchor="{ancla}" font-size="{tam:g}"{grueso} '
                 f'{attrs}>{tx}</text>')
