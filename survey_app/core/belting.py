"""
Belting — altura a la que dejar la cabina (por debajo del FFL del piso más alto)
para instalar los belts, respetando el recorrido de diseño.

Datos:
  Del plano:   HGP (striker↔buffer del contrapeso con la cabina en el último piso), HQ (travel height).
  Del usuario: HGPR (distancia REAL striker↔buffer del contrapeso).  → por elevador.

Cálculo (todo en mm; HGP/HGPR/HQ/DSTS en mm):
  DSTS = HGPR − HGP − (HQ/1000)
  · HQ/1000 = elongación del belt sobre el recorrido (≈0.1% del travel).
  · DSTS > 0 = cuánto BAJA la cabina respecto al FFL del piso más alto.
"""

from core.i18n import d as _d
from core import ascensores, texto_svg
from core.num import cota, medida          # v762 · A4


def compute_dsts(hgp, hq, hgpr) -> float:
    return float(hgpr) - float(hgp) - float(hq) / 1000.0


def compute_belting(hgp, hq, hgpr_list) -> list:
    """DSTS por elevador. hgpr_list = lista de HGPR (uno por elevador)."""
    out = []
    for i, h in enumerate(hgpr_list):
        # ⚠️ v763 · a la CENTÉSIMA, como la cota (A4): HQ/1000 lleva tres decimales (14045 → 14.045) y a 1 decimal
        # el DSTS de 120 − 85 − 14.045 salía «21.0» en vez de 20.96 (visto al medir v762)
        out.append({"elevador": i + 1, "hgpr": float(h),
                    "dsts": round(compute_dsts(hgp, hq, h), 2)})
    return out


def _nombre_lift(nombres, n) -> str:
    """v753 · #36/#40: el ascensor `n` (1, 2…) con el nombre del plano si lo da («Lift 1B.2»), si no «Lift n».
    SIN escapar: lo escapa quien lo pinta (`texto_svg.ajustado` / `cabe`)."""
    nombres = list(nombres or [])
    try:
        n = int(n)
    except (TypeError, ValueError):
        return str(n)
    return ascensores.rotulo(nombres, n - 1, _d) if n > 0 else _d("Lift {n}", n=n)       # v771 · la regla, en un sitio


def belting_svg(results: list, proyecto: str = "", nombres=None) -> str:
    """Diagrama por elevador (v183, replanteado).

    DSTS es la posición CON SIGNO de la cabina respecto al FFL del piso más alto:
    DSTS > 0 = la cabina baja esa distancia POR DEBAJO del FFL; DSTS < 0 = queda
    POR ENCIMA. El dibujo antiguo ponía la cabina siempre debajo en una posición
    fija, contradiciendo a la tabla y sin reflejar la magnitud. Ahora el FFL es la
    línea de referencia común y cada cabina se coloca a su DSTS con signo, a escala
    ampliada común para comparar entre elevadores. Sin <marker>/<defs> (compat)."""
    results = results or []
    n = max(1, len(results))
    RED, AMBER, CABF, CABS = "#c0392b", "#b5731a", "#dbe6f2", "#2e6da4"
    GRID, INK, MUT = "#e6e9ef", "#333333", "#8a8f99"

    colw = 150
    ML = 24
    # ⚠️ v534 · El dibujo no puede ser más estrecho que su TÍTULO. Con 1 ascensor medía
    # 198 de ancho y el título pide ~350: salía cortado por la derecha (visto en
    # producción; con 2 también). Con menos de 3 ascensores las columnas se centran.
    VW = max(470, ML * 2 + n * colw)
    X0 = (VW - n * colw) / 2.0          # margen izquierdo de la primera columna
    VH = 300
    y_ffl = 134            # línea FFL común (referencia)
    BAND = 66              # px del mayor |DSTS|
    cab_h = 44
    frame_top, frame_bot = 58, 252

    dstss = [float(r["dsts"]) for r in results]
    maxabs = max((abs(d) for d in dstss), default=0.0)
    esc = (BAND / maxabs) if maxabs > 0.05 else 0.0     # mm → px

    p = [f'<svg viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" '
         f'style="width:100%;max-width:{VW}px;font-family:Arial,Helvetica,sans-serif;'
         f'display:block;margin:0 auto">',
         f'<rect x="0" y="0" width="{VW}" height="{VH}" fill="#ffffff"/>',
         f'<text x="18" y="22" font-size="12" fill="#1a3a5c" font-weight="bold">'
         f'{_d("BELTING — car position relative to the FFL of the top floor")}</text>',
         f'<text x="18" y="36" font-size="8.5" fill="{MUT}">'
         f'{_d("DSTS = how far the car goes down (+, below) or up (-, above)")} · '
         f'{_d("position at enlarged scale")}</text>']
    if proyecto:
        # v534 · El nombre de la obra va en SU línea: a la derecha del título se pisaba
        # con él hasta con 3 ascensores (el título ocupa 350 de los 498).
        # v595 · MEDIDO: un nombre largo se salía por la izquierda del dibujo (como v590-v594).
        p.append(f'<text x="{VW-18}" y="50" text-anchor="end" font-size="9" '
                 f'fill="#1f2937" font-weight="bold">{texto_svg.cabe(proyecto, VW - 126, 9, True)}</text>')

    # ── FFL: línea de referencia común a todos los elevadores ──
    p.append(f'<line x1="{ML}" y1="{y_ffl}" x2="{VW-ML}" y2="{y_ffl}" '
             f'stroke="{RED}" stroke-width="2"/>')
    # v776 · HER-14: el rótulo de la línea, arriba con una muestra: junto a ella lo cruzaba la cota del primer ascensor si subía
    p.append(f'<line x1="18" y1="47" x2="32" y2="47" stroke="{RED}" stroke-width="2"/>')
    p.append(f'<text x="37" y="50" font-size="8.5" fill="{RED}" '
             f'font-weight="bold">FFL {_d("top floor")}</text>')

    for i, r in enumerate(results):
        x0 = X0 + i * colw
        w = colw - 34
        cx = x0 + w / 2
        dsts = float(r["dsts"])
        hgpr = float(r.get("hgpr", 0))
        roof = y_ffl + dsts * esc            # techo de la cabina (con signo)

        # marco del hueco (guía)
        p.append(f'<rect x="{x0:.1f}" y="{frame_top}" width="{w:.1f}" '
                 f'height="{frame_bot-frame_top}" fill="none" stroke="{GRID}" '
                 f'stroke-width="1"/>')
        # cabina, colocada a su DSTS
        cabw = w - 46
        p.append(f'<rect x="{cx-cabw/2:.1f}" y="{roof:.1f}" width="{cabw:.1f}" '
                 f'height="{cab_h}" rx="3" fill="{CABF}" stroke="{CABS}" '
                 f'stroke-width="1.2"/>')
        p.append(f'<text x="{cx:.1f}" y="{roof+cab_h/2+3:.1f}" text-anchor="middle" '
                 f'font-size="9" fill="{CABS}">{_d("Car")}</text>')

        # cota DSTS: del FFL al techo de la cabina (línea; el valor va al pie
        # para no solaparse con la cabina cuando el DSTS es pequeño/negativo)
        dimx = x0 + 12
        if abs(roof - y_ffl) > 1:
            ya, yb = (y_ffl, roof) if roof >= y_ffl else (roof, y_ffl)
            p.append(f'<line x1="{dimx:.1f}" y1="{ya:.1f}" x2="{dimx:.1f}" y2="{yb:.1f}" '
                     f'stroke="{AMBER}" stroke-width="1.3"/>')
            for yy in (ya, yb):
                p.append(f'<line x1="{dimx-3:.1f}" y1="{yy:.1f}" x2="{dimx+3:.1f}" '
                         f'y2="{yy:.1f}" stroke="{AMBER}" stroke-width="1.3"/>')

        # etiquetas al pie (línea base fija, alineadas entre elevadores)
        if dsts > 0.005:                              # v763 · a la centésima, como la cifra (era 0.05)
            _dir, _dc = _d("below FFL"), RED
        elif dsts < -0.005:
            _dir, _dc = _d("above FFL"), CABS
        else:
            _dir, _dc = _d("at FFL"), MUT
        _fs, _nom = texto_svg.ajustado(_nombre_lift(nombres, r["elevador"]), colw - 12, 9.5, True)   # v753 · del plano
        p.append(f'<text x="{cx:.1f}" y="266" text-anchor="middle" font-size="{_fs:g}" '
                 f'fill="{INK}" font-weight="bold">{_nom}</text>')   # v595 · era «Elevator»
        p.append(f'<text x="{cx:.1f}" y="279" text-anchor="middle" font-size="9" '
                 f'fill="{_dc}" font-weight="bold">DSTS {cota(dsts, 1)} mm</text>')   # v596 · un decimal, como la tabla
        p.append(f'<text x="{cx:.1f}" y="290" text-anchor="middle" font-size="7.5" '
                 f'fill="{MUT}">{_dir} · HGPR {cota(hgpr, 1)}</text>')   # v597 · un decimal, como la tabla

    p.append("</svg>")
    return "".join(p)


# ═════════════════════════════════════════════════════════════════════════════════════════════════
# CASO II (v738) · el contrapeso ARRIBA y la cabina ABAJO (spec del usuario, 08/12/2026: «Belting Case II —
# CW striker distance»). Se deja el contrapeso a DTFFLCWS por debajo del FFL del último piso antes de instalar las STM:
#
#   DTFFLCWS = [HSG − (HSS2 + HP)] − [E + HGP] ± DCSFFLP
#   B = HSG − (HSS2 + HP)      FFL del foso → parte de arriba del buffer del contrapeso
#   A = B − (E + HGP)          la fórmula de Schindler (STM installation, preparation), antes del ajuste
#   E = la elongación de las STM, por TABLA con HQ en METROS (no la HQ/1000 del caso I: decidido, «solo el caso 2»)
#   DCSFFLP = lo MEDIDO: el sill de la cabina contra el del rellano del foso; + encima, − debajo, 0 a nivel
# Con la tolerancia del HGP («250 −30/0»: puede bajar a 220) el resultado sube lo mismo: A + tol.
# ═════════════════════════════════════════════════════════════════════════════════════════════════
TABLA_E = ((30, 45), (60, 70), (90, 95), (120, 115), (150, 140))     # HQ ≤ m → E mm (Schindler, STM prep.)
HQ_MAX_TABLA_M = TABLA_E[-1][0]                                       # más arriba: aviso y E a mano (decidido)
POSICIONES = ("Above", "Level", "Below")       # DATO (como `rc_caso`): la pantalla los traduce con `t()`
_SIGNO = {"Above": 1, "Level": 0, "Below": -1}


def tolerancia_mal(hgp, tol) -> bool:
    """¿La tolerancia de menos del HGP es mayor que él? (caso II: dejaría un HGP mínimo negativo). La pantalla y el asistente."""
    return medida(tol) > 0 and medida(hgp) > 0 and medida(tol) >= medida(hgp)


def por_encima(r) -> list:
    """Los ascensores (0…) cuyo DTFFLCWS sale 0 o menos: el striker quedaría a la altura del FFL de arriba, o por encima."""
    return [int(f["elevador"]) - 1 for f in (r or {}).get("filas") or [] if float(f["dtf"]) <= 0]


def elongacion(hq_mm) -> tuple:
    """`(E mm, tope m)` del primer tramo de la tabla con HQ —en METROS— ≤ tope. Sin HQ, o pasados los 150 m de la
    tabla: `(None, None)` (la E va a mano)."""
    try:
        hq_m = float(hq_mm) / 1000.0
    except (TypeError, ValueError):
        return None, None
    if hq_m <= 0:
        return None, None
    for tope, e in TABLA_E:
        if hq_m <= tope:
            return float(e), tope
    return None, None


def dcs_medido(pos, dcs) -> float:
    """El DCSFFLP que cuenta: 0 a nivel (aunque la casilla traiga otra cosa), y siempre en positivo."""
    return 0.0 if pos == "Level" else abs(float(dcs or 0))


def compute_caso2(hsg, hss2, hp, hgp, hgp_tol, e, lifts) -> dict:
    """El caso II por ascensor. `lifts` = [(posición del sill de la cabina, DCSFFLP)], uno por ascensor; `e` = la
    elongación (de `elongacion` o a mano). Todo en mm, a la centésima (v763: era al décimo, A4)."""
    hsg, hss2, hp, hgp, e = (float(x or 0) for x in (hsg, hss2, hp, hgp, e))
    tol = abs(float(hgp_tol or 0))
    buf = hss2 + hp
    b = hsg - buf
    a = b - (e + hgp)
    a_tol = a + tol                                  # = B − (E + (HGP − tol)): el HGP en su mínimo
    filas = []
    for i, (pos, dcs) in enumerate(lifts):
        m = dcs_medido(pos, dcs)
        s = _SIGNO.get(pos, 0) * m
        filas.append({"elevador": i + 1, "pos": pos, "dcs": round(m, 2),
                      "dtf": round(a + s, 2), "dtf_tol": round(a_tol + s, 2)})
    return {"buf": round(buf, 2), "b": round(b, 2), "a": round(a, 2), "a_tol": round(a_tol, 2),
            "e": e, "tol": round(tol, 2), "filas": filas}


def mm_txt(x) -> str:
    """Una medida tal cual: «410» si es entera, «410.5» si no (en el dibujo y las cifras: un «410» de un 410,5
    escondería medio milímetro que la tabla sí enseña). v762 · A4: `num.cota` (hasta 2 decimales, como todas)."""
    return cota(x if x not in (None, "") else 0)


# Del cuadro «Set the CW striker at» del dibujo caben estas líneas sin pisar el corte del recorrido; con más
# ascensores, las primeras y «+N more» (la tabla y el PDF los traen todos).
_LINEAS_CUADRO = 3        # v776 · HER-14: con 4 el cuadro tapaba «CW striker»

# v739 · lo mínimo que se DIBUJA (px) del pedestal (HSS2), del buffer (HP), del tramo HGP + E sobre el buffer y de A:
# a escala salían de 1 a 14 px con los planos reales. Con estos mínimos las 2 líneas del striker, HP y HSS2 caben
# debajo de la línea del striker sin moverse (HSS2 en yF − 3), y la etiqueta de A dentro del foso.
_MIN_PED, _MIN_BUF, _MIN_SOBRE, _MIN_A = 12.0, 12.0, 26.0, 20.0


def _alturas_foso(reales, minimos, total: float) -> list:
    """Las alturas DIBUJADAS de los tramos del foso: cada uno al menos su mínimo (si mide algo) y, si así se pasan del
    foso (`total`), lo que sobra se descuenta de los tramos que tienen holgura, en proporción a ella.

    ⚠️ Sin el descuento, ampliar HGP + E con A de 5 mm (foso de 1100 con 965 de buffer) subía el striker POR ENCIMA
    del FFL del foso, encima de la cota DCSFFLP."""
    h = [max(v, m) if v > 0 else 0.0 for v, m in zip(reales, minimos)]
    exceso = sum(h) - total
    holgura = [max(0.0, x - m) for x, m in zip(h, minimos)]
    if exceso > 0 and sum(holgura) > 0:
        f = min(1.0, exceso / sum(holgura))
        h = [x - f * hg for x, hg in zip(h, holgura)]
    return h


def _pila_etiquetas(items, arriba: float, abajo: float) -> list:
    """Las líneas base de unas etiquetas apiladas en vertical (`items` = [(y deseada, tamaño de letra)], de arriba
    abajo) repartidas sin montarse y dentro de [arriba, abajo]: cada una lo más cerca posible de lo suyo.

    La caja de un texto en Arial va de 0,905·tam por encima de la línea base a 0,212·tam por debajo (lo que mide
    `getBBox` en el navegador); entre dos, 1 px de aire. Primero baja las que pisan a la de encima, luego sube desde
    `abajo` y por último vuelve a bajar desde `arriba` (si no caben, gana no montarse)."""
    ys = [float(y) for y, _ in items]
    sep = [0.212 * items[i - 1][1] + 0.905 * items[i][1] + 1.0 for i in range(1, len(items))]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + sep[i - 1])
    if ys:
        ys[-1] = min(ys[-1], abajo)
    for i in range(len(ys) - 2, -1, -1):
        ys[i] = min(ys[i], ys[i + 1] - sep[i])
    if ys:
        ys[0] = max(ys[0], arriba)
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + sep[i - 1])
    return ys


def caso2_svg(r: dict, hsg, hss2, hp, hgp, hq_mm, proyecto: str = "", e_tope=None, nombres=None) -> str:
    """El dibujo del caso II (la maqueta del 08/12, `C:\\CopeX\\diseno\\belting_caso2`): arriba el FFL del último piso,
    el contrapeso y la cota DTFFLCWS; un corte (el recorrido, HQ, no va a escala); abajo, A ESCALA, el FFL del foso,
    la cabina con su sill (DCSFFLP), el foso (HSG), el pedestal (HSS2) y el buffer (HP), B y la A medida desde el FFL
    del foso hasta donde queda el striker con la cabina arriba (HGP + E sobre el buffer). `e_tope` = el tramo de la
    tabla (None = E a mano). Sin <marker>/<defs> (compat. svglib, como el caso I)."""
    RED, AMBER, CABF, CABS = "#c0392b", "#b5731a", "#dbe6f2", "#2e6da4"
    INK, MUT, NAVY = "#333333", "#8a8f99", "#1a3a5c"
    VW, VH = 540, 500
    XL, XR = 96, 430                                  # las paredes del hueco
    hsg, hss2, hp, hgp, hq_mm = (float(x or 0) for x in (hsg, hss2, hp, hgp, hq_mm))
    tol = float(r.get("tol") or 0)
    _a, _at, _b, _e = mm_txt(r["a"]), mm_txt(r["a_tol"]), mm_txt(r["b"]), mm_txt(r["e"])
    p = [f'<svg viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" style="width:100%;'
         f'max-width:{int(VW * 1.4)}px;font-family:Arial,Helvetica,sans-serif;display:block;margin:0 auto">',
         f'<rect x="0" y="0" width="{VW}" height="{VH}" fill="#ffffff"/>',
         f'<text x="18" y="22" font-size="12" fill="{NAVY}" font-weight="bold">'
         f'{_d("BELTING CASE II — counterweight at the top, car at the bottom")}</text>',
         f'<text x="18" y="36" font-size="8.5" fill="{MUT}">'
         f'{_d("DTFFLCWS = from the FFL of the top floor down to the CW striker · pit to scale, travel not to scale")}'
         f'</text>']
    if proyecto:
        _nom = texto_svg.cabe(proyecto, VW - 36, 9, True)      # (escapado, como en el caso I)
        p.append(f'<text x="{VW-18}" y="50" text-anchor="end" font-size="9" fill="#1f2937" font-weight="bold">'
                 f'{_nom}</text>')
    for x in (XL, XR):
        p.append(f'<line x1="{x}" y1="62" x2="{x}" y2="202" stroke="{INK}" stroke-width="1.6"/>')
        p.append(f'<line x1="{x}" y1="222" x2="{x}" y2="440" stroke="{INK}" stroke-width="1.6"/>')
    # ── arriba: el FFL del último piso y el contrapeso
    yT = 96
    p.append(f'<line x1="40" y1="{yT}" x2="{VW-40}" y2="{yT}" stroke="{NAVY}" stroke-width="1.2" '
             f'stroke-dasharray="6 4"/>')
    p.append(f'<text x="18" y="{yT-5}" font-size="9" fill="{NAVY}" font-weight="bold">FFL TOP</text>')
    xc0, xc1 = 330, 392
    xb = (xc0 + xc1) / 2
    p.append(f'<line x1="{xb}" y1="62" x2="{xb}" y2="122" stroke="{MUT}" stroke-width="1.2"/>')
    p.append(f'<text x="{xb+4}" y="74" font-size="7.5" fill="{MUT}">STM</text>')
    p.append(f'<rect x="{xc0}" y="122" width="{xc1-xc0}" height="54" fill="#eef0f3" stroke="#555" stroke-width="1.2"/>')
    p.append(f'<text x="{xb}" y="152" text-anchor="middle" font-size="9" fill="{INK}" font-weight="bold">CW</text>')
    p.append(f'<rect x="{xb-9}" y="176" width="18" height="7" fill="{RED}"/>')
    p.append(f'<text x="{xc0-4}" y="183" text-anchor="end" font-size="8" fill="{RED}">{_d("CW striker")}</text>')
    xa = 412
    p.append(f'<line x1="{xa}" y1="{yT}" x2="{xa}" y2="183" stroke="{RED}" stroke-width="1.4"/>')
    for y, s in ((yT, 1), (183, -1)):
        p.append(f'<polygon points="{xa},{y} {xa-4},{y+7*s} {xa+4},{y+7*s}" fill="{RED}"/>')
    p.append(f'<text x="{XR+8}" y="132" font-size="10" fill="{RED}" font-weight="bold">DTFFLCWS</text>')
    p.append(f'<text x="{XR+8}" y="146" font-size="9.5" fill="{RED}">{_a} ± DCSFFLP</text>')
    if tol > 0:
        p.append(f'<text x="{XR+8}" y="159" font-size="8" fill="{MUT}">(HGP −{mm_txt(tol)}: {_at})</text>')
    # el resultado por ascensor, en el hueco libre de arriba a la izquierda (la cabina está abajo)
    filas = r.get("filas") or []
    _ver = filas if len(filas) <= _LINEAS_CUADRO else filas[:_LINEAS_CUADRO - 1]
    _n = len(_ver) + (1 if len(_ver) < len(filas) else 0)
    p.append(f'<rect x="{XL+10}" y="108" width="196" height="{22+14*_n}" rx="5" fill="#fbf3f2" stroke="#e7c3bf"/>')
    p.append(f'<text x="{XL+20}" y="124" font-size="9" fill="{RED}" font-weight="bold">'
             f'{_d("Set the CW striker at:")}</text>')
    for i, f in enumerate(_ver):
        _pos = {"Above": _d("car sill {x} above", x=mm_txt(f["dcs"])),
                "Below": _d("car sill {x} below", x=mm_txt(f["dcs"]))}.get(f["pos"], _d("car sill level"))
        # v753 · #36/#40: con el nombre del plano («Lift 1B.2 (West)»). La línea entera cabe en el cuadro (176 px):
        # la letra baja hasta 7 y, si ni así, el NOMBRE se corta con «…» (la cifra y el sill no se cortan nunca)
        _nom = _nombre_lift(nombres, f["elevador"])
        _cifra, _resto = f"{cota(float(f['dtf']), 1)} mm", f" · {_pos}"
        _fs = 9.0
        while _fs > 7 and (texto_svg.ancho(_nom + ": ", _fs) + texto_svg.ancho(_cifra, _fs, True)
                           + texto_svg.ancho(_resto, _fs)) > 176:
            _fs -= 0.5
        _nom = texto_svg.cabe(_nom, 176 - texto_svg.ancho(": ", _fs) - texto_svg.ancho(_cifra, _fs, True)
                              - texto_svg.ancho(_resto, _fs), _fs)
        p.append(f'<text x="{XL+20}" y="{139+14*i}" font-size="{_fs:g}" fill="{INK}">'
                 f'{_nom}: <tspan font-weight="bold">{_cifra}</tspan>'
                 f' · {_pos}</text>')
    if len(_ver) < len(filas):
        p.append(f'<text x="{XL+20}" y="{139+14*len(_ver)}" font-size="8.5" fill="{MUT}">'
                 f'{_d("+{n} more — see the table", n=len(filas) - len(_ver))}</text>')
    # el corte: el recorrido no va a escala
    for y in (204, 212):
        p.append(f'<polyline points="{XL-14},{y} {XL+40},{y} {XL+48},{y-6} {XL+56},{y+6} {XL+64},{y} {XR+14},{y}" '
                 f'fill="none" stroke="{MUT}" stroke-width="1"/>')
    p.append(f'<text x="{(XL+XR)/2+30}" y="200" text-anchor="middle" font-size="8.5" fill="{MUT}">'
             f'HQ = {cota(hq_mm, miles=True)} mm ({hq_mm/1000:.3f} m) · {_d("travel")}</text>')
    # ── abajo, A ESCALA: el FFL del foso, la cabina, el foso y el buffer del contrapeso
    yP = 300
    k = 120.0 / hsg if hsg > 0 else 0.0               # px por mm: el foso, 120 px

    def _y(v):                                        # dentro del dibujo, aunque los datos no cuadren
        return max(226.0, min(440.0, v))
    yF = yP + 120.0
    # ⚠️ v739 · con los buffers de los planos reales (HSS2 de 15 a 390, HP de 80, HGP + E de 130 en fosos de 1100 a
    # 2610) el pedestal, el buffer y el tramo HGP + E quedaban de 1 a 14 px A ESCALA y sus 5 etiquetas caían en la
    # misma franja, montadas (y HP/HSS2 sobre la línea de A): el guardián solo probaba el ejemplo de la spec. Las
    # piezas finas se AMPLÍAN a un mínimo (y el subtítulo lo dice) y las etiquetas van en una pila (`_pila_etiquetas`).
    _reales = [float(r["a"] or 0) * k, (hgp + float(r["e"] or 0)) * k, hp * k, hss2 * k]   # A, HGP + E, HP, HSS2
    _mins = [_MIN_A, _MIN_SOBRE, _MIN_BUF, _MIN_PED]
    if _reales[0] > 0:                                # cuadran: los 4 tramos suman el foso (120 px)
        _h = _alturas_foso(_reales, _mins, yF - yP)
    else:                                             # A ≤ 0 (avisado en pantalla): sin foso que repartir
        _h = [0.0] + _alturas_foso(_reales[1:], _mins[1:], 10 ** 9)
    h_sob, h_buf, h_ped = _h[1:]
    ampliado = any(v > 0 and abs(h - v) > 0.5 for h, v in zip(_h, _reales))
    yPed = _y(yF - h_ped)
    yBT = _y(yPed - h_buf)                            # la parte de arriba del buffer
    if ampliado:                                      # p[3] = el subtítulo (y=36): no todo el foso va a escala
        p[3] = (f'<text x="18" y="36" font-size="8.5" fill="{MUT}">'
                f'{_d("DTFFLCWS = from the FFL of the top floor down to the CW striker · pit to scale (thin parts enlarged), travel not to scale")}'
                f'</text>')
    p.append(f'<line x1="40" y1="{yP}" x2="{VW-40}" y2="{yP}" stroke="{NAVY}" stroke-width="1.2" '
             f'stroke-dasharray="6 4"/>')
    p.append(f'<text x="18" y="{yP-5}" font-size="9" fill="{NAVY}" font-weight="bold">FFL PIT</text>')
    xk0, xk1, dy = 116, 236, 7                        # la cabina, con el sill un poco por encima (DCSFFLP)
    p.append(f'<rect x="{xk0}" y="{yP-dy-62}" width="{xk1-xk0}" height="62" fill="{CABF}" stroke="{CABS}" '
             f'stroke-width="1.4"/>')
    p.append(f'<text x="{(xk0+xk1)/2}" y="{yP-dy-30}" text-anchor="middle" font-size="10" fill="{CABS}" '
             f'font-weight="bold">{_d("CAR")}</text>')
    p.append(f'<line x1="{xk1-34}" y1="{yP-dy}" x2="{xk1+4}" y2="{yP-dy}" stroke="{CABS}" stroke-width="2.4"/>')
    p.append(f'<text x="{xk1-38}" y="{yP-dy-4}" text-anchor="end" font-size="7.5" fill="{CABS}">'
             f'{_d("car sill")}</text>')
    p.append(f'<line x1="{xk1+10}" y1="{yP-dy}" x2="{xk1+10}" y2="{yP}" stroke="{AMBER}" stroke-width="1.4"/>')
    p.append(f'<text x="{xk1+15}" y="{yP-dy-12}" font-size="8" fill="{AMBER}" font-weight="bold">DCSFFLP</text>')
    p.append(f'<text x="{xk1+15}" y="{yP-dy-2}" font-size="7.5" fill="{AMBER}">{_d("above + · below −")}</text>')
    p.append(f'<line x1="{XL}" y1="{yF}" x2="{XR}" y2="{yF}" stroke="{INK}" stroke-width="2"/>')
    for x in range(XL, XR, 14):
        p.append(f'<line x1="{x}" y1="{yF}" x2="{x-8}" y2="{yF+8}" stroke="{MUT}" stroke-width="0.8"/>')
    p.append(f'<text x="{XL+6}" y="{yF-5}" font-size="8" fill="{MUT}">{_d("pit floor")}</text>')
    xh = 66                                           # HSG
    p.append(f'<line x1="{xh}" y1="{yP}" x2="{xh}" y2="{yF}" stroke="{INK}" stroke-width="1.1"/>')
    for y, s in ((yP, 1), (yF, -1)):
        p.append(f'<polygon points="{xh},{y} {xh-3.5},{y+6*s} {xh+3.5},{y+6*s}" fill="{INK}"/>')
    p.append(f'<text x="{xh-6}" y="{(yP+yF)/2-2}" text-anchor="end" font-size="9" fill="{INK}" '
             f'font-weight="bold">HSG</text>')
    p.append(f'<text x="{xh-6}" y="{(yP+yF)/2+10}" text-anchor="end" font-size="9" fill="{INK}">{mm_txt(hsg)}</text>')
    p.append(f'<rect x="{xb-22}" y="{yPed}" width="44" height="{yF-yPed}" fill="#d9dde3" stroke="#555"/>')
    p.append(f'<rect x="{xb-12}" y="{yBT}" width="24" height="{yPed-yBT}" fill="#f6e7cc" stroke="{AMBER}"/>')
    p.append(f'<text x="{xb}" y="{yF+20}" text-anchor="middle" font-size="7.5" fill="{MUT}">{_d("CW buffer")}</text>')
    p.append(f'<line x1="{xa}" y1="{yP}" x2="{xa}" y2="{yBT}" stroke="{NAVY}" stroke-width="1.3"/>')      # B
    for y, s in ((yP, 1), (yBT, -1)):
        p.append(f'<polygon points="{xa},{y} {xa-3.5},{y+6*s} {xa+3.5},{y+6*s}" fill="{NAVY}"/>')
    p.append(f'<line x1="{xb+12}" y1="{yBT}" x2="{xa+6}" y2="{yBT}" stroke="{NAVY}" stroke-width="0.8" '
             f'stroke-dasharray="3 3"/>')
    p.append(f'<text x="{XR+8}" y="{(yP+yBT)/2+3}" font-size="9.5" fill="{NAVY}" font-weight="bold">B {_b}</text>')
    p.append(f'<text x="{XR+8}" y="{(yP+yBT)/2+15}" font-size="7.5" fill="{MUT}">{_d("FFL pit → top of")}</text>')
    p.append(f'<text x="{XR+8}" y="{(yP+yBT)/2+25}" font-size="7.5" fill="{MUT}">{_d("the CW buffer")}</text>')
    # el striker con la cabina ARRIBA: HGP + E por encima del buffer → la misma A, desde el FFL del foso
    yS = _y(yBT - h_sob)
    xA = xb - 34
    # la línea del striker llega hasta la de A (en v738 empezaba 8 px a su derecha y A no «aterrizaba» en nada)
    p.append(f'<line x1="{xA}" y1="{yS}" x2="{xb+26}" y2="{yS}" stroke="{RED}" stroke-width="1.1" '
             f'stroke-dasharray="4 3"/>')
    p.append(f'<line x1="{xA}" y1="{yP}" x2="{xA}" y2="{yS}" stroke="{RED}" stroke-width="1.2"/>')
    # las 5 etiquetas, de arriba abajo, TODAS a la izquierda de la línea de A (en v738 HP y HSS2 la cruzaban) y
    # repartidas sin montarse dentro del foso; HP y HSS2 con una guía a su bloque
    xT = xA - 6
    _et = [((yP + yS) / 2 + 3, 9, RED, True, f"A {_a}"),
           (yS + 11, 7.5, RED, False, _d("CW striker with the car at the top")),
           (yS + 21, 7.5, MUT, False, _d("= HGP {h} + E {e} above the buffer", h=mm_txt(hgp), e=_e)),
           ((yBT + yPed) / 2 + 3, 8.5, AMBER, True, f"HP {mm_txt(hp)}"),
           ((yPed + yF) / 2 + 3, 8.5, INK, False, f"HSS2 {mm_txt(hss2)}")]
    _ys = _pila_etiquetas([(y, tam) for y, tam, *_ in _et], min(yP, yS) + 10, yF - 3)
    for (_o, tam, col, neg, txt), y in zip(_et, _ys):
        _neg = ' font-weight="bold"' if neg else ""
        p.append(f'<text x="{xT}" y="{y:.1f}" text-anchor="end" font-size="{tam}" fill="{col}"{_neg}>{txt}</text>')
    for y, (y0, y1, xbl) in zip(_ys[3:], ((yBT, yPed, xb - 12), (yPed, yF, xb - 22))):
        if y1 - y0 > 0:                               # la guía: del final del texto al borde de su bloque
            p.append(f'<line x1="{xT+3}" y1="{y-3:.1f}" x2="{xbl-2}" y2="{(y0+y1)/2:.1f}" stroke="{MUT}" '
                     f'stroke-width="0.6"/>')
    # la cuenta, abajo
    p.append(f'<text x="18" y="{VH-26}" font-size="9" fill="{INK}">A = B − (E + HGP) = {_b} − ({_e} + {mm_txt(hgp)})'
             f' = <tspan font-weight="bold">{_a}</tspan> · B = HSG − (HSS2 + HP) = {mm_txt(hsg)} − '
             f'({mm_txt(hss2)} + {mm_txt(hp)})</text>')
    # v763 · HQ en metros con sus tres decimales, como arriba y en la pantalla («14.045 m»; decía «14.0 m»)
    _orig = (_d("HQ {h} m ≤ {t} m", h=f"{hq_mm/1000:.3f}", t=e_tope) if e_tope else
             _d("by hand: HQ {h} m, over the {t} m of the table", h=f"{hq_mm/1000:.3f}", t=HQ_MAX_TABLA_M))
    _rango = (" · " + _d("with HGP −{t}: {x} ± DCSFFLP", t=mm_txt(tol), x=_at)) if tol > 0 else ""
    p.append(f'<text x="18" y="{VH-12}" font-size="9" fill="{INK}">E = {_e} mm ({_orig}) · DTFFLCWS = A ± DCSFFLP'
             f'{_rango}</text>')
    p.append("</svg>")
    return "".join(p)
