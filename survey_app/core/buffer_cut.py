"""
Corte de buffers (buffer cutting).

Del plano se lee HKP = distancia entre el striker de la cabina y el buffer de la
cabina cuando la cabina sirve el primer nivel. El usuario mide en obra el valor
real HKPR de cada buffer. El corte de cada buffer es:

    CutBuffer = HKP − HKPR

Todo en mm. Si CutBuffer < 0, no hay nada que cortar (el buffer real ya queda por
debajo del teórico → revisar en obra), se marca como aviso.

⚠️ v752 · Tres decisiones del tracker (14/12/2026):
  · D2: también el buffer del CONTRAPESO — HGP (el 2º valor de la fila «HKP/HGP» del plano) y el HGPR medido, con
    la MISMA cuenta. El resultado lo dice en `tipo` («car» / «cw») y `siglas()` da las letras de cada uno.
  · D4: un buffer HIDRÁULICO no se corta NUNCA. La misma diferencia dice cuántos mm de suplementos (shims) quitar de
    debajo (HKPR < HKP: el buffer está alto) o poner (HKPR > HKP: está bajo). `clase` = «std» / «hyd».
  · #46: un corte negativo ya no habla de cortar: «No cut — 40.0 mm below HKP: check it on site».
Cada buffer lleva su `accion` (cortar / debajo / ok; quitar / poner / ok) y `mm` (la cifra sin signo). Un cálculo
guardado antes de v752 no las trae: `accion()` la deduce (estándar y de cabina, como eran todos).
"""

from core.i18n import d as _d
from core import texto_svg
from core.num import cota                  # v762 · A4

# v763 · lo que se ve distinto de 0 a la centésima cuenta (era 0.05, para un decimal): con 0.05 salía «0.04» al lado de
# «No cut»; la cota y lo que se dice, de acuerdo (A4)
_TOL = 0.005


def _accion(cut: float, hidraulico: bool) -> str:
    if hidraulico:
        return "quitar" if cut > _TOL else ("poner" if cut < -_TOL else "ok")
    return "cortar" if cut > _TOL else ("debajo" if cut < -_TOL else "ok")


def compute_buffer_cut(hkp: float, hkpr_list: list, contrapeso: bool = False,
                       hidraulico: bool = False) -> dict:
    """hkp: valor del plano (HKP, o HGP si `contrapeso`). hkpr_list: el medido de cada buffer (HKPR / HGPR).
    Devuelve {'HKP', 'tipo', 'clase', 'buffers':[{'n','HKPR','CutBuffer','mm','accion','warn'}]}.
    ⚠️ Las claves «HKP»/«HKPR» se quedan para los dos tipos: los cálculos guardados y el asistente las leen."""
    hkp = float(hkp or 0)
    buffers = []
    for i, hkpr in enumerate(hkpr_list, start=1):
        v = float(hkpr or 0)
        # ⚠️ v763 · a la CENTÉSIMA, como la cota (A4): a 1 decimal, 440 − 420.25 salía «19.8» junto al «420.25»
        # (visto al medir v762)
        cut = round(hkp - v, 2)
        buffers.append({"n": i, "HKPR": v, "CutBuffer": cut, "mm": round(abs(cut), 2),
                        "accion": _accion(cut, hidraulico),
                        # «revisar en obra»: solo el estándar que queda por DEBAJO (el hidráulico se suplementa)
                        "warn": (not hidraulico) and cut < -_TOL})
    return {"HKP": hkp, "buffers": buffers, "tipo": "cw" if contrapeso else "car",
            "clase": "hyd" if hidraulico else "std"}


def es_hidraulico(res: dict) -> bool:
    return (res or {}).get("clase") == "hyd"


def es_contrapeso(res: dict) -> bool:
    return (res or {}).get("tipo") == "cw"


def siglas(res: dict) -> tuple:
    """(valor del plano, valor medido): («HKP», «HKPR») de la cabina o («HGP», «HGPR») del contrapeso."""
    return ("HGP", "HGPR") if es_contrapeso(res) else ("HKP", "HKPR")


def accion(b: dict, res: dict) -> str:
    a = (b or {}).get("accion")
    if a:
        return a
    try:
        cut = float((b or {}).get("CutBuffer") or 0)
    except (TypeError, ValueError):
        cut = 0.0
    return _accion(cut, es_hidraulico(res))


def mm(b: dict) -> float:
    try:
        return abs(float((b or {}).get("CutBuffer") or 0))
    except (TypeError, ValueError):
        return 0.0


def que_hacer(b: dict, res: dict, tr=_d) -> str:
    """La frase de lo que hay que hacer con ese buffer (la tabla, el PDF y el aviso). `tr` = `t` en pantalla."""
    a, x, s = accion(b, res), _m1(mm(b)), siglas(res)[0]
    if a == "cortar":
        return tr("Cut {x} mm", x=x)
    if a == "debajo":
        return tr("No cut — {x} mm below {s}: check it on site", x=x, s=s)
    if a == "quitar":
        return tr("Remove {x} mm of shims under the buffer", x=x)
    if a == "poner":
        return tr("Add {x} mm of shims under the buffer", x=x)
    if es_hidraulico(res):
        return tr("No shims to change — it is at {s}", s=s)
    return tr("No cut — it is at {s}", s=s)


def resumen_buffer(b: dict, res: dict) -> str:
    """Lo de cada buffer en el resumen guardado: el corte como siempre («Buffer 1: 20.0»), y lo demás en palabras."""
    a, x = accion(b, res), _m1(mm(b))
    if a == "cortar":
        return x
    if a == "debajo":
        return _d("no cut ({x} below)", x=x)
    if a == "quitar":
        return _d("remove {x} shims", x=x)
    if a == "poner":
        return _d("add {x} shims", x=x)
    return _d("no change") if es_hidraulico(res) else _d("no cut")


def _bajo_el_buffer(b: dict, res: dict) -> list:
    """Las líneas de debajo de cada buffer en el dibujo, tras «Buffer n» y el medido (la 1ª va en negrita)."""
    a, x, s = accion(b, res), _m1(mm(b)), siglas(res)[0]
    if a == "cortar":
        return [_d("cut {x}", x=x)]
    if a == "debajo":
        return [_d("no cut"), _d("{x} below {s}", x=x, s=s)]
    if a == "quitar":
        return [_d("remove shims"), f"{x} mm"]
    if a == "poner":
        return [_d("add shims"), f"{x} mm"]
    return [_d("no change") if es_hidraulico(res) else _d("no cut")]


# ══════════════════════════════════════════════════════════
#  Diagrama de cortes (v129)
# ══════════════════════════════════════════════════════════
def _mm(v) -> str:
    """mm: entero si lo es, 1 decimal si no (mismo criterio que diagrams._mm)."""
    return cota(v)                         # v762 · A4: los decimales que tiene, hasta 2 (`num.cota`)


def _m1(v) -> str:
    """v597 · Lo MEDIDO y lo calculado (HKPR, corte), con UN decimal: como la tabla, el resumen
    guardado y el PDF («cut 20» frente a «Buffer 1: 20.0», visto en producción). `_mm` queda
    para la cota del plano (HKP), que va entera."""
    return cota(v, 1)                      # v762 · A4: y el 2º decimal si lo hay


def _al_lado(b: dict, res: dict) -> str:
    """v752 · #47: la cifra que va AL LADO del bloque (antes iba encima del rayado y quedaba tachada)."""
    return "" if accion(b, res) == "ok" else _m1(mm(b))


def buffer_cut_svg(res: dict, proyecto: str = "") -> str:
    """Alzado esquemático del corte de cada buffer (v182, replanteado).

    HKP y HKPR NO son alturas: son la HOLGURA (distancia) entre el striker de la
    cabina y el borde superior del buffer — dos elementos que no se tocan. HKP es
    la de diseño (del plano) y HKPR la medida en obra. Cortar el buffer baja su
    borde superior y por tanto AGRANDA la holgura; el corte = HKP − HKPR es la
    rebanada que se quita del borde superior para pasar de HKPR a HKP.

    Por eso el dibujo muestra, arriba, el striker (barra fija) y, común a todos,
    la línea HKP (dónde debe quedar el borde superior del buffer tras cortar).
    Por buffer: el borde real (a HKPR del striker) y, si HKPR < HKP, la rebanada
    roja entre el borde real y la línea HKP = lo que se corta. Si HKPR > HKP la
    holgura ya es mayor que la de diseño: nada que cortar, «no cut — x below HKP».

    ⚠️ v752 · El del contrapeso (D2) dice HGP/HGPR y «COUNTERWEIGHT STRIKER». El hidráulico (D4) no se corta: el
    bloque queda en la línea de diseño sobre su paquete de suplementos, y la banda entre el borde real y esa línea
    dice cuánto quitar (alto, rojo) o poner (bajo, ámbar). La cifra va AL LADO del bloque, nunca encima de un trazo
    (#47; lo vigila `guardianes/svg_choques.py` con valores reales).

    La holgura striker↔buffer no va a escala (rótulo ≈); el corte sí, a escala
    ampliada para que unos pocos mm se vean. Se declara en el pie.
    """
    bufs = (res or {}).get("buffers") or []
    if not bufs:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'

    NAVY, RED, REDBG = "#1a3a5c", "#c0392b", "#fdecec"
    AMBER, AMBERBG = "#c77700", "#fff4e0"
    GREY, GREYLN, INK, MUT, GREEN = "#eef2f7", "#8a94a6", "#1f2937", "#7a8699", "#1e8449"
    SHIM, SHIMLN = "#f4efe6", "#a89a80"

    hid, cw = es_hidraulico(res), es_contrapeso(res)
    S, SR = siglas(res)
    hkp = float(res.get("HKP") or 0)
    n = len(bufs)
    paso = max(96, min(150, 660 // max(1, n)))
    LEFT = 78
    bw = min(48, int(paso * 0.5))

    if hid:
        titulo = _d("COUNTERWEIGHT HYDRAULIC BUFFERS · SHIMS") if cw else _d("CAR HYDRAULIC BUFFERS · SHIMS")
        sub = (f'{_d("a hydraulic buffer is never cut: shims under it set the striker")}↔'
               f'{_d("buffer clearance to")} {S} = {_mm(hkp)} mm · {_d("shims")} = {S} − {SR}')
        ley = ((REDBG, RED, _d("too high: remove shims under it")),
               (AMBERBG, AMBER, _d("too low: add shims under it")))
        pie = _d("clearance ≈ not to scale · difference at enlarged scale")
    else:
        titulo = _d("COUNTERWEIGHT BUFFER CUTTING") if cw else _d("CAR BUFFER CUTTING")
        sub = (f'{_d("cutting the buffer lowers its edge and widens the striker")}↔'
               f'{_d("buffer clearance up to")} {S} = {_mm(hkp)} mm · {_d("cut")} = {S} − {SR}')
        ley = ((REDBG, RED, _d("material to cut (lowers the buffer down to {s})", s=S)),
               (AMBERBG, AMBER, _d("below {s}: no cut, check it on site", s=S)))
        pie = _d("clearance ≈ not to scale · cut at enlarged scale")
    striker = _d("COUNTERWEIGHT STRIKER") if cw else _d("CAR STRIKER")

    # ⚠️ v597 · El rótulo «HKP design 520» va anclado a la derecha, a la altura de la línea: se
    # reserva SU ancho (medido) a la derecha del último buffer. Con 5 buffers la cifra del corte
    # del último («10.0», un decimal desde v597) lo pisaba — verif_v533 lo vio.
    # v752 · y desde que la cifra va AL LADO del bloque (#47), también el ancho de esa cifra.
    _lbl_hkp = f"{S} {_d('design')} {_mm(hkp)}"
    _fin_buf = LEFT + paso * (n - 0.5) + bw / 2
    _ult = _al_lado(bufs[-1], res)
    if _ult:
        _fin_buf += 5 + texto_svg.ancho(_ult, 8.5, True)
    # La leyenda: el 2º rótulo empieza tras el 1º (medido), y el dibujo es tan ancho como haga falta
    _w1 = texto_svg.ancho(ley[0][2], 7.5)
    _x2 = max(230, 31 + _w1 + 16)
    VW = max(460, LEFT + paso * n + 26,
             int(_fin_buf + 8 + texto_svg.ancho(_lbl_hkp, 8.5, True) + 20 + 1),
             int(18 + texto_svg.ancho(sub, 8) + 18 + 1),
             int(_x2 + 13 + texto_svg.ancho(ley[1][2], 7.5) + 18 + 1))
    VH = 300

    y_stick = 60                 # borde inferior del striker (referencia)
    STICK_H = 11
    GAP_VIS = 72                 # holgura visual striker→línea HKP (NO a escala)
    y_hkp = y_stick + GAP_VIS    # línea HKP: borde superior de diseño (común)
    CUT_BAND = 56                # px del mayor corte por encima de la línea HKP
    BUF_H = 58                   # alto esquemático del cuerpo del buffer
    y_bot = y_hkp + BUF_H        # base (piso) del buffer
    SH = 14                      # v752 · el paquete de suplementos del hidráulico, bajo el cuerpo

    cuts = [mm(b) for b in bufs]
    maxc = max(cuts, default=0.0)
    esc = (CUT_BAND / maxc) if maxc > _TOL else 0.0    # mm → px (corte)

    x0, x1 = LEFT - 44, VW - 20
    p = [f'<svg viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" '
         f'style="width:100%;max-width:{VW}px;font-family:Arial,Helvetica,sans-serif;'
         f'display:block;margin:0 auto">',
         f'<rect x="0" y="0" width="{VW}" height="{VH}" fill="#ffffff"/>',
         f'<text x="18" y="24" font-size="11" fill="{INK}" font-weight="bold">{titulo}</text>',
         f'<text x="18" y="37" font-size="8" fill="{MUT}">{sub}</text>']
    if proyecto:
        # v594 · MEDIDO para que no pise el título (iba sin medir, como en Rails hasta v593)
        _libre = VW - 36 - texto_svg.ancho(titulo, 11, True) - 16
        p.append(f'<text x="{VW-18}" y="24" text-anchor="end" font-size="9" '
                 f'fill="{INK}" font-weight="bold">{texto_svg.cabe(proyecto, _libre, 9, True)}</text>')

    # ── Striker (barra fija, referencia común) ──
    p.append(f'<rect x="{x0}" y="{y_stick-STICK_H}" width="{x1-x0}" height="{STICK_H}" '
             f'fill="{NAVY}"/>')
    p.append(f'<text x="{(x0+x1)/2:.0f}" y="{y_stick-2}" text-anchor="middle" '
             f'font-size="8" fill="#ffffff" font-weight="bold">{striker}</text>')

    # ── Línea HKP: borde superior de diseño (común a todos) ──
    p.append(f'<line x1="{x0}" y1="{y_hkp}" x2="{x1}" y2="{y_hkp}" '
             f'stroke="{NAVY}" stroke-width="1.3" stroke-dasharray="9,3,2,3"/>')
    p.append(f'<text x="{x1}" y="{y_hkp-4}" text-anchor="end" font-size="8.5" '
             f'fill="{NAVY}" font-weight="bold">{_lbl_hkp}</text>')

    # ── Cota de la holgura HKP en el margen izquierdo (no a escala: ≈) ──
    xd = 24
    ymid = (y_stick + y_hkp) / 2
    p.append(f'<line x1="{xd}" y1="{y_stick}" x2="{xd}" y2="{y_hkp}" '
             f'stroke="{MUT}" stroke-width="0.9"/>')
    p.append(f'<path d="M{xd-3},{y_stick+5} L{xd},{y_stick} L{xd+3},{y_stick+5}" '
             f'fill="none" stroke="{MUT}" stroke-width="0.9"/>')
    p.append(f'<path d="M{xd-3},{y_hkp-5} L{xd},{y_hkp} L{xd+3},{y_hkp-5}" '
             f'fill="none" stroke="{MUT}" stroke-width="0.9"/>')
    p.append(f'<rect x="{xd-6}" y="{ymid-6:.0f}" width="12" height="12" fill="#ffffff"/>')
    p.append(f'<text x="{xd}" y="{ymid+3:.0f}" text-anchor="middle" font-size="9" '
             f'fill="{MUT}">≈</text>')
    p.append(f'<text x="{xd}" y="{y_hkp+11}" text-anchor="middle" font-size="7.5" '
             f'fill="{MUT}">{S}</text>')

    for i, b in enumerate(bufs):
        cx = LEFT + paso * i + paso * 0.5
        hkpr = float(b["HKPR"])
        a = accion(b, res)
        m = mm(b)
        xL, xR = cx - bw / 2, cx + bw / 2
        _cc = RED if a in ("cortar", "quitar") else (AMBER if a in ("debajo", "poner") else GREEN)
        _base = y_bot - SH if hid else y_bot          # el cuerpo del hidráulico se apoya en sus suplementos

        if a in ("debajo", "poner"):
            # Borde real POR DEBAJO de la línea de diseño. Estándar: el cuerpo está ahí (nada que cortar → revisar).
            # Hidráulico: el cuerpo se dibuja ya en la línea (sobre los suplementos) y la banda es lo que falta.
            yreal = min(_base - 10, y_hkp + (m * esc if esc else 16))
            if hid:
                p.append(f'<rect x="{xL:.1f}" y="{y_hkp}" width="{bw}" height="{_base-y_hkp:g}" '
                         f'fill="{GREY}" stroke="{GREYLN}" stroke-width="1"/>')
            else:
                p.append(f'<rect x="{xL:.1f}" y="{yreal:.1f}" width="{bw}" '
                         f'height="{y_bot-yreal:.1f}" fill="{GREY}" stroke="{GREYLN}" stroke-width="1"/>')
            p.append(f'<rect x="{xL:.1f}" y="{y_hkp}" width="{bw}" height="{yreal-y_hkp:.1f}" '
                     f'fill="{AMBERBG}" stroke="{AMBER}" stroke-width="0.8" stroke-dasharray="3,2"/>')
            p.append(f'<line x1="{xL-4:.1f}" y1="{yreal:.1f}" x2="{xR+4:.1f}" y2="{yreal:.1f}" '
                     f'stroke="{AMBER}" stroke-width="2"/>')
            # la cifra, al lado: en medio de la banda si cabe; si no, justo debajo del borde real
            _yt = ((y_hkp + yreal) / 2 + 3) if yreal - y_hkp >= 12 else (yreal + 9)
            p.append(f'<text x="{xR+5:.1f}" y="{_yt:.1f}" font-size="8.5" fill="{AMBER}" '
                     f'font-weight="bold">{_m1(m)}</text>')
        else:
            # cuerpo final del buffer: borde superior en la línea HKP (tras cortar, o ya suplementado)
            p.append(f'<rect x="{xL:.1f}" y="{y_hkp}" width="{bw}" height="{_base-y_hkp:g}" '
                     f'fill="{GREY}" stroke="{GREYLN}" stroke-width="1"/>')
            if a in ("cortar", "quitar") and esc:
                yreal = y_hkp - m * esc          # borde real, por encima de HKP
                hslice = y_hkp - yreal
                if hid:
                    # lo que sobra de altura: se QUITA de los suplementos, el buffer no se toca
                    p.append(f'<rect x="{xL:.1f}" y="{yreal:.1f}" width="{bw}" height="{hslice:.1f}" '
                             f'fill="{REDBG}" stroke="{RED}" stroke-width="0.8" stroke-dasharray="3,2"/>')
                else:
                    # rebanada a cortar (borde real → línea HKP), rayada; las rayas no salen de la rebanada
                    p.append(f'<rect x="{xL:.1f}" y="{yreal:.1f}" width="{bw}" '
                             f'height="{hslice:.1f}" fill="{REDBG}" stroke="{RED}" '
                             f'stroke-width="0.9"/>')
                    nb = max(2, int(hslice // 6))
                    for k in range(nb):
                        yy = yreal + hslice * (k + 1) / (nb + 1)
                        p.append(f'<line x1="{xL:.1f}" y1="{yy:.1f}" x2="{xR:.1f}" '
                                 f'y2="{max(yreal, yy-5):.1f}" stroke="{RED}" stroke-width="0.5"/>')
                # borde real (nivel medido, a HKPR del striker)
                p.append(f'<line x1="{xL-4:.1f}" y1="{yreal:.1f}" x2="{xR+4:.1f}" '
                         f'y2="{yreal:.1f}" stroke="{RED}" stroke-width="2"/>')
                # ⚠️ v752 · #47: la cifra iba DENTRO de la rebanada, encima de las rayas (quedaba tachada) y con un
                # corte pequeño chocaba con el borde real. Va AL LADO del bloque: en medio de la rebanada si cabe;
                # si no, a la altura del borde real, por encima.
                _yt = ((yreal + y_hkp) / 2 + 3) if hslice >= 12 else (yreal - 3)
                p.append(f'<text x="{xR+5:.1f}" y="{_yt:.1f}" font-size="8.5" fill="{RED}" '
                         f'font-weight="bold">{_m1(m)}</text>')
                p.append(f'<text x="{cx:.1f}" y="{yreal-4:.1f}" text-anchor="middle" '
                         f'font-size="7.5" fill="{RED}">{_d("real edge")}</text>')
            else:
                # corte ≈ 0: el borde real ya coincide con el de diseño
                p.append(f'<line x1="{xL-4:.1f}" y1="{y_hkp}" x2="{xR+4:.1f}" '
                         f'y2="{y_hkp}" stroke="{GREEN}" stroke-width="2"/>')
                p.append(f'<text x="{cx:.1f}" y="{y_hkp-4:.1f}" text-anchor="middle" '
                         f'font-size="7.5" fill="{GREEN}">{_d("no change") if hid else _d("no cut")}</text>')
        if hid:
            # el paquete de suplementos (shims), bajo el cuerpo: lo que se quita o se pone
            p.append(f'<rect x="{xL:.1f}" y="{y_bot-SH}" width="{bw}" height="{SH}" '
                     f'fill="{SHIM}" stroke="{SHIMLN}" stroke-width="0.8"/>')
            p.append(f'<text x="{cx:.1f}" y="{y_bot-SH/2+2.5:.1f}" text-anchor="middle" '
                     f'font-size="7" fill="{MUT}">{_d("shims")}</text>')

        # etiqueta bajo cada buffer
        p.append(f'<text x="{cx:.1f}" y="{y_bot+16:.0f}" text-anchor="middle" '
                 f'font-size="8.5" fill="{INK}" font-weight="bold">Buffer {b["n"]}</text>')
        p.append(f'<text x="{cx:.1f}" y="{y_bot+28:.0f}" text-anchor="middle" '
                 f'font-size="7.5" fill="{MUT}">{SR} {_m1(hkpr)}</text>')
        for j, linea in enumerate(_bajo_el_buffer(b, res)):
            _fw = ' font-weight="bold"' if j == 0 else ""
            p.append(f'<text x="{cx:.1f}" y="{y_bot+40+12*j:.0f}" text-anchor="middle" '
                     f'font-size="7.5" fill="{_cc}"{_fw}>{linea}</text>')

    # ── Leyenda ──
    # ⚠️ v533 · La nota de escala va en SU línea, debajo. Iba en la misma que los dos rótulos,
    # anclada a la derecha: con 1-3 buffers el dibujo mide 460 de ancho y caía encima del
    # segundo («clearance already greater…»). Visto en producción al migrar a `st.iframe`.
    _yl = VH - 30
    (f1, s1, l1), (f2, s2, l2) = ley
    _dash1 = ' stroke-dasharray="2,1.5"' if hid else ""
    p.append(f'<rect x="18" y="{_yl-8}" width="9" height="9" fill="{f1}" '
             f'stroke="{s1}" stroke-width="0.7"{_dash1}/>')
    p.append(f'<text x="31" y="{_yl}" font-size="7.5" fill="{MUT}">{l1}</text>')
    p.append(f'<rect x="{_x2:.0f}" y="{_yl-8}" width="9" height="9" fill="{f2}" '
             f'stroke="{s2}" stroke-width="0.7" stroke-dasharray="2,1.5"/>')
    p.append(f'<text x="{_x2+13:.0f}" y="{_yl}" font-size="7.5" fill="{MUT}">{l2}</text>')
    p.append(f'<text x="18" y="{VH-12}" font-size="7" fill="{MUT}">{pie}</text>')
    p.append("</svg>")
    return "".join(p)
