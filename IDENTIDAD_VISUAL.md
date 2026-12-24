# COPEX — Manual de identidad visual

Las reglas de imagen de la app: colores, letra, iconos, forma, componentes y textos. Se escribió el 30/11/2026 (v714)
a partir de lo que el código usa DE VERDAD (`survey_app/core/theme.py`, `.streamlit/config.toml`, las pantallas), no
de una idea: si algo de aquí no coincide con la app, manda la app y se corrige el manual (o se arregla la app y se
dice aquí).

**Cómo se mantiene.** Un token nuevo o cambiado en `theme.py` → se cambia aquí en el mismo commit.
`guardianes/verif_identidad.py` (en la suite) compara este manual con el código: los tokens de color, la escala de
letra, la paleta, el tema, los tintes de estado y el degradado de la marca. Si alguien cambia uno sin el otro, la suite
se pone en rojo.

Regla de fondo: la app **se vende**, y lo que vende es la **coherencia** (misma tarjeta, mismo chip, mismos colores en
todas las pantallas). Una pantalla nueva usa las piezas de aquí; si falta una, se añade a `theme.py` y a este manual.

---

## 1. La marca

- **Nombre:** COPEX. Debajo, siempre **«Lift installation management»** (inglés de Australia: *lift*, nunca *elevator*).
- **Bloque de marca:** el degradado de la marca con «COPEX» en blanco, peso 900 y `letter-spacing: .18em`, con la
  letra de la app, y el subtítulo en `SOBRE_MARCA`. Aparece en el menú lateral y en el login (los dos con los tokens
  desde v715), en la cabecera de los correos y (en marino) en las cabeceras de los PDF.
- **Degradado de la marca:** `DEGRADADO_MARCA` = `linear-gradient(135deg,#1a3a5c,#2e6da4)` (de `MARINO` a `AZUL`).
- **Sobre el degradado** el texto va en blanco (`#ffffff`) o en `SOBRE_MARCA` (`#e2ecf9`, 4.58:1 contra el extremo
  claro). Ningún otro color de texto encima.
- **Login (v714):** en el ordenador, la marca con lo que hace la app (Projects, Crew, Costs, Technical tools) | la
  tarjeta para entrar; en el móvil, la marca en una banda y el formulario justo debajo.
- **Icono de la app** (v715): el degradado de la marca, «COPEX» en blanco con la letra de la app en su peso Black y
  «LIFT» en `SOBRE_MARCA`, todo dentro del 66 % central (Android y la web instalable recortan el borde). Lo DIBUJA
  `survey_app/core/iconos.py`, no se edita a mano: `python -m core.iconos` (desde `survey_app`) escribe
  `static/icon-192.png` e `icon-512.png` (web instalable, pestaña del navegador y portada del informe del cliente) y los
  `assets/` de la app Android (`C:\Users\diego\copex_mobile`; luego `npx capacitor-assets generate --android` y
  `gradlew assembleDebug`). La pantalla de arranque de Android: «COPEX» y «Lift installation management» sobre el
  degradado. La web instalable se llama «COPEX — Lift installation management»; `theme-color` = `MARINO`.

## 2. Color

### 2.1 Tokens (`core/theme.py`)

| Token | Valor | Para qué |
|---|---|---|
| `AZUL` | `#2e6da4` | Marca y acción: botón principal, enlaces, acento por defecto, hover (la letra del botón principal sigue BLANCA, v783). Es el `primaryColor` del tema. |
| `AZUL_OSC` | `#1e4e79` | Activo y titulares: valor de `st.metric`, títulos de sección, insignia de cuadrilla en el mapa. |
| `MARINO` | `#1a3a5c` | El oscuro de la marca: degradado, cabeceras de PDF, títulos de los planos. Antes de v714 estaba escrito a mano 65 veces. |
| `SOBRE_MARCA` | `#e2ecf9` | Texto secundario sobre el degradado. |
| `ROJO` | `#c0392b` | Retraso, alarma, vencido, fuera de límite. |
| `VERDE` | `#1e8449` | Correcto, a tiempo, adelanto, hecho. |
| `AMBAR` | `#e67e22` | Al límite, por vencer. **Solo como acento** (borde, icono): como texto da 2.85:1. |
| `AMBAR_TXT` | `#8a5600` | El ámbar cuando es TEXTO (5.65:1 sobre `#fff4e0`). `theme.texto_seguro(color)` hace el cambio. |
| `TXT` | `#1f2937` | Texto principal. Es el `textColor` del tema. |
| `GRIS_TXT` | `#5b6472` | Texto secundario (5.98:1 sobre blanco). |
| `GRIS_SUAVE` | `#667080` | Texto terciario y estados en reposo: porcentajes, pies, indicador a cero (≥ 4.5:1 en los tres fondos). |
| `PISTA` | `#eef1f5` | Pista de las barras de avance y separadores de fila. |
| `BORDE` | `#e3e8ef` | Borde de tarjetas, cajas y botones. |
| `FONDO_SUAVE` | `#f4f7fb` | Fondo suave: el `secondaryBackgroundColor` del tema y el hover de las filas. |

### 2.2 El tema oficial (`.streamlit/config.toml [theme]`)

| Clave | Valor |
|---|---|
| `primaryColor` | `#2e6da4` |
| `backgroundColor` | `#ffffff` |
| `secondaryBackgroundColor` | `#f4f7fb` |
| `textColor` | `#1f2937` |
| `font` | `sans serif` |

### 2.3 Tintes de estado (fondo + texto, siempre en pareja)

Para píldoras, indicadores y botones con estado. Viven en `core/operaciones_ui.py` (`ROJO_BG`/`ROJO_TX`…).

| Estado | Fondo | Texto | Cuándo |
|---|---|---|---|
| Rojo | `#fdecec` | `#c0392b` | Urgente: retraso, alarma, vencido, «should have started». |
| Ámbar | `#fff4e0` | `#8a5600` | Atención: por vencer, por revisar, por aprobar. |
| Verde | `#e8f5ee` | `#1e8449` | A tiempo, adelantada, hecho. |
| Gris | `#f4f6f9` | `#667080` | En reposo: un indicador a cero. |

### 2.4 Paleta categórica (`theme.PALETA`)

Para series y categorías (tortas, rubros), en este orden; arranca en el azul de la marca. No se definen paletas por
pantalla.

`#2e6da4` · `#BA7517` · `#1e8449` · `#8e44ad` · `#c0392b` · `#16a085` · `#e67e22` · `#2980b9` · `#d4537e` · `#7f8c8d` ·
`#f1c40f` · `#34495e`

Los trabajos del tablero (roster) tienen su propia paleta con nombre (`roster.PALETA`: Magenta, Orange…): es el
color de CADA trabajo, y el Home lo respeta (el borde de la obra en «Today's crew»).

### 2.5 Reglas de color

- **El color dice algo**: rojo = hay que actuar ya, ámbar = pronto, verde = bien, azul = marca o acción, gris = nada.
  Nunca rojo «para que se vea».
- **Nunca solo color**: el estado va también en palabras («18d behind», «no Pre-Start yet»).
- **Contraste**: todo texto ≥ 4.5:1 (WCAG AA). La app se abre en obra, al sol (v326). Medido, no estimado.
- **Acento ≠ texto**: un color vivo vale para un borde de 3 px; como texto se oscurece (`texto_seguro`).

## 3. Letra

### 3.1 Familias

- **Interfaz:** la `sans serif` del tema de Streamlit (Source Sans). No se carga ninguna otra.
- **Iconos:** Material Symbols Rounded (la que ya carga Streamlit).
- **PDF:** Helvetica y Helvetica-Bold (reportlab).
- **Correos:** `'Segoe UI', Arial, sans-serif`.

### 3.2 Escala (`theme.ESCALA_FS`, v333): nueve tamaños, ninguno más

| Token | px | Para qué |
|---|---|---|
| `FS_XS` | 11 | Micro: chips, pies de tarjeta, rótulos de grupo en MAYÚSCULAS. |
| `FS_SM` | 12 | Secundario denso (el más usado): notas, píldoras, ayudas. |
| `FS_MD` | 13 | Cuerpo compacto: filas de tablas y listas. |
| `FS_BASE` | 14 | Cuerpo. |
| `FS_LG` | 16 | Destacado; título de sección del kit. |
| `FS_XL` | 18 | Título de caja (Home). |
| `FS_H3` | 21 | Título de pantalla o tarjeta; cifra mediana. |
| `FS_H2` | 26 | Cifra grande (KPI). |
| `FS_H1` | 34 | Cifra hero (cronómetro) y logotipo COPEX. |

`verif_v333` pone la suite en rojo si aparece un `font-size` fuera de esta escala. Los `font-size="7.5"` de los planos
SVG van aparte (escala de dibujo técnico, para el PDF).

### 3.3 Pesos

- 500: pies de tarjeta.
- 600: botones, etiquetas, cabecera de un desplegable.
- 700: cifras, títulos de tarjeta, cabeceras de columna.
- 800: título de caja, cifra grande.
- 900: solo el logotipo «COPEX».
- **Rótulo de grupo** («TODAY · 7», «FREE TODAY · 6»): 11 px, peso 700, MAYÚSCULAS, `letter-spacing: .05em`, `GRIS_TXT`.

## 4. Iconos

- **Material Symbols Rounded, monocromos.** En markdown, botones, etiquetas, desplegables y métricas:
  `:material/nombre:`, **con un espacio detrás** (pegado a una letra o a `{` sale literal, v252).
- **Dentro de HTML** (`st.html`, `<div>`): `theme.icono(nombre, color, size)`; `projects_ui._MI` es el mismo, anterior.
- **Nunca** en celdas de `st.dataframe`, PDF ni correos: ahí, texto o emoji.
- **El nombre tiene que existir** (`streamlit.material_icon_names.ALL_MATERIAL_ICONS`): uno inexistente sale como
  cuadritos (v288).
- **Emoji** solo en los IDs internos de navegación (`"📊 Proyectos"`: se comparan por igualdad). Lo que se lee, con
  Material.

## 5. Forma

- **Radio:** 999 px chip; 14 px tarjeta del login y píldora de persona; 12 px tarjeta KPI, `st.metric` y contenedor con
  borde; 10 px caja del Home, desplegable y tabla; 9 px botón; 8 px píldora del resumen y botón-verbo.
- **Borde:** 1 px `BORDE`. **Acento lateral:** 3 px en la tarjeta KPI (color del estado); 4 px en la obra de
  «Today's crew» (el color de su trabajo en el tablero) y en la caja del reloj de Timeclock (gris sin fichar, `AZUL`
  con la jornada abierta, `VERDE` en una obra).
- **Sombra:** en reposo `0 1px 2px rgba(16,24,40,.04)`; al pasar por encima, `0 2px 8px rgba(46,109,164,.13)` en la
  tarjeta KPI y `0 2px 8px -2px rgba(46,109,164,.28)` en el botón.
- **Densidad:** el contenido va a 2 rem de los lados y hasta 1400 px de ancho (el login, 1000); 0.6 rem entre bloques.
  La app maneja mucha información: menos aire es más profesional.
- **Movimiento:** el botón responde al pulsar (v326) y la cifra entra al recalcularse (v336); con «reducir movimiento»
  no hay animaciones.

## 6. Piezas (usar estas; no inventar otra)

| Pieza | Dónde | Para qué |
|---|---|---|
| `theme.kpi_row(items)` | kit | Fila de tarjetas KPI (etiqueta, valor, pie, acento). Con cifras largas (céntimos), `minimo=theme.ancho_cifras(valores)`: menos tarjetas por fila, nunca una cifra partida en dos líneas (v731). |
| Botón `cpxkpi_*` | kit (CSS) | Tarjeta KPI que se pulsa: `etiqueta\n\nvalor\n\npie`, tres líneas (una de dos pinta la cifra como pie, trampa 49). |
| `theme.chip(texto, color)` | kit | Píldora de estado dentro de HTML. |
| `theme.section(título, sub)` | kit | Cabecera de sección con línea. |
| Radio `cpxseg_*` | kit (CSS) + `core/segmentado.py` | Control segmentado (una opción entre pocas). La raya entre opciones es un hueco de 1 px del color del borde; en el teléfono, 44 px de alto y 8 a cada lado. Si no cabe en una línea, filas REPARTIDAS e iguales (6 → 3 + 3, 7 → 4 + 3) por el ancho de SU hueco, también con el menú abierto (v760). Nunca dentro de un `st.container(horizontal=True)`. |
| `theme.dinero` / `dinero_html` | kit | Importes («-$128»; escapa el `$` para que dos no sean LaTeX). |
| `theme.dinero_justo` | kit | Lo que PROMETE una cifra (un botón «Invoice $137.50», un precio, lo que queda por facturar): céntimos solo cuando los hay («$138», «$137.50»). `dinero(x, 0)` es para un resumen que redondea a propósito (v743). |
| `theme.icono` | kit | Icono dentro de HTML. |
| `theme.dos_por_fila` / `por_fila` | kit | Columnas que se reparten por el ancho de su caja. |
| Caja blanca + título con nota | Home (`operaciones_ui`) | Fondo blanco, borde, radio 10, título de 18 px y la nota a la derecha en 12 px. |
| Fila que se pulsa | Home | La frase (y debajo el detalle) es un botón; el verbo, a la derecha («Open», «Chase»…). |
| Cabecera del Home | Home | El NOMBRE DEL CLIENTE (21 px, 800, `MARINO`, con el icono `business`) y la fecha debajo, en la misma fila que las cifras (v716). |
| Cifras sin caja | Home | Valor de 26 px y etiqueta de 13 px, separadas por una línea fina. |
| Caja desplegable | Home | Lo largo que no hace falta siempre («Today's crew»): cerrada, su línea dice lo esencial y lo que hay que mirar; con clave `exp_…`. |
| Caja del reloj | Timeclock (`timeclock_ui._reloj`, v717) | El estado en un rótulo de grupo con su color, la obra a 18 px, el cronómetro a 34 px (la letra de la app, cifras de ancho fijo) y lo que se hace ahora, a 44 px de alto. |
| «Before you leave this site» | Timeclock (v717) | Fondo `FONDO_SUAVE`: cada documento que falta con su icono (`AMBAR`) y su botón-verbo («Do it», «Sign»), y debajo el candado en `AMBAR_TXT`. Todo hecho: una línea verde. |
| Tarjeta de lista + Call · Email · Map | Contacts (`clientes_ui`, v745) | Una lista que se usa desde el móvil: cuando su CAJA mide ≤ 640 px (`@container`, nunca la pantalla), tarjetas en lugar de la tabla — el nombre (botón terciario, 16 px, 700, ≥ 36 px de alto) abre la ficha; debajo, la persona, una línea de chips y cifras en gris, y las acciones; 15 y «Show all (n)». Call · Email · Map (`clientes_ui.acciones_html`): píldoras de 40 px de alto, la primera en `AZUL` lleno; cada una solo si hay dato, y el texto es la PALABRA (un email como texto de un `<a>` deja un enlace vacío, v603). Las mismas, bajo el nombre de la ficha. |
| Bloque de marca | menú lateral, login | Ver § 1. |
| `ausencias_equipo_ui.grafica` | Planning → Absences | Calendario del equipo (v785): personas × días, 26 px por persona, la gente disponible en la primera fila (en rojo si baja del 70 %). El fondo es de la empresa (fin de semana gris, festivo azul claro, cierre lila); las barras, de cada uno: vacaciones `AZUL`, baja `ROJO`, día libre gris, día de la empresa morado, sin aprobar `AMBAR`. Se toca una barra y su ficha sale debajo; las demás se apagan. En el móvil, 2 semanas de entrada; con menos de 17 px por día (v786), la fecha solo en los lunes y la gente disponible una vez por semana (la del día con menos). |
| Celda del tablero | Planning → Panel (`roster_ui._vista_celda`, v787) | Quien no viene no es un hueco: «off» en gris (festivo o cierre, con su nombre bajo la fecha), «Leave» en rojo (vacaciones, baja) y «Requested» en `AMBAR_TXT` sin fondo (lo pedido, sin decidir). «＋» es solo para quien está libre. En la vista Día lo mismo, con el motivo escrito: «away · Annual leave · …», «free · has asked for …». |
| Línea que se abre | Absences → «Company days» (`cpd_line_*`, v786) | La línea ENTERA es el botón: el de la flecha se agranda con un `::after` y no encoge al pulsar (`button:active{transform:none}`). |

## 7. Texto y formato

- **Idioma base: inglés** (`t()`), de Australia: *lift*, *quote*, *Pre-Start*. El español es opcional y nunca cambia un
  dato guardado.
- **Fechas:** DD/MM/YYYY (`num.dmy`); corta, DD/MM. **Horas:** 24 h, HH:MM. Nunca ISO en pantalla.
- **Horas trabajadas, como el reloj** (decisión del usuario, v717): «7 h 40», «7 h», «25 min» (`timeclock.hm`), en
  Timeclock y en sus avisos. La nómina, las horas de Finance y Xero siguen con decimales.
- **Días:** enteros y con el sentido dicho: «18d behind», «2d ahead», «on time».
- **Personas por su NOMBRE**, nunca por el login. **Obras** con su nombre; en mapas y píldoras, el corto
  («Bondi Junction L2», `operaciones_ui.corto`).
- **Plurales** bien dichos («1 job», «3 jobs»); «pending» no lleva plural.
- **Botones con verbo** («Open», «Assign», «Approve»), no «OK».

## 8. Composición (las reglas acordadas)

- **Elementos activos:** cifra, indicador, pin o fila llevan a donde se resuelve.
- **Llenar, no encoger:** una caja vacía se llena con un dato que ya se calcula; encogerla solo la hace pequeña.
- **Doble columna cuando se pueda**, mezclada con simple. Tablas, mapas, diagramas y el tablero a ancho completo,
  salvo el Home (tabla y mapa con una caja al lado, decidido el 30/11/2026).
- **Por el ancho de la CAJA, no de la ventana** (`@container`): el menú abierto o cerrado cambia 300 px. En el móvil,
  las cifras de 3 en 3 y el dinero de 2 en 2.
- **Medir, no estimar:** el límite de un texto es de ancho, no de caracteres. Se mide en el navegador.
- **Lo que se toca, ≥ 36 px de alto** (v326; 44 es lo ideal para el dedo). El Home lo cumple desde v715
  (`operaciones_ui.ALTO_TOQUE`): medido, lo más bajo de sus 76 botones mide 36. La caja del reloj de Timeclock, 44
  (`timeclock_ui.ALTO_TOQUE`, v717): se usa con el dedo, en la obra.

## 9. Lo que no se hace

- `st.tabs` (mezclaba contenido): la sub-navegación es el menú lateral.
- `<marker>` o `<defs>` en los SVG.
- CSS suelto que no esté acotado a una clave (`st-key-…`) o a una clase propia; lo común va en `theme.py`.
- Comentarios dentro del CSS de una pantalla, o clases con palabras españolas (trampa 61).
- Un tamaño de letra fuera de la escala o un color fuera de este manual.
- `:material/…:` dentro de HTML; dos `$` sin escapar en la misma cadena.
- Encoger una caja para que «quepa» en vez de darle información.

## 10. Pendientes

Ninguno. Los tres que se vieron al escribir el manual (v714) se arreglaron en v715: la cabecera del menú lateral
con la letra de la app y `SOBRE_MARCA` (tenía 'Segoe UI' y `#b0c8e8`, 3.2:1), el icono de la app sin «ELEVATOR»
(ahora lo dibuja `core/iconos.py`) y el Home de v713 con todo lo que se toca a 36 px.
Lo que se vea después va aquí, con su medida y su propuesta.
