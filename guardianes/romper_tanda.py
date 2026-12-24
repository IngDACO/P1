# -*- coding: utf-8 -*-
"""Batería de roturas de la tanda en copias y sin repetir (22/12/2026): `verif_tanda` contra piezas ROTAS.
Rompe GUARDIANES, no la app. ⚠️ Verde de BASE primero (v459). Con TOPE de tiempo (v522).

⚠️ Las marcadas son las que quitarían la garantía de todas las demás sin que se notara: dar por probado lo que no, o
probar (o romper) el proyecto que no es.
"""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_tanda"
TOPE_S = 600
C = "copias.py"
M = "memoria_roturas.py"
T = "tanda.py"
A = "arnes/sitecustomize.py"
P = "../backup_survey.ps1"

ROTURAS = [
    # ── copias.py ──
    ("⚠️ una de las cuatro formas de la ruta se queda sin cambiar", C,
     [("""    return re.sub(pat, lambda _m: 'r"%s"' % _formas(nueva)[1], texto)\n""", "    return texto\n")]),
    ("otra carpeta que empieza igual también se cambia", C,
     [('    fin = r"(?![A-Za-z0-9_])"\n', '    fin = ""\n')]),
    ("los restos de las baterías entran en la copia", C,
     [('    if ps[0] == "guardianes" and any(x.startswith("_") for x in ps[1:]):\n', "    if False:\n")]),
    ("⚠️ lo nuevo que deja una batería no se ve", C,
     [('            out[rel] = "nuevo"\n', "            pass\n")]),
    ("⚠️ lo cambiado se toma por «solo la fecha»", C,
     [('        out[rel] = "fecha" if igual else "cambiado"\n', '        out[rel] = "fecha"\n')]),
    ("⚠️ restaurar no restaura", C,
     [("            (copia / rel).write_bytes(_de_copia(pat, copia, rel))\n        os.utime",
       "            pass\n        os.utime")]),
    ("⚠️ cambiar una librería no cambia lo probado", C,
     [('or rel in ("survey_app/requirements.txt", "survey_app/.streamlit/config.toml"):', "or False:")]),
    ("⚠️ no dice qué cambió desde que empezó", C,
     [("    return sorted((a ^ b) | {x for x in a & b if _b(raiz / x) != _b(pat / x)})\n", "    return []\n")]),
    # ── memoria_roturas.py ──
    ("⚠️ quien LLAMA a la función rota deja de contar", M,
     [('        out.update(ind["usan"].get(n, ()))\n', "        pass\n")]),
    ("⚠️ a quien ella llama deja de contar (v762)", M,
     [('        out.update(ind["define"].get(n, ()))\n', "        pass\n")]),
    ("⚠️ lo importado con `from x import y as z` no se sigue", M,
     [("            if x.id in sueltos:\n", "            if False:\n")]),
    ("⚠️ lo usado como `modulo.funcion` no se sigue", M,
     [("isinstance(x.value, ast.Name) and x.value.id in mods:", "isinstance(x.value, ast.Name) and False:")]),
    ("⚠️ una rotura que no se sabe situar se recuerda igual", M,
     [("        if None in toca:\n            return None\n", "        if None in toca:\n            partes.append(0)\n            continue\n")]),
    ("⚠️ la rotura misma deja de contar", M,
     [('"\\n".join(viejas), "\\n".join(nuevas),', '"\\n".join(viejas), "",')]),
    ("⚠️ el módulo que importa un guardián deja de contar", M,
     [('            modulos_locales(guardianes, Path(guardianes) / (m.split(".")[0] + ".py"), vistos)\n', "            pass\n")]),
    ("⚠️ el que lanza o lee como fichero, tampoco", M,
     [("            modulos_locales(guardianes, p, vistos)\n", "            pass\n")]),
    ("⚠️ se recuerda un VERDE", M,
     [("    if codigo in (0, 2, None):", "    if codigo in (2, None):")]),
    ("⚠️ se recuerda un rojo de la red", M,
     [("    return not _AJENO.search(", "    return not re.compile(\"$^\").search(")]),
    ("⚠️ …ni el que solo sale en el registro", M, [("not ajenas(error) - (verde or Counter())", "True")]),
    ("⚠️ uno de más pasa por simulado", M, [("not ajenas(error) - (verde or Counter())", "not (set(ajenas(error)) - set(verde or ()))")]),
    ("la hora «:45.429» pasa por un 429", M, [('_HORA.sub("", y.strip())', "y.strip()")]),
    ("⚠️ con corte y entero son lo mismo", M,
     [('"corte" if corte else "entero")', '"corte")')]),
    ("⚠️ una batería nueva se conforma con lo cazado con corte", M,
     [('    corte, extra = bool(env.get("COPEX_CORTE")), ', "    corte, extra = True, ")]),
    ("⚠️ una rotura se contesta con el verde de la suite", M,
     [("    if cam == {} and not extra and g[:-3] in e.verdes:\n", "    if not extra and g[:-3] in e.verdes:\n")]),
    ("⚠️ la pasada completa mira la memoria", M,
     [("    if cl and e.leer:\n", "    if cl:\n")]),
    ("⚠️ lo que se cazaba y ya no, se sigue dando por cazado", M,
     [("            olvidar(e.memoria, cl)", "            pass  ")]),
    ("⚠️ el .pyc de la rotura anterior vale para la siguiente", T,
     [('"GIT_OPTIONAL_LOCKS": "0", "PYTHONDONTWRITEBYTECODE": "1",', '"GIT_OPTIONAL_LOCKS": "0",')]),
    ("cada prueba vuelve a compilar la app entera", T,
     [("        C.compilar(self.patron)\n", "")]),
    ("⚠️ la firma de una batería no mira sus guardianes", M,
     [("*sorted(guardianes_h), *sorted(partes))", "*sorted(partes))")]),
    ("⚠️ …ni el código que la rodea", M,
     [("*sorted(guardianes_h), *sorted(partes))", "*sorted(guardianes_h))")]),
    # ── tanda.py ──
    ("⚠️ una batería que deja su copia rota sale en verde", T,
     [("            mal = salio_mal(cod, txt) or bool(tocado) or red_real\n", "            mal = salio_mal(cod, txt) or red_real\n")]),
    ("⚠️ …y la siguiente trabaja sobre lo roto", T,
     [("            C.restaurar(self.patron, c, self.listas[c], t)\n", "")]),
    ("⚠️ querer entrar en el proyecto real no es un fallo", T,
     [("            mal = salio_mal(cod, txt) or bool(tocado) or red_real\n", "            mal = salio_mal(cod, txt) or bool(tocado)\n")]),
    ("⚠️ una batería en rojo se da por pasada", T,
     [("    def apunta(b, mal, txt, seg, n, y):\n        if not mal:\n", "    def apunta(b, mal, txt, seg, n, y):\n        if True:\n")]),
    ("⚠️ una batería a la que le cambió algo no se lanza", T,
     [('or f not in hechas.get(b, ())]', "or b not in hechas]")]),
    ("⚠️ para desplegar basta con la suite", T,
     [('    faltan = {"suite", "baterias"} - ', '    faltan = {"suite"} - ')]),
    ("⚠️ dejar una batería fuera también vale para desplegar", T,
     [("    if not malas and not solo and not sin:\n", "    if not malas and not solo:\n")]),
    ("⚠️ las baterías corren con la suite en rojo", T,
     [('            print("\\n⚠️ LA SUITE ESTÁ EN ROJO: no se corren las baterías.")\n            return 1\n',
       '            print("\\n⚠️ LA SUITE ESTÁ EN ROJO: no se corren las baterías.")\n')]),
    ("⚠️ la noche prueba lo que está a medio escribir", T,
     [('    t = Taller(cuantas, commit="HEAD")\n', "    t = Taller(cuantas)\n")]),
    ("⚠️ la noche se fía de la memoria", T,
     [("    malas = baterias(t, lista, set(), salida, False, apunta,", "    malas = baterias(t, lista, set(), salida, True, apunta,")]),
    ("⚠️ lo que la noche encontró no se dice", T,
     [("    malas = sorted(b for b, (_, m, _, _) in c.items() if m)\n", "    malas = []\n")]),
    ("pasada la hora, la noche sigue empezando baterías", T,
     [("        if hasta and time.time() >= hasta:", "        if False:")]),
    ("las copias corren de una en una", T,
     [("    with ThreadPoolExecutor(len(taller.copias)) as varios:\n", "    with ThreadPoolExecutor(1) as varios:\n")]),
    # ── v790 · la suite corta ──
    ("⚠️ la suite corta también con la app cambiada", T,
     [("    if not antes or not leidos or any(not _PRUEBA.fullmatch(r) and not _DOCUMENTO.fullmatch(r) for r in cambia):\n",
       "    if not antes or not leidos:\n")]),
    ("⚠️ se deja las que LEEN lo que ha cambiado", T, [(" or toca & set(leidos[p.stem])\n", "\n")]),
    ("⚠️ …las que recorren la carpeta donde aparece una", T, [(' | {r.lower()[:r.rfind("/") + 1] or "/" for r in cambia if (r in antes) != (r in ahora)}', "")]),
    ("…las que la nombran", T, [("                or any(n in M.leer(p) for n in nombres)):\n", "                ):\n")]),
    ("⚠️ …y las generales", T, [('p.name.startswith("check_") or p.stem in nombres', "p.stem in nombres")]),
    ("⚠️ una corta se fía de otra corta", T, [("        if not corta:   ", "        if True:   ")]),
    ("⚠️ se compara con una suite entera de hace un mes", T, [("        vale = dia >= ", "        vale = True or dia >= ")]),
    ("⚠️ las librerías instaladas no cuentan", C, [("[sys.version, *libs]", "[sys.version]")]),
    ("⚠️ no saber qué lee cada una no importa", T, [("    if not antes or not leidos or any(", "    if not antes or any(")]),
    ("⚠️ `run_suite --solo` se calla las que no encuentra", "run_suite.py",
     [("            sys.exit(1)\n    if _a.startswith(\"--procesos=\")", "    if _a.startswith(\"--procesos=\")")]),
    ("⚠️ el arnés pierde lo leído si el guardián acaba a la fuerza", A, [(', encoding="utf-8", buffering=1)', ', encoding="utf-8")')]),
    ("un `import` cuenta como recorrer la carpeta", A, [('        if suceso != "open" and "importlib" in ', '        if False and "importlib" in ')]),
    ("⚠️ las carpetas recorridas no se apuntan", A, [('        if suceso not in ("open", "os.listdir", "os.scandir"):', '        if suceso != "open":')]),
    # ── v790 · lo que hacía repetir sin motivo ──
    ("⚠️ la noche borra la firma de la tanda", M, [("fecha text, primary key (bateria, firma))", "fecha text, primary key (bateria))")]),
    ("⚠️ la que rompe un guardián sale «cambiada» en cada tanda", M, [("leer(patron / r if (patron / r).is_file() else p)", "leer(p)")]),
    ("⚠️ una prueba que se equivoca vacía la memoria de verdad", M, [('if _TANDA.name.startswith("copex_tanda_"):', "if False:")]),
    ("la noche deja para el final la que salió mal", T, [("(not (b in hechas and hechas[b][1]), hechas[b][3]", '("", hechas[b][3]')]),
    # ── el arnés ──
    ("⚠️ desde una copia se puede tocar el proyecto real", A,
     [('if os.environ.get("COPEX_REAL"):\n', "if False:\n")]),
    ("⚠️ …leerlo, al menos", A, [('    _donde = {"open": (0,), ', "    _donde = {")]),
    ("⚠️ …o lanzar algo de él", A, [(" or _lo_nombra(args[1])):\n", "):\n")]),
    ("⚠️ el intento no queda apuntado", A,
     [('            _anotar(os.environ["COPEX_RED"], "proyecto-real %s BLOQUEADA\\n" % que)\n', "            pass\n")]),
    ("deja que Windows ponga la tanda en ahorro", A, [("        p = _P(1, 1, 0) ", "        p = _P(1, 1, 1) ")]),
    ("⚠️ lo que lanza un GUARDIÁN también pasa por la memoria", A,
     [('        if not os.path.basename(sys.argv[0] if sys.argv else "").startswith("romper_"):\n', "        if False:\n")]),
    # ── el despliegue ──
    ("⚠️ se despliega aunque no haya pasado la tanda", P,
     [("o repite con -SinTanda si es una urgencia.\" -ForegroundColor Red\n        exit 1\n",
       "o repite con -SinTanda si es una urgencia.\" -ForegroundColor Red\n")]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", M,
           [('ESQUEMA = "1"  ', 'ESQUEMA = "1"  # (control)')])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.normpath(os.path.join(SCRW, rel))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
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
    print("0. Verde de base: ok", flush=True)
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg), flush=True)
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        cazadas += r is False
        print("  %s %s" % ("CAZADA  " if r is False else "COLGADA " if r is None else "ESCAPADA", desc), flush=True)
        if r is not False:
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok      " if r is True else "ESCAPADA", desc))
    if r is not True:
        malas.append(desc)
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
