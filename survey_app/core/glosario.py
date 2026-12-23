"""El glosario ÚNICO de las siglas de las herramientas (v753 · tracker #34, #37, #39 y #44).

Antes había tres sitios que decían cada uno una cosa: las ayudas del Survey en ESPAÑOL en una pantalla inglesa
(`schindler.PARAM_DESCRIPTIONS`, con BT «ancho del contrapeso»), el `USER_ONLY` del Survey (RAIL «rail head width»,
cuando es la altura del diente del catálogo) y la guía del asistente. Plumb, Rails, Buffers y Belting casi no llevaban
(?), y BSR, HKPR, LFKK y LFGK no se explicaban en ningún sitio. Ahora esto es lo ÚNICO que define una sigla: los (?) de
las cinco herramientas, el asistente (`para_el_asistente`) y el PDF de las herramientas (`para_el_pdf`) leen de aquí.

De dónde sale cada definición:
  - «plano»: la leyenda de abreviaturas de los planos de Schindler (el corpus de 451 planos de la oficina,
    `C:\\CopeX\\tracker\\corpus_textos`), con su texto en `leyenda` SOLO si está en ella (medido: 28 planos la traen;
    BT, HGP y HP no salen con texto propio, y HGP es el 2º valor de la fila «HKP/HGP [mm]»). LFKK y LFGK, de la nota
    de 3 planos («LFKK = Distance from top landing to end last car guide rail»).
  - «usuario»: lo que dijo el usuario (FS, 14/12/2026: el marco y el sill como una unidad; «car striker», v632).
  - «app»: lo que hace el código con ella, cuando ningún plano la explica (TG, FRAME, OFFSET_CABIN…).
El usuario corrige las que no sean así: se cambia AQUÍ y cambia en todas partes.

⚠️ Módulo HOJA: solo importa `core.i18n`. Los textos van en inglés (el idioma base) y se traducen al pintar con `t()`.
"""
from core.i18n import t

# Dónde se toma el valor que se teclea (la última línea del (?)).
_FUENTE = {
    "drawing": "From the drawing.",
    "site": "Measured on site.",
    "catalogue": "From the rail catalogue, by the rail code on the drawing.",
    "calc": "Worked out by the tool.",
    "table": "From Schindler's table.",
}

# sigla → (qué es, cómo se lee, de dónde sale el valor, la leyenda del plano o "")
SIGLAS = {
    # ── El hueco y la cabina (del plano) ─────────────────────────────────────────────────────────────────────────
    "BS": ("Shaft width", "Wall to wall, as designed: SF1 + BKS + 2×RAIL + SF2.", "drawing", "WIDTH OF SHAFT"),
    "TS": ("Shaft depth", "Front wall to back wall, as designed.", "drawing", "SHAFT DEPTH"),
    "BK": ("Car width", "The width of the car.", "drawing", "WIDTH OF CAR"),
    "TK": ("Car depth", "The depth of the car.", "drawing", "DEPTH OF CAR"),
    "BT": ("Landing door opening", "The clear width of the landing door opening (OL and OR are measured either "
           "side of it). Not the car width.", "drawing", ""),
    "BKS": ("Distance between car rails", "Between the two car guide rails. The car block is BKS + 2×RAIL wide.",
            "drawing", "DISTANCE BETWEEN CAR RAILS"),
    "BGS": ("Distance between counterweight rails", "Between the two counterweight guide rails.", "drawing",
            "DISTANCE BETWEEN CWT RAILS"),
    "TKA": ("Car sill depth", "The depth of the car sill.", "drawing", "DEPTH OF CAR SILL"),
    "TKS": ("Car sill to landing sill", "The gap between the car sill and the landing sill.", "drawing",
            "CAR SILL TO LANDING SILL"),
    "TSW": ("Front wall to landing sill", "From the front wall of the shaft to the landing sill.", "drawing",
            "HOISTWAY FRONT WALL TO LANDING SILL"),
    "TKSW": ("Front wall to car rail axis", "From the front wall of the shaft to the centre line of the car guide "
             "rails.", "drawing", "HOISTWAY FRONT WALL TO CL. OF CAR GUIDES"),
    "SF1": ("Left wall to car rail", "From the left wall to the car guide rail (SF on the drawing; 1 = left).",
            "drawing", "WALL TO GUIDE RAIL"),
    "SF2": ("Right wall to car rail", "From the right wall to the car guide rail (SF on the drawing; 2 = right).",
            "drawing", "WALL TO GUIDE RAIL"),
    "SG": ("Counterweight centre to wall", "From the centre of the counterweight to its wall (the Omega side).",
           "drawing", "CWT CENTRE TO WALL"),
    "TG": ("Counterweight depth", "The counterweight's size towards the wall SG is measured to: SG − TG/2 is the "
           "gap between the counterweight and that wall.", "drawing", ""),
    "BKF1": ("Car front return, left", "The width of the car's front return on the left (1 = LH).", "drawing",
             "CAR FRONT RETURN WIDTH (1=LH)"),
    "BKF2": ("Car front return, right", "The width of the car's front return on the right (2 = RH).", "drawing",
             "CAR FRONT RETURN WIDTH (2=RH)"),
    "NS": ("Stops", "The number of stops: one row of the survey per stop.", "drawing", "NUMBER OF STOPS"),
    # ── La matriz del Survey: una fila por parada, medida en obra (v753) ──────────────────────────────────────────
    "WR": ("Right wall to rail line", "From the right wall to the line of the right car rail (the plumb), at each "
           "stop. Below its limit there is too little room.", "site", ""),
    "WL": ("Left wall to rail line", "From the left wall to the line of the left car rail (the plumb), at each stop. "
           "Below its limit there is too little room.", "site", ""),
    "FR": ("Front wall to right rail", "From the front wall to the centre of the right car rail, at each stop. Below "
           "its limit the rail is too close to the wall.", "site", ""),
    "FL": ("Front wall to left rail", "From the front wall to the centre of the left car rail, at each stop. Below "
           "its limit the rail is too close to the wall.", "site", ""),
    "OR": ("Room right of the door opening", "At the landing door opening, the space on the right of BT, at each "
           "stop. Over its limit the door does not fit: it has to be cut.", "site", ""),
    "OL": ("Room left of the door opening", "At the landing door opening, the space on the left of BT, at each "
           "stop. Over its limit the door does not fit: it has to be cut.", "site", ""),
    # ── Lo que se mide en obra (Survey y Plumb) ──────────────────────────────────────────────────────────────────
    "BSR": ("Real shaft width", "Wall to wall, measured on site. Narrower than BS means the shaft needs adjusting.",
            "site", ""),
    "FS": ("Frame and sill", "The landing door frame together with its sill, seen as one unit, measured from the "
           "same line as TSW. If FS is bigger than TSW, the frame sticks out of the shaft a little at the opening.",
           "site", ""),
    "FRAME": ("Door frame", "The width of the landing door frame beside the opening.", "site", ""),
    "RAIL": ("Rail tooth height", "The height of the rail's tooth, measured from its back. Not the head width.",
             "catalogue", ""),
    "OFFSET_CABIN": ("Car offset", "How far the car sits off the centre line of its rails, to the side chosen in "
                     "«Car offset side».", "site", ""),
    "LengthTemplate": ("Template length", "From the line of the two plumbs to the tip of the plumb template.",
                       "site", ""),
    # ── Plumb line (lo que da la herramienta) ────────────────────────────────────────────────────────────────────
    "DBP": ("Distance between the plumbs", "The spacing between the two plumb lines.", "calc", ""),
    "DBPW": ("Front wall to plumb", "From the front wall to the plumb lines.", "calc", ""),
    "RW": ("Front wall to template", "From the front wall to the template.", "calc", ""),
    "d1": ("Template to plumb C1", "The diagonal from the template to the left plumb, checked with a tape.", "calc",
           ""),
    "d2": ("Template to plumb C2", "The diagonal from the template to the right plumb, checked with a tape.", "calc",
           ""),
    "di": ("Left wall to plumb", "From the real left wall to the left plumb. di + DBP + dd = BSR.", "calc", ""),
    "dd": ("Plumb to right wall", "From the right plumb to the real right wall. di + DBP + dd = BSR.", "calc", ""),
    # ── Rails ─────────────────────────────────────────────────────────────────────────────────────────────────────
    "LFKK": ("Top landing to the end of the last car rail", "Used for the car rails, in Case 1 and Case 2.",
             "drawing", "LFKK = DISTANCE FROM TOP LANDING TO END LAST CAR GUIDE RAIL"),
    "LFGK": ("Top landing to the end of the last counterweight rail", "Used for the counterweight rails, in Case 1 "
             "and Case 2.", "drawing", "LFGK = DISTANCE FROM TOP LANDING TO END LAST CWT GUIDE RAIL"),
    "L": ("Top floor to the shaft bottom (Rails, Case 1)", "From the FFL of the top floor down to the bottom of the "
          "shaft, measured for each lift.", "site", ""),
    "A": ("Installed rail stack (Rails, Case 1)", "The standard rails in the stack, added up: 2500 mm and 5000 mm "
          "lengths. The same for every lift. (In Belting Case II, A is another figure: the one before DCSFFLP.)",
          "calc", ""),
    "RC": ("Car rail length needed (Rails, Case 1)", "L + LFKK, for each lift.", "calc", ""),
    "RCW": ("Counterweight rail length needed (Rails, Case 1)", "L + LFGK, for each lift.", "calc", ""),
    "CutRC": ("Cut on the 1st car rail (Rails, Case 1)", "RC − A. Negative = trim that much off the 1st rail; "
              "positive = it falls short: add that much.", "calc", ""),
    "CutRCW": ("Cut on the 1st counterweight rail (Rails, Case 1)", "RCW − A. Negative = trim that much off the 1st "
               "rail; positive = it falls short: add that much.", "calc", ""),
    # v776 · HER-04, decidido por el usuario: es la medida que debe QUEDAR, no lo que se quita
    "CutRZ": ("Length the top RZ rail must have (Rails, Case 2)", "LFKK − RZ with the second-to-last rail above the FFL, "
              "LFKK + RZ below: cut the top rail TO it. Negative = the second-to-last rail already passes the design end.", "calc", ""),
    "CutRO": ("Length the top RO rail must have (Rails, Case 2)", "LFKK − RO with the second-to-last rail above the FFL, "
              "LFKK + RO below: cut the top rail TO it. Negative = the second-to-last rail already passes the design end.", "calc", ""),
    "CutRF": ("Length the top RF rail must have (Rails, Case 2)", "LFGK − RF with the second-to-last rail above the FFL, "
              "LFGK + RF below: cut the top rail TO it. Negative = the second-to-last rail already passes the design end.", "calc", ""),
    "CutRB": ("Length the top RB rail must have (Rails, Case 2)", "LFGK − RB with the second-to-last rail above the FFL, "
              "LFGK + RB below: cut the top rail TO it. Negative = the second-to-last rail already passes the design end.", "calc", ""),
    "RZ": ("Car rail (Case 2)", "From the top of the second-to-last car rail to the FFL of the top landing, "
           "measured on site for each lift (above or below: the sub-case).", "site", ""),
    "RO": ("Car rail (Case 2)", "From the top of the second-to-last car rail to the FFL of the top landing, "
           "measured on site for each lift (above or below: the sub-case).", "site", ""),
    "RF": ("Counterweight rail (Case 2)", "From the top of the second-to-last counterweight rail to the FFL of "
           "the top landing, measured on site for each lift (above or below: the sub-case).", "site", ""),
    "RB": ("Counterweight rail (Case 2)", "From the top of the second-to-last counterweight rail to the FFL of "
           "the top landing, measured on site for each lift (above or below: the sub-case).", "site", ""),
    # ── Buffers ──────────────────────────────────────────────────────────────────────────────────────────────────
    "HKP": ("Car buffer clearance", "From the car striker (the plate under the car that lands on the buffer) to "
            "the car buffer, with the car at the 1st level, as designed. The 1st value of the HKP/HGP row.", "drawing",
            "HKP/HGP [mm]"),
    "HKPR": ("Real car buffer clearance", "The same distance as HKP, measured on site at each buffer.", "site", ""),
    "HGP": ("Counterweight buffer clearance", "From the counterweight striker (the plate under the counterweight "
            "frame) to the counterweight buffer, as designed. The 2nd value of the HKP/HGP row.", "drawing",
            "HKP/HGP [mm]"),
    "HGPR": ("Real counterweight buffer clearance", "The same distance as HGP, measured on site for each lift.",
             "site", ""),
    # ── Belting ──────────────────────────────────────────────────────────────────────────────────────────────────
    "HQ": ("Travel height", "From the bottom landing to the top landing.", "drawing", "TRAVEL HEIGHT"),
    "DSTS": ("Car below the top floor (Case I)", "How far below the FFL of the top floor to leave the car to "
             "install the belts.", "calc", ""),
    "HSG": ("Pit depth", "From the FFL of the bottom landing down to the pit floor.", "drawing", "PIT DEPTH"),
    "HSS2": ("Counterweight buffer pedestal", "The height of the counterweight buffer's pedestal.", "drawing",
             "CWT BUFFER PLINTH HEIGHT"),
    "HP": ("Buffer fully extended", "The overall height of the counterweight buffer, fully extended.", "drawing",
           ""),
    "E": ("STM elongation", "How much the belts stretch, from Schindler's table by the travel height in metres.",
          "table", ""),
    "DCSFFLP": ("Car sill to the pit landing", "From the car sill to the FFL of the pit landing sill, for each "
                "lift: added if the car sill is above, taken away if below, 0 when level.", "site", ""),
    "DTFFLCWS": ("Counterweight striker below the top floor (Case II)", "How far below the FFL of the top floor to "
                 "leave the counterweight striker before installing the STM.", "calc", ""),
}


def titulo(sigla: str) -> str:
    """«Shaft width»: el nombre corto, en el idioma de la pantalla."""
    e = SIGLAS.get(sigla)
    return t(e[0]) if e else ""


def ayuda(sigla: str) -> str:
    """El (?) de un campo: qué es, cómo se lee y de dónde sale el valor. Vacío si la sigla no está (nunca rompe)."""
    e = SIGLAS.get(sigla)
    if not e:
        return ""
    nombre, como, fuente, leyenda = e
    pie = t(_FUENTE[fuente])
    if leyenda:
        pie += " " + t("On the drawing: «{x}».", x=leyenda)
    return f"**{t(nombre)}.** {t(como)}\n\n*{pie}*"


def ayuda_varias(siglas) -> str:
    """v753 · El (?) de un sitio con VARIAS siglas (las filas RZ, RO, RF y RB de la tabla del caso 2 de Rails): cada
    una con su nombre y cómo se lee, y de dónde sale el valor una sola vez al final (si todas salen del mismo sitio)."""
    filas, fuentes = [], []
    for s in siglas:
        e = SIGLAS.get(s)
        if not e:
            continue
        filas.append(f"**{s}** · {t(e[0])}. {t(e[1])}")
        if e[2] not in fuentes:
            fuentes.append(e[2])
    if not filas:
        return ""
    pie = " ".join(t(_FUENTE[f]) for f in fuentes)
    return "\n\n".join(filas) + f"\n\n*{pie}*"


def para_el_asistente() -> str:
    """El bloque de siglas de la guía del asistente, en inglés y entero (la guía es una sola, en caché)."""
    filas = []
    for s, (nombre, como, fuente, leyenda) in SIGLAS.items():
        f = _FUENTE[fuente][:-1]
        if leyenda:
            f += f"; the drawing calls it «{leyenda}»"
        filas.append(f"- **{s}**: {nombre}. {como} ({f}.)")
    return "\n".join(filas)


def para_el_pdf(siglas) -> list:
    """[(sigla, nombre)] de las que salen en un PDF, en su orden y sin repetir: la tabla «Abbreviations»."""
    vistas = []
    for s in siglas:
        if s in SIGLAS and s not in [v for v, _ in vistas]:
            vistas.append((s, SIGLAS[s][0]))
    return vistas
