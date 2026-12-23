"""Nóminas y colillas de pago (cuentas por pagar a usuarios) — Fase 3 financiera.

Hoja `Nominas`, una fila por usuario×periodo. La base = horas de jornada del
periodo (fichaje) × `TarifaHora`. Los conceptos (devengos/deducciones/aportes)
se precargan con lo de ley del grupo (retención de impuesto, superannuation) y
son EDITABLES: agregar/quitar según se requiera.

  Neto a pagar     = Base + Σ(devengo) − Σ(deducción)
  Costo empleador  = Base + Σ(devengo) + Σ(aporte)   (informativo; el aporte, p.ej.
                     super, no se le descuenta al usuario)

⚠️ NO es un motor fiscal certificado: la retención y el super se precargan con
un % configurable por grupo (default AU) y son editables; el usuario valida los
números. (Ver la nota del módulo financiero en memoria.)
"""
import json
import logging

import streamlit as st

from core import auth, clock, timeclock
from core import columnas, pasada
from core.num import col_letter as _col_letter, num as _num, parse_date as _parse_date

from core.i18n import t
from core.fallos import LecturaFallida, si_no_se_lee
logger = logging.getLogger(__name__)

NOMINAS_SHEET = "Payroll"
NOMINAS_HEADERS = [
    "ID", "Group", "User", "Name", "PeriodFrom", "PeriodTo",
    "Hours", "HourlyRate", "Base", "ConceptsJSON", "Net",
    "PaymentDate", "Status", "Note", "CreatedBy", "Created",
    # v774 · GAS-05: los tramos si la tarifa cambió dentro del periodo (JSON; vacía = horas × tarifa). AL FINAL (v363)
    "RateLines",
]
_NCOL = {h: i + 1 for i, h in enumerate(NOMINAS_HEADERS)}
TIPOS = ["devengo", "deduccion", "aporte"]



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    from core import timeclock
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza

def is_configured() -> bool:
    return timeclock._secrets_present()


def conceptos_de(f: dict) -> list:
    try:
        return json.loads(f.get("ConceptsJSON", "") or "[]")
    except Exception:
        return []


def neto(base, conceptos) -> float:
    tot = _num(base)
    for c in conceptos or []:
        _tp = str(c.get("tipo", "")).lower()
        if _tp == "devengo":
            tot += _num(c.get("monto"))
        elif _tp == "deduccion":
            tot -= _num(c.get("monto"))
    return round(tot, 2)


# ── Worksheet + lecturas ─────────────────────────────────────────
def _ws():
    if not timeclock._secrets_present():
        return None, t("Google Sheets is not configured.")
    try:
        return timeclock.get_sheet(NOMINAS_SHEET, tuple(NOMINAS_HEADERS)), None
    except Exception as e:
        logger.warning("payroll: no se pudo abrir la hoja: %s", e)
        return None, f"{t('Could not open sheet')} {NOMINAS_SHEET}: {e}"


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str):
    """Registros de NOMINAS_SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(NOMINAS_SHEET, NOMINAS_HEADERS) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(NOMINAS_SHEET))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar(NOMINAS_SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


def list_nominas(grupo: str = None, usuario: str = None, incluir_anuladas: bool = False) -> list:
    out = []
    for r in _records():
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        if usuario is not None and str(r.get("User", "")) != str(usuario):
            continue
        if not incluir_anuladas and str(r.get("Status", "")).lower() == "anulada":
            continue
        out.append(r)
    return out


def get_nomina(nid: str) -> dict:
    for r in _records():
        if str(r.get("ID", "")) == str(nid):
            return r
    return {}


def resumen(grupo: str) -> dict:
    """{a_pagar (Σneto emitidas), pagado (Σneto pagadas), n}."""
    ap = pg = 0.0
    n = 0
    for f in list_nominas(grupo):
        n += 1
        if str(f.get("Status", "")).lower() == "pagada":
            pg += _num(f.get("Net"))
        else:
            ap += _num(f.get("Net"))
    return {"a_pagar": round(ap, 2), "pagado": round(pg, 2), "n": n}


def ultimo_hasta(grupo: str):
    """La fecha hasta la que hay nóminas generadas (la mayor `PeriodTo` de las no anuladas), o None (v671, H15 del
    ciclo 2: «Generate» volvía a proponer el periodo ya generado y pagado en parte)."""
    _f = [_parse_date(n.get("PeriodTo")) for n in list_nominas(grupo)]
    _f = [x for x in _f if x]
    return max(_f) if _f else None


@pasada.en_una                 # v774 · GAS-19
def horas_sin_pagar(grupo: str) -> list:
    """Las horas fichadas DESPUÉS de generar la colilla de su periodo (v671, H15 del ciclo 2).

    `[{nid, usuario, nombre, desde, hasta, en_colilla, ahora, dif, pagada, tarifa}]` por persona y periodo (sumando
    las colillas de ajuste del mismo periodo). Ciclo 2: +0.23 h de hjg,ujgjg y +0.13 h de Bobo entraron tras generar
    y no estaban en ninguna colilla, sin que nada lo dijera. `nid` es la colilla a la que se le añadiría (la última
    SIN pagar del periodo) o la primera si todas están pagadas (entonces va en una colilla de ajuste)."""
    grupos = {}
    for n in list_nominas(grupo):
        k = (str(n.get("User", "")), str(n.get("PeriodFrom", "")), str(n.get("PeriodTo", "")))
        grupos.setdefault(k, []).append(n)
    out, _por_periodo, _aus_periodo = [], {}, {}
    for (u, d, h), ns in grupos.items():
        if (d, h) not in _por_periodo:
            try:
                _por_periodo[(d, h)] = timeclock.horas_por_usuario_rango(grupo, d, h, solo_cerradas=True)
            except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
                raise
            except Exception as e:
                logger.warning("payroll.horas_sin_pagar %s-%s: %s", d, h, e)
                _por_periodo[(d, h)] = {}
            # ⚠️ v766 · Codex ATL03: la ausencia pagada de AHORA (con el recorte de v432: un día vale una jornada).
            # Sin poder leerla, `None`: no se recorta nada a ciegas (las horas trabajadas se proponen igual).
            try:
                from core import ausencias as _AU
                _aus_periodo[(d, h)] = _AU.horas_pagadas_grupo(grupo, d, h)
            except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
                raise
            except Exception as e:
                logger.warning("payroll.horas_sin_pagar: ausencias %s-%s: %s", d, h, e)
                _aus_periodo[(d, h)] = None
        _x = _por_periodo[(d, h)].get(u) or {}
        ahora = _num(_x.get("exactas", _x.get("horas")))        # v766 · exactas, como `generar`
        en = round(sum(_num(n.get("Hours")) for n in ns), 4)
        dif = round(ahora - en, 2)
        # ⚠️ v767 · Lo visto al medir v766: una colilla de ANTES de v766 pagó las `Hours` de cada fila (redondeadas a 2
        # decimales), y contra las exactas salía «+0.01 h» sin una sola marca nueva (Bobo, NOM-0004: 0.0219 + 0.0044 h
        # por las marcas, 0.02 + 0.00 guardadas). Solo es «fichado después» si aparece TAMBIÉN contra lo guardado.
        _guard = _num(_x.get("guardadas", ahora))
        if round(min(ahora, _guard) - en, 2) < 0.01:
            continue
        # ⚠️ v766 · ATL03: 8 h de vacaciones ya pagadas y, después, 3 h fichadas ese día: el ajuste sumaba 3 h y dejaba
        # las 8 de ausencia (11 h, 550 en vez de 400). Lo que la ausencia paga AHORA menos lo que pagó la colilla; solo
        # el RECORTE (≤ 0): una ausencia que la colilla no marca como tal (editada antes de v766) no se vuelve a pagar.
        _aus_now = _aus_periodo.get((d, h))
        aus_en = round(sum(horas_ausencia(n) for n in ns), 4)
        aus_dif = 0.0
        if _aus_now is not None and aus_en > 0:
            aus_dif = min(0.0, round(_num((_aus_now.get(u) or {}).get("horas")) - aus_en, 2))
        _sin = [n for n in ns if str(n.get("Status", "")).lower() != "pagada"]
        _ref = (_sin or ns)[-1]
        out.append({"nid": str(_ref.get("ID", "")), "usuario": u, "nombre": str(_ref.get("Name", "") or u),
                    "desde": d, "hasta": h, "en_colilla": round(en, 2), "ahora": round(ahora, 2), "dif": dif,
                    "en_exactas": en,          # v768 · D3: lo que «Settle» manda para comprobar que nada cambió
                    "dif_exactas": round(ahora - en, 4),          # v766 · lo que se paga (`dif` es para leer)
                    "aus_dif": aus_dif, "aus_en": round(aus_en, 2),
                    "pagada": not _sin, "tarifa": _num(_ref.get("HourlyRate"))})
    return sorted(out, key=lambda x: (x["hasta"], x["nombre"]), reverse=True)


SUPER_DEFECTO = 12.0          # v774 · GAS-12: el de Australia desde el 01/07/2025 (ATO); decía 11,5


@pasada.en_una
def ausencias_distintas(grupo: str) -> list:
    """Los periodos ya generados cuya ausencia pagada NO es la de hoy (v774 · GAS-07/HOR-06): se registró, aprobó o canceló
    después. `[{nid, usuario, nombre, desde, hasta, en, ahora, dif}]`; `dif` > 0 falta por pagar, < 0 se pagó de más.

    ⚠️ Se DICE, no se ajusta solo (v766: una ausencia que la colilla no marca no se vuelve a pagar). El recorte por horas
    fichadas ese día lo salda `horas_sin_pagar`."""
    from core import ausencias as _AU
    grupos, out, _por = {}, [], {}
    for n in list_nominas(grupo):
        k = (str(n.get("User", "")), str(n.get("PeriodFrom", "")), str(n.get("PeriodTo", "")))
        grupos.setdefault(k, []).append(n)
    _tardias = {(x["usuario"], x["desde"], x["hasta"]) for x in horas_sin_pagar(grupo)}
    for (u, d, h), ns in grupos.items():
        if (u, d, h) in _tardias:
            continue
        if (d, h) not in _por:
            _por[(d, h)] = _AU.horas_pagadas_grupo(grupo, d, h)
        ahora = round(_num((_por[(d, h)].get(u) or {}).get("horas")), 2)
        en = round(sum(horas_ausencia(n) for n in ns), 2)
        # una editada a mano (un devengo sin marca) no se puede comparar: solo si la colilla marca su ausencia, o no tiene
        # ningún devengo más
        if abs(ahora - en) < 0.01 or (en == 0 and any(str(c.get("tipo", "")).lower() == "devengo" for n in ns for c in conceptos_de(n))):
            continue
        out.append({"nid": str(ns[-1].get("ID", "")), "usuario": u, "nombre": str(ns[-1].get("Name", "") or u), "desde": d,
                    "hasta": h, "en": en, "ahora": ahora, "dif": round(ahora - en, 2)})
    return sorted(out, key=lambda x: (x["hasta"], x["nombre"]), reverse=True)


@pasada.en_una
def sin_colilla(grupo: str, max_periodos: int = 6) -> list:
    """Quien tiene horas o ausencia pagada en un periodo YA generado y ninguna colilla (v774 · GAS-11): se quedó fuera (una
    jornada abierta o de más de 16 h, sin tarifa) y al arreglarlo nada volvía a nombrarlo. `[{usuario, nombre, desde, hasta,
    horas, aus_h}]`, de los últimos periodos."""
    por = {}
    for n in list_nominas(grupo):
        por.setdefault((str(n.get("PeriodFrom", "")), str(n.get("PeriodTo", ""))), set()).add(str(n.get("User", "")))
    out = []
    for (d, h) in sorted(por, key=lambda x: x[1], reverse=True)[:max_periodos]:
        for clave, x in calculo(grupo, d, h).items():
            if clave in por[(d, h)] or (x["horas"] < 0.01 and x["aus_h"] < 0.01) or solapes_de(grupo, d, h).get(clave):
                continue
            out.append({"usuario": clave, "nombre": x["nombre"], "desde": d, "hasta": h, "horas": round(x["horas"], 2),
                        "aus_h": x["aus_h"]})
    return out


def es_ausencia(c: dict) -> bool:
    """¿El concepto es la ausencia pagada (v430)? Lo marca `origen`, nunca el texto."""
    return str(c.get("tipo", "")).lower() == "devengo" and str(c.get("origen", "")) == "ausencia"


def horas_txt(h) -> str:
    """Las horas de la cuenta impresa: con dos decimales si son exactas, y si no con los que tienen (hasta cuatro)."""
    x = round(_num(h), 4)
    return f"{x:.2f}" if abs(x - round(x, 2)) < 5e-5 else f"{x:.4f}".rstrip("0")


def tramos_de(n: dict) -> list:
    """`[{horas, tarifa, desde, hasta}]` si la tarifa cambió dentro del periodo (v774 · GAS-05), o [] (una sola: horas × tarifa)."""
    try:
        x = json.loads(str((n or {}).get("RateLines", "") or "").strip() or "[]")
        return [t_ for t_ in x if isinstance(t_, dict)] if isinstance(x, list) else []
    except ValueError:
        return []


@pasada.en_una
def calculo(grupo, desde, hasta) -> dict:
    """Lo que toca pagar a cada persona en [desde, hasta], SIN escribir nada: la usan `generar` y la vista previa.

    `{clave: {nombre, horas (exactas), base, tarifa, tramos, aus_h, aus_monto, por_tipo, sin_tarifa}}`.
    ⚠️ v774 · GAS-17: la vista previa multiplicaba las horas redondeadas ($360.96) y la colilla las exactas ($360.80): ahora es la
    misma cuenta. GAS-05: cada hora (y cada día de ausencia pagada), a la tarifa de su día; `tarifa` es la media si hubo dos, y
    `tramos` lo cuenta. Solo jornadas CERRADAS (v663)."""
    from core import ausencias as AU
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    dias = timeclock.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True, exactas=True)
    nombres = {k: v["nombre"] for k, v in timeclock.horas_por_usuario_rango(grupo, d0, d1, solo_cerradas=True).items()}
    aus = AU.horas_pagadas_dia(grupo, d0, d1) or {}
    tf = auth.tarifas(grupo)
    out = {}
    for clave in sorted(set(dias) | set(aus)):
        a = aus.get(clave) or {}
        segs = sorted((dias.get(clave) or {}).items())
        tr = tf.por_tarifa(clave, segs)
        h = sum(x for _d, x in segs)
        # una sola tarifa: horas exactas × tarifa, redondeado UNA vez (v766, AYL05)
        base = round(sum(r * x for r, x, _a, _b in tr), 2)
        aus_segs = [(d, sum(_num(v) for v in porh.values())) for d, porh in (a.get("dias") or {}).items()]
        aus_segs = [(d, x) for d, x in aus_segs if x > 0]
        aus_h = round(sum(x for _d, x in aus_segs), 2)
        _dias = [d for d, _x in segs] + [d for d, _x in aus_segs]
        _rs = {tf.en(clave, d) for d in _dias}
        out[clave] = {
            "nombre": nombres.get(clave) or str(a.get("nombre") or clave), "horas": h, "base": base,
            "tarifa": (next(iter(_rs)) if len(_rs) == 1 else round(base / h, 4) if h > 0 else tf.en(clave, d1)),
            "tramos": ([{"horas": round(x, 4), "tarifa": r, "desde": p.isoformat(), "hasta": u.isoformat()}
                        for r, x, p, u in tr] if len(tr) > 1 else []),
            "aus_h": aus_h, "aus_monto": round(tf.importe(clave, aus_segs), 2), "por_tipo": dict(a.get("por_tipo") or {}),
            "recortados": list(a.get("recortados") or []), "sin_tarifa": bool(_rs) and min(_rs) <= 0}
    return out


def horas_ausencia(n: dict) -> float:
    """Horas de ausencia pagada de una colilla: las guardadas en el concepto (v766) o, en una de antes, importe ÷ tarifa."""
    tar = _num(n.get("HourlyRate"))
    tot = 0.0
    for c in conceptos_de(n):
        if es_ausencia(c):
            if "horas" in c:
                tot += _num(c.get("horas"))
            elif tar > 0:
                tot += _num(c.get("monto")) / tar
    return tot


def es_retencion(c: dict) -> bool:
    return str(c.get("tipo", "")).lower() == "deduccion" and "PAYG" in str(c.get("concepto", ""))


def es_super(c: dict) -> bool:
    return str(c.get("tipo", "")).lower() == "aporte" and str(c.get("concepto", "")) == "Superannuation"


def _redondeo(x) -> float:
    """A céntimos, mitad hacia arriba (como se escribe un importe), sin el error del binario."""
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _pct_de(monto, bruto, defecto=None, otros=()) -> float:
    """El % de un importe sobre el bruto, para una colilla de ANTES de v766 (que no lo guardaba): el de la empresa si
    da ese mismo importe; si no, el de su LOTE (`otros`, de `_pct_lote`) si lo da; si no, el % «redondo» (de 0,5 en
    0,5, luego 0,25, 0,1, 0,05, 0,01) más cercano que lo da. Con un bruto pequeño varios lo dan (0,07 de 0,90 es 7,5 y
    también 8): por eso el lote va antes, y el mensaje dice el % usado."""
    m, b = _num(monto), _num(bruto)
    if b <= 0 or m <= 0:
        return 0.0
    for cand in ([defecto] if defecto else []) + [x for x in otros if x]:
        if _redondeo(b * _num(cand) / 100.0) == round(m, 2):
            return float(_num(cand))
    raw = 100.0 * m / b
    for paso in (0.5, 0.25, 0.1, 0.05, 0.01):
        cand = round(round(raw / paso) * paso, 4)
        if cand > 0 and _redondeo(b * cand / 100.0) == round(m, 2):
            return cand
    return round(raw, 4)


def _bruto(n: dict, con=None) -> float:
    con = conceptos_de(n) if con is None else con
    return _num(n.get("Base")) + sum(_num(c.get("monto")) for c in con if str(c.get("tipo", "")).lower() == "devengo")


def _pct_lote(n: dict, es) -> list:
    """El % que `generar` dio a las colillas del MISMO lote que `n` (empresa, periodo y minuto de creación; sin las de
    ajuste): el guardado si lo hay, o el deducido de la de mayor bruto, donde el redondeo ya no engaña (v766, ATL04)."""
    try:
        todas = list_nominas(str(n.get("Group", "")))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return []
    _cl = lambda x: (str(x.get("PeriodFrom", "")), str(x.get("PeriodTo", "")), str(x.get("Created", ""))[:16])  # noqa: E731
    guardados, mejor = [], (0.0, 0.0)
    for x in todas:
        if str(x.get("ID", "")) == str(n.get("ID", "")) or _cl(x) != _cl(n) \
                or str(x.get("Note", "")).startswith("Adjustment"):
            continue
        cx = conceptos_de(x)
        bx = _bruto(x, cx)
        for c in cx:
            if es(c):
                if "pct" in c:
                    guardados.append(_num(c["pct"]))
                elif bx > mejor[0]:
                    mejor = (bx, _pct_de(c.get("monto"), bx))
    return guardados + ([mejor[1]] if mejor[1] else [])


def _pcts(n: dict) -> tuple:
    """(super %, retención %) de una colilla.

    ⚠️ v766 · Codex ATL04/ATL05: se deducían de los importes REDONDEADOS (con 0,90 $ de bruto, 0,07 de retención daban
    7,78 % en vez de 7,5: el ajuste de 360 retenía 28 y no 27) y el super sumaba TODOS los aportes (un aporte fijo de
    25 sobre 400 lo hacía 18,25 %, y al añadir horas se cobraba dos veces). Ahora: el % que la colilla GUARDA en su
    concepto (`pct`, desde v766) y, en una de antes, `_pct_de` sobre el PAYG y el Superannuation solamente; los demás
    aportes y deducciones son importes fijos y no se tocan."""
    con = conceptos_de(n)
    bruto = _num(n.get("Base")) + sum(_num(c.get("monto")) for c in con if str(c.get("tipo", "")).lower() == "devengo")
    grupo = str(n.get("Group", ""))

    def _def(clave, por_defecto):
        try:
            return auth.group_num_setting(grupo, clave, por_defecto) if grupo else None
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            return None

    sup = ret = 0.0
    for c in con:
        if es_super(c):
            sup = _num(c["pct"]) if "pct" in c else _pct_de(c.get("monto"), bruto, _def("DefaultSuper", SUPER_DEFECTO),
                                                              _pct_lote(n, es_super))
        elif es_retencion(c):
            ret = _num(c["pct"]) if "pct" in c else _pct_de(c.get("monto"), bruto, _def("DefaultWithholding", 0.0),
                                                              _pct_lote(n, es_retencion))
    return sup, ret


def _recortar_ausencia(con: list, aus_h: float, tarifa: float) -> float:
    """Quita `aus_h` (> 0) horas a la ausencia pagada de los conceptos, de la última hacia atrás. Devuelve las quitadas."""
    import re as _re
    quedan = aus_h
    for c in reversed(con):
        if quedan <= 0.0001 or not es_ausencia(c):
            continue
        _h = _num(c["horas"]) if "horas" in c else (_num(c.get("monto")) / tarifa if tarifa > 0 else 0.0)
        quita = min(_h, quedan)
        if quita <= 0:
            continue
        nuevas = round(_h - quita, 4)
        c["horas"] = nuevas
        c["monto"] = round(nuevas * tarifa, 2)
        c["concepto"] = _re.sub(r" — [0-9.]+ h$", "", str(c.get("concepto", ""))) + f" — {nuevas:g} h"
        quedan = round(quedan - quita, 4)
    return round(aus_h - quedan, 4)


def _ausencia_que_resta(h: float, tarifa: float) -> dict:
    return {"concepto": f"Paid absence replaced by clocked hours — -{h:g} h", "tipo": "devengo",
            "monto": -round(h * tarifa, 2), "origen": "ausencia", "horas": -h}


def saldar_horas(nid: str, horas, creado_por: str = "", aus_horas=0.0, en_colilla=None) -> tuple:
    """Paga las horas que faltan de un periodo (v671, H15): a una colilla SIN pagar se le suman (horas, base, super y
    retención a su mismo %); si está pagada, va una colilla de AJUSTE del mismo periodo, solo con esas horas. `(ok, msg)`.

    ⚠️ v766 · Codex ATL03: `aus_horas` (≤ 0, de `horas_sin_pagar`) es la ausencia pagada que esas horas reemplazan (el
    mismo día ya no se paga dos veces): se le quita a la colilla, o va en el ajuste como un devengo negativo. Y el super
    y la retención, a SU % (`_pcts`, ATL04/ATL05) y guardado en el concepto."""
    n = get_nomina(nid)
    if not n:
        return False, t("Payslip not found.")
    h = round(_num(horas), 4)                 # v766 · exactas (4 decimales, como `generar`)
    if h <= 0:
        return False, t("There are no hours to add.")
    aus_h = max(0.0, -round(_num(aus_horas), 2))          # horas de ausencia que se QUITAN
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05/ABL03): la colilla y sus horas, otra vez FRESCAS y bajo el cerrojo de la hoja con lo que
    # se escribe: dos «Settle» a la vez (un doble toque, dos personas de la oficina) sumaban las horas dos veces o hacían
    # dos colillas de ajuste. Quien llama dice lo que vio (`en_colilla`); si ya no es eso, no se toca nada.
    with hojas.cerrojo(w):
        if en_colilla is not None:
            _invalidate()
            n = get_nomina(nid)
            if not n:
                return False, t("Payslip not found.")
            if abs(horas_en_colillas(n) - _num(en_colilla)) > 0.005:
                return False, t("These hours were settled or changed since you looked: nothing was added. Check them "
                                "and try again.")
        tarifa = _num(n.get("HourlyRate"))
        sup_pct, ret_pct = _pcts(n)
        _pcts_txt = t("super {s}% · withholding {r}%", s=f"{sup_pct:g}", r=f"{ret_pct:g}")
        if str(n.get("Status", "")).lower() != "pagada":
            con = conceptos_de(n)
            quitadas = _recortar_ausencia(con, aus_h, tarifa) if aus_h > 0 else 0.0
            if aus_h - quitadas > 0.005:
                # ⚠️ v774 · GAS-08: la ausencia la pagó OTRA colilla del periodo (esta es un ajuste): lo que falte por quitar va
                # restando, como en una pagada. Si no, el segundo pago tardío del mismo día pagaba ese día dos veces
                _q = round(aus_h - quitadas, 4)
                con.append(_ausencia_que_resta(_q, tarifa))
                quitadas = aus_h
            _horas_nuevas = round(_num(n.get("Hours")) + h, 4)
            # v774 · con dos tarifas en el periodo, `tarifa` es la media: a lo que ya tenía se le suma lo nuevo
            base = round(_num(n.get("Base")) + h * tarifa, 2) if tramos_de(n) else round(_horas_nuevas * tarifa, 2)
            bruto = base + sum(_num(c.get("monto")) for c in con if str(c.get("tipo", "")).lower() == "devengo")
            for c in con:
                if es_super(c):
                    c["monto"], c["pct"] = _redondeo(bruto * sup_pct / 100.0), sup_pct
                elif es_retencion(c):
                    c["monto"], c["pct"] = _redondeo(bruto * ret_pct / 100.0), ret_pct
            row = _find_row(w, nid)
            if row is None:
                return False, t("Payslip not found.")
            try:
                w.batch_update([
                    {"range": f"{_col_letter(_NCOL['Hours'])}{row}", "values": [[str(_horas_nuevas)]]},
                    {"range": f"{_col_letter(_NCOL['Base'])}{row}", "values": [[str(base)]]},
                    {"range": f"{_col_letter(_NCOL['ConceptsJSON'])}{row}",
                     "values": [[json.dumps(con, ensure_ascii=False)]]},
                    {"range": f"{_col_letter(_NCOL['Net'])}{row}", "values": [[str(neto(base, con))]]},
                    # v774 · con dos tarifas, lo añadido es un renglón más de su cuenta
                    *([{"range": f"{_col_letter(_NCOL['RateLines'])}{row}", "values": [[json.dumps(tramos_de(n) + [
                        {"horas": h, "tarifa": tarifa, "desde": str(n.get("PeriodFrom", "")),
                         "hasta": str(n.get("PeriodTo", ""))}])]]}] if tramos_de(n) else []),
                ], value_input_option="RAW")
            except Exception as e:
                return False, str(e)
            _invalidate()
            if quitadas > 0:
                return True, t("{h} h added to payslip {n}, and {a} h less of paid absence on the same days (one working "
                               "day is paid per day) · {p}.", h=f"{h:.2f}", n=nid, a=f"{quitadas:.2f}", p=_pcts_txt)
            return True, t("{h} h added to payslip {n} · {p}.", h=f"{h:.2f}", n=nid, p=_pcts_txt)
        # pagada: colilla de ajuste
        base = round(h * tarifa, 2)
        con = []
        if aus_h > 0:
            # en el ajuste, la ausencia ya pagada que esas horas reemplazan va RESTANDO (un devengo negativo)
            con.append(_ausencia_que_resta(aus_h, tarifa))
        bruto = round(base + sum(_num(c.get("monto")) for c in con), 2)
        # ⚠️ v774 · GAS-08: el super y la retención van SIEMPRE con su %, aunque hoy sean $0: un ajuste a $0 los perdía, y la
        # hora que se le añadía después iba «super 0% · withholding 0%»
        if ret_pct > 0:
            con.append({"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion",
                        "monto": _redondeo(bruto * ret_pct / 100.0), "pct": ret_pct})
        if sup_pct > 0:
            con.append({"concepto": "Superannuation", "tipo": "aporte",
                        "monto": _redondeo(bruto * sup_pct / 100.0), "pct": sup_pct})
        try:
            nuevo = _ids_nuevos(_max_num(), 1)[0]
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return False, hojas.aviso_sin_ids()
        try:
            w.append_rows([[nuevo, str(n.get("Group", "")), str(n.get("User", "")), str(n.get("Name", "")),
                            str(n.get("PeriodFrom", "")), str(n.get("PeriodTo", "")), str(h), str(tarifa), str(base),
                            json.dumps(con, ensure_ascii=False), str(neto(base, con)), "", "emitida",
                            f"{NOTA_AJUSTE}{nid}: hours clocked after it was paid", str(creado_por or ""),
                            clock.now().strftime("%Y-%m-%d %H:%M:%S"), ""]], value_input_option="RAW")
        except Exception as e:
            return False, str(e)
        _invalidate()
        if aus_h > 0:
            return True, t("Adjustment payslip {n} created: +{h} h worked and −{a} h of paid absence on the same days ({x} "
                           "was already paid) — net {m} · {p}.", n=nuevo, h=f"{h:.2f}", a=f"{aus_h:.2f}", x=nid,
                           m=f"${neto(base, con):,.2f}", p=_pcts_txt)
        return True, t("Adjustment payslip {n} created for {h} h ({x} was already paid) · {p}.", n=nuevo, h=f"{h:.2f}",
                       x=nid, p=_pcts_txt)


NOTA_AJUSTE = "Adjustment to "


def ajusta_a(n: dict) -> str:
    """El ID de la colilla que ajusta (v671), o "" si no es de ajuste."""
    x = str((n or {}).get("Note", "") or "")
    return x[len(NOTA_AJUSTE):].split(":")[0].strip() if x.startswith(NOTA_AJUSTE) else ""


def ajustes_de(nid: str, grupo: str) -> list:
    """Los IDs de las colillas de ajuste VIVAS de esa (v774 · GAS-09)."""
    return [str(x.get("ID", "")) for x in list_nominas(grupo) if ajusta_a(x) == str(nid)]


def horas_en_colillas(n: dict) -> float:
    """v768 · D3: las horas de TODAS las colillas (sin anular) de esa persona y ese periodo, leídas de la lista: lo que
    `horas_sin_pagar` llama `en_colilla` (sus `en_exactas`)."""
    _k = (str(n.get("User", "")), str(n.get("PeriodFrom", "")), str(n.get("PeriodTo", "")))
    return round(sum(_num(x.get("Hours")) for x in list_nominas(str(n.get("Group", "")))
                     if (str(x.get("User", "")), str(x.get("PeriodFrom", "")), str(x.get("PeriodTo", ""))) == _k), 4)


# ── Escrituras ───────────────────────────────────────────────────
def _max_num() -> int:
    """El mayor NOM- en uso, leído FRESCO (v581): es ruta de ESCRITURA, y un número
    sacado de la caché de 120 s puede salir repetido — el ID es la identidad (v323)."""
    from core import hojas
    w, _err = _ws()
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    ids = [str(f[0]) for f in hojas.valores_para_id(w)[1:] if f]
    mx = 0
    for nid in ids:
        nid = str(nid)
        if nid.startswith("NOM-"):
            try:
                mx = max(mx, int(nid.split("-")[1]))
            except Exception:
                pass
    return mx


def _ids_nuevos(mx: int, n: int) -> list:
    """`n` IDs NOM- libres a partir de `mx`, con una sola lectura (v581)."""
    from core import hojas
    # ⚠️ v768 · A16: sin el `except` de los `max + k` (sin la reserva de v654): `siguientes_ids_libres` tiene su red
    return hojas.siguientes_ids_libres("NOM-", mx, n, propia=NOMINAS_SHEET)


def solapes_de(grupo, d_iso, h_iso) -> dict:
    """{usuario: [{id, desde, hasta, nombre}]}: colillas (no anuladas) cuyo periodo SOLAPA con [d_iso, h_iso] sin ser
    el mismo. `generar` salta a esa persona (v364: se pagaban dos veces); v704 · V3 del ciclo 7: la vista previa lo
    dice ANTES (con 16/11–22/11 y la NOM-0006 de 17/11–22/11, la nota salía vacía)."""
    _d, _h = _parse_date(d_iso), _parse_date(h_iso)
    solapes = {}
    if _d and _h:
        for f in list_nominas(grupo):            # ya excluye las anuladas (v347)
            fd, fh = _parse_date(f.get("PeriodFrom")), _parse_date(f.get("PeriodTo"))
            if not fd or not fh:
                continue                          # sin fechas legibles no se puede afirmar
            if str(f.get("PeriodFrom", "")) == d_iso and str(f.get("PeriodTo", "")) == h_iso:
                continue                          # el duplicado EXACTO ya lo trata `existentes`
            if fd <= _h and _d <= fh:             # intersección de intervalos cerrados
                solapes.setdefault(str(f.get("User", "")), []).append(
                    {"id": str(f.get("ID", "")), "desde": str(f.get("PeriodFrom", "")),
                     "hasta": str(f.get("PeriodTo", "")),
                     "nombre": str(f.get("Name", "") or f.get("User", ""))})
    return solapes


@si_no_se_lee(lambda x: {"error": x})          # v769 · GAS-03: sin poder leer lo ya emitido, no se genera nada
def generar(grupo, desde, hasta, super_pct=0.0, ret_pct=0.0, creado_por="") -> dict:
    """Crea una nómina por usuario con horas en [desde, hasta]. (batch, 1 escritura).

    Precarga: retención (deducción = base×ret%) y superannuation (aporte = base×super%),
    ambos editables luego. Salta usuarios que YA tienen nómina de ese mismo periodo.
    Devuelve {creadas, omitidas, sin_tarifa: [nombres]}.

    ⚠️ v346 — SIN TARIFA NO SE GENERA (decisión del usuario). Antes se creaba igual con
    base $0: una colilla de $0 por trabajo hecho es un documento EQUIVOCADO, y se
    quedaba ahí (en la hoja real había una, `NOM-0002`: 8,69 h de trabajo → $0, emitida
    antes de que esa persona tuviera tarifa). Ahora se salta y se devuelve el NOMBRE
    para poder arreglarlo. **Es reversible**: al ponerle la tarifa y volver a generar el
    mismo periodo entra sin duplicar, porque no dejó fila que active el salto de
    duplicados. Al resto del equipo no le afecta: su nómina se genera igual.
    """
    w, err = _ws()
    if err:
        return {"error": err}
    d_iso, h_iso = str(desde), str(hasta)
    # ⚠️ v663 · solo jornadas CERRADAS: una abierta contaba «hasta ahora» y lo que siguiera
    # después de generar ya no entraba en ninguna colilla. Se nombra a quién se deja fuera.
    # ⚠️ v774 · HOR-02/GAS-16: fuera de VERDAD, también si tiene otras cerradas: se le hacía la colilla sin ese día, el aviso
    # decía «quedó fuera, genera otra vez», y al regenerar se omitía («already existed»). Cerrada, entra en el mismo periodo.
    _abiertas = timeclock.jornadas_abiertas(grupo, desde, hasta)
    abiertas = sorted(_abiertas.values())
    # ⚠️ v671 · quien tiene en el periodo una jornada CERRADA imposible (más de 16 h) queda FUERA hasta arreglarla
    # (H27 del ciclo 2: 71.95 h de un olvido se habrían pagado como trabajadas). Se dice a quién y por qué.
    largas = {}
    try:
        for _j in timeclock.jornadas_largas(grupo, desde=_parse_date(str(desde)), hasta=_parse_date(str(hasta))):
            largas.setdefault(_j["usuario"], _j)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("payroll.generar: no se pudieron mirar las jornadas largas: %s", e)
    # ⚠️ v347: las ANULADAS no bloquean. Antes se contaban como existentes, así que
    # **no había forma de reemitir el periodo de nadie**: anulabas la nómina mal hecha
    # y al regenerar decía «omitidas: 1» y no creaba nada. Si se puede deshacer, tiene
    # que poder rehacerse (el principio de v340 con lo archivado). La fila anulada se
    # queda como rastro de lo que se corrigió; `list_nominas` la oculta por defecto y
    # ni `resumen` ni el `costo_nomina` del P&L la cuentan, así que no se duplica nada.
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05): lo que ya hay (leído FRESCO), los solapes y el alta, juntos bajo el cerrojo de la hoja:
    # dos «Generate» del mismo periodo a la vez no se veían el uno al otro y pagaban dos veces (lo que v364 vio con dos
    # periodos que se solapaban, generados por dos personas a la vez).
    with hojas.cerrojo(w):
        _invalidate()
        _todas = list_nominas(grupo, incluir_anuladas=True)
        _vivas = [f for f in _todas if str(f.get("Status", "")).lower() != "anulada"]
        existentes = {(str(f.get("User", "")), str(f.get("PeriodFrom", "")), str(f.get("PeriodTo", "")))
                      for f in _vivas}
        # v774 · GAS-09: las de AJUSTE cuya original está anulada: tapan el periodo, y se dice cuál hay que anular
        _anul = {str(f.get("ID", "")) for f in _todas if str(f.get("Status", "")).lower() == "anulada"}
        _sueltas = {(str(f.get("User", "")), str(f.get("PeriodFrom", "")), str(f.get("PeriodTo", ""))): f
                    for f in _vivas if ajusta_a(f) in _anul}
        ajustes_sueltos = []

        # ⚠️ v364: el salto de duplicados de arriba compara la TERNA EXACTA, así que un
        # periodo que SOLAPA con otro ya emitido pasaba sin que nada avisara — y esas horas
        # se pagan DOS VECES. No es hipotético: salió con datos reales cuando dos personas
        # generaron nóminas a la vez (quincenas 20/07-02/08 y 03/08-16/08 contra un
        # 21/07-19/08); a `campo1` se le pagaron 567 h habiendo trabajado 354.
        # La conciliación de v313 lo detectaba («sin explicar −$36.035»), pero DESPUÉS de
        # emitir: aquí se corta antes.
        solapes = solapes_de(grupo, d_iso, h_iso)      # v704 · una definición, la usa también la vista previa

        # ⚠️ v430: las AUSENCIAS PAGADAS. La base sale de las horas FICHADAS, y quien está
        # de vacaciones o de baja no ficha: sin esto, aprobarle unas vacaciones a alguien
        # significaba pagarle $0 esa quincena — y si estuvo fuera el periodo ENTERO, ni
        # siquiera aparecía en `horas`, así que **no se le generaba nómina en absoluto**.
        # Por eso las claves se unen abajo en vez de recorrer solo lo fichado.
        # v774 · la cuenta entera (horas, tarifa de cada día y ausencias), de la MISMA función que la vista previa
        previo = calculo(grupo, desde, hasta)

        # v432: días en que la ausencia se recortó porque además se fichó. Se informan
        # para que el ajuste NO sea silencioso (ver `ausencias.horas_pagadas_grupo`).
        recortes = []
        for _k, _v in previo.items():
            for _r in _v["recortados"]:
                recortes.append({"nombre": _v.get("nombre") or _k, "usuario": _k,
                                 "fecha": str(_r["fecha"]), "fichadas": _r["fichadas"],
                                 "pagadas": _r["pagadas"]})

        rows, creadas, omitidas, sin_tarifa, solapadas = [], 0, 0, [], []
        fuera_largas = []
        try:
            base_num = _max_num()
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return {"error": hojas.aviso_sin_ids()}
        for clave, info in sorted(previo.items()):
            if (clave, d_iso, h_iso) in existentes:
                _aj = _sueltas.get((clave, d_iso, h_iso))
                if _aj:
                    ajustes_sueltos.append({"nombre": info["nombre"], "id": str(_aj.get("ID", "")), "de": ajusta_a(_aj)})
                else:
                    omitidas += 1
                continue
            if clave in _abiertas:
                continue                      # ya está en `abiertas`, con su nombre
            if clave in largas:
                _j = largas[clave]
                fuera_largas.append(f"{_j['nombre']} ({_j['horas']:.2f} h, {_j['entrada'][8:10]}/{_j['entrada'][5:7]})")
                continue
            if clave in solapes:
                # ⚠️ NO se emite: pagar dos veces las mismas horas es un error de dinero y
                # es MUY difícil de ver después (la colilla individual sale correcta; solo
                # el total del periodo delata). Se nombra el periodo que estorba para que
                # se pueda anular o cambiar el rango.
                for s in solapes[clave]:
                    solapadas.append({"nombre": s["nombre"], "usuario": clave,
                                      "id": s["id"], "desde": s["desde"], "hasta": s["hasta"]})
                continue
            tarifa = _num(info["tarifa"])
            if info["sin_tarifa"]:
                # ⚠️ v346: se SALTA, no se crea con $0 (ver el docstring).
                sin_tarifa.append((str(info.get("nombre") or clave), clave))
                continue
            # ⚠️ v766 · Codex AYL05: el dinero de las horas EXACTAS (sin redondear), redondeado una vez: 451 min a 48 $/h
            # son 360.80 (con 7.52 h, 360.96). `Hours` guarda 4 decimales para que horas × tarifa = base.
            _exactas, base = info["horas"], info["base"]
            conceptos = []

            # ⚠️ v430: la ausencia pagada va como DEVENGO, **no sumada a `Base`**. `Base` y
            # la columna `Horas` son «lo trabajado», y es contra eso que `conciliacion_mo`
            # (v313) contrasta la jornada fichada: meterlo dentro haría que cada vacación
            # aprobada apareciera como un descuadre («sin explicar») que no existe.
            _ah, monto_aus = info["aus_h"], info["aus_monto"]
            if base <= 0 and monto_aus <= 0:
                continue                      # v774 · HOR-02: una colilla de $0 no se hace (v346)
            if monto_aus > 0:
                from core import ausencias as _AU
                conceptos.append({
                    # ⚠️ En idioma BASE, sin `t()`: es el concepto de la COLILLA, que se
                    # imprime y se guarda en la hoja — un documento, no una pantalla (v436).
                    "concepto": (_AU.etiqueta_ausencias(info["por_tipo"])
                                 or "Paid absence") + f" — {_ah:g} h",
                    "tipo": "devengo", "monto": monto_aus, "origen": "ausencia", "horas": _ah})   # v766 · sus horas

            # ⚠️ La retención y el aporte se calculan sobre base + ausencia pagada: un día
            # de vacaciones es salario ordinario, y dejarlo fuera lo pagaría sin impuesto
            # ni superannuation. Los dos porcentajes siguen siendo editables después.
            bruto = round(base + monto_aus, 2)
            if ret_pct > 0:
                # ⚠️ v436: el texto se GUARDA en `ConceptosJSON`, así que esto solo afecta a
                # las nóminas NUEVAS; las ya emitidas conservan el suyo en español (son
                # datos históricos). Nadie compara este texto — se comparan `tipo` y
                # `origen`, que siguen igual.
                # v766 · Codex ATL04: el % VA en el concepto (`pct`): un ajuste lo usa en vez de deducirlo del importe
                conceptos.append({"concepto": "Income tax withheld (PAYG)",
                                  "tipo": "deduccion", "monto": _redondeo(bruto * ret_pct / 100.0), "pct": float(ret_pct)})
            if super_pct > 0:
                conceptos.append({"concepto": "Superannuation",
                                  "tipo": "aporte", "monto": _redondeo(bruto * super_pct / 100.0), "pct": float(super_pct)})
            nt = neto(base, conceptos)
            rows.append([
                "", grupo, clave, str(info["nombre"]), d_iso, h_iso,   # el ID, abajo (v581)
                str(round(_exactas, 4)), str(tarifa), str(base),
                json.dumps(conceptos, ensure_ascii=False), str(nt),
                "", "emitida", "", str(creado_por or ""),
                clock.now().strftime("%Y-%m-%d %H:%M:%S"),
                json.dumps(info["tramos"]) if info["tramos"] else "",          # v774 · GAS-05
            ])
            creadas += 1
        if rows:
            # ⚠️ v581 · los IDs, TODOS de una vez y saltando los que otra hoja referencia:
            # numerar `base + 1, + 2…` fila a fila se saltaba la comprobación de v427.
            for _f, _nid in zip(rows, _ids_nuevos(base_num, len(rows))):
                _f[0] = _nid
            w.append_rows(rows, value_input_option="RAW")
            _invalidate()
    # ⚠️ v348: desempatar HOMÓNIMOS. En producción salió `['Bobo', 'fijiofgjei',
    # 'fijiofgjei']`: dos personas distintas con el mismo nombre, en el aviso que
    # justamente te dice a quién ponerle la tarifa. El login solo se añade cuando el
    # nombre se repite, para no ensuciar el caso normal (regla de v151/v306/v319).
    _veces = {}
    for nom, _ in sin_tarifa:
        _veces[nom] = _veces.get(nom, 0) + 1
    st_txt = [f"{nom} ({clave})" if _veces[nom] > 1 else nom for nom, clave in sin_tarifa]
    return {"creadas": creadas, "omitidas": omitidas, "sin_tarifa": st_txt, "abiertas": abiertas,
            "solapadas": solapadas, "recortes": recortes, "largas": fuera_largas, "ajustes_sueltos": ajustes_sueltos}


def _find_row(w, nid):
    for i, r in enumerate(columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))):
        if str(r.get("ID", "")) == str(nid):
            return i + 2
    return None


def update_conceptos(nid: str, conceptos: list) -> tuple:
    w, err = _ws()
    if err:
        return False, err
    f = get_nomina(nid)
    if not f:
        return False, t("Payslip not found.")
    row = _find_row(w, nid)
    if row is None:
        return False, t("Payslip not found.")
    nt = neto(f.get("Base"), conceptos)
    try:
        w.batch_update([
            {"range": f"{_col_letter(_NCOL['ConceptsJSON'])}{row}",
             "values": [[json.dumps(conceptos, ensure_ascii=False)]]},
            {"range": f"{_col_letter(_NCOL['Net'])}{row}", "values": [[str(nt)]]},
        ], value_input_option="RAW")
    except Exception as e:
        return False, str(e)
    _invalidate()
    return True, t("Payslip updated.")


def marcar_pagada(nid: str, fecha="") -> tuple:
    w, err = _ws()
    if err:
        return False, err
    row = _find_row(w, nid)
    if row is None:
        return False, t("Payslip not found.")
    try:
        w.batch_update([
            {"range": f"{_col_letter(_NCOL['Status'])}{row}", "values": [["pagada"]]},
            {"range": f"{_col_letter(_NCOL['PaymentDate'])}{row}",
             "values": [[str(fecha or clock.today().isoformat())]]},
        ], value_input_option="RAW")
    except Exception as e:
        return False, str(e)
    _invalidate()
    return True, t("Payslip marked as paid.")


def deshacer_pago(nid: str) -> tuple:
    """v574 · «Mark as paid» por error no tenía vuelta atrás: vuelve a EMITIDA y sin fecha."""
    w, err = _ws()
    if err:
        return False, err
    row = _find_row(w, nid)
    if row is None:
        return False, t("Payslip not found.")
    try:
        w.batch_update([
            {"range": f"{_col_letter(_NCOL['Status'])}{row}", "values": [["emitida"]]},
            {"range": f"{_col_letter(_NCOL['PaymentDate'])}{row}", "values": [[""]]},
        ], value_input_option="RAW")
    except Exception as e:
        return False, str(e)
    _invalidate()
    return True, t("Payment undone: the payslip is unpaid again.")


def anular(nid: str) -> tuple:
    w, err = _ws()
    if err:
        return False, err
    row = _find_row(w, nid)
    if row is None:
        return False, t("Payslip not found.")
    # ⚠️ v574 · una PAGADA no se anula: el dinero ya salió, y anularla la sacaría de lo
    # pagado sin que nadie lo note. Primero se deshace el pago (la pantalla lo dice).
    if str((get_nomina(nid) or {}).get("Status", "")).lower() == "pagada":
        return False, t("A paid payslip cannot be voided: undo the payment first.")
    # ⚠️ v774 · GAS-09: con una de ajuste viva, el periodo no se puede volver a generar («already existed») y se perdía su
    # ausencia pagada: primero la de ajuste
    _aj = ajustes_de(nid, str((get_nomina(nid) or {}).get("Group", "")))
    if _aj:
        return False, t("It has an adjustment payslip ({l}): void that one first, or this period could not be generated "
                        "again.", l=", ".join(_aj))
    try:
        w.update_cell(row, _NCOL["Status"], "anulada")
    except Exception as e:
        return False, str(e)
    _invalidate()
    return True, t("Payslip voided.")
