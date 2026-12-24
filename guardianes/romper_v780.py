# -*- coding: utf-8 -*-
"""Batería de roturas de v780 (12ª de la auditoría del 22/12/2026: WhatsApp, los asistentes y las copias). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una clave a la vista (o un parte sin sus cotas), un gasto sin freno, la decisión de la
oficina deshecha, una foto personal delante de la cuadrilla y una copia que dice «OK» sin haberla hecho.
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
G = "verif_v780"
TOPE_S = 900
W, WP, AG, WU, V = "core/whatsapp.py", "whatsapp_puente.py", "core/whatsapp_agente.py", "core/whatsapp_ui.py", "core/vocabulario.py"
CA, CU, CT, ME, RD = "core/chat_agent.py", "core/chat_ui.py", "core/chat_tools.py", "core/agente_memoria.py", "core/resumen_dia.py"
RE, P, PU, EX, CO = "core/resumen_envio.py", "core/projects.py", "core/projects_ui.py", "../exportar_hojas.py", "../copia_copex.ps1"
YM = "../.github/workflows/resumen_manana.yml"
BK = "../backup_survey.ps1"
_RED = os.environ.get("COPEX_RED", "")
INTENTOS = []        # lo que el arnés paró en la ÚLTIMA pasada («host MÉTODO»), para decir QUÉ rotura abre el camino


def _tam_red():
    try:
        return os.path.getsize(_RED) if _RED else 0
    except OSError:
        return 0


def _intentos(desde):
    if not _RED:
        return []
    try:
        with open(_RED, "rb") as f:
            f.seek(desde)
            texto = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [l.strip() for l in texto.splitlines() if l.rstrip().endswith("BLOQUEADA")]


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope). En `INTENTOS`, lo que el arnés paró en ella."""
    desde = _tam_red()
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        INTENTOS[:] = _intentos(desde)
        return None
    INTENTOS[:] = _intentos(desde)
    return r.returncode == 0


def di_intentos():
    if INTENTOS:
        print("           ↳ el arnés paró %d intento(s) de escribir: %s" % (len(INTENTOS), "; ".join(sorted(set(INTENTOS)))))


ROTURAS = [
    ('⚠️ WHA-03 · «clave 4821» a la vista', W,
     [('           r"(?<!punto\\s)(?<!palabra\\s)claves?(?=\\s+(?=\\S*\\d)\\S{3,})")\n',
       '           r"zzz")\n')]),
    ('WHA-03 · «Casa Azul» a medias', W,
     [('                          r"(\\S+(?:(?<![,;.])[^\\S\\n]+\\S+)*)")\n',
       '                          r"(\\S+)")\n')]),
    ('WHA-03 · «the code for the gate»', W,
     [('codes?\\s+(?:for|to|of)\\s+(?:the\\s+)?" + _SITIO + "|"',
       'codes?\\s+zz" + _SITIO + "|"')]),
    ('WHA-03 · «Pass Lift2026»', W,
     [('    for exp in (_CLAVE_VALOR, _CLAVE_ES, _PIN_CIFRAS, _PASS):\n',
       '    for exp in (_CLAVE_VALOR, _CLAVE_ES, _PIN_CIFRAS):\n')]),
    ('⚠️ WHA-12 · un pasador tapa las cotas', W,
     [('r"(?:pins?\\s+(?:codes?|numbers?)|pins?(?=',
       'r"(?:pins?|pins?(?=')]),
    ('⚠️ WHA-12 · en los 15 min de después, todo número', W,
     [('            x = _parecen(x, solo_detras=not corto)\n',
       '            x = _parecen(x)\n')]),
    ('WHA-12 · la respuesta de después, a la vista', W,
     [('        elif contexto:\n            x = _parecen(',
       '        elif False:\n            x = _parecen(')]),
    ('⚠️ WHA-10 · un cursor para todas', WP,
     [('        seqs[grupo] = hasta[grupo]\n',
       '        seqs[grupo] = hasta[grupo] if len(grupos) == 1 else 0\n')]),
    ('WHA-10 · atascado y callado', WP,
     [('            atasco[grupo] = int(atasco.get(grupo, 0) or 0) + 1\n',
       '            atasco[grupo] = 1\n')]),
    ('⚠️ WHA-10 · una fila mala lo para todo', WP,
     [('        if _codigo(e) != 400 or len(filas) < 2:\n',
       '        if True:\n')]),
    ('WHA-10 · si es la hoja, se pierde todo', WP,
     [('    if not bien:                            # no es una fila: es la hoja\n',
       '    if False:                            # no es una fila: es la hoja\n')]),
    ('WHA-10 · un texto que no cabe', W,
     [('str(ev.get("kind", "") or ""), cabe(texto),',
       'str(ev.get("kind", "") or ""), texto,')]),
    ('⚠️ WHA-11 · la foto, dos veces tras un apagón', WP,
     [('            guardar_estado(carpeta, est)        # v780 · WHA-11: si el PC se apaga ahora, no se sube otra vez\n',
       '')]),
    ('WHA-11 · lo gastado se olvida', WP,
     [('        guardar_estado(carpeta, est)        # v780 · WHA-11: lo gastado, apuntado aunque el PC se apague\n',
       '')]),
    ('WHA-11 · un cerrojo de un muerto estorba', WP,
     [(' or (_p.isdigit() and not _vive(int(_p))):',
       ':')]),
    ('WHA-11 · quita el cerrojo de otra', WP,
     [('            if mio:                         # v780',
       '            if True:                         # v780')]),
    ('⚠️ WHA-13 · «Ignore» sigue subiendo', WP,
     [('            if tipo_de(ev.get("chat")) == "ignore":\n',
       '            if False:\n')]),
    ('WHA-13 · y quién escribe en él', WP,
     [('                        and tipo_de(chat) != "ignore":\n',
       '                        and True:\n')]),
    ('⚠️ WHA-14 · la foto personal, a la vista de todos', WP,
     [('        privado = tipo_de(ev.get("chat")) == "person" and mime',
       '        privado = False and mime')]),
    ('⚠️ WHA-14 · en Files, como foto de obra', WP,
     [('if mime.startswith("image/") and not ev.get("privado") else "otro"',
       'if mime.startswith("image/") else "otro"')]),
    ('WHA-14 · sin preguntar nada a la oficina', WP,
     [('            cuentas["propuestas"] += _fotos_por_confirmar(g, est, ofi, ahora)\n',
       '')]),
    ('WHA-14 · se añade a una ya decidida', WP,
     [('            if p is None or (p.get("Status") == W.PENDIENTE and not p.get("DecidedBy")):\n',
       '            if True:\n')]),
    ('WHA-14 · «Show them to the crew» no la enseña', P,
     [('            dws.batch_update([{"range": f"{col}{n}", "values": [[str(tipo)]]} for n in filas], value_input_option="RAW")\n            _invalidate()\n    return len(filas)',
       '            _invalidate()\n    return len(filas)')]),
    ('⚠️ WHA-06 · el puente tapa lo decidido', W,
     [('        if k and (str(r.get("DecidedBy", "") or "").strip() or not',
       '        if k and (True or not')]),
    ('⚠️ WHA-04 · lo que falla no se cuenta', WP,
     [('                        gastado(float(getattr(e, "usd", 0.0) or 0.0))\n                        break\n',
       '                        break\n')]),
    ('WHA-04 · el lote no se acorta', WP,
     [('max(1, A.MAX_NUEVOS >> max(0, int(tropiezos.get(chat, 0)) - 1))',
       'A.MAX_NUEVOS')]),
    ('⚠️ WHA-04 · el mismo lote para siempre', WP,
     [('                        if tropiezos[chat] >= TROPIEZOS_MAX:\n',
       '                        if False:\n')]),
    ('WHA-04 · sin decirlo', W,
     [('    if NOTA_CAIDO in nota or NOTA_SIN_LEER in nota:\n',
       '    if False:\n')]),
    ('WHA-04 · con el servicio caído, prueba con todos los chats', AG,
     [('        return self.motivo in ("refusal", "max_tokens", "json", "timeout")\n',
       '        return True\n')]),
    ('WHA-04 · la respuesta cortada «cuesta 0»', AG,
     [('        raise Fallo(r.stop_reason, usd)\n',
       '        raise Fallo(r.stop_reason)\n')]),
    ('⚠️ WHA-07 · la segunda mitad del parte se tira', WP,
     [('                        if not mas or it["type"] == "question":\n',
       '                        if True:\n')]),
    ('WHA-07 · se repite lo ya confirmado', WP,
     [('                        it = dict(it, message_ids=mas, text="\\n".join((todos.get(x) or {}).get("text", "") for x in mas).strip()\n                                  or it["text"])\n',
       '')]),
    ('⚠️ WHA-08 · lo corregido no llega a la tarjeta', WP,
     [('                if p.get("Type") == "log":            # es lo que se guardará\n',
       '                if False:            # es lo que se guardará\n')]),
    ('WHA-08 · lo borrado se queda', WP,
     [('            if ms and not vivos:\n',
       '            if False:\n')]),
    ('WHA-08 · se guarda lo viejo de la pantalla', WU,
     [('        if _ahora and accion not in ("dismiss", "seen") and W.detalle(_ahora) != W.detalle(item):\n',
       '        if False:\n')]),
    ('⚠️ WHA-09 · cada empresa borra el gasto de la otra', WP,
     [('for k, v in gasto.items() if not k.startswith(g + "|") or k == clave_dia}',
       'for k, v in gasto.items() if k == clave_dia}')]),
    ('WHA-18 · la pregunta abierta no sale', WU,
     [('        sitio = sorted(sitio, key=lambda p: not (p.get("Type") == "question" and p.get("Status") == W.ABIERTA))\n',
       '')]),
    ('WHA-18 · 60 de 70, callado', WU,
     [('            if len(msgs) > 60 and not st.session_state.get(_todos):\n                st.caption(',
       '            if len(msgs) > 60 and not st.session_state.get(_todos):\n                str(')]),
    ('⚠️ WHA-15 · el apóstrofo del iPhone', V,
     [('    texto = re.sub("[\\u2019\\u2018\\u02bc\\u00b4`]", "\'", str(texto or ""))\n',
       '    texto = str(texto or "")\n')]),
    ('WHA-15 · «not installed»', V,
     [('    r"|not\\s+(?:yet\\s+|been\\s+)*(?!finished|completed)\\w+ed|going',
       '    r"|going')]),
    ('WHA-15 · «No belts installed»', V,
     [('    r"|^\\W*no\\s+(?!\\d)\\w", re.I)\n',
       '    , re.I)\n')]),
    ('WHA-17 · «Issues: none» lo aparta todo', V,
     [('                en_pendiente = False\n            if not l or _NADA.match(l):\n',
       '                pass\n            if not l or _NADA.match(l):\n')]),
    ('WHA-17 · «then» no separa', V,
     [('|\\bthen\\b|',
       '|')]),
    ('⚠️ WHA-19 · la copia pisa la de ayer', EX,
     [('    carpeta = destino / hoy.isoformat()\n',
       '    carpeta = destino\n')]),
    ('WHA-19 · un libro vacío, callado', EX,
     [('len(datos) < previo.stat().st_size / 2:',
       'False:')]),
    ('⚠️ WHA-16 · «OK» sin haber arrancado', CO,
     [('    $global:LASTEXITCODE = 1\n    try { & $cmd }',
       '    try { & $cmd }'),
      ('; $global:LASTEXITCODE = 1 }\n    if ($LAST',
       ' }\n    if ($LAST')]),
    ('⚠️ v789 · la copia del despliegue se ignora si hay otra en marcha', BK,
     [('            $t.Settings.MultipleInstances = "Queue"\n', '')]),
    ('⚠️ v789 · dice «lanzada» estando en cola', BK,
     [('    if ($ocupada) {', '    if ($false) {')]),
    ('⚠️ v789 · la tarea que no existe, callada', BK,
     [('    if (-not $t) { Write-Host "  AVISO: no existe la tarea COPEX copia: esta version NO se copia sola" -ForegroundColor Red; return }',
       '    if (-not $t) { return }')]),
    ('v789 · el despliegue no lanza la copia', BK,
     [('}\nStart-CopiaCopex\n', '}\n')]),
    ('WHA-20 · sin huellas', YM,
     [('pip install -q --require-hashes --only-binary :all: -r .github/requisitos_manana.txt',
       'pip install -q -r survey_app/requirements.txt')]),
    ('⚠️ v783 · el trabajo de la mañana, sin validez para YAML', YM,
     [('        run: |\n          pip install -q --require-hashes', '        run: pip install -q --require-hashes')]),
    ('⚠️ IAS-02 · las imágenes se pintan', CA,
     [('    s = _IMAGEN.sub(lambda m: m.group(1), s)\n',
       ''),
      ('    s = s.replace("![", "!\\\\[")',
       '    s = s.replace("zz[", "!\\\\[")')]),
    ('IAS-02 · un enlace ajeno se puede pulsar', CA,
     [('return u.scheme == "https" and bool(h) and (',
       'return True or (')]),
    ('⚠️ IAS-17 · el error de la API, a la vista', CA,
     [('    return SinRespuesta("⚠️ " + t("The assistant is not available right now. Try again in a few minutes."))\n',
       '    return SinRespuesta("⚠️ " + str(motivo))\n')]),
    ('IAS-17 · se guarda y vuelve al modelo', CU,
     [('                                              **({"error": True} if isinstance(_response, SinRespuesta) else {})})\n',
       '                                              })\n')]),
    ('⚠️ IAS-10 · lo hecho no se dice', CU,
     [('        apuntar_hechos(_hechos)      # v780',
       '        str(_hechos)      # v780')]),
    ('IAS-10 · «Undo» no deshace', CU,
     [('            return TA.borrar(que["id"], que["pid"], a["usuario"], a["rol"] in ("administrator", "owner"))\n',
       '            return True, ""\n')]),
    ('⚠️ IAS-08 · reclama un Pre-Start en una entrega', CT,
     [('    _no = _TC.no_pide_documentos(prj)\n',
       '    _no = ""\n')]),
    ('⚠️ IAS-06 · los avisos al campo, como alarmas', CT,
     [('    als = sorted([r for r in abiertas if AL.es_alarma(r)], key',
       '    als = sorted([r for r in abiertas], key')]),
    ('IAS-06 · la de seguridad, al final', CT,
     [('    return sorted(als, key=lambda r: not AL.es_seguridad(r)), len',
       '    return als, len')]),
    ('IAS-11 · cortadas sin decir cuántas', CT,
     [('    return {nombre + "_count": len(xs), nombre:',
       '    return {nombre + "_count": len(xs[:MAX_LISTA]), nombre:')]),
    ('⚠️ IAS-09 · la regla de otra empresa manda', ME,
     [('str(r.get("Kind")) != REGLA or str(r.get("Group", "")) in (str(grupo or ""), "")])',
       'True])')]),
    ('⚠️ IAS-16 · un cerrojo para todas', RD,
     [('    with _cerrojo_de(a, k):\n',
       '    with a["cerrojo"]:\n')]),
    ('IAS-16 · cada uno espera su propio fallo', RD,
     [('        _f = a["fallos"].get(k)             # v780',
       '        _f = None             # v780')]),
    ('⚠️ IAS-12 · un idioma se lleva al otro', RE,
     [('        except Exception as e:\n            logger.warning("resumen_envio(%s, %s): %s", grupo, idi, type(e).__name__)\n            cuenta["errores"] += 1\n    return cuenta',
       '        except ZeroDivisionError as e:\n            logger.warning("resumen_envio(%s, %s): %s", grupo, idi, type(e).__name__)\n            cuenta["errores"] += 1\n    return cuenta')]),
    ('IAS-12 · el pie, siempre en inglés', RE,
     [('    with i18n.en(idi):\n        return RD.como_texto(res)',
       '    with i18n.en("en"):\n        return RD.como_texto(res)')]),
    ('IAS-13 · WhatsApp sin botón', PU,
     [('           "whatsapp": t("Go to WhatsApp")}',
       '           }')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           W, [('# ── D4: lo que nunca sale del PC ─', '# ── D4: lo que nunca sale del PC (control) ─')])


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel)
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in txt
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    print("0. Verde de base")
    _base = corre()
    di_intentos()
    if not _base:
        print("  ⚠️ el guardián NO está en verde sin roturas: la batería no prueba nada")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (deben poner ROJO al guardián)")
    cazadas, total, saltadas, colgadas = 0, len(ROTURAS), [], []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, det = aplica(rel, cambios)
        if ok is None:
            saltadas.append(desc)
            print("  ??       %s  (ancla %s)" % (desc, det))
            continue
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        if not verde:
            cazadas += 1
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))
        di_intentos()

    print("")
    print("2. Control (debe seguir VERDE)")
    _d, _r, _c = CONTROL
    _ok, bak, p, det = aplica(_r, _c)
    control_ok = False
    if _ok is None:
        print("  ??      ancla del control %s" % det)
    else:
        try:
            control_ok = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        print("  %s %s" % ("ok     " if control_ok else "MAL    ", _d))
        di_intentos()

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
