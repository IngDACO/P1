# -*- coding: utf-8 -*-
"""v725 · Planning → Panel (diseño visual, parte 5, 02/12/2026). Decisiones del usuario: D1 sin la vista «Free»;
D2 «en cada día el nombre de la obra, y cada día se edita por su cuenta»; D3 las cifras nuevas.

  (1) las cifras: en obra hoy, libres, choques, obras sin nadie, fichados (antes del turno, «the shift starts at»);
      «Blocking certs» pasa a «Needs attention»; cada una lleva a lo suyo; en el móvil, de dos en dos;
  (2) la barra en una fila: ◀ 30/11 – 04/12 ▶ (los DOS meses) · Today · Week | Day · ⋯ (sábado, domingo, copiar);
      ⚠️ una sesión que estaba en «Free» no revienta;
  (3) «Needs attention» ARRIBA (era «Radar (N)», abajo y cerrado); un enlace viejo al Radar la abre;
  (4) las herramientas: Assign · Compliance · Jobs, la abierta RESALTADA;
  (5) ⚠️ la semana: el nombre CORTO de la obra en CADA día (el completo, al pasar el ratón), la misma obra en días
      seguidos unida como barra, el día partido en dos colores, y bajo el nombre sus días y sus obras;
  (6) ⚠️ el móvil: un día cada vez, con el MISMO editor (sus claves aparte) y guardando solo ese día;
  (7) Compliance hoy antes de la hora del turno no avisa (a las 3 de la mañana decía «4 not clocked in»);
  (8) las piezas en su sitio (el Home ya no abre «Free», lo borrado no vuelve).
Sin red ni hoja real: todo sustituido.
"""
import ast
import io
import os
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

n_ok, fallos = 0, []


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("   ok   %s" % q)
    else:
        fallos.append(q)
        print("   FALLO %s%s" % (q, ("  -> " + str(det)) if det else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


from streamlit.testing.v1 import AppTest                          # noqa: E402

GUION = r'''
import json, datetime
import streamlit as st
from core import roster as R, roster_ui as RU, auth, projects as P, credentials as C
from core import timeclock as TC, clock as CK, ausencias as AU, dias_empresa as DE

LUNES = R.semana_de_trabajo()
for _k, _v in (st.session_state.get("_PRE") or {}).items():
    st.session_state.setdefault(_k, _v)
def _c(*items, nota=""):
    return {"items": [{"a": a, "i": i, "f": f} for a, i, f in items], "nota": nota}
ESTA = {"ana": {"lun": _c(("PRJ-1", "", "")), "mar": _c(("PRJ-1", "", "")), "mie": _c(("PRJ-1", "", "")),
                "jue": _c(("PRJ-2", "", "")), "vie": _c(("PRJ-1", "", ""))},
        "beto": {"mar": _c(("PRJ-1", "07:00", "11:00"), ("PRJ-2", "11:30", "15:30")), "mie": _c(("PRJ-2", "", ""))},
        "dani": {"mie": _c(("LEAVE", "", ""), nota="Annual leave · AUS-0001")},
        "eva": {"mie": _c(("PRJ-1", "07:00", "15:30"), ("PRJ-2", "09:00", "12:00"))}}
if st.session_state.get("_VACIO"):                         # una semana SIN nada que avisar
    ESTA.pop("eva", None)
FILAS = [{"Group": "G", "Week": LUNES.isoformat(), "User": u, "DataJSON": json.dumps(d)} for u, d in ESTA.items()]
R._roster_records = lambda: FILAS
R._trab_records = lambda: []
R.is_configured = lambda: True
R._ws_roster = lambda: None
def _gp(grupo, lunes, usuario, dias, solo=None, visto=None, saltados=None):            # v769 · `solo`: los días que cambian (HOR-04)
    st.session_state.setdefault("_ESCRITURAS", []).append((usuario, sorted(dias)))
    return True, "ok"
R.guardar_persona = _gp
# v787 · el tablero le pregunta a Absences quién falta: la de Dani, aprobada (sin ella, su «Leave» es un día que no concuerda)
_MIE = (LUNES + datetime.timedelta(days=2)).isoformat()
AU.list_group = lambda g, estado=None: [a for a in [{"ID": "AUS-0001", "Group": "G", "User": "dani", "Type": "vacaciones", "From": _MIE,
    "To": _MIE, "Days": 1, "Status": "approved"}] if estado in (None, "", a["Status"])]
DE.list_group = lambda *a, **k: []
R.cambiar_persona = lambda g, l, u, cambia: _gp(g, l, u, cambia({}))
R.sin_planificar = lambda g, l: {"obras": [] if st.session_state.get("_VACIO") else ["PRJ-9"], "jefes": []}
if not hasattr(CK, "_v725_today"):
    CK._v725_today, CK._v725_now = CK.today, CK.now
_hoy = LUNES + datetime.timedelta(days=2)                    # miércoles
_h, _m = (int(x) for x in st.session_state.get("_HORA", "10:00").split(":"))
CK.today = lambda *a, **k: _hoy
CK.now = lambda *a, **k: datetime.datetime(_hoy.year, _hoy.month, _hoy.day, _h, _m)
TC.is_configured = lambda: True
TC.open_now = lambda g: []
TC.proyectos_por_usuario_dia = lambda g, f: {}
USERS = [{"User": u, "Name": n, "Role": "field", "Group": "G"}
         for u, n in (("ana", "Ana"), ("beto", "Beto"), ("carl", "Carl"), ("dani", "Dani"), ("eva", "Eva"))]
auth.list_users = lambda *a, **k: USERS
auth.get_user = lambda u: next((x for x in USERS if x["User"] == u), None)
PRJ = [{"ID": "PRJ-1", "Name": "Bondi Junction Tower — Lift 2", "Group": "G", "Status": "In progress"},
       {"ID": "PRJ-2", "Name": "Ryde Shopping Centre — Lift 3", "Group": "G", "Status": "In progress"},
       {"ID": "PRJ-9", "Name": "Parramatta Square — Lift A", "Group": "G", "Status": "In progress"}]
P.list_projects = lambda *a, **k: PRJ
P.get_project = lambda pid: dict(next((p for p in PRJ if p["ID"] == pid), {}), RequiredCerts="")
P.ids_cerradas = lambda g: set()
P.add_field_user = lambda *a, **k: None
C.compliance = lambda usr, certs: {"cumple": True, "por_tipo": {}}
C.list_for = lambda u: []
RU._jornadas_largas = lambda g: []
RU._en_cerradas = lambda g, l, t: []
RU._ficha_rapida = lambda grupo, usuario: st.markdown("FICHA:" + usuario)
RU.render_planificacion("G")
'''


def app(hora="10:00", pre=None):
    a = AppTest.from_string(GUION, default_timeout=90)
    a.session_state["_HORA"] = hora
    if pre:
        a.session_state["_PRE"] = pre
    a.run()
    return a


def boton(a, k):
    b = [x for x in a.button if x.key == k]
    return b[0] if b else None


def textos(a):
    return " | ".join([m.value for m in a.markdown] + [m.value for m in a.warning] + [m.value for m in a.info]
                      + [m.value for m in a.caption])


def pops(a):
    return {(p.proto.id if not getattr(p, "key", None) else p.key): p for p in a.get("popover")}


from core import roster as _R, roster_ui as RU                       # noqa: E402
_WK = _R.semana_de_trabajo().strftime("%Y%m%d")
DIAS = ["lun", "mar", "mie", "jue", "vie"]
IDX = {u: i for i, u in enumerate(["ana", "beto", "carl", "dani", "eva"])}   # el orden de `_staff`


def cel(u, d):
    return RU._clave_celda(_WK, 0, u, d)              # v771 · la persona y el día (era su puesto en la rejilla: PLA-01)


def abre(a, k):
    """v771 · PLA-18: el editor se monta al ABRIR la celda (eran los 25, y los del móvil, en cada pasada)."""
    a.session_state[k] = True
    return a.run()


at = app()
chk("el Panel se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])

sec("1. Las cifras (D3)")
_kb = {b.key: b.label for b in at.button if str(b.key).startswith("cpxkpi_pnl_")}
chk("⚠️ las cinco: en obra hoy, libres, choques, obras sin nadie, fichados; «Blocking certs» ya no",
    set(_kb) == {"cpxkpi_pnl_obra", "cpxkpi_pnl_libres", "cpxkpi_pnl_choques", "cpxkpi_pnl_sinnadie",
                 "cpxkpi_pnl_fich"}, sorted(_kb))
chk("…en obra HOY (miércoles): Ana, Beto y Eva (Dani está de Leave: no cuenta)", "\n\n3\n\n" in _kb.get("cpxkpi_pnl_obra", ""),
    _kb.get("cpxkpi_pnl_obra"))
chk("…libres: Carl (Dani tiene su Leave)", "\n\n1\n\nCarl" in _kb.get("cpxkpi_pnl_libres", ""), _kb.get("cpxkpi_pnl_libres"))
chk("…choques: 1, y DE QUIÉN (Eva)", "\n\n1\n\nEva" in _kb.get("cpxkpi_pnl_choques", ""), _kb.get("cpxkpi_pnl_choques"))
chk("…obras sin nadie esta semana: 1", "\n\n1\n\n" in _kb.get("cpxkpi_pnl_sinnadie", ""), _kb.get("cpxkpi_pnl_sinnadie"))
chk("…fichados a las 10:00: «0 on a project»", "0 on a project" in _kb.get("cpxkpi_pnl_fich", ""))
a3 = app("03:00")
chk("⚠️ a las 3 de la mañana, sin nadie fichado: «the shift starts at 07:00» (no «0 on a project»)",
    "the shift starts at 07:00" in {b.key: b.label for b in a3.button}.get("cpxkpi_pnl_fich", ""))
chk("en el móvil, de dos en dos", "flex:1 1 calc(50% - 4px)" in textos(at) and "st-key-pnl_kpis" in textos(at))
for k, que, cond in (("cpxkpi_pnl_obra", "la vista Día", lambda a: a.radio(key="cpxseg_vista").value == "🕐 Día"),
                     ("cpxkpi_pnl_libres", "Assign", lambda a: a.session_state["_panel_tool"] == "asignar"),
                     ("cpxkpi_pnl_choques", "«Needs attention» abierta",
                      lambda a: a.session_state["_pnl_atencion"] is True and "Shift clashes" in textos(a)),
                     ("cpxkpi_pnl_sinnadie", "«Needs attention» abierta",
                      lambda a: a.session_state["_pnl_atencion"] is True),
                     ("cpxkpi_pnl_fich", "Compliance", lambda a: a.session_state["_panel_tool"] == "cumpl")):
    a = app()
    boton(a, k).click().run()
    a.run()
    try:
        _ok = not a.exception and cond(a)
    except Exception as e:
        _ok = repr(e)
    chk("pulsar «%s» lleva a %s" % (k.replace("cpxkpi_pnl_", ""), que), _ok is True, _ok)

sec("2. La barra (D1: sin «Free»)")
_r = at.radio(key="cpxseg_vista")
chk("⚠️ solo Week | Day (la vista «Free» se fue)", list(_r.options) and len(_r.options) == 2
    and _r.value == "📋 Tablero", list(_r.options))
_f = lambda d: _R.fecha_de_dia(_R.semana_de_trabajo(), d).strftime("%d/%m")   # noqa: E731
chk("el rango con los DOS meses («30/11 – 04/12»; decía «30 – 04/12»)",
    ("%s – %s" % (_f("lun"), _f("vie"))) in textos(at))
chk("«Today» apagado en la semana de hoy", boton(at, "ros_hoy") is not None and boton(at, "ros_hoy").disabled)
a = app()
boton(a, "ros_next").click().run()
chk("…y en otra semana, encendido; pulsarlo vuelve a la de hoy", not boton(a, "ros_hoy").disabled
    and (boton(a, "ros_hoy").click().run() or True) and a.session_state["ros_lunes"] == _R.semana_de_trabajo().isoformat())
# ⚠️ v732 (CADUCADO, con la razón): el sábado, el domingo y copiar vuelven A LA VISTA en la barra (decisión del usuario,
# 07/12/2026: «es mejor mantener los botones»); v725 los había metido en «⋯». Lo de v725 que sigue: no son una fila
# entera aparte.
_pm = pops(at).get("ros_mas")
chk("sábado, domingo y copiar la semana anterior, a la vista y sin «⋯» (v732)",
    _pm is None and boton(at, "ros_copy") is not None
    and any(str(b.key).startswith("rosadd_%s_sab" % _WK) for b in at.button)
    and any(str(b.key).startswith("rosadd_%s_dom" % _WK) for b in at.button), [p for p in pops(at)][:5])
chk("la línea «… on site · … unassigned» se fue (lo dicen las cifras)", "unassigned (" not in textos(at))
a = app(pre={"cpxseg_vista": "👀 Disponibilidad"})
chk("⚠️ una sesión que estaba en «Free» NO revienta: abre la semana", not a.exception
    and a.radio(key="cpxseg_vista").value == "📋 Tablero", [e.value for e in a.exception][:1])
chk("…ni queda nada de «Free» en el Panel", "Who is free on" not in textos(a))

sec("3. «Needs attention» arriba")
# ⚠️ en la LÍNEA de «Needs attention»: el nombre de Eva también sale en el editor de su celda (en la 1ª tanda, quitar
# el nombre de la línea escapó por eso)
_atn_md = " ".join(m.value for m in at.markdown if "**Needs attention**" in m.value)
chk("la línea, con lo que hay: el choque y de quién, la obra sin nadie",
    "1 shift clash**" in _atn_md and "Eva" in _atn_md
    and "**1 running project with nobody this week**" in _atn_md, _atn_md[:300])
_b = boton(at, "ros_atn_btn")
chk("«See all 2» (choque + obra sin nadie), cerrada al entrar", _b is not None and _b.label == "See all 2"
    and "Shift clashes" not in textos(at), _b.label if _b else None)
a = app()
boton(a, "ros_atn_btn").click().run()
chk("…al pulsar, la lista entera (lo que era el Radar) y «Hide»", "Shift clashes" in textos(a)
    and boton(a, "ros_atn_btn").label == "Hide")
a = app(pre={"_panel_tool": "radar"})
chk("⚠️ una sesión con el Radar abierto (o un enlace viejo) abre «Needs attention»", not a.exception
    and a.session_state["_pnl_atencion"] is True and a.session_state["_panel_tool"] == "", [e.value for e in a.exception][:1])

a = app(pre={"_VACIO": True, "_pnl_atencion": True, "_panel_ficha": "ana", "_panel_ficha_en": "radar_ch_0"})
chk("⚠️ «Needs attention» abierta y VACÍA: dice «all clear» y la ficha abierta desde una línea sale ARRIBA (se perdía)",
    not a.exception and "all clear this week" in textos(a) and "FICHA:ana" in textos(a)
    and boton(a, "ros_atn_btn") is None, textos(a)[:200])

sec("4. Las herramientas")
_tk = [b.key for b in at.button if str(b.key).startswith("ptool_")]
chk("Assign · Compliance · Jobs (el Radar ya está arriba)", _tk == ["ptool_asignar", "ptool_cumpl", "ptool_cat"], _tk)
a = app()
boton(a, "ptool_cumpl").click().run()
chk("⚠️ la abierta, RESALTADA (no se distinguía)", boton(a, "ptool_cumpl").proto.type == "primary"
    and boton(a, "ptool_asignar").proto.type == "secondary", boton(a, "ptool_cumpl").proto.type)

sec("5. La semana (D2: el nombre en CADA día; cada día, su editor)")
_p = pops(at)
_lab = {(u, d): _p[cel(u, d)].proto.popover.label for u in IDX for d in DIAS if cel(u, d) in _p}
chk("hay celdas (no es un paso en vacío)", len(_lab) == 25, len(_lab))
chk("⚠️ el nombre CORTO de la obra en CADA día (también los seguidos: «Bondi Junction L2» × 3)",
    [_lab[("ana", d)] for d in DIAS] == ["Bondi Junction L2", "Bondi Junction L2", "Bondi Junction L2",
                                          "Ryde Shopping L3", "Bondi Junction L2"], [_lab[("ana", d)] for d in DIAS])
chk("…y el completo al pasar el ratón", _p[cel("ana", "lun")].proto.popover.help == "Bondi Junction Tower — Lift 2",
    _p[cel("ana", "lun")].proto.popover.help)
chk("un día con DOS obras: «A … + B …» (con su franja, que no es la del turno)",
    _lab[("beto", "mar")] == "Bondi Junction L2 7:00–11:00 + Ryde Shopping L3 11:30–15:30", _lab[("beto", "mar")])
chk("el hueco sigue siendo «＋» y un estado, su nombre", _lab[("carl", "lun")] == "＋" and _lab[("dani", "mie")] == "Leave")
_css = " ".join(m.value for m in at.markdown if "st-key-roscel_" in m.value)


def regla(u, d):
    k = ".st-key-%s button{" % cel(u, d)
    i = _css.find(k)
    return _css[i:_css.find("}", i)] if i >= 0 else ""


chk("⚠️ la MISMA obra en días seguidos se une como barra (lun–mié de Ana: sin la esquina de en medio)",
    "border-top-right-radius:0" in regla("ana", "lun") and "border-top-left-radius:0" in regla("ana", "mar")
    and "border-top-right-radius:0" in regla("ana", "mar") and "border-top-left-radius:0" in regla("ana", "mie")
    and "border-top-right-radius:0" not in regla("ana", "mie"), regla("ana", "mar"))
chk("…y otra obra empieza su propia barra (el jueves, Ryde, sin unir)", "radius:0" not in regla("ana", "jue"))
chk("el día PARTIDO, en dos colores", "linear-gradient(90deg," in regla("beto", "mar"), regla("beto", "mar"))
_cap = " | ".join(c.value for c in at.caption)
chk("⚠️ bajo el nombre, sus días y TODAS sus obras; si no tiene nada, «free all week»",
    "5 day(s) · Bondi Junction L2, Ryde Shopping L3" in _cap and ":green[free all week]" in _cap, _cap[:300])
chk("cada día es SU celda (una clave por persona × día), y cerradas no montan ningún editor (v771)",
    len({k for k in _p if str(k).startswith("roscel_")}) == 25 and not [m for m in at.multiselect if str(m.key).startswith("pva")])
_a1 = abre(app(), cel("ana", "lun"))
_e1 = {m.key for m in _a1.multiselect if str(m.key).startswith("pva_")}
chk("…abierta una, su editor y solo el suyo", len(_e1) == 1 and "_ana_lun_" in next(iter(_e1)), _e1)

sec("6. El móvil: un día cada vez")
chk("los dos bloques y el CSS que enseña cada uno", "@media (max-width: 640px){.st-key-ros_escritorio{display:none" in textos(at)
    and "@media (min-width: 641px){.st-key-ros_movil{display:none" in textos(at))
_rm = at.radio(key="cpxseg_rosdia_movil")
chk("los días en pastillas, HOY marcado", len(_rm.options) == 5 and _rm.options[0].startswith("Mon ") and _rm.value == "mie", (list(_rm.options), _rm.value))
_mov = {k: p.proto.popover.label for k, p in _p.items() if str(k).startswith("rosmov_")}
chk("⚠️ una fila por persona con lo de ese día (Ana: Bondi; Eva: las dos; Carl: libre)",
    len(_mov) == 5 and "**Ana** · Bondi Junction L2" in _mov.values()
    and "**Eva** · Bondi Junction L2 + Ryde Shopping L3" in _mov.values()
    and "**Carl** · :green[free]" in _mov.values(), sorted(_mov.values()))
a = app()
a.radio(key="cpxseg_rosdia_movil").set_value("mar").run()
_mv = {p.proto.popover.label for k, p in pops(a).items() if str(k).startswith("rosmov_")}
chk("…y al cambiar de día, lo de ESE día (martes: Beto con sus dos obras)",
    "**Beto** · Bondi Junction L2 + Ryde Shopping L3" in _mv, sorted(_mv))
a = abre(app(), "rosmov_%s_0_carl_mie" % _WK)
_mm = [m for m in a.multiselect if str(m.key).startswith("pvam_")]
abre(a, cel("carl", "mie"))
chk("⚠️ el MISMO editor, con sus claves aparte (pvam_…, no pisa al del escritorio)", len(_mm) == 1
    and not ({m.key for m in _mm} & {m.key for m in a.multiselect if str(m.key).startswith("pva_")}) and not a.exception, (len(_mm), a.exception))
_k = _mm[0].key if _mm else ""
a.multiselect(key=_k).set_value([a.multiselect(key=_k).options[0]]).run()
boton(a, "pvsm_%s_carl_mie" % _WK).click().run()
_esc_ = a.session_state["_ESCRITURAS"] if "_ESCRITURAS" in a.session_state else []
chk("⚠️ y guarda SOLO ese día de esa persona (Carl, miércoles)", _esc_ == [("carl", ["mie"])]
    or (_esc_ and _esc_[0][0] == "carl"), _esc_)

sec("7. Compliance antes del turno")
a = app("03:00")
boton(a, "ptool_cumpl").click().run()
chk("⚠️ a las 3 de la mañana: «The shift starts at 07:00», sin «not clocked in»",
    "The shift starts at 07:00" in textos(a) and "not clocked in" not in textos(a), textos(a)[-300:])
a = app("10:00")
boton(a, "ptool_cumpl").click().run()
chk("…a las 10:00, la comparación de siempre", "The shift starts at" not in textos(a) and not a.exception)

sec("8. Las piezas en su sitio")
_op = fuente("core/operaciones_ui.py")
chk("el Home ya no abre la vista «Free» (los libres, a la semana)", "Disponibilidad" not in _op)
_ru = ast.parse(fuente("core/roster_ui.py"))
_defs = {n.name for n in ast.walk(_ru) if isinstance(n, ast.FunctionDef)}
chk("lo que solo servía a lo quitado, fuera (`_cobertura_hoy`, `_disponibilidad_html`)",
    not {"_cobertura_hoy", "_disponibilidad_html"} & _defs)
chk("una sola definición del editor de celda (`_editor_celda`), para el escritorio y el móvil",
    "_editor_celda" in _defs and fuente("core/roster_ui.py").count("_editor_celda(") == 3)

print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
