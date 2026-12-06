# -*- coding: utf-8 -*-
"""Conversión de v726 · T1 del usuario («conviértelas», 02/12/2026): las obras que en realidad eran TRABAJOS pasan a
ser trabajos (JOB-####), y la de prueba se borra.

    PRJ-0028 Delivery · Completed  → trabajo CERRADO (aislado, su cliente)
    PRJ-0029 Other    · On hold    → trabajo EN PAUSA (aislado, tipo «Repair»: una reparación de puerta de rellano)
    PRJ-0033 Delivery · Planned    → trabajo POR PROGRAMAR (aislado; su cotización 0002 apunta al trabajo, con su precio)
    PRJ-0041 «C1 — Throwaway» (archivada, «delete at the end») → se BORRA

Lo que cuelga de ellas (medido en solo lectura el 06/12): ni horas, ni documentos, ni compras, ni facturas, ni alarmas;
sí el tablero (13 celdas), la cotización COT-0005, el rastro de cambios y los resúmenes del día (esos dos son HISTORIA:
no se reescriben). El tablero y la cotización se re-apuntan al trabajo; la obra se borra con sus actividades
(`projects.delete_project`); el trabajo guarda `desde` = la PRJ, así que un enlace viejo abre el trabajo.

    py -3.12 sueltos/convertir_trabajos_v726.py             → EN SECO: lo que haría
    py -3.12 sueltos/convertir_trabajos_v726.py --columnas  → SOLO adelanta la migración (trampa 59): las columnas
                                                               ParentID y JobJSON de Projects y la hoja JobTypes, en el
                                                               libro de cliente1 y en el maestro
    py -3.12 sueltos/convertir_trabajos_v726.py --aplicar   → copia en D:\\CopeX\\migraciones\\v726 y CONVIERTE

⚠️ `--aplicar` ESCRIBE en la hoja real de cliente1 (datos de PRUEBA). Se lanza DESPUÉS de desplegar v726: con v725 en
producción, un JOB-#### saldría en la cartera como una obra.
"""
import json
import os
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "migracion-v726", "nombre": "Jobs conversion v726", "rol": "owner",
                            "grupo": ""}
from core import clock, tenant                          # noqa: E402
from core import jobs as J                                         # noqa: E402
from core import projects as P                                     # noqa: E402

G = "cliente1"
APLICAR = "--aplicar" in sys.argv
COLUMNAS = "--columnas" in sys.argv
QUIEN = "migracion-v726"
COPIA = r"D:\CopeX\migraciones\v726"

# El tipo de la reparación (PRJ-0029 era «Other»): una empresa de ascensores repara; es un tipo más de su lista.
REPAIR = {"nombre": "Repair", "color": "#d4537e", "modo": J.MODO_AISLADO, "certs": "",
          "checklist": "Isolate the lift\nReplace the faulty part\nTest the door and the lift\nPhoto of the finished work",
          "servicio_id": "", "prestart": True}

CONVERTIR = {
    "PRJ-0028": {"tipo": "Delivery", "estado": J.CERRADO},
    "PRJ-0029": {"tipo": "Repair", "estado": J.EN_PAUSA},
    "PRJ-0033": {"tipo": "Delivery", "estado": J.POR_PROGRAMAR, "cotizacion": "COT-0005"},
}
BORRAR = ("PRJ-0041",)


def _migrar_columnas():
    """Trampa 59: abrir Projects con los HEADERS nuevos añade ParentID y JobJSON; abrir JobTypes la crea. En el libro de
    cliente1 y en el maestro (sin sesión de grupo, `get_sheet` cae en el maestro)."""
    for donde in (G, None):
        if donde:
            with tenant.como_grupo(donde):
                _pw, _e = P._projects_ws()
                _tw = J._ws_tipos()
        else:
            _pw, _e = P._projects_ws()
            _tw = J._ws_tipos()
        print("  %-9s Projects: %s · cabecera termina en %s · JobTypes: %s"
              % (donde or "maestro", "OK" if _pw is not None else _e,
                 (_pw.row_values(1)[-3:] if _pw is not None else "—"), "OK" if _tw is not None else "NO"))


def _iso(x):
    return str(x or "").strip()[:10]


def _hist(e, f, u, n=""):
    return {"e": e, "f": str(f or "")[:16], "u": str(u or ""), "n": str(n or "")}


def _plan(prj, conv, ahora):
    """El trabajo que sale de esta obra: los campos de `J.crear` y lo que se guarda después (historia, constancia)."""
    pid = str(prj.get("ID"))
    acts = [a for a in P.list_activities(pid)] if hasattr(P, "list_activities") else []
    a0 = acts[0] if acts else {}
    ini_real, fin_real = _iso(a0.get("ActualStartDate")), _iso(a0.get("ActualEndDate"))
    creado, por = str(prj.get("Created", "")), str(prj.get("CreatedBy", "")) or QUIEN
    est = conv["estado"]
    _de = "converted from the project %s (%s, %s)" % (pid, prj.get("Type", ""), prj.get("Status", ""))
    hist = [_hist("Created", creado, por, _de)]
    hecho = None
    if est in (J.CERRADO, J.EN_PAUSA):
        hist.append(_hist(J.PROGRAMADO, creado, por))
        if ini_real:
            hist.append(_hist(J.EN_CURSO, ini_real, "", "actual start on the project"))
    if est == J.CERRADO:
        hecho = {"u": "", "f": (fin_real or _iso(prj.get("EndDateEst"))),
                 "nota": "Completed on the project %s (100%%, actual end %s)."
                         % (pid, "/".join(reversed((fin_real or _iso(prj.get("EndDateEst"))).split("-")))),
                 "fotos": []}
        hist.append(_hist(J.HECHO, hecho["f"], "", hecho["nota"]))
        hist.append(_hist(J.CERRADO, ahora, QUIEN, "the project was Completed"))
    if est == J.EN_PAUSA:
        hist.append(_hist(J.EN_PAUSA, ahora, QUIEN, "it was on hold on the project (%s%% done)"
                          % int(float(prj.get("Progress") or 0))))
    if est == J.POR_PROGRAMAR and _iso(prj.get("StartDate")):
        hist[0]["n"] += "; it was planned for %s and has to be scheduled again" % "/".join(
            reversed(_iso(prj.get("StartDate")).split("-")))
    desde = hasta = ""
    if est != J.POR_PROGRAMAR:
        desde, hasta = _iso(prj.get("StartDate")), _iso(prj.get("EndDateEst"))
    return {"pid": pid, "titulo": str(prj.get("Name", "")), "cliente": str(prj.get("Client", "")),
            "cliente_id": str(prj.get("ClientID", "")), "desde": desde, "hasta": hasta,
            "direccion": str(prj.get("Location", "")), "lat": str(prj.get("Lat", "")), "lng": str(prj.get("Lng", "")),
            "crew": [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()],
            "instrucciones": str(prj.get("Instructions", "")), "estado": est, "historia": hist, "hecho": hecho,
            "creado": creado, "por": por, "budget": str(prj.get("Budget", "") or ""),
            "manual": est if est in J.MANUALES else "", "antes": J.EN_CURSO if est == J.EN_PAUSA else ""}


def _precio_de_cotizacion(cid):
    from core import quotes as Q
    c = next((x for x in Q._records() if str(x.get("ID")) == cid), {})
    if not c:
        return {}, {}
    try:
        lineas = json.loads(c.get("LinesJSON") or "[]")
    except Exception:
        lineas = []
    horas = round(sum(float(li.get("horas") or 0) for li in lineas), 2)
    return c, {"origen": "quote", "cotizacion": cid, "numero": str(c.get("Number", "")),
               "precio": round(float(c.get("Subtotal") or 0), 2), "horas": horas}


def _repuntar_tablero(mapa, quitar=(), escribir=True):
    """Cada celda del tablero que apunta a una PRJ convertida pasa a apuntar a su trabajo, y lo que apunta a una que se
    BORRA (`quitar`) sale del tablero: `projects.delete_project` no toca el tablero y dejaría asignaciones a una obra
    que ya no existe (1 batch_update). Con `escribir=False` solo cuenta. Devuelve (re-apuntadas, quitadas)."""
    from core import roster as R
    w = R._ws_roster()
    vals = w.get_all_values()
    quitar = set(quitar)
    lote, n, fuera = [], 0, 0
    for i, r in enumerate(vals):
        if i == 0 or len(r) < 5 or str(r[1]) != G or not any(p in r[4] for p in list(mapa) + list(quitar)):
            continue
        d = json.loads(r[4] or "{}")
        for dk, cel in list(d.items()):
            c = R._norm_cell(cel)
            items = []
            for it in c["items"]:
                if it["asig"] in quitar:
                    fuera += 1
                    continue
                a = mapa.get(it["asig"], it["asig"])
                n += a != it["asig"]
                items.append({"a": a, "i": it["ini"], "f": it["fin"]})
            if items or str(c["nota"]).strip():
                d[dk] = {"items": items, "nota": c["nota"]}
            else:
                d.pop(dk)
        lote.append({"range": R._a1(i + 1, 5), "values": [[json.dumps(R._compact(d), ensure_ascii=False)]]})
    if lote and escribir:
        w.batch_update(lote, value_input_option="RAW")
        R._invalidate()
    return n, fuera


def main():
    if COLUMNAS:
        print("Adelantar la migración (trampa 59):")
        _migrar_columnas()
        return
    ahora = clock.now().strftime("%Y-%m-%d %H:%M")
    with tenant.como_grupo(G):
        prjs = {p: P.get_project(p) for p in list(CONVERTIR) + list(BORRAR)}
        falta = [p for p, v in prjs.items() if not v]
        if falta:
            print("⚠️ No están (¿ya convertidas?):", falta)
            for p in falta:
                print("   ", p, "→", J.por_alias(p) or "—")
            if all(p in falta for p in CONVERTIR):
                return
        planes = {p: _plan(prjs[p], c, ahora) for p, c in CONVERTIR.items() if prjs.get(p)}
        cot, precio = _precio_de_cotizacion("COT-0005")
        print("EN SECO" if not APLICAR else "APLICANDO", "· cliente1 ·", ahora)
        for p, pl in planes.items():
            print("\n%s → %s · %s · %s" % (p, CONVERTIR[p]["tipo"], pl["estado"], pl["titulo"]))
            print("   cliente %s (%s) · %s–%s · crew %s · %s" % (pl["cliente"], pl["cliente_id"] or "sin ID",
                                                               pl["desde"] or "sin fecha", pl["hasta"], pl["crew"],
                                                               pl["direccion"]))
            for h in pl["historia"]:
                print("   ·", h)
            if CONVERTIR[p].get("cotizacion"):
                print("   precio de la cotización:", precio, "· la cotización", cot.get("ID"), "→ el trabajo")
        print("\nBorrar:", BORRAR)
        print("tablero (re-apuntar, quitar):",
              _repuntar_tablero({p: "JOB-?" for p in planes}, [b for b in BORRAR if prjs.get(b)], escribir=False))
        if not APLICAR:
            print("\n(nada escrito: --aplicar para convertir)")
            return

        os.makedirs(COPIA, exist_ok=True)
        with open(os.path.join(COPIA, "copia_%s.json" % clock.now().strftime("%Y%m%d_%H%M")), "w",
                  encoding="utf-8") as f:
            json.dump({"proyectos": prjs, "actividades": {p: P.list_activities(p) for p in prjs if prjs[p]},
                       "cotizacion": cot}, f, ensure_ascii=False, indent=1, default=str)
        print("\ncopia en", COPIA)

        print("tipos sembrados:", J.sembrar(G, QUIEN))
        tipos = {str(tp.get("Name")): str(tp.get("ID")) for tp in J.list_tipos(G, incluir_inactivos=True)}
        if "Repair" not in tipos:
            ok, rid = J.crear_tipo(G, creado_por=QUIEN, **REPAIR)
            print("tipo Repair:", ok, rid)
            tipos = {str(tp.get("Name")): str(tp.get("ID")) for tp in J.list_tipos(G, incluir_inactivos=True)}
        mapa = {}
        for p, pl in planes.items():
            ok, jid = J.crear(G, tipos[CONVERTIR[p]["tipo"]], pl["titulo"], cliente=pl["cliente"],
                              cliente_id=pl["cliente_id"], desde=pl["desde"], hasta=pl["hasta"],
                              direccion=pl["direccion"], lat=pl["lat"], lng=pl["lng"], crew=pl["crew"],
                              instrucciones=pl["instrucciones"], precio=precio if CONVERTIR[p].get("cotizacion") else None,
                              creado_por=pl["por"], al_tablero=False, desde_obra=p, estado_inicial=pl["estado"])
            print("\n%s → %s %s" % (p, ok, jid))
            if not ok:
                print("   ⚠️ se para aquí: no se borra nada")
                return
            mapa[p] = jid
            d = J.datos(J.get(jid))
            d["historia"] = pl["historia"]
            if pl["hecho"]:
                d["hecho"] = pl["hecho"]
            if pl["antes"]:
                d["antes"] = pl["antes"]
            campos = {"JobJSON": json.dumps(d, ensure_ascii=False), "Created": pl["creado"]}
            if pl["manual"]:
                campos["ManualStatus"] = pl["manual"]
            if pl["budget"]:
                campos["Budget"] = pl["budget"]
            print("   guardado:", P.update_project(jid, campos))
        print("\ntablero (re-apuntadas, quitadas):", _repuntar_tablero(mapa, [b for b in BORRAR if prjs.get(b)]))
        if cot and "PRJ-0033" in mapa:
            from core import quotes as Q
            w = Q._ws()
            row, _r = Q._fila(w, cot["ID"])
            print("cotización", cot["ID"], "→", mapa["PRJ-0033"], Q._set(w, row, {"ProjectID": mapa["PRJ-0033"]}))
            try:
                Q._invalidate()
            except Exception:
                pass
        for p in list(mapa) + [b for b in BORRAR if prjs.get(b)]:
            print("borrar", p, P.delete_project(p))
        P._invalidate()

        print("\n── Comprobación ──")
        for p, jid in mapa.items():
            j = J.get(jid)
            print("  %s: %s · %s · %s · alias %s · PRJ existe: %s" % (jid, j.get("Type"), J.estado(j), j.get("Name"),
                                                                       J.por_alias(p), bool(P.get_project(p))))
        print("  PRJ-0041 existe:", bool(P.get_project("PRJ-0041")))


if __name__ == "__main__":
    main()
