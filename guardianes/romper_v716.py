# -*- coding: utf-8 -*-
"""Batería de roturas de v716 («Finish», Today's crew desplegable y el cliente en la cabecera). ⚠️ Verde de BASE
primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v716"
TOPE_S = 300
HO = "core/operaciones_ui.py"

ROTURAS = [
    ("⚠️ vuelve la columna «Next step»", HO,
     [('(t("Project"), t("Progress"), t("Schedule"), t("Finish"))', '(t("Project"), t("Progress"), t("Schedule"), t("Next step"))')]),
    ("la fecha prevista no se guarda (sin «→»)", HO, [('"ps": ps, "prev": _prev,', '"ps": ps, "prev": None,')]),
    ("⚠️ irse más tarde sale en verde", HO, [("        col = ROJO_TX if tarde else VERDE_TX\n", "        col = VERDE_TX\n")]),
    ("previsto = plan enseña las dos fechas", HO,
     [('    if prev and plan and prev.strftime("%Y%m%d") != plan.strftime("%Y%m%d"):',
       '    if prev and plan:')]),
    ("«By end date» vuelve a ordenar por el plan (no por lo que se ve)", HO,
     [('return sorted(filas, key=lambda f: (f["prev"].isoformat()[:10] if f.get("prev") else (f["fin"] or "9999")))',
       'return sorted(filas, key=lambda f: (f["fin"] or "9999"))')]),
    ("lo siguiente del plan se pierde (la ayuda vuelve a «Open the project»)", HO,
     # v727 · re-anclada: en el Home la obra es «project»
     [('help=t("{s} — open the project", s=f["sig"]["texto"])):', 'help=t("Open the project")):')]),
    ("⚠️ Today's crew vuelve a ir siempre abierta (sin desplegable)", HO,
     [('    with st.expander(f"**{_tit}** · {_res}", key="exp_ops_equipo"):', '    with st.container(key="exp_ops_equipo"):')]),
    ("la línea de la cuadrilla cuenta píldoras, no personas", HO,
     [('_mirar = {p["usuario"] for o in c["obras"] for p in o["personas"] if p["aviso"] or p["doble_aviso"]}',
       '_mirar = [p["usuario"] for o in c["obras"] for p in o["personas"] if p["aviso"] or p["doble_aviso"]]')]),
    ("la línea de la cuadrilla sin quién mirar", HO,
     [('            _res += " · :orange[:material/warning: " + t("{n} to check", n=len(_mirar)) + "]"\n', "")]),
    ("⚠️ el cliente vuelve a gris y pequeño", HO,
     [(".ops-head .tit{{font-size:{T.FS_H3}px;font-weight:800;color:{T.MARINO};",
       ".ops-head .tit{{font-size:{T.FS_BASE}px;font-weight:800;color:{T.GRIS_TXT};")]),
    ("⚠️ las cifras vuelven a otra fila (fuera de la cabecera)", HO,
     [("        if eq is not None:\n            with c2:\n                _cifras(grupo, eq)\n", "")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", HO,
           [("def _fin_html(f, clase=\"\") -> str:\n",
             "# (control) comentario inocuo\ndef _fin_html(f, clase=\"\") -> str:\n")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak.replace("\r\n", "\n")
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if corre() is not True:
        print("⚠️ el guardian YA esta rojo: la tanda saldria «cazada» sin probar nada")
        sys.exit(1)
    print("0. Verde de base: ok")
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg))
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if r is False:
            cazadas += 1
            print("  ok    cazada: %s" % desc)
        else:
            print("  ESCAPA %s (%s)" % (desc, "COLGADA" if r is None else "verde"))
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok   " if r is True else "ESCAPA", desc))
    if r is not True:
        malas.append(desc)
    if corre() is not True:
        print("⚠️ el guardian NO vuelve a verde tras restaurar")
        malas.append("restaurar")
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
