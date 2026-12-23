"""
Optimizador de posición del bloque cabina (rieles + frame).

Retorna TODAS las combinaciones óptimas (mismo mínimo de valores fuera de límite)
y un log detallado de cada paso evaluado.

Flujo en cada paso (rl, fb):
  Paso 1: aplicar desplazamientos iniciales (rl, fb) a la matriz
  Paso 2: si OR/OL en WALL_STOP (del lado del muro) > LIMIT Y FS > TSW, vaya RL hacia donde vaya (v681)
          → aplicar FB extra = FS − TSW (cabina evade el muro físicamente)
          → fb_extra_applied = True
  Paso 2b: si fb_extra_applied Y RL va hacia la pared Y |RL| > FRAME → SKIP
           (apertura de cabina quedaría tapada por la pared limitante)
  Paso 3: contar violaciones (excluye OR/OL del nivel evadido)
  Paso 4: SKIP duro si OR/OL en WALL_STOP > LIMIT y NO se pudo evadir, vaya RL hacia donde vaya (v681)

⚠️ v681 · H3 del ciclo 4, decidido por el usuario: «un muro limitante es aquel que no puede ser cortado… lo único que se
puede hacer es empujar el elevador hacia atrás hasta que esquive el límite físico de esa pared; todos los demás niveles
sí pueden ser cortados» y, cuando el muro YA está fuera en su nivel y la solución se aleja de él sin bastar, «se debe
empujar hacia atrás» (opción a: ninguna solución deja el muro por encima de su límite; para librarlo vale alejarse lo
suficiente o empujar si cabe; si no, se descarta; entre las válidas, la de menos cortes). Hasta v680 los pasos 2 y 4
solo actuaban yendo HACIA el muro: con FS 120 la solución se alejó 18 mm, el muro (436 → 418, límite 401) quedó fuera
sin empujar ni descartar, y el informe pedía cortarlo.
"""
from core.i18n import t
from core import limites as LM
from core.num import cota                  # v763 · A4: «|RL|=3.25 > LIMIT R=3.2» decía «3.2 > 3.2»


def _pasos(radio, justos=()) -> list:
    """Los desplazamientos que se prueban en [−radio, radio]: de medio en medio milímetro DESDE EL 0, los extremos, y los valores
    `justos` (lo que pide cada columna y los topes físicos).

    ⚠️ v775 · SUR-05: salían de −radio en saltos de 0,5. Con una medida con décimas (radio 8,1) se probaba −8,1… −0,1, 0,4… y
    nunca el 0, y en 93 de 300 matrices al azar había una solución con MENOS valores fuera que no se veía. Con medidas enteras,
    los pasos son los mismos de siempre."""
    r = abs(float(radio))
    k = int(r / 0.5 + 1e-9)
    v = [i * 0.5 for i in range(-k, k + 1)] + [-r, r] + [float(x) for x in justos if x is not None and abs(float(x)) <= r + LM.EPS]
    out = []
    for x in sorted(v):
        if not out or x - out[-1] > LM.EPS:
            out.append(round(x, 6) + 0.0)
    return out


_LATERAL = {"WR": 1.0, "WL": -1.0, "OR": -1.0, "OL": 1.0}      # lo que suma un RL a cada columna
_FRONTAL = {"FR": 1.0, "FL": 1.0}                              # y un FB


def _justos(filas, lims, signos, desde, hasta, params, malla) -> list:
    """Los desplazamientos que ponen una medida JUSTO en su límite y dejan menos valores fuera que ninguno de la `malla`.

    ⚠️ v775 · SUR-05: el nº de valores fuera solo cambia en esos puntos, así que ahí está el mínimo de verdad; de medio en medio
    milímetro se puede saltar (un piso que cabe entre 3,0 y 3,3). Solo se añaden los que MEJORAN: con medidas enteras o a medio
    milímetro ya están en la malla, y no se prueba ni un paso más."""
    n = len(filas)
    lm = {(i, c): LM.efectivo(lims[c], c, i, n, params) for i in range(n) for c in signos}

    def fuera(x):
        return sum(1 for i, f in enumerate(filas) for c, s in signos.items() if LM.fuera(f[c] + s * x, lm[(i, c)], c))
    dentro = lambda x: desde - LM.EPS <= x <= hasta + LM.EPS                                                     # noqa: E731
    m = min((fuera(x) for x in malla if dentro(x)), default=None)
    cand = {round((lm[(i, c)] - f[c]) / s, 6) for i, f in enumerate(filas) for c, s in signos.items()}
    cand = {x for x in cand if dentro(x)}
    con = {x: fuera(x) for x in cand}
    mejor = min(con.values(), default=None)
    return [] if mejor is None or (m is not None and mejor >= m) else [x for x in cand if con[x] == mejor]


def optimize(survey_adjusted: list, limits: dict, params: dict) -> dict:
    # ── Parámetros de pared ────────────────────────────────────
    wall      = params.get("WALL_LIMITING", False)
    wall_stop = params.get("WALL_STOP", None)
    wall_side = params.get("WALL_SIDE", None)
    tsw       = params.get("TSW", 0)
    fs        = params.get("FS", None)
    frame     = float(params.get("FRAME", 0))

    # ── Columnas activas según caso ────────────────────────────
    # Caso 1 (wall): OR/OL cuentan como OFF completo
    # Caso 2:        OR/OL no cuentan (se manejan como CUT en la UI/reporte)
    full_lim_map = {
        "WR": limits["LIMIT_WR"], "FR": limits["LIMIT_FR"],
        "OR": limits["LIMIT_OR"], "WL": limits["LIMIT_WL"],
        "FL": limits["LIMIT_FL"], "OL": limits["LIMIT_OL"],
    }
    if wall:
        cols    = ["WR", "FR", "OR", "WL", "FL", "OL"]
        lim_map = dict(full_lim_map)
    else:
        cols    = ["WR", "FR", "WL", "FL"]
        lim_map = {k: full_lim_map[k] for k in cols}

    # ── Rango del barrido ──────────────────────────────────────
    # ⚠️ v761 · A8 (Codex AVL04, reproducido): sin nada fuera (BSR 1.808, sin muro) los DIF son NEGATIVOS (holgura) y el
    # radio salía −2: `arange(2, −1.5)` está VACÍO, ni un paso evaluado y «sin solución», aunque (−1, 3) valía. El radio
    # es una distancia: su valor absoluto (con holgura de 2 mm, moverse hasta 2 no rompe WR/WL). Con un radio ≥ 0 nada
    # cambia.
    max_rl   = abs(float(limits["MAX_OFF_RL"]))
    max_fb   = abs(float(limits["MAX_OFF_FB"]))
    fb_max_back = limits.get("FB_MAX_BACK", float("inf"))
    _d = {c: float(limits.get("DIF_" + c, 0.0) or 0.0) for c in LM.COLS}
    rl_steps = _pasos(max_rl, (_d["WR"], -_d["WL"], _d["OR"], -_d["OL"], limits.get("DIF_CTRL_RL"), limits.get("LIMIT_L"),
                               None if limits.get("LIMIT_R") is None else -limits["LIMIT_R"]))
    fb_steps = _pasos(max_fb, (_d["FR"], _d["FL"], fb_max_back))
    if survey_adjusted:
        _lat = {c: s for c, s in _LATERAL.items() if c in cols or LM.con_controlador(c, len(survey_adjusted) - 1, len(survey_adjusted), params)}
        rl_steps = _pasos(max_rl, rl_steps + _justos(survey_adjusted, full_lim_map, _lat, max(-max_rl, -float(limits.get("LIMIT_R", max_rl))),
                                                     min(max_rl, float(limits.get("LIMIT_L", max_rl))), params, rl_steps))
        fb_steps = _pasos(max_fb, fb_steps + _justos(survey_adjusted, full_lim_map, _FRONTAL, -max_fb, min(max_fb, fb_max_back), params,
                                                     fb_steps))

    # ── Controlador en el frame (reduce LIMIT_OR/OL −70 mm en último nivel) ──
    ctrl_in_frame = params.get("CTRL_IN_FRAME", False)
    ctrl_side     = params.get("CTRL_SIDE", None)
    last_row_idx  = len(survey_adjusted) - 1

    # ── Restricciones laterales físicas ────────────────────────
    limit_r = limits.get("LIMIT_R", max_rl)
    limit_l = limits.get("LIMIT_L", max_rl)

    # ── Constantes de muro (no dependen de rl ni fb) ───────────
    wall_active    = bool(wall and wall_stop is not None and wall_side in ("R", "L"))
    wall_stop_idx  = int(wall_stop) - 1 if wall_active else -1
    wall_check_col = ("OR" if wall_side == "R" else "OL") if wall_active else None
    wall_lim_val   = full_lim_map.get(wall_check_col) if wall_check_col else None
    if wall_active:
        # ⚠️ v775 · SUR-09: con el muro en la última parada y el controlador de su lado, el límite de ESE piso es el reducido
        # (−70): se comprobaba contra el normal, faltaban 49 mm y el informe decía «stays within its limit»
        wall_lim_val = LM.efectivo(wall_lim_val, wall_check_col, wall_stop_idx, len(survey_adjusted), params)

    best_total_off = None
    best_solutions = []
    step_log       = []

    # ── Helper: aplicar desplazamientos a survey_adjusted ────
    def _apply(rl_, fb_):
        return [{
            "WR": row["WR"] + rl_,
            "FR": row["FR"] + fb_,
            "OR": row["OR"] - rl_,   # rl>0 → resta OR  / rl<0 → suma OR
            "WL": row["WL"] - rl_,
            "FL": row["FL"] + fb_,
            "OL": row["OL"] + rl_,   # rl>0 → suma OL  / rl<0 → resta OL
        } for row in survey_adjusted]

    for rl in rl_steps:
        # ── Validar rango RL contra LIMIT_R / LIMIT_L (físico) ──
        if rl < 0 and abs(rl) > limit_r + LM.EPS:
            step_log.append({
                "rl": float(rl), "fb": None, "status": "SKIP",
                "reason": f"|RL|={cota(abs(rl), 1)} > LIMIT R={cota(limit_r, 1)}",
                "skip_type": "physical_rl",
                "total_off": None, "off_by_col": {}, "min_by_col": {}, "max_by_col": {},
            })
            continue
        if rl > 0 and abs(rl) > limit_l + LM.EPS:
            step_log.append({
                "rl": float(rl), "fb": None, "status": "SKIP",
                "reason": f"|RL|={cota(abs(rl), 1)} > LIMIT L={cota(limit_l, 1)}",
                "skip_type": "physical_rl",
                "total_off": None, "off_by_col": {}, "min_by_col": {}, "max_by_col": {},
            })
            continue

        # ── Dirección hacia la pared (evalúa una vez por rl) ──
        toward_wall = (
            wall_active and
            ((wall_side == "R" and rl < 0) or (wall_side == "L" and rl > 0))
        )

        for fb in fb_steps:
            # ── Validar FB hacia atrás ──────────────────────────
            if fb > fb_max_back + LM.EPS:
                step_log.append({
                    "rl": float(rl), "fb": float(fb), "status": "SKIP",
                    "reason": f"FB={cota(fb, 1)} > FB_MAX_BACK={cota(fb_max_back, 1)}",
                    "skip_type": "physical_fb",
                    "total_off": None, "off_by_col": {}, "min_by_col": {}, "max_by_col": {},
                })
                continue

            # ── Paso 1: desplazamientos iniciales ────────────────
            modified         = _apply(rl, fb)
            fb_applied       = float(fb)
            fb_extra_applied = False

            # ── Paso 2: FB extra si va hacia la pared ────────────
            # Condición: RL implica colisión (OR/OL en WALL_STOP > LIMIT) y FS > TSW.
            # El extra exacto depende de cuánto FR/FL del piso limitante ya supera
            # su propio límite gracias al fb actual del loop:
            #   excess       = FR/FL_piso_limitante − LIMIT_FR/FL   (puede ser negativo)
            #   extra_needed = max(0, FS−TSW − excess)
            # Casos:
            #   1) Piso limitante es el más crítico en FR/FL (excess ≈ 0) → extra completo
            #   2) Otro piso más crítico ya empujó fb; wall_stop lleva ventaja → extra reducido
            #   3) Sin violación FR/FL (fb=0); wall_stop ya está sobre límite → extra reducido
            # Tras la evasión, el nivel WALL_STOP queda fuera del conteo OR/OL.
            # ⚠️ v681 · Vaya RL hacia donde vaya (ver el docstring): el muro no se corta nunca. Y «esquivado» (`wall_evaded`)
            # es un hecho aparte del empuje (`fb_extra_applied`):
            #   - con extra_needed = 0 (el piso del muro ya está FS−TSW o más por detrás de su límite frontal, el caso 3 de
            #     arriba) el muro YA está esquivado sin empujar. Hasta v680 eso no se marcaba y, yendo hacia el muro, se
            #     descartaba como choque; con los datos de PRJ-0045 (FS 120) la regla nueva se quedaba SIN solución.
            #   - si el empuje entero no cabe detrás (FB_MAX_BACK), NO está esquivado: hasta v680 se empujaba lo que cupiera
            #     y se daba por esquivado. El muro no se corta, así que esa solución no vale.
            wall_evaded = False
            if wall_active and 0 <= wall_stop_idx < len(modified):
                if LM.fuera(modified[wall_stop_idx][wall_check_col], wall_lim_val, wall_check_col):
                    if fs is not None and fs > tsw:
                        # Columna frontal del lado de la pared (FR si R, FL si L)
                        fb_col     = "FR" if wall_side == "R" else "FL"
                        fb_lim_val = full_lim_map[fb_col]

                        # Valor FR/FL en el piso limitante con el (rl, fb) actual
                        fr_at_wall = modified[wall_stop_idx][fb_col]

                        # Cuánto ya supera el límite frontal en ese piso
                        excess = fr_at_wall - fb_lim_val

                        # Push extra necesario para completar la evasión
                        extra_needed = max(0.0, (fs - tsw) - excess)
                        objetivo     = fb + extra_needed

                        if objetivo <= fb_max_back + 1e-3:
                            wall_evaded = True
                            if objetivo > fb_applied + 1e-3:
                                fb_applied       = float(objetivo)
                                modified         = _apply(rl, fb_applied)
                                fb_extra_applied = True

            # ── Paso 2b: restricción apertura de cabina ──────────
            # Si la cabina evadió la pared (empujando, o ya por detrás de ella: v681) y el RL hacia la pared
            # supera FRAME, la apertura de la cabina queda tapada → SKIP.
            if wall_evaded and toward_wall and frame > 0 and abs(rl) > frame:
                step_log.append({
                    "rl":               float(rl),
                    "fb":               float(fb),
                    "fb_applied":       float(fb_applied),
                    "fb_extra_applied": fb_extra_applied,
                    "wall_evaded":      True,
                    "status":           "SKIP",
                    # v589 · en el idioma base (decía «Apertura tapada»)
                    "reason":           t("Opening covered: |RL|={rl} > FRAME={f}",
                                          rl=cota(abs(rl), 1), f=cota(frame, 1)),
                    "skip_type":        "frame_opening",
                    "total_off":        None,
                    "off_by_col":       {},
                    "min_by_col":       {},
                    "max_by_col":       {},
                    "wall_fail":        False,
                    "wall_reason":      "",
                })
                continue

            # ── Paso 3: contar valores fuera de límite ────────────
            off_by_col = {}
            min_by_col = {}
            max_by_col = {}
            total_off  = 0
            for col in cols:
                lim      = lim_map[col]
                col_vals = [r[col] for r in modified]
                off      = 0
                for row_idx, v in enumerate(col_vals):
                    eff_lim = LM.efectivo(lim, col, row_idx, last_row_idx + 1, params)
                    # Nivel de pared evadido (con FB extra o ya por detrás, v681) → no contar
                    if wall_evaded and row_idx == wall_stop_idx and col == wall_check_col:
                        continue
                    if LM.fuera(v, eff_lim, col):
                        off += 1
                off_by_col[col] = off
                total_off      += off
                min_by_col[col] = round(min(col_vals), 2)
                max_by_col[col] = round(max(col_vals), 2)

            # ── Caso 2: controlador activo sobre OR/OL (no están en cols) ──
            if ctrl_in_frame and ctrl_side in ("R", "L"):
                ctrl_col = "OR" if ctrl_side == "R" else "OL"
                if ctrl_col not in cols:
                    ctrl_base_lim = full_lim_map[ctrl_col] - LM.CONTROLADOR_MM
                    last_v        = modified[last_row_idx][ctrl_col]
                    if LM.fuera(last_v, ctrl_base_lim, ctrl_col):
                        off_by_col[ctrl_col] = off_by_col.get(ctrl_col, 0) + 1
                        total_off += 1

            # ── Paso 4: chequeo duro de pared ────────────────────
            # SKIP si OR/OL > LIMIT en la parada del muro y NO se pudo evadir: alejándose tampoco vale dejarlo fuera
            # (v681: hasta entonces solo yendo HACIA la pared, y el informe pedía cortar el muro).
            wall_fail   = False
            wall_reason = ""
            if wall_active and not wall_evaded and 0 <= wall_stop_idx < len(modified):
                stop_row = modified[wall_stop_idx]
                if wall_side == "R" and LM.fuera(stop_row["OR"], wall_lim_val, "OR"):
                    wall_fail   = True
                    wall_reason = t("Wall: OR at stop {s} = {v} > LIMIT OR = {l}", s=wall_stop,
                                    v=cota(stop_row["OR"], 1), l=cota(wall_lim_val, 1))
                if wall_side == "L" and LM.fuera(stop_row["OL"], wall_lim_val, "OL"):
                    wall_fail   = True
                    wall_reason = t("Wall: OL at stop {s} = {v} > LIMIT OL = {l}", s=wall_stop,
                                    v=cota(stop_row["OL"], 1), l=cota(wall_lim_val, 1))

            log_entry = {
                "rl":               float(rl),
                "fb":               float(fb),
                "fb_applied":       float(fb_applied),
                "fb_extra_applied": fb_extra_applied,
                "wall_evaded":      wall_evaded,
                "total_off":        total_off,
                "off_by_col":       off_by_col.copy(),
                "min_by_col":       min_by_col.copy(),
                "max_by_col":       max_by_col.copy(),
                "wall_fail":        wall_fail,
                "wall_reason":      wall_reason,
            }

            if wall_fail:
                log_entry["status"]    = "SKIP"
                log_entry["reason"]    = wall_reason
                log_entry["skip_type"] = "wall"
                step_log.append(log_entry)
                continue

            log_entry["status"]    = "VALID"
            log_entry["reason"]    = ""
            log_entry["skip_type"] = None
            step_log.append(log_entry)

            solution = {
                "rl":               float(rl),
                "fb":               float(fb),
                "fb_applied":       float(fb_applied),
                "fb_extra_applied": fb_extra_applied,
                "wall_evaded":      wall_evaded,
                "total_off":        total_off,
                "matrix":           modified,
                "off_by_col":       off_by_col.copy(),
                "min_by_col":       min_by_col.copy(),
                "max_by_col":       max_by_col.copy(),
            }

            if best_total_off is None or total_off < best_total_off:
                best_total_off = total_off
                best_solutions = [solution]
            elif total_off == best_total_off:
                best_solutions.append(solution)

    # ── Equivalentes: misma posición (rl, fb APLICADO) = la misma matriz ──
    # ⚠️ v682 · Visto verificando v681 en producción: con el empuje extra del muro, varios fb del barrido acaban en el
    # MISMO fb aplicado, y PRJ-0045 (FS 140) daba «143 optimal solutions» que eran 11 posiciones repetidas 13 veces. El
    # selector de la solución activa tenía etiquetas idénticas y saltaba de una a otra, y la parte «extra» del empuje
    # (19 o 13 mm) cambiaba sin que la cabina se moviera. Se queda UNA por posición: la de mayor fb del barrido (el
    # empuje extra mínimo que hace falta), en el orden de siempre.
    _una = {}
    for s in best_solutions:
        k = (round(s["rl"], 3), round(s["fb_applied"], 3))
        if k not in _una or s["fb"] > _una[k]["fb"]:
            _una[k] = s
    best_solutions = [s for s in best_solutions if _una[(round(s["rl"], 3), round(s["fb_applied"], 3))] is s]

    # ── Desempate: menor desplazamiento total |rl| + |fb_applied| ──
    if best_solutions:
        best_selected = min(
            best_solutions,
            key=lambda s: abs(s["rl"]) + abs(s["fb_applied"])
        )
    else:
        best_selected = None

    return {
        "best":           best_selected,
        "all_solutions":  best_solutions,
        "step_log":       step_log,
        "best_total_off": best_total_off,
    }
