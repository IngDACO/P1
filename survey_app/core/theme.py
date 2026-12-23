"""
Sistema de diseño COPEX (v283) — la capa de estilo compartida por toda la app.

Por qué existe: la app es un PRODUCTO que se vende, así que lo que decide la
primera impresión es la **coherencia** (misma tarjeta, mismo chip, mismos colores
en todas las pantallas), no una pantalla suelta bonita.

Dos capas, a propósito:
1. **Tema oficial** (`.streamlit/config.toml [theme]`) = color de marca, fondos y
   tipografía. Es API soportada de Streamlit → estable entre versiones.
2. **Este módulo** = lo que el tema NO cubre: densidad, tarjetas KPI, chips,
   cabeceras de sección. El CSS a medida es más frágil, así que se mantiene
   ACOTADO y en UN solo sitio (si una versión de Streamlit lo rompe, se arregla
   aquí y no en 20 pantallas).

Uso: `theme.inject()` una vez por página (idempotente por sesión) y luego los
helpers `kpi_row`, `chip`, `section`.
"""
import streamlit as st

# ── Paleta COPEX (los colores que la app YA usa en diagramas y estados) ──
AZUL = "#2e6da4"        # marca / primario
AZUL_OSC = "#1e4e79"    # activo / titulares
ROJO = "#c0392b"        # fuera de límite, retraso, alarma
VERDE = "#1e8449"       # correcto, adelanto
AMBAR = "#e67e22"       # al límite, por vencer
GRIS_TXT = "#5b6472"    # texto secundario · 5.98:1 sobre blanco
# ⚠️ v326: era #9aa7b8, que da **2.27:1** sobre el fondo suave — la MITAD del
# mínimo WCAG AA (4.5:1). Se usa en los indicadores en reposo, que es el estado
# que más se ve, y esta app se abre EN OBRA con sol. #667080 mantiene la jerarquía
# de tres niveles (principal → secundario → terciario) y pasa en los tres fondos:
# blanco 5.01 · #f4f7fb 4.66 · #f7fafd 4.78. Medido, no estimado.
GRIS_SUAVE = "#667080"  # texto terciario (porcentajes, pies)
AMBAR_TXT = "#8a5600"   # ámbar cuando es TEXTO · 5.65:1 sobre #fff4e0 (era #c77700, 3.18)
TXT = "#1f2937"         # texto principal
PISTA = "#eef1f5"       # fondo de barra/pista
BORDE = "#e3e8ef"
FONDO_SUAVE = "#f4f7fb"
# ── La MARCA (v714) · el bloque de marca del menú lateral, del login, de los correos y de las cabeceras de los PDF ──
# El marino era el color MÁS usado de la app (65 veces, escrito a mano) y no estaba aquí. Ver IDENTIDAD_VISUAL.md.
MARINO = "#1a3a5c"         # el oscuro de la marca: el degradado, los PDF, los títulos de los planos
SOBRE_MARCA = "#e2ecf9"    # texto secundario SOBRE el degradado · 4.58:1 contra su extremo claro (v327)
DEGRADADO_MARCA = f"linear-gradient(135deg,{MARINO},{AZUL})"


# ── Un color de ACENTO no siempre sirve como color de TEXTO ──────────────
# ⚠️ v328: `_kpi_card(label, valor, color)` tiñe con el mismo color el borde de
# acento Y el valor. Pasarle AMBAR (#e67e22) daba un importe a **2.85:1** sobre
# blanco — el KPI «Por facturar» de Rentabilidad. El acento vivo está bien en un
# borde de 3 px (no es texto); como texto hay que oscurecerlo.
# Se resuelve AQUÍ y no en cada llamada: hay ~20 tarjetas repartidas por la app y
# la siguiente que alguien escriba tiene que salir accesible sin acordarse.
_TEXTO_SEGURO = {AMBAR: AMBAR_TXT}


def texto_seguro(color: str) -> str:
    """El equivalente legible de un color de acento, para usarlo como TEXTO."""
    return _TEXTO_SEGURO.get(color, color) if color else color



# ── ESCALA TIPOGRÁFICA (v333) ────────────────────────────────────────────
# ⚠️ Había **31 tamaños distintos para 102 usos**, 24 de ellos fuera de cualquier
# escala (11.52, 12.48, 16.32, 17.92, 21.12… los residuos de escribir en `rem`).
# Eso no es una escala, es acumulación: nadie la eligió y por eso nadie la puede
# respetar. Nueve pasos, y todo se ajusta al más cercano — medido antes de tocar:
# 30 de los 31 valores se mueven ≤1 px, y solo 24→26 se mueve 2 px (3 usos).
#
# Se usan LITERALES en px, no `var(--…)`, a propósito: parte de este CSS viaja a
# `email_notify` (los clientes de correo no resuelven variables CSS) y a los SVG
# que `svglib` convierte a PDF. Un token que no resuelve deja el texto a un tamaño
# por defecto y no avisa.
FS_XS   = 11    # micro: chips, pies de tarjeta, notas al pie
FS_SM   = 12    # secundario denso (el más usado de la app)
FS_MD   = 13    # cuerpo compacto
FS_BASE = 14    # cuerpo
FS_LG   = 16    # destacado / cuerpo grande
FS_XL   = 18    # subtítulo
FS_H3   = 21    # título de sección
FS_H2   = 26    # cifra grande (valor de KPI)
FS_H1   = 34    # cifra hero (cronómetro)
ESCALA_FS = (FS_XS, FS_SM, FS_MD, FS_BASE, FS_LG, FS_XL, FS_H3, FS_H2, FS_H1)


# Paleta CATEGÓRICA (torta de rubros, series): arranca en el azul de marca y
# alterna tonos distinguibles. Única fuente — no redefinir paletas por módulo.
PALETA = ["#2e6da4", "#BA7517", "#1e8449", "#8e44ad", "#c0392b", "#16a085",
          "#e67e22", "#2980b9", "#d4537e", "#7f8c8d", "#f1c40f", "#34495e"]

_CSS = f"""
<style>
/* ── Densidad: la app maneja mucha información; menos aire = más profesional ── */
/* ⚠️ v326: el lateral NUNCA se había fijado, así que heredaba los 5rem (80 px por
   lado) de fábrica de Streamlit: **160 px regalados** en cada pantalla, el 14 % del
   ancho útil. Se notaba en HOME, donde las 3 columnas caían a 345/248/248 px sobre
   una pantalla de 1440. A 2rem se recuperan 96 px para TODAS las pantallas. */
div.block-container {{
  padding-top: 2.2rem; padding-bottom: 9.5rem; max-width: 1400px;
  padding-left: 2rem; padding-right: 2rem;
}}
/* ⚠️ v707 · El marco (decisión del usuario al repasar el diseño, 24/11):
   · fuera «Fork», el icono de GitHub y el ⋮ de Streamlit Cloud (el repositorio es PÚBLICO: invitaban a copiar el
     código); el aviso de «Running…» de la cabecera sigue;
   · sin ellos, con el menú lateral abierto la barra de la app sube 40 px. Con él cerrado NO: en la cabecera va «>>»
     (lo que lo abre, también en el móvil) y la barra quedaría debajo;
   · la cabecera transparente ya no tapa los clics de lo que sube (solo sus botones los reciben);
   · abajo 9.5rem (eran 3; v782 · B9: 6): ni la insignia de Streamlit Cloud ni la burbuja del asistente (llega a 132 px del borde) tapan
     lo último de la página («Remove» de una cotización quedaba debajo a 639 px). */
[data-testid="stToolbarActions"], [data-testid="stMainMenu"] {{ display: none !important; }}
[data-testid="stApp"]:not(:has([data-testid="stExpandSidebarButton"])) div.block-container {{ margin-top: -40px; }}
/* ⚠️ también sus DIV: la barra de herramientas (`stToolbar`, z-index 999990) pone su propio `pointer-events: auto` y
   tapaba el buscador subido (medido con `elementsFromPoint` en una mini-app) */
[data-testid="stHeader"], [data-testid="stHeader"] div {{ pointer-events: none !important; }}
[data-testid="stHeader"] button, [data-testid="stHeader"] a {{ pointer-events: auto !important; }}
/* v707 · La burbuja del asistente (`chat_ui.burbuja`): fija, redonda, encima de la insignia de Streamlit Cloud */
.st-key-cpx_chat_burbuja {{ position: fixed !important; right: 20px; bottom: 76px; z-index: 999990;
  width: auto !important; }}
.st-key-cpx_chat_burbuja button {{ width: 56px; height: 56px; min-height: 56px; border-radius: 50% !important;
  padding: 0; box-shadow: 0 4px 14px rgba(0,0,0,.22); }}
/* la conversación, en el panel: toda la altura que deja la cabecera del panel y el cuadro de escribir */
/* ⚠️ el alto lo manda su ENVOLTORIO con `flex: 0 0 440px` (la base gana a `height` en una columna flexible, y la
   caja crece hasta él): se fija su base (medido en una mini-app con la burbuja real) */
[data-testid="stLayoutWrapper"]:has(> .st-key-cpx_chat_hist) {{
  flex: 0 0 max(220px, calc(100vh - 340px)) !important; height: max(220px, calc(100vh - 340px)) !important; }}
/* v708 · la insignia de Streamlit Cloud (abajo a la derecha, fuera de la app) tapaba el extremo derecho de «Clear the
   conversation» en el panel (medido en producción con v707): el panel deja 56 px abajo, y la caja baja 50.
   ⚠️ v709 · el panel es un `<section role="dialog">` dentro de `[data-testid="stDialog"]` (medido en el Cloud):
   con `div[role="dialog"]` (v708) la regla no encajaba en nada — trampa 12, la del marcado local del modal */
[data-testid="stDialog"] [role="dialog"]:has(.st-key-cpx_chat_hist) {{ padding-bottom: 56px !important; }}
/* el icono va en la etiqueta (markdown): un <span> con la fuente de Material Symbols, a 14 px de fábrica */
.st-key-cpx_chat_burbuja button p, .st-key-cpx_chat_burbuja button p span {{ font-size: 26px !important;
  line-height: 1; }}
@media (max-width: 640px) {{
  div.block-container {{ padding-left: 1rem; padding-right: 1rem; }}
}}
[data-testid="stVerticalBlock"] {{ gap: 0.6rem; }}
h1 {{ font-size:26px !important; font-weight: 700; letter-spacing: -.4px; }}
h2 {{ font-size:21px !important; font-weight: 700; letter-spacing: -.3px; }}
h3 {{ font-size:18px !important; font-weight: 650; }}
h4 {{ font-size:16px !important; font-weight: 650; color: {AZUL_OSC}; }}

/* ── Métricas nativas como TARJETA (no números flotando) ── */
[data-testid="stMetric"] {{
  background: #fff; border: 1px solid {BORDE}; border-radius: 12px;
  padding: 12px 14px; box-shadow: 0 1px 2px rgba(16,24,40,.04);
}}
[data-testid="stMetricLabel"] p {{
  font-size:12px !important; font-weight: 600; letter-spacing: .3px;
  text-transform: uppercase; color: {GRIS_TXT};
}}
/* ⚠️ v335: Streamlit recorta la etiqueta con elipsis (`nowrap`+`overflow:hidden`) y
   en una columna estrecha eso deja «Dispon…» — medido en Inventario: 39 px de ancho
   para 73 que necesita, o sea media palabra. Una etiqueta truncada no informa de
   nada, y encima la culpa era en parte del kit (mayúsculas + letter-spacing la
   ensanchan). Que use dos líneas: ocupar 12 px más de alto es mejor que no leerse. */
[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] > div,
[data-testid="stMetricLabel"] p {{
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; line-height: 1.25;
}}
[data-testid="stMetricValue"] {{ font-size:26px; font-weight: 700; color: {AZUL_OSC}; }}
/* ⚠️ v534: lo mismo que la etiqueta (v335), pero con el VALOR, que es peor: en cuatro
   columnas a 471 px (tableta, o PC con el menú abierto) el desplazamiento del Survey se
   leía «+0.0…» —76 px para los 99 que pide «+0.0 mm»— y una fecha, «30/09/2…». Un número
   cortado en obra es un número que alguien completa de memoria. Medido en producción: el
   recorte lo pone el contenedor de markdown DENTRO del valor. Que parta en dos líneas. */
[data-testid="stMetricValue"] [data-testid="stMarkdownContainer"],
[data-testid="stMetricValue"] [data-testid="stMarkdownContainer"] p {{
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; line-height: 1.2; overflow-wrap: anywhere;
}}

/* ── Contenedores con borde: tarjetas de verdad ── */
[data-testid="stVerticalBlockBorderWrapper"] {{
  border-radius: 12px; border-color: {BORDE};
  box-shadow: 0 1px 2px rgba(16,24,40,.04);
}}

/* ── Botones: menos "botón de formulario", más control de producto ──
   ⚠️ v326: estos selectores usaban el combinador HIJO (`>`). Cuando un botón lleva
   `help=`, Streamlit lo envuelve en `stTooltipHoverTarget`, así que deja de ser hijo
   directo y **el estilo del kit no le llegaba**. Medido en producción: 10 de 25
   botones visibles (**40 %**) se quedaban sin radio, sin peso, sin hover y sin el
   acuse de recibo — incluidos el ← de la barra y todos los indicadores. Descendiente,
   no hijo. */
[data-testid="stButton"] button,
[data-testid="stFormSubmitButton"] button,
[data-testid="stDownloadButton"] button {{
  border-radius: 9px; font-weight: 600; border-color: {BORDE};
  min-height: 38px;            /* v326: eran 32 px — corto para ratón, imposible con el dedo */
  transition: border-color .14s ease, background .14s ease,
              transform .09s ease-out, box-shadow .14s ease;
}}
/* ⚠️ v783 · menos el PRINCIPAL: su fondo ya es azul, y con el ratón encima (en el móvil, tras tocarlo) la letra salía
   {AZUL} sobre #1d4567, 1,9:1 (medido en producción). El suyo lo pone Streamlit: letra blanca. `:where` no pesa: las
   reglas de debajo (indicadores, tarjetas) siguen ganando a esta. */
[data-testid="stButton"] button:not(:where([data-testid="stBaseButton-primary"])):hover {{
  border-color: {AZUL}; color: {AZUL};
  box-shadow: 0 2px 8px -2px rgba(46,109,164,.28);
}}

/* ── ACUSE DE RECIBO (v326) ──────────────────────────────────────────────
   El fallo de sensación más caro de la app: una navegación tarda hasta 2,9 s y
   NADA respondía al clic — se pulsaba y no pasaba absolutamente nada, así que el
   usuario vuelve a pulsar y entonces sí parece rota. Esto NO acelera el rerun:
   confirma que se recibió, que es lo que separa "no funcionó" de "está
   trabajando". Ocurre en el navegador, antes de que el servidor conteste. */
[data-testid="stButton"] button:active,
[data-testid="stFormSubmitButton"] button:active,
[data-testid="stDownloadButton"] button:active {{
  transform: scale(.985); opacity: .72; transition: transform .09s ease-out;
}}

/* ── ESTADO DE CARGA (v332) ──────────────────────────────────────────────
   ⚠️ La regla de v326 apuntaba a `[data-testid="stMain"]` y **stMain es un
   `<section>`**, así que NO casaba con nada: el atenuado nunca llegó a verse. Mismo
   error que el combinador `>` de v327 — un selector supuesto en vez de medido. Sin
   nombre de etiqueta, que además es más robusto si Streamlit lo cambia.

   Dos señales, porque resuelven cosas distintas: la BARRA dice «te he oído y estoy
   trabajando» (aparece al instante, en el navegador) y el ATENUADO dice «lo que ves
   ya no es lo definitivo». Sin ellas, hasta 2,9 s de pantalla idéntica y quieta. */
/* ⚠️ v634 · `overflow:hidden` deja desplazar por código: en una página corta, un scrollIntoView
   movía este contenedor 63 px (medido): el menú subía y quedaba una franja blanca abajo. */
[data-testid="stAppViewContainer"] {{ overflow: clip !important; }}
[data-testid="stMain"] {{ transition: opacity .2s ease; }}
body:has([data-testid="stStatusWidget"]) [data-testid="stMain"] {{ opacity: .55; }}

body::before {{
  content: ""; position: fixed; inset: 0 0 auto 0; height: 3px; z-index: 9999;
  pointer-events: none; opacity: 0; transition: opacity .15s ease;
  background: linear-gradient(90deg, transparent, {AZUL} 45%, {AZUL_OSC} 55%, transparent);
  background-size: 42% 100%; background-repeat: no-repeat;
}}
body:has([data-testid="stStatusWidget"])::before {{
  opacity: 1; animation: cpx-cargando 1.05s ease-in-out infinite;
}}
@keyframes cpx-cargando {{
  from {{ background-position: -42% 0; }}
  to   {{ background-position: 142% 0; }}
}}

/* ⚠️ Respeta a quien pide menos movimiento (y a quien se marea con él). */
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{
    animation-duration: .001ms !important; transition-duration: .001ms !important;
  }}
}}

/* ── Expander: cabecera legible, sin caja pesada ── */
[data-testid="stExpander"] details {{ border-radius: 10px; border-color: {BORDE}; }}
[data-testid="stExpander"] summary p {{ font-weight: 600; }}

/* ── Tabs de datos / tablas: encabezado sobrio ── */
[data-testid="stDataFrame"] {{ border-radius: 10px; }}

/* ── Sidebar: superficie de marca ── */
[data-testid="stSidebar"] {{ border-right: 1px solid {BORDE}; }}

/* ── Cabecera de Streamlit transparente (evita la franja oscura arriba) ── */
[data-testid="stHeader"] {{ background: transparent; }}

/* ⚠️ v582 · FANTASMAS (trampa 37). Streamlit 1.64 deja en el navegador copias viejas
   —atenuadas, que no responden— de un bloque CON CLAVE cuando lo que ocupa su sitio en la
   pasada siguiente tiene otra forma: crear el primer artículo del catálogo dejó CUATRO
   formularios de alta muertos donde iba la tabla (y 57 desplegables con clave de la app
   hacen un envío + `st.rerun()`). Con la pasada TERMINADA no debe quedar nada «viejo»: lo
   que sigue marcado es un fantasma. Durante la pasada se ve atenuado, como siempre.
   Medido en producción con un estilo temporal: la pantalla queda con su único formulario.
   El bloque fantasma no lleva la marca (la llevan sus elementos): se oculta el que solo
   tiene contenido viejo. */
[data-testid="stApp"][data-test-script-state="notRunning"] [data-stale="true"] {{
  display: none !important;
}}
[data-testid="stApp"][data-test-script-state="notRunning"] [data-testid="stLayoutWrapper"]:has([data-stale="true"]):not(:has([data-stale="false"])) {{
  display: none !important;
}}
/* ⚠️ v600 · …y DURANTE las pasadas. La regla de arriba solo vale con la pasada parada: en
   cuanto arranca otra, los fantasmas vuelven a verse atenuados en su sitio viejo (visto
   verificando v599: el «Record check-in» de una ficha salía a media pantalla en la LISTA de
   Inventory, ~2 s por pasada). No hay CSS que distinga un fantasma de lo viejo legítimo
   mientras corre, así que `app.py` los MARCA al acabar cada pasada —con la pasada parada,
   Streamlit no tiene nada vivo en «stale» (su `Zd` devuelve false), así que lo marcado es
   fantasma seguro— y aquí se ocultan para siempre. Si un nodo marcado vuelve a la vida,
   deja de estar «stale» y se ve. Medido en una mini-app (nodos, no claves): 3 fantasmas,
   0 vistos en la pasada siguiente, y lo viejo legítimo sigue atenuado (13 elementos). */
[data-copex-fantasma][data-stale="true"] {{
  display: none !important;
}}
[data-testid="stLayoutWrapper"][data-copex-fantasma]:not(:has([data-stale="false"])) {{
  display: none !important;
}}

/* ── Piezas del kit (kpi_row / chip / section) ── */
/* ⚠️ v581 · REJILLA de columnas iguales, no flex. Con `flex: 1 1 150px` la tarjeta que
   caía sola a la última fila se estiraba a TODO el ancho: medido en producción a 846 px
   con el menú abierto, Status, Timeclock y Library salían «3 + 1 de 472 px» y Costs
   «4 + 1». En rejilla conserva el ancho de su columna (151 px).
   `--cpx-min` = la BASE de la tarjeta, NO su min-width: con los 104 px de `_kpi_card`
   salían 4 de 111 px y «16/11/2026» se partía en dos líneas (el fallo de v559).
   `min(100%, …)`: en un móvil, una columna sola nunca desborda. Las filas que pintan
   tarjetas propias usan esta MISMA clase (una definición) con su `--cpx-min`. */
.cpx-kpis {{
  display: grid; gap: 10px; margin: 2px 0 12px;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--cpx-min, 150px)), 1fr));
}}
.cpx-kpi {{
  flex: 1 1 150px; background: #fff; border: 1px solid {BORDE};
  border-left: 3px solid var(--cpx-accent, {AZUL}); border-radius: 12px;
  padding: 10px 13px; box-shadow: 0 1px 2px rgba(16,24,40,.04);
}}
.cpx-kpi .lbl {{
  font-size:12px; font-weight: 600; letter-spacing: .3px;
  text-transform: uppercase; color: {GRIS_TXT}; margin-bottom: 2px;
}}
.cpx-kpi .val {{ font-size:26px; font-weight: 700; color: {AZUL_OSC}; line-height: 1.15; }}

/* ── La cifra ENTRA cuando se recalcula (v336) ───────────────────────────
   Al cambiar un filtro (el periodo de Finanzas, la ventana de Horas) los números
   nuevos aparecían idénticos en sitio a los viejos, así que no había forma de ver
   QUE habían cambiado: se filtraba y la pantalla parecía la misma.
   ⚠️ NO es un contador animado: `st.markdown` no ejecuta scripts, así que un
   count-up necesitaría un iframe por tarjeta y eso rompería la maquetación. Un
   gesto de entrada da la misma señal —«esto se acaba de recalcular»— con CSS y
   sin tocar el valor. 220 ms y 3 px: se percibe, no se sufre. */
@keyframes cpx-entra {{
  from {{ opacity: 0; transform: translateY(3px); }}
  to   {{ opacity: 1; transform: none; }}
}}
.cpx-kpi .val {{ animation: cpx-entra .22s ease-out both; }}
[data-testid="stMetricValue"] {{ animation: cpx-entra .22s ease-out both; }}
@media (prefers-reduced-motion: reduce) {{
  .cpx-kpi .val, [data-testid="stMetricValue"] {{ animation: none; }}
}}
.cpx-kpi .sub {{ font-size:12px; color: {GRIS_TXT}; margin-top: 1px; }}
.cpx-chip {{
  display: inline-block; padding: 2px 9px; border-radius: 999px;
  font-size:12px; font-weight: 600; line-height: 1.5;
}}

/* ── KPI CLICKEABLE: un botón con key `cpxkpi_*` se ve como tarjeta KPI ──
   (el principio del usuario: nada pasivo — la métrica lleva a su sección).
   Usa la clase `st-key-<key>` que Streamlit pone en el contenedor del widget. */
[class*="st-key-cpxkpi_"] button {{
  background: #fff !important; border: 1px solid {BORDE} !important;
  border-left: 3px solid {AZUL} !important; border-radius: 12px !important;
  padding: 12px 14px !important; min-height: 64px;
  box-shadow: 0 1px 2px rgba(16,24,40,.04);
  justify-content: flex-start !important;
}}
[class*="st-key-cpxkpi_"] button:hover {{
  border-color: {AZUL} !important; box-shadow: 0 2px 8px rgba(46,109,164,.13);
}}
[class*="st-key-cpxkpi_"] button p {{
  text-align: left !important; width: 100%;
  font-size:16px !important; font-weight: 700 !important; color: {AZUL_OSC};
}}
/* ⚠️ v544 · Streamlit 1.64 pinta la etiqueta de un botón EN COLUMNAS en UNA línea: el
   contenedor del markdown lleva `white-space:nowrap`+elipsis y los <p> salen `inline`
   (el texto entero se va a un `title`). Las 3 líneas de la tarjeta se ponían una detrás
   de otra y se recortaban: en el Home se leía «AC…», «PR…», «HO…», sin el número.
   Medido en producción a 846 px y a 1366 px. El botón de los resultados del buscador
   (fuera de columnas) no lo sufre: es el modo «recortar» de Streamlit, no la tarjeta.
   Se devuelve el salto de bloque; la elipsis de cada línea la ponen las reglas de abajo. */
[class*="st-key-cpxkpi_"] button [data-testid="stMarkdownContainer"] {{
  white-space: normal !important; width: 100%;
}}
[class*="st-key-cpxkpi_"] button [data-testid="stMarkdownContainer"] p {{
  display: block !important;
}}
/* ⚠️ v567 · Dentro del botón, un `<span>` flex CENTRADO encoge al ancho del texto: con un
   texto corto («INCOME / $0») la tarjeta salía CENTRADA (43 px de texto en un botón de
   146; medido en el Resumen de Finanzas, 846 px). Se estira a todo el ancho y a la
   izquierda — probado en vivo con un estilo temporal antes de escribirlo: las tres líneas
   arrancan a 16 px del borde y usan los 115 px. */
[class*="st-key-cpxkpi_"] button > div {{
  width: 100%; justify-content: flex-start !important;
}}
[class*="st-key-cpxkpi_"] button > div > span {{
  flex: 1 1 auto; width: 100%; justify-content: flex-start !important;
}}
/* Tarjeta KPI de TRES líneas (v303): el label del botón va como
   `etiqueta\n\nvalor\n\ncontexto` y Streamlit lo renderiza como TRES <p>.
   ⚠️ VERIFICADO EN VIVO antes de escribir esto (mini-app + medición del DOM):
   `\n\n` da <p> separados; `  \n` da UN <p> con <br> dentro (no sirve, no se
   pueden estilar por separado) y `\n` simple también colapsa en uno.
   Espeja `.cpx-kpi .lbl/.val/.sub` de arriba para que la tarjeta clickeable y la
   pasiva se vean IGUAL. Los `:not(...)` dejan intacta la tarjeta de una sola
   línea: sin ellos, un botón KPI de un solo <p> se encogería a .72rem. */
[class*="st-key-cpxkpi_"] button p:first-child:not(:last-child) {{
  font-size:12px !important; font-weight: 600 !important; letter-spacing: .3px;
  text-transform: uppercase; color: {GRIS_TXT} !important; margin-bottom: 1px !important;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
[class*="st-key-cpxkpi_"] button p:nth-child(2):not(:last-child) {{
  font-size:26px !important; font-weight: 700 !important; color: {AZUL_OSC} !important;
  line-height: 1.15 !important; margin: 0 !important;
  /* ⚠️ v550 · El NÚMERO no se parte nunca. Desde v549 los botones parten su texto
     (`wrap=True`) con `break-word`, y en una tarjeta estrecha (62 px: pantalla de 1024 con
     el menú abierto) «0%» salía «0» / «%» y «4 h», «4» / «h» — medido en producción. La
     etiqueta y el pie ya se recortan con «…»; la cifra tiene que leerse entera. */
  white-space: nowrap !important; word-break: keep-all !important;
  overflow-wrap: normal !important;
}}
/* ⚠️ `nowrap` + elipsis NO es cosmético: es lo que garantiza que las 3 tarjetas de
   una fila midan LO MISMO. Sin él, un pie de 94 px en los 93 px útiles que hay
   dentro de la columna del mapa salta a 2 líneas y esa tarjeta crece 20 px — pasó,
   medido. Con esto, un texto que no quepa se recorta con "…" en vez de descuadrar
   la fila. Aun así los pies se escriben cortos (ver `render_kpis`). */
[class*="st-key-cpxkpi_"] button p:last-child:not(:first-child) {{
  font-size:12px !important; font-weight: 500 !important; color: {GRIS_TXT} !important;
  margin-top: 1px !important;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
/* ── TARJETA DE HERRAMIENTA (v588): un botón con key `cpxtool_*` es una tarjeta entera
   (título · para qué sirve · último uso), toda tocable. Mismo arreglo de 1.64 que la KPI:
   el markdown del botón vuelve a partir en bloques y se estira a la izquierda. La fila
   iguala las alturas (`height:100%` en la cadena de la columna): con alturas distintas, los
   botones de una fila no se alineaban (medido en v587: 228 · 225 · 183 px). */
.st-key-cpx_herr_hub [data-testid="stColumn"] > [data-testid="stVerticalBlock"],
.st-key-cpx_herr_hub [data-testid="stColumn"] [data-testid="stElementContainer"],
.st-key-cpx_herr_hub [data-testid="stColumn"] [data-testid="stButton"] {{ height: 100%; }}
[class*="st-key-cpxtool_"] button {{
  background: #fff !important; border: 1px solid {BORDE} !important;
  border-top: 3px solid {AZUL} !important; border-radius: 12px !important;
  padding: 14px 16px !important; min-height: 140px; height: 100%;
  box-shadow: 0 1px 2px rgba(16,24,40,.04);
  justify-content: flex-start !important; align-items: flex-start !important;
}}
[class*="st-key-cpxtool_"] button:hover {{
  border-color: {AZUL} !important; box-shadow: 0 2px 8px rgba(46,109,164,.13);
}}
[class*="st-key-cpxtool_"] button > div {{
  width: 100%; justify-content: flex-start !important; align-items: flex-start !important;
}}
[class*="st-key-cpxtool_"] button > div > span {{
  flex: 1 1 auto; width: 100%; justify-content: flex-start !important;
}}
[class*="st-key-cpxtool_"] button [data-testid="stMarkdownContainer"] {{
  width: 100%; white-space: normal !important;   /* (orden propio: la línea de la KPI es ancla de romper_v544) */
}}
[class*="st-key-cpxtool_"] button [data-testid="stMarkdownContainer"] p {{
  display: block !important; text-align: left !important;
}}
[class*="st-key-cpxtool_"] button p:first-child {{
  font-size: 16px !important; font-weight: 700 !important; color: {AZUL_OSC} !important;
  margin: 0 0 4px !important; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
[class*="st-key-cpxtool_"] button p:nth-child(2) {{
  font-size: 13px !important; font-weight: 400 !important; color: {TXT} !important;
  line-height: 1.35 !important; margin: 0 0 8px !important;
}}
/* El último uso en DOS líneas si hace falta (medido en una mini-app a 446 px de rejilla:
   «Last used 12/10/2026 · Bondi Junction Tower — Lift 1» se recortaba con «…» y perdía la
   obra; en dos líneas cabe y la fila sigue igualada — 140 px, 168 en el móvil). */
[class*="st-key-cpxtool_"] button p:nth-child(3) {{
  font-size: 12px !important; font-weight: 500 !important; color: {GRIS_TXT} !important;
  margin: 0 !important; line-height: 1.3 !important;
}}
/* ── TOGGLE SEGMENTADO: un `st.radio(horizontal=True)` con key `cpxseg_*` se ve
   como un control segmentado, no como dos bolitas sueltas (v292).
   ⚠️ Verificado EN VIVO antes de escribirlo (mini-app + medición del DOM):
   la bolita queda `display:none`, el elegido sale `rgb(232,238,246)` y el otro
   transparente. (v292 lo resaltaba con `:has(input:checked)` dentro de `@supports`;
   desde v551 lo hace `data-selected`, que el DOM de 1.64 trae de serie.) */
/* ⚠️ v760 · En el teléfono se partían en dos líneas (las pestañas de la obra dejaban «To-do» sola abajo; medidos en
   producción y en una mini-app, se partían SEIS). Decisión del usuario (maqueta en C:\\CopeX\\diseno\\segmentado_movil):
   filas REPARTIDAS. La raya entre opciones es el hueco de 1 px, que deja ver el fondo del color del borde: así separa
   también una fila de otra, y cada fila se llena entera (las opciones crecen). En una línea se ve igual que antes.
   El bloque toma todo el ancho para que `core/segmentado.py` mida SU hueco (`@container`) y reparta las filas. */
[class*="st-key-cpxseg_"] {{ width: 100% !important; container-type: inline-size; }}
[class*="st-key-cpxseg_"] div[role="radiogroup"] {{
  gap: 1px !important; display: inline-flex !important; background: {BORDE};
  border: 1px solid {BORDE}; border-radius: 9px; overflow: hidden;
  flex-wrap: wrap !important; max-width: 100%; align-items: stretch !important;
}}
/* ⚠️ v551 · Reescrito para Streamlit 1.64. El radio pasó a react-aria y su DOM es
   `radiogroup > div > label[data-testid=stRadioOption] > span(input oculto) + div(bolita
   16×16 + texto)`: cada opción va en su PROPIO div y el `label` ya no es hijo directo del
   grupo, así que todas las reglas `> label` de v292 dejaron de aplicarse — salían las
   bolitas y ningún resaltado (visto en el Panel y en las pestañas de la obra). Ahora se
   ancla en `data-testid` y en `data-selected`, que marca la elegida sin necesitar
   `:has()`. Probado antes en producción con un estilo temporal. */
[class*="st-key-cpxseg_"] div[role="radiogroup"] > div {{
  margin: 0 !important; flex: 1 1 auto; display: flex !important; background: #fff;
}}
[class*="st-key-cpxseg_"] [data-testid="stRadioOption"] {{
  margin: 0 !important; padding: 6px 14px !important; border-radius: 0 !important;
  flex: 1 1 auto; display: flex !important; align-items: center;
}}
[class*="st-key-cpxseg_"] [data-testid="stRadioOption"] > div {{ flex: 1 1 auto; }}
[class*="st-key-cpxseg_"] div[role="radiogroup"][aria-orientation="horizontal"] [data-testid="stRadioOption"] > div {{
  justify-content: center;
}}
/* v760 · en el teléfono, 8 px a cada lado (las cinco pestañas de la obra caben: 328 px de 353) y 44 de alto, el de
   los botones del móvil (app.py): con guantes, 35 px se quedaban cortos. */
@media (max-width: 640px) {{
  [class*="st-key-cpxseg_"] [data-testid="stRadioOption"] {{ padding: 6px 8px !important; min-height: 44px; }}
}}
[class*="st-key-cpxseg_"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{
  display: none !important;
}}
[class*="st-key-cpxseg_"] [data-testid="stRadioOption"]:hover {{ background: {FONDO_SUAVE}; }}
[class*="st-key-cpxseg_"] [data-testid="stRadioOption"][data-selected="true"] {{
  background: #e8eef6 !important;
}}
[class*="st-key-cpxseg_"] [data-testid="stRadioOption"][data-selected="true"] p {{
  color: {AZUL_OSC} !important; font-weight: 700 !important;
}}

/* v695 · D3 del ciclo 6 (decisión del usuario): los avisos de `flash` FLOTAN arriba a la derecha y se
   desvanecen. Ocupaban sitio arriba de la página y, al irse en la pasada siguiente, TODO subía ~55 px: un
   toque en «Read it again» cayó en «Confirm» y acreditó (medido en producción). Sin `pointer-events`, nunca
   tapan un toque. El envoltorio, fuera del flujo: así no deja hueco ni separación. */
[data-testid="stLayoutWrapper"]:has(> .st-key-cpx_flash) {{
  position: absolute !important; height: 0 !important; margin: 0 !important; padding: 0 !important;
}}
.st-key-cpx_flash {{
  position: fixed !important; top: 58px; right: 16px; left: auto !important;
  /* v697 · a 800 px con el menú abierto, 560 px empezaban DEBAJO del menú (`z-index` 999991) y se leía «ask
     added.»: más estrecho y por ENCIMA del menú (medido en producción) */
  width: min(480px, calc(100vw - 32px)) !important; z-index: 1000000;
  pointer-events: none; background: #fff; border-radius: 10px;
  box-shadow: 0 6px 22px rgba(0, 0, 0, .18);
  animation: cpxFlashFuera 9s ease forwards;
}}
.st-key-cpx_flash [data-testid="stAlert"] {{ margin: 0 !important; }}
@keyframes cpxFlashFuera {{ 0%, 82% {{ opacity: 1; }} 100% {{ opacity: 0; visibility: hidden; }} }}
/* v734 · `flash` emite el bloque SIEMPRE (si solo existía con aviso, movía una posición todo lo de detrás y la página
   saltaba al actuar): vacío, no se ve. Y como Streamlit reusa sus nodos, cada aviso nuevo va en la ranura `_a` o `_b`
   (alternas) y la animación cambia de NOMBRE con ella: así vuelve a empezar (con el mismo nodo, el segundo aviso salía
   ya desvanecido). */
.st-key-cpx_flash:not(:has([data-testid="stAlert"])) {{ display: none !important; }}
.st-key-cpx_flash:has(.st-key-cpx_flash_b) {{ animation-name: cpxFlashFueraB; }}
@keyframes cpxFlashFueraB {{ 0%, 82% {{ opacity: 1; }} 100% {{ opacity: 0; visibility: hidden; }} }}
/* ⚠️ v696 · Con «reducir movimiento», la regla de arriba deja TODA animación en .001 ms y, con `forwards`, el aviso
   pasaba al instante a su estado final: invisible (medido en producción: «Task added.» con opacidad 0 desde el
   primer momento). Sin animación, se queda visible hasta la pasada siguiente, flotando, sin mover nada. */
/* ⚠️ v698 · …pero sin animación se quedaba ENCIMA del contenido hasta la pasada siguiente (en el campo tapaba media
   advertencia del parte): con «reducir movimiento», desaparece DE GOLPE a los 9 s (`steps`, sin fundido). La
   duración con `!important` y esta especificidad gana a la global de .001 ms. */
@media (prefers-reduced-motion: reduce) {{
  .st-key-cpx_flash {{ animation: cpxFlashFuera 9s steps(1, end) forwards !important;
                      animation-duration: 9s !important; }}
  .st-key-cpx_flash:has(.st-key-cpx_flash_b) {{ animation-name: cpxFlashFueraB !important; }}
}}

.cpx-sec {{
  display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 9px;
  margin: 14px 0 6px; padding-bottom: 5px; border-bottom: 1px solid {BORDE};
}}
.cpx-sec .t {{ font-size:16px; font-weight: 700; color: {AZUL_OSC}; white-space: nowrap; }}
.cpx-sec .s {{ font-size:13px; color: {GRIS_TXT}; }}
</style>
"""


def inject():
    """Inyecta el CSS del sistema de diseño.

    ⚠️ SE EMITE EN CADA RUN, a propósito. Streamlit **reconstruye el DOM en cada
    rerun**: un elemento que no se vuelve a emitir DESAPARECE. La v283 lo guardaba
    con un flag en `session_state` ("idempotente por sesión") y el resultado fue que
    el estilo solo existía en el primer run — las tarjetas KPI salían como texto
    plano en cuanto había cualquier interacción. Evidencia: el CSS de densidad del
    tablero (emitido sin guarda) sí se aplicaba. **No volver a poner una guarda aquí.**
    """
    st.markdown(_CSS, unsafe_allow_html=True)


# ⚠️ v600 · El MARCADOR de fantasmas (ver la regla `data-copex-fantasma` del CSS). Corre en la
# página de la app: al pasar a «notRunning», todo lo que siga en `data-stale="true"` es un
# fantasma (Streamlit 1.64 no marca nada vivo como «stale» con la pasada parada) y se le pone
# la marca, a él y a los bloques suyos que no tengan nada vivo. Sube desde cada fantasma en vez
# de recorrer todos los bloques de la página en cada pasada.
# Se instala UNA vez en el contexto de la página (un <script> en su <head>), para no depender
# de que el recuadro que lo trae siga montado; si la página no lo admitiera, corre desde aquí.
_MARCADOR = r"""(function(){
if(window.__copexFantasmas)return;window.__copexFantasmas=true;
function marcar(){var a=document.querySelector('[data-testid="stApp"]');
 if(!a||a.getAttribute('data-test-script-state')!=='notRunning')return;
 var n=document.querySelectorAll('[data-stale="true"]');
 for(var i=0;i<n.length;i++){n[i].setAttribute('data-copex-fantasma','1');
  var w=n[i].parentElement&&n[i].parentElement.closest('[data-testid="stLayoutWrapper"]');
  while(w&&!w.querySelector('[data-stale="false"]')){w.setAttribute('data-copex-fantasma','1');
   w=w.parentElement&&w.parentElement.closest('[data-testid="stLayoutWrapper"]');}}}
var o=new MutationObserver(marcar);
function eng(){var a=document.querySelector('[data-testid="stApp"]');
 if(!a){setTimeout(eng,300);return;}
 o.observe(a,{attributes:true,attributeFilter:['data-test-script-state']});marcar();}
eng();})();"""


def script_fantasmas() -> str:
    """El `<script>` que instala el marcador en la página (va en el recuadro de la PWA)."""
    import json
    return ("<script>(function(){try{var P=window.parent,D=P.document;if(P.__copexFantasmas)return;"
            "var c=" + json.dumps(_MARCADOR) + ";"
            "try{var s=D.createElement('script');s.textContent=c;D.head.appendChild(s);}catch(e){}"
            "if(!P.__copexFantasmas){try{P.eval(c);}catch(e){(new Function('window','document',c))(P,D);}}"
            "}catch(e){}})();</script>")


def _esc(s) -> str:
    """Escapa texto para meterlo en HTML.

    ⚠️ v312: además DESHACE el escape de markdown `\\$`. `dinero()` devuelve `\\$1.234`
    porque en markdown dos `$` sueltos se interpretan como LaTeX — pero en HTML la
    barra no es un escape, es un carácter, y salía en pantalla: la tarjeta de Gastos
    mostraba literalmente `\\$3,145`. Como TODAS las piezas HTML del kit pasan por aquí
    (`kpi_row`, `_kpi_card`, `chip`…), esto lo arregla en el único sitio donde importa
    y hace imposible volver a cometer el error pasando el importe equivocado.
    """
    return (str(s).replace("\\$", "$")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def dinero(valor, dec: int = 2, simbolo: str = "$") -> str:
    """Importe formateado y **seguro para `st.markdown` / `st.metric`** (v309).

    ⚠️ Streamlit trata lo que hay entre dos `$` de una misma cadena como **LaTeX**.
    Medido en vivo con las cadenas reales de la app:
      - `"Subtotal **$3,145.20** · Impuesto **$314.52**"` → se renderiza como una
        FÓRMULA ilegible (el DOM trae KaTeX de verdad).
      - `"**$0.00** · pagado $1,287"` → los `$` **desaparecen** y los `**` salen
        literales, que es lo que se veía en el P&L.
      - `st.metric("Cobrado", "$3,145 de $3,145")` → muestra `3,145 de 3,145`,
        sin símbolo de moneda.
    Con `\\$` los cuatro casos salen bien, y **con una sola cifra el escape es
    inofensivo** (verificado), así que se escapa SIEMPRE en vez de contar dólares.

    Por eso el formato de importes vive en UN sitio: cada vez que alguien escriba
    `f"${x:,.2f}"` a mano el fallo vuelve, y vuelve en las pantallas de dinero.
    """
    return _importe(valor, dec, simbolo, True)


def _importe(valor, dec: int, simbolo: str, escapar: bool) -> str:
    """⚠️ v566 · el SIGNO va delante del símbolo: «-$128», no «$-128» (visto en el Resumen
    de Finanzas: «Profit $-128»). Un importe que redondea a cero no lleva signo (-0,004 →
    «$0.00», no «-$0.00»). El guion es el ASCII: se copia y pega bien y existe en todas
    las fuentes."""
    try:
        v = float(valor or 0)
    except (TypeError, ValueError):
        v = 0.0
    _cifra = f"{abs(v):,.{dec}f}"
    _neg = v < 0 and _cifra.strip("0.,") != ""
    return ("-" if _neg else "") + ("\\" if escapar else "") + simbolo + _cifra


def dinero_html(valor, dec: int = 2, simbolo: str = "$") -> str:
    """El mismo importe que `dinero`, SIN el escape: para meterlo DENTRO de HTML (v558).

    ⚠️ Dentro de un bloque HTML de `st.markdown(..., unsafe_allow_html=True)` el markdown
    no procesa los escapes, así que el `\\$` de `dinero` salía con la barra a la vista
    (visto en producción en las tarjetas de la cartera: «🧾 \\$133»). Ahí tampoco hace
    falta: el bloque HTML va crudo y no abre LaTeX. Fuera de HTML, `dinero`.
    """
    # v566 · ya no es `dinero(...)[1:]`: con el signo delante, quitar el primer carácter
    # quitaba el «-» y dejaba la barra.
    return _importe(valor, dec, simbolo, False)


def dec_justos(valor) -> int:
    """0 si el importe es entero al céntimo, 2 si no (v743)."""
    try:
        v = round(float(valor or 0), 2)
    except (TypeError, ValueError):
        return 0
    return 0 if abs(v - round(v)) < 0.005 else 2


def dinero_justo(valor, html: bool = False, simbolo: str = "$") -> str:
    """El importe con céntimos SOLO cuando los tiene: «$138», «$137.50» (v743, A9 de la validación del 13/12).

    Para lo que PROMETE una cifra (un botón «Invoice $138», el precio de un trabajo, lo que queda por facturar): con
    `dinero(x, 0)` el botón decía $138 y la factura salía de $137.50 (la familia de K08, v730). Un resumen que
    redondea a propósito (las cifras de la cartera, el P&L) sigue con `dinero(x, 0)`. `html=True` = `dinero_html`."""
    return _importe(valor, dec_justos(valor), simbolo, not html)


def dos_por_fila(clave: str) -> str:
    """<style> para que las columnas del contenedor con clave `clave` vayan 2 POR FILA
    cuando ese contenedor mide ≤700 px (`@container`). v576: sin esto, a ≤640 px Streamlit
    apila las columnas y cada tarjeta ocupa el ancho entero (las 4 cifras de Contacts, 400
    px de alto a 640). Es la regla medida en Gastos (v568) e Invoices (v569), ya en un sitio."""
    _c = f".st-key-{clave}"
    return (f"<style>{_c}{{container-type:inline-size}}"
            f"@container (max-width:700px){{{_c} [data-testid='stHorizontalBlock']"
            f"{{flex-wrap:wrap!important}}{_c} [data-testid='stHorizontalBlock']"
            ">[data-testid='stColumn']{flex:0 1 calc(50% - 0.5rem)!important;"
            "min-width:calc(50% - 0.5rem)!important;width:calc(50% - 0.5rem)!important}}</style>")


def por_fila(clave: str, n: int) -> str:
    """<style> para UNA fila de `st.columns` dentro del contenedor `clave`: `n` por fila,
    partiendo a la siguiente sin huecos (y sin estirar la última), y 2 por fila bajo 700 px
    (`dos_por_fila`). v577: con filas FIJAS de 3, a ≤700 px cada fila se partía por su
    cuenta (2 + 1, 2 + 1) y cinco cifras salían 2 / 1 / 2 con un hueco (visto en Horas
    con la pantalla a 1024 px). ⚠️ La regla de 700 va DETRÁS: misma especificidad, gana."""
    _c = f".st-key-{clave}"
    _w = f"calc({100 / n:.4f}% - {(n - 1) / n:.4f}rem)"
    return (f"<style>{_c} [data-testid='stHorizontalBlock']{{flex-wrap:wrap!important}}"
            f"{_c} [data-testid='stHorizontalBlock']>[data-testid='stColumn']"
            f"{{flex:0 1 {_w}!important;min-width:{_w}!important;width:{_w}!important}}</style>"
            + dos_por_fila(clave))


def ancho_cifras(valores) -> int:
    """La BASE (px, el `--cpx-min` de `.cpx-kpis`) para que la cifra MÁS LARGA de una fila de `kpi_row` quepa en UNA
    línea a 26 px (v731). Con céntimos (v730, los totales de Quotes) la rejilla daba tarjetas de 152 px (122 para la
    cifra) y «$81,061.20» —125 px— salía partida, «$81,061.2 / 0» (medido en producción a 700 px; a 375, igual desde
    $100,000.00). Medido con la letra real: 12,4-12,6 px por carácter en «$0-9,.» → 13 + relleno y borde (30) + 4.
    Nunca por debajo de los 150 de siempre. Cuenta lo que SE VE: el `\\$` de `dinero` sale como «$» (`_esc`)."""
    n = max((len(str(v).replace("\\$", "$")) for v in valores), default=0)
    return max(150, 13 * n + 34)


def kpi_row(items, minimo=None):
    """Fila de tarjetas KPI. `items` = [(label, valor)] o [(label, valor, sub)] o
    [(label, valor, sub, color_acento)]. Una sola fila responsive.
    `minimo` (px, v731): la base de cada tarjeta cuando una cifra larga no cabría en los 150 de siempre
    (`ancho_cifras`); la rejilla pone entonces menos por fila en vez de partir la cifra."""
    if not items:
        return
    out = []
    for it in items:
        lbl, val = it[0], it[1]
        sub = it[2] if len(it) > 2 else ""
        acc = it[3] if len(it) > 3 else AZUL
        out.append(
            f'<div class="cpx-kpi" style="--cpx-accent:{acc}">'
            f'<div class="lbl">{_esc(lbl)}</div>'
            f'<div class="val">{_esc(val)}</div>'
            + (f'<div class="sub">{_esc(sub)}</div>' if sub else "")
            + "</div>")
    _st = f' style="--cpx-min:{int(minimo)}px"' if minimo else ""
    st.markdown(f'<div class="cpx-kpis"{_st}>' + "".join(out) + "</div>",
                unsafe_allow_html=True)


def chip(texto, color=AZUL) -> str:
    """Chip/píldora coloreada (devuelve HTML para componer en un markdown)."""
    return (f'<span class="cpx-chip" style="background:{color}1a;color:{color};">'
            f'{_esc(texto)}</span>')


def section(titulo, sub=""):
    """Cabecera de sección con línea — separa bloques sin gritar."""
    st.markdown(
        f'<div class="cpx-sec"><span class="t">{_esc(titulo)}</span>'
        + (f'<span class="s">{_esc(sub)}</span>' if sub else "")
        + "</div>", unsafe_allow_html=True)


def icono(nombre, color="", size="20px") -> str:
    """Icono Material DENTRO de HTML (v714). `:material/x:` solo se pinta en markdown, botones y etiquetas: dentro de
    un `<div>` sale como texto. Aquí va la fuente que Streamlit ya carga (Material Symbols Rounded). El mismo que
    `projects_ui._MI`, que es anterior. ⚠️ El nombre tiene que EXISTIR (`streamlit.material_icon_names`)."""
    _c = f"color:{color};" if color else ""
    return (f"<span style=\"font-family:'Material Symbols Rounded';font-size:{size};vertical-align:-4px;{_c}\">"
            f"{_esc(nombre)}</span>")
