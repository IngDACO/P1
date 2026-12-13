# -*- coding: utf-8 -*-
"""v746 · lo visto al MEDIR v745 (Contacts en el móvil) en producción, como oficina (Bobo):

1. Las píldoras Call · Email · Map se salían 3 px por debajo de cada tarjeta (a 768 con el menú y a 375): el markdown de
   Streamlit lleva `margin-bottom:-16px` (por el margen del último párrafo) y las tarjetas no tienen párrafos, así que
   su caja medía 16 px menos que su contenido y el relleno de 12 de la tarjeta no alcanzaba.
2. La vista oculta (la tabla en el móvil, las tarjetas en el escritorio) dejaba su ENVOLTURA (`stLayoutWrapper`) y el
   bloque del `<style>`, cada uno con el hueco del bloque (~10 px): dos huecos vacíos bajo la tabla (el bloque medía
   451 px con una tabla de 400 y su leyenda de 22) o encima de las tarjetas.

Probado ANTES en producción con un estilo temporal (las mismas reglas): 13 px bajo las píldoras en las 12 tarjetas a
375, el bloque de 451 a 432 a 1280 terminando donde la tabla, y el `<style>` oculto SIGUE aplicando (la caja sigue
siendo contenedor y las tarjetas salen).

Sobre el PRINCIPIO, no la forma (trampa 16): cada vista se oculta con su envoltura y por la MISMA condición; lo único
que se oculta del bloque de la lista es un markdown que es SOLO un `<style>` (lo comprueba el árbol REAL de
`render_contactos`, AppTest); y el margen se anula solo dentro de una tarjeta.
"""
import os
import re
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402,F401
from streamlit.testing.v1 import AppTest                          # noqa: E402

FALLOS, N_OK = [], 0


def chk(q, cond, det=""):
    global N_OK
    if cond:
        N_OK += 1
        print("  ok   %s" % q)
    else:
        FALLOS.append(q)
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:500]) if det != "" else ""))


def sec(x):
    print("\n" + x)


from core import clientes_ui as CU                                # noqa: E402
from core import theme as T                                       # noqa: E402

ENV = '[data-testid="stLayoutWrapper"]'


def ocultos(css):
    """{condición del @container: {selector oculto, …}}, leyendo cada bloque `@container clis (…){…}` por sus llaves."""
    out = {}
    for m in re.finditer(r"@container clis \(([^)]*)\)\{", css):
        i, prof = m.end(), 1
        while prof and i < len(css):
            prof += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        cuerpo = css[m.end():i - 1]
        for sel, decl in re.findall(r"([^{}]+)\{([^{}]*)\}", cuerpo):
            if "display:none" in decl.replace(" ", ""):
                out.setdefault(m.group(1).replace(" ", ""), set()).update(s.strip() for s in sel.split(","))
    return out


# ═════════════════════════════════════════════════════════════════
sec("0. La sonda se valida con casos conocidos (trampa 12)")
_malo = ("@container clis (max-width:640px){.st-key-cpx_clis_wide{display:none!important}}"
         "@container clis (min-width:641px){.st-key-cpx_clis_cards{display:none!important}}")
_bueno = (_malo + "@container clis (max-width:640px){%s:has(> .st-key-cpx_clis_wide){display:none!important}}"
          "@container clis (min-width:641px){%s:has(> .st-key-cpx_clis_cards){display:none!important}}" % (ENV, ENV))
chk("con lo de v745 (solo el bloque), la sonda VE que falta la envoltura",
    ENV + ":has(> .st-key-cpx_clis_wide)" not in ocultos(_malo).get("max-width:640px", set()), ocultos(_malo))
chk("…y con la forma buena, la ve", ENV + ":has(> .st-key-cpx_clis_wide)" in ocultos(_bueno).get("max-width:640px", set())
    and ENV + ":has(> .st-key-cpx_clis_cards)" in ocultos(_bueno).get("min-width:641px", set()), ocultos(_bueno))

# ═════════════════════════════════════════════════════════════════
sec("1. Cada vista se oculta CON su envoltura, por la misma condición")
_css = CU._css_contactos()
_o = ocultos(_css)
_n, _a = "max-width:%dpx" % CU._TARJETAS_PX, "min-width:%dpx" % (CU._TARJETAS_PX + 1)
chk("las dos condiciones salen del umbral de v745 (`_TARJETAS_PX`), sin un número nuevo", set(_o) == {_n, _a}, set(_o))
chk("⚠️ caja estrecha: se ocultan la tabla Y su envoltura (era un hueco de ~10 px sobre las tarjetas)",
    {".st-key-cpx_clis_wide", ENV + ":has(> .st-key-cpx_clis_wide)"} <= _o.get(_n, set()), _o.get(_n))
chk("⚠️ caja ancha: se ocultan las tarjetas Y su envoltura (era un hueco bajo la tabla)",
    {".st-key-cpx_clis_cards", ENV + ":has(> .st-key-cpx_clis_cards)"} <= _o.get(_a, set()), _o.get(_a))
chk("…y nunca la vista que toca (una condición no oculta las dos)",
    not any("cpx_clis_cards" in s for s in _o.get(_n, ())) and not any("cpx_clis_wide" in s for s in _o.get(_a, ())))
chk("la envoltura es el mismo contrato que ya usa la app (`theme`, el aviso flotante: `stLayoutWrapper:has(> …)`)",
    CU._ENVOLTURA == ENV and (ENV + ":has(> .st-key-cpx_flash)") in open(os.path.join(RAIZ, "core", "theme.py"),
                                                                         encoding="utf-8").read())

# ═════════════════════════════════════════════════════════════════
sec("2. El bloque del `<style>` no deja hueco, y el margen de la tarjeta")
_reg_estilo = '.st-key-cpx_clis_tabla > [data-testid="stElementContainer"]:has(style){display:none!important}'
chk("⚠️ el bloque del `<style>` se oculta, solo como hijo DIRECTO de la caja de la lista", _reg_estilo in _css)
chk("…y ninguna otra regla oculta un bloque que lleve un `<style>` (la ficha pinta el suyo con Call · Email · Map)",
    _css.count(":has(style)") == 1)
_reg_mb = ('[class*="st-key-cli_card_"] [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"]'
           "{margin-bottom:0!important}")
chk("⚠️ el margen de −16 px del markdown, a 0 DENTRO de una tarjeta (las píldoras se salían 3 px)", _reg_mb in _css)
chk("…solo ahí: ninguna otra regla toca el margen del markdown", _css.count("stMarkdownContainer") == 1)
_pref = re.findall(r'\[class\*="([^"]+)"\] \[data-testid="stMarkdown"\]', _css)
chk("…y el selector de la tarjeta (leído del CSS) alcanza a cada tarjeta y no a «Show all» (`cli_cards_all`)",
    len(_pref) == 1 and _pref[0] in "st-key-cli_card_0" and _pref[0] in "st-key-cli_card_14"
    and _pref[0] not in "st-key-cli_cards_all", _pref)
chk("sin comentarios dentro del CSS y sin `@media` (trampa 61; por la caja, v745)", "/*" not in _css and "@media" not in _css)
_fs = {int(x) for x in re.findall(r"font-size:(\d+)px", _css)}
chk("tamaños de letra de la escala, como en v745", _fs and _fs <= set(T.ESCALA_FS), _fs)

# ═════════════════════════════════════════════════════════════════
sec("3. El árbol REAL de la lista (AppTest, `render_contactos`): lo que los selectores con «>» esperan")
APP = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "X", "rol": "administrator", "grupo": "cliente1"})
from core import clientes_ui as CU, clientes as C, projects as P, alerts, expenses
_F = [{"ID": "CLI-1", "Name": "Meridian Property Group", "ContactName": "Sarah Mitchell", "Phone": "02 9000 1001",
       "Email": "sarah@meridian.example", "Address": "12 Smith St, Sydney NSW", "Active": "SI"},
      {"ID": "CLI-2", "Name": "Ryde Retail Holdings", "ContactName": "", "Phone": "", "Email": "", "Address": "",
       "Active": "SI"}]
C.is_configured = lambda: True
C.list_clientes = lambda g, incluir_inactivos=False: list(_F)
P.list_projects = lambda grupo=None, **k: [{"ID": "PRJ-1", "Name": "Tower L1", "Client": "Meridian Property Group",
                                             "ClientID": "CLI-1", "Status": "In progress", "Progress": 40}]
P.project_hours_bulk = lambda g: {}
alerts.is_configured = lambda: False
expenses.is_configured = lambda: False
CU.render_contactos("cliente1")
'''
at = AppTest.from_string(APP, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])


def bloques(n, key):
    out = []
    if type(n).__name__ == "Block" and getattr(n, "key", None) == key:
        out.append(n)
    for c in (getattr(n, "children", {}) or {}).values():
        out += bloques(c, key)
    return out


_lista = bloques(at.main, "cpx_clis_tabla")
_hijos = list((_lista[0].children or {}).values()) if _lista else []
chk("la caja de la lista existe y tiene hijos (no pasar en vacío, trampa 1)", len(_lista) == 1 and len(_hijos) >= 3,
    len(_hijos))
_claves = [getattr(h, "key", None) for h in _hijos if type(h).__name__ == "Block"]
chk("⚠️ las dos vistas son hijas DIRECTAS de la caja (lo que pide `stLayoutWrapper:has(> …)`)",
    "cpx_clis_wide" in _claves and "cpx_clis_cards" in _claves, _claves)
_con_estilo = [h for h in _hijos if type(h).__name__ == "Markdown" and "<style" in str(h.value)]
chk("⚠️ el `<style>` es hijo DIRECTO de la caja (lo que pide `> [stElementContainer]:has(style)`)",
    len(_con_estilo) == 1, len(_con_estilo))
chk("⚠️ …y ese markdown es SOLO estilo: ocultarlo no esconde nada que se lea",
    all(re.fullmatch(r"\s*<style>.*</style>\s*", str(h.value), re.S) for h in _con_estilo),
    [str(h.value)[-80:] for h in _con_estilo])
chk("ningún otro hijo directo lleva un `<style>`",
    sum(1 for h in _hijos if "<style" in str(getattr(h, "value", "") or "")) == len(_con_estilo))
_tarj = [b for i in range(2) for b in bloques(at.main, "cli_card_%d" % i)]
_md_t = [c for b in _tarj for c in (b.children or {}).values() if type(c).__name__ == "Markdown"]
chk("las líneas de cada tarjeta van en un markdown DENTRO de su bloque `cli_card_*` (lo que alcanza la regla del margen)",
    len(_tarj) == 2 and len(_md_t) == 2 and all('class="cpx-card-l"' in str(m.value) for m in _md_t), len(_md_t))
_btn = [b for b in at.button if str(b.key or "").startswith("cli_card_open_")]
_btn[0].click()
at.run()
_mf = [m for m in at.markdown if "cpx-acts-ficha" in str(m.value)]
chk("la ficha (abierta desde la tarjeta) pinta su estilo con Call · Email · Map, FUERA de la caja de la lista",
    len(_mf) == 1 and "<style>" in str(_mf[0].value) and not bloques(at.main, "cpx_clis_tabla"), len(_mf))

print("\n" + ("TODO OK · %d ok · 0 FALLOS" % N_OK if not FALLOS else "%d FALLO(S): %s" % (len(FALLOS), FALLOS)))
sys.exit(1 if FALLOS else 0)
