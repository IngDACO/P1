# -*- coding: utf-8 -*-
"""Cerrar la empresa unos días, y volver a abrirla (v785).

`dias_empresa` dice QUÉ días son. Esto hace lo que un cierre deja detrás: a cada persona su ausencia (de sus vacaciones, pagada por la
empresa o sin paga: D2 del usuario, se elige cada vez), el tablero libre y UN aviso por persona. Y al quitarlo, lo deshace entero.

- Lo que una persona ya tuviera esos días se respeta: solo se cubren los que le quedan.
- De sus vacaciones sale lo que le quede; el resto, sin paga, y se dice ANTES de confirmar quién y cuánto (`vista`).
- A un casual no se le pagan (no acumula vacaciones ni cobra el día que no trabaja), como el festivo (D3).
- Un FESTIVO no deja ausencias: se deriva de la hoja. Solo libera el tablero.

Nada de aquí pinta: la ventana es `dias_empresa_ui`."""
import logging
import threading
from datetime import timedelta

from core import ausencias as AU
from core import clock
from core import condiciones as CD
from core import dias_empresa as DE
from core import roster as R
from core.fallos import LecturaFallida
from core.i18n import t
from core.num import dmy, parse_date

logger = logging.getLogger(__name__)

# Fair Work: casi todos los convenios piden 28 días de aviso por escrito para mandar a la gente de vacaciones en un cierre
AVISO_DIAS = 28
# cada cuántas semanas se repite (0 = no se repite), y el tope: un año de RDO cada dos semanas son 26
CADA = (0, 1, 2, 4)
MAX_REPETIDAS = 60


def repetidas(desde, hasta, cada, tope) -> list:
    """`[(desde, hasta)]`: ese rango y, con `cada` semanas > 0, los siguientes que empiecen hasta `tope`."""
    d0, d1, tope = parse_date(desde), parse_date(hasta), parse_date(tope)
    if not d0 or not d1 or d1 < d0:
        return []
    out = [(d0, d1)]
    while cada and tope and len(out) < MAX_REPETIDAS:
        a = d0 + timedelta(days=7 * cada * len(out))
        if a > tope:
            break
        out.append((a, a + (d1 - d0)))
    return out


def plantilla(grupo) -> list:
    """Quién trabaja en la empresa hoy (las cuentas que pueden entrar, sin el propietario), por nombre."""
    from core import auth
    return sorted((u for u in auth.list_users(grupo) if auth.activo(u) and str(u.get("Role", "")) != "owner" and u.get("User")),
                  key=lambda u: str(u.get("Name") or u["User"]).lower())


def nadie_libra(grupo, excepto) -> bool:
    """v786 · ¿Están TODOS entre los que trabajan? Entonces no hay día de empresa: nadie libra, y aun así los planes de obra dejaban de contarlo."""
    return bool(excepto) and not {str(u["User"]) for u in plantilla(grupo)} - {str(x) for x in excepto}


def _tramos(dias, laborables) -> list:
    """Los días sueltos en tramos `[(desde, hasta, n)]`: dos son del mismo tramo si entre ellos no hay otro día de trabajo."""
    pos, out = {d: i for i, d in enumerate(laborables)}, []
    for d in sorted(dias):
        if out and pos[d] == pos[out[-1][1]] + 1:
            out[-1] = (out[-1][0], d, out[-1][2] + 1)
        else:
            out.append((d, d, 1))
    return out


def reparto(grupo, rangos, paga, excepto=(), solo=None) -> list:
    """Lo que ese cierre (o esos: un RDO repetido) le deja a cada persona:
    `[{usuario, nombre, casual, filas: [(nº de rango, tipo, desde, hasta, días)], dias, saldo, faltan, ya}]`.

    `saldo` = días que salen de sus vacaciones; `faltan` = los que no le alcanzan y van sin paga; `ya` = los que ya tenía cubiertos.
    El saldo se gasta EN ORDEN y por periodo: dos RDO en el mismo año no cuentan dos veces el mismo día."""
    out = []
    vivas = {}
    for a in AU.list_group(grupo):
        if str(a.get("Status", "")) in AU.VIGENTES:
            vivas.setdefault(str(a.get("User", "")), []).append((parse_date(a.get("From")), parse_date(a.get("To"))))
    fest = DE.festivos(grupo)
    laborables = [[d for d in AU.dias_del_rango(a, b) if d not in fest] for a, b in rangos]
    for u in plantilla(grupo):
        usr = str(u["User"])
        if usr in set(excepto) or (solo is not None and usr not in solo):
            continue
        ing = parse_date(u.get("StartedOn"))
        ya = lambda d: any(a and b and a <= d <= b for a, b in vivas.get(usr, ()))          # noqa: E731
        p = {"usuario": usr, "nombre": str(u.get("Name") or usr), "casual": False, "filas": [], "dias": 0, "saldo": 0, "faltan": 0,
             "ya": 0}
        libres = {}                                        # {inicio del periodo: días de vacaciones que le quedan}
        for i, dias in enumerate(laborables):
            suyos = [d for d in dias if not ing or d >= ing]
            p["ya"] += sum(1 for d in suyos if ya(d))
            suyos = [d for d in suyos if not ya(d)]
            por_tipo = {}
            for d in suyos:
                if CD.es_casual(u, d):
                    p["casual"] = True
                    tipo = "libre"
                elif paga == DE.PAGA_EMPRESA:
                    tipo = AU.EMPRESA
                elif paga == DE.SIN_PAGA:
                    tipo = "libre"
                else:
                    per = AU.periodo_saldo(grupo, usr, d)
                    if per["desde"] not in libres:
                        libres[per["desde"]] = max(0, int(AU.saldo(grupo, usr, "vacaciones", ref=d)["disponibles"]))
                    if libres[per["desde"]] > 0:
                        libres[per["desde"]] -= 1
                        p["saldo"] += 1
                        tipo = "vacaciones"
                    else:
                        p["faltan"] += 1
                        tipo = "libre"
                por_tipo.setdefault(tipo, []).append(d)
            for tipo, ds in por_tipo.items():
                p["filas"] += [(i, tipo, a, b, n) for a, b, n in _tramos(ds, dias)]
            p["dias"] += len(suyos)
        out.append(p)
    return out


def en_tablero(grupo, fechas, excepto=(), solo=None) -> int:
    """Cuántas asignaciones de TRABAJO hay en el tablero esos días (las que se van a liberar). `solo`: las de esas personas."""
    n, semanas = 0, {}
    for f in fechas:
        semanas.setdefault(R.lunes_de(f), []).append(f)
    for lun, fs in semanas.items():
        datos = R.get_semana(grupo, lun) or {}
        for usr in datos:
            if str(usr) in excepto or (solo is not None and str(usr) not in solo):
                continue
            for f in fs:
                n += sum(1 for it in R.celda_items(datos, usr, R.DIAS_TODOS[f.weekday()]) if it["asig"] not in R.ESTADOS)
    return n


def obras_que_se_mueven(grupo, nuevos) -> list:
    """`[(id, nombre, fin previsto de hoy, el de después)]` de las obras activas si esos días dejan de contar (D1), de la que más se
    mueve a la que menos."""
    from core import projects as P
    from core.calendario import Calendario
    nuevos, out = frozenset(nuevos), []
    for p in P.list_projects(grupo=grupo):
        if not P.es_activa(p):
            continue
        try:
            s = P.project_schedule(str(p.get("ID", "")))
        except LecturaFallida:
            raise
        except Exception as e:
            logger.warning("cierres: el plan de %s: %s", p.get("ID"), e)
            continue
        cal = ((s or {}).get("sched") or {}).get("cal")
        if not s or cal is None or nuevos <= cal.libres:
            continue
        x = float(s["sched"]["total_dias"]) + float(s["proj"].get("dias_cadena") or 0)
        antes, desp = cal.fin(x), Calendario(cal.inicio, cal.pausas, None, cal.libres | nuevos).fin(x)
        if desp > antes:
            out.append((str(p.get("ID", "")), str(p.get("Name", "")), antes, desp))
    return sorted(out, key=lambda x: (-(x[3] - x[2]).days, x[1].lower()))


def vista(grupo, clase, rangos, paga, excepto=()) -> dict:
    """Lo que va a pasar, ANTES de confirmar: `{fechas, personas, tablero, obras, aviso}`. No escribe nada."""
    fest = DE.festivos(grupo)
    fechas = [d for a, b in rangos for d in AU.dias_del_rango(a, b, True) if d not in fest]
    lab = [d for d in fechas if d.weekday() < 5]
    hoy = clock.today(grupo)
    return {"fechas": fechas, "laborables": lab,
            "personas": [] if clase == DE.FESTIVO else reparto(grupo, rangos, paga, excepto),
            "tablero": en_tablero(grupo, [d for d in fechas if d >= hoy], set(excepto)),
            "obras": obras_que_se_mueven(grupo, lab) if lab else [],
            # el plazo de aviso solo pesa si se manda a la gente de vacaciones
            "aviso": (AVISO_DIAS if paga == DE.PAGA_SALDO and clase != DE.FESTIVO and rangos
                      and (rangos[0][0] - hoy).days < AVISO_DIAS else 0)}


def _filas(grupo, r, personas, i, nombre):
    return [{"usuario": p["usuario"], "nombre": p["nombre"], "tipo": tipo, "desde": a, "hasta": b, "motivo": nombre,
             "dia_empresa": r} for p in personas for k, tipo, a, b, _n in p["filas"] if k == i]


def cerrar(grupo, clase, nombre, rangos, paga, excepto, quien, avisar=True) -> tuple:
    """Cierra la empresa esos días. (ok, {ids, creadas, saltadas, tablero, sin_tablero} | mensaje).

    El orden es: el día de empresa → la ausencia de cada uno → el tablero → los avisos. Si las ausencias no se pueden guardar, el
    día de empresa se quita y no queda nada a medias; si falla el tablero, lo demás vale y se dice
    (`vaciar_tablero` lo vuelve a intentar, desde la ficha del día)."""
    excepto = tuple(excepto or ())
    if nadie_libra(grupo, excepto):
        return False, t("Everyone is on the list of who works, so nobody would be off. Leave at least one person out of it.")
    personas = [] if clase == DE.FESTIVO else reparto(grupo, rangos, paga, excepto)
    ok, ids = DE.anadir(grupo, [{"clase": clase, "nombre": nombre, "desde": a, "hasta": b, "paga": paga, "excepto": excepto}
                                for a, b in rangos], quien)
    if not ok:
        return False, ids
    res = {"ids": ids, "creadas": [], "saltadas": [], "tablero": 0, "sin_tablero": ""}
    if clase == DE.FESTIVO:
        hoy = clock.today(grupo)
        okt, n = R.liberar_dias(grupo, [d for a, b in rangos for d in AU.dias_del_rango(a, b, True) if d >= hoy], set(excepto))
        res["tablero"], res["sin_tablero"] = (n, "") if okt else (0, str(n))
        return True, res
    filas = [f for i, cid in enumerate(ids) for f in _filas(grupo, cid, personas, i, nombre)]
    if filas:
        oka, x = AU.alta_varias(grupo, filas, quien)
        if not oka:
            mal = [c for c in ids if not DE.quitar(grupo, c, quien)[0]]
            return False, (x if not mal else t("{e} And the company day could not be undone: remove it from the list.", e=x))
        res["creadas"], res["saltadas"] = x["creadas"], x["saltadas"]
        okt, n = R.poner_ausencias(grupo, res["creadas"])
        res["tablero"], res["sin_tablero"] = (n, "") if okt else (0, str(n))
        if avisar:
            avisar_dias(grupo, nombre, res["creadas"])
    return True, res


def cargar_festivos(grupo, quien) -> tuple:
    """Pone los festivos oficiales que faltan, de una vez, y libera el tablero de esos días. (ok, {cuantos, tablero, sin_tablero} |
    mensaje)."""
    faltan = DE.por_cargar(grupo)
    if not faltan:
        return True, {"cuantos": 0, "tablero": 0, "sin_tablero": ""}
    ok, ids = DE.anadir(grupo, [{"clase": DE.FESTIVO, "nombre": n, "desde": d, "hasta": d, "paga": "", "excepto": ()}
                                for d, n in faltan], quien)
    if not ok:
        return False, ids
    okt, n = R.liberar_dias(grupo, [d for d, _n in faltan])
    return True, {"cuantos": len(ids), "tablero": n if okt else 0, "sin_tablero": "" if okt else str(n)}


def de_cierre(grupo, cid) -> list:
    """Las ausencias vigentes que dejó ese cierre."""
    return [a for a in AU.list_group(grupo) if str(a.get("CompanyDay", "") or "") == str(cid) and str(a.get("Status", "")) in AU.VIGENTES]


def sin_cubrir(grupo, r) -> list:
    """Quien trabaja hoy en la empresa y ese cierre no le alcanza (entró después, o se le canceló): `reparto` de esa gente."""
    if str(r.get("Kind", "")) == DE.FESTIVO:
        return []
    a, b = DE._rango(r)
    if not a or b < clock.today(grupo):
        return []
    return [p for p in reparto(grupo, [(a, b)], str(r.get("Pay", "")), DE.exceptos(r)) if p["dias"]]


def sumar_gente(grupo, cid, quien) -> tuple:
    """Mete en el cierre a quien le falta (`sin_cubrir`). (ok, {personas, sin_tablero} | mensaje)."""
    r = DE.get(grupo, cid)
    if not r or str(r.get("Status", "")) != DE.ACTIVO:
        return False, t("That company day was not found.")
    ps = sin_cubrir(grupo, r)
    if not ps:
        return True, {"personas": 0, "sin_tablero": ""}
    ok, x = AU.alta_varias(grupo, _filas(grupo, cid, ps, 0, str(r.get("Name", ""))), quien)
    if not ok:
        return False, x
    okt, n = R.poner_ausencias(grupo, x["creadas"])
    avisar_dias(grupo, str(r.get("Name", "")), x["creadas"])
    return True, {"personas": len({a["User"] for a in x["creadas"]}), "sin_tablero": "" if okt else str(n)}


def cambiar_excepto(grupo, cid, trabajan, quien) -> tuple:
    """Quién trabaja ese día de empresa, cambiado después. (ok, {trabajan, libran, sin_tablero} | mensaje): a quien pasa a trabajar se le cancela lo
    suyo de ese cierre (y se le dice); a quien deja de trabajar se le da, como a los demás."""
    r = DE.get(grupo, cid)
    if not r or str(r.get("Status", "")) != DE.ACTIVO:
        return False, t("That company day was not found.")
    antes, ahora = DE.exceptos(r), {str(x) for x in trabajan or ()}
    if nadie_libra(grupo, ahora):
        return False, t("If everyone works it, it is not a day off: use «Remove» instead.")
    nuevos = ahora - antes
    ok, m = DE.poner_excepto(grupo, cid, ahora)
    if not ok:
        return False, m
    fuera, sin_tab = [], ""
    if nuevos:
        ok, fuera = AU.cancelar_varias(grupo, lambda a: str(a.get("CompanyDay", "") or "") == str(cid)
                                       and str(a.get("User", "")) in nuevos, quien)
        if not ok:
            okv, mv = DE.poner_excepto(grupo, cid, antes)    # como estaba: si no, trabajaría y tendría sus vacaciones gastadas
            return False, (fuera if okv else f"{fuera} {mv}")
        if fuera:
            okt, nt = R.poner_ausencias(grupo, fuera, quitar=True)
            sin_tab = "" if okt else str(nt)
            avisar_dias(grupo, str(r.get("Name", "")), fuera, quitado=True)
    n = 0
    if antes - ahora:
        if str(r.get("Kind", "")) == DE.FESTIVO:
            n = len(antes - ahora)
        else:
            ok, x = sumar_gente(grupo, cid, quien)
            if not ok:
                return False, x
            n, sin_tab = x["personas"], sin_tab or x["sin_tablero"]
    return True, {"trabajan": len({a["User"] for a in fuera}), "libran": n, "sin_tablero": sin_tab}


def quedan_en_tablero(grupo, r) -> int:
    """Las asignaciones que siguen puestas en ese día de empresa, de hoy en adelante: el tablero falló al cerrar, o alguien las puso
    después. Las de quien lo trabaja no cuentan."""
    a, b = DE._rango(r)
    if not a:
        return 0
    hoy = clock.today(grupo)
    ds = [d for d in AU.dias_del_rango(a, b, True) if d >= hoy]
    if str(r.get("Kind", "")) == DE.FESTIVO:
        return en_tablero(grupo, ds, DE.exceptos(r))
    suyas = {}
    for x in de_cierre(grupo, r.get("ID")):
        suyas.setdefault(str(x.get("User", "")), set()).update(AU.dias_de(x))
    return sum(en_tablero(grupo, [d for d in ds if d in v], solo={u}) for u, v in suyas.items())


def vaciar_tablero(grupo, cid) -> tuple:
    """Quita del tablero lo que siga asignado en ese día de empresa (`quedan_en_tablero`). (ok, mensaje)."""
    r = DE.get(grupo, cid)
    if not r or str(r.get("Status", "")) != DE.ACTIVO:
        return False, t("That company day was not found.")
    if str(r.get("Kind", "")) == DE.FESTIVO:
        a, b = DE._rango(r)
        hoy = clock.today(grupo)
        ok, n = R.liberar_dias(grupo, [d for d in AU.dias_del_rango(a, b, True) if d >= hoy], DE.exceptos(r))
    else:
        ok, n = R.poner_ausencias(grupo, de_cierre(grupo, cid))
    return ok, (t("The board is free on those days.") if ok else str(n))


def reabrir(grupo, cid, quien) -> tuple:
    """Quita un día de empresa y lo que dejó. (ok, {personas, sin_tablero} | mensaje).

    Primero las ausencias y al final el día: si algo falla en medio, el día sigue en la lista y se puede volver a tocar «Remove»."""
    r = DE.get(grupo, cid)
    if not r or str(r.get("Status", "")) != DE.ACTIVO:
        return False, t("It had already been removed.")
    ok, x = AU.cancelar_varias(grupo, lambda a: str(a.get("CompanyDay", "") or "") == str(cid), quien)
    if not ok:
        return False, x
    okt, n = R.poner_ausencias(grupo, x, quitar=True)
    ok2, m = DE.quitar(grupo, cid, quien)
    if not ok2:
        return False, m
    if x:
        avisar_dias(grupo, str(r.get("Name", "")), x, quitado=True)
    return True, {"personas": len({a["User"] for a in x}), "sin_tablero": "" if okt else str(n)}


def avisar_dias(grupo, titulo, filas, quitado=False) -> None:
    """UN aviso por persona con todos sus días, en un hilo (13 personas eran 13 correos seguidos antes de volver a pintar). En inglés,
    como el resto de avisos, y sin parar nada si el correo falla."""
    from core import auth, notify
    titulo = notify.ajeno(titulo)                      # lo teclea la oficina y va en un correo HTML (v778)
    por = {}
    for a in filas:
        por.setdefault(str(a.get("User", "")), []).append(a)
    if not por:
        return
    fichas = {str(u.get("User", "")): u for u in auth.list_users(grupo)}

    def _dia(a):
        d, h = dmy(a.get("From")), dmy(a.get("To"))
        x = AU.cfg_tipo(a.get("Type", ""))
        _m = notify.ajeno(str(a.get("Reason", "") or "").strip())
        return (f"• {d}" + (f" → {h}" if h != d else "") + f" · {a.get('Days', '')} day(s) · {x.get('nombre', '')}"
                + ("" if x.get("pagado") else " (unpaid)") + (f" · {_m}" if _m and _m != titulo else ""))

    def _hilo():
        for usr, suyas in por.items():
            try:
                _c = ("cancelled" if quitado else "in your calendar")
                notify.enviar_a(fichas.get(usr), usr, f"🌴 {titulo}: days off {_c}",
                                [f"<b>{titulo}</b>: these days off are {_c}.", "",
                                 *[_dia(a) for a in sorted(suyas, key=lambda x: str(x.get('From', '')))], "",
                                 "You can see them in COPEX → My absences."])
            except Exception as e:
                logger.warning("cierres: el aviso a %s: %s", usr, e)
    threading.Thread(target=_hilo, name="dias-libres", daemon=True).start()
