# COPEX Elevator Survey Analyzer — Brief de negocio

> Documento para el chat ESTRATÉGICO. El chat TÉCNICO mantiene CLAUDE.md (detalle de implementación).

## Qué es
Plataforma web (Streamlit) para empresas que **instalan elevadores Schindler**. Digitaliza y
automatiza el trabajo de campo y de oficina de un survey de instalación.

## Problema que resuelve
Hoy el survey, el cálculo de posicionamiento, las plomadas, los cortes de riel y los informes se
hacen a mano / en Excel, con errores y tiempo perdido. La app lo automatiza a partir del **PDF del
plano**, y además ordena la **gestión del proyecto** (cronograma, avance, documentos, horas).

## Funciones clave (ya construidas y desplegadas)

> Puesto al día por el chat técnico el **08/09/2026 (v481)**. La lista anterior era de
> v75 y se había quedado corta en más de la mitad. Revisada otra vez el **07/12/2026 (v729)**:
> lo nuevo desde v532 va en «La capa con IA y lo que llega del campo», más abajo.

**Técnico de obra (el diferenciador)**
- **Survey + optimizador**: lee el plano (PDF), calcula límites y la mejor posición del elevador.
- **Cinco herramientas técnicas**: Survey · Plomadas · Corte de rieles · Corte de buffers · Belting,
  todas con diagramas a escala, PDF propio y guardado en el proyecto. El Belting cubre los dos casos de
  Schindler (v738): cabina arriba (DSTS) y contrapeso arriba (DTFFLCWS, con la tabla de elongación de los STM
  por recorrido), y el asistente también lo calcula. Los Buffers (v752) cubren la cabina y el contrapeso, y el
  buffer hidráulico, que nunca se corta: dicen los suplementos a quitar o a poner.
  Desde v762 cada cota sale con los decimales que tiene (435.5 no se redondea a 436 ni en pantalla ni en el
  PDF), un valor que no es un número no llega a un PDF ni se guarda, y las plomadas dicen hacia qué lado mover
  el conjunto por el signo del cálculo y «DOES NOT FIT — DO NOT SET OUT» cuando el hueco no da.
  Desde v775 el Survey no calcula si falta una medida (dice cuál), y desde v776 cada cota de las herramientas dice de
  qué plano salió, avisa si el plano de la obra cambió, y en Rails, caso 2, el número es la LONGITUD que debe quedar
  en el último riel, no lo que se corta (decisión del usuario).
  Desde v763 también los RESULTADOS van a la centésima (un corte de 19.75 ya no sale «19.8»): las tablas
  dicen lo mismo que el PDF y lo guardado, y el Survey y los textos que escribe la app para el cliente igual.
- **El plano se lee UNA vez** al crear la obra y alimenta a las cinco. Desde v751 lo lee en la mitad de
  tiempo (una pasada por página, con el texto idéntico comprobado en 6393 páginas de 451 planos reales) y
  trae también el lado del contrapeso, que pone el lado Omega del Survey y de las plomadas. Desde v753
  nombra los ascensores como el plano («Lift 1B.1», «Lift 1B.2» en un DUPLEX) en plomadas, rieles y belting,
  cada sigla tiene UNA definición (la ayuda de cada campo, el asistente y las abreviaturas de los PDF salen
  del mismo glosario) y el Survey dibuja dónde se miden BSR, FS y la plantilla con los valores de la obra.
  Desde v754, si el riel del plano no está en el catálogo, la oficina escribe su altura para esa obra (el plano
  queda entero) y al propietario le llega el aviso para añadirlo; y quitar el PDF al crear la obra suelta lo leído.
  Desde v761 una revisión del plano con el MISMO nombre se lee de nuevo (se reconoce por su contenido), lo que
  puso el plano anterior y el nuevo no trae se vacía para que se escriba, y lo preparado (el expediente de entrega,
  el lote de etiquetas, el PDF de diagramas) avisa si cambió desde que se preparó en vez de descargarse viejo.
- **Informes con IA**: uno para el cliente (descargable) y uno técnico interno (auto por correo).

**Gestión de la obra**
- Cronograma (Gantt) + curva S real vs planificada + proyección de adelanto/retraso (earned value).
- **Cartera** de proyectos con salud, retraso, alarmas y presupuesto; agrupaciones (un edificio con
  varios elevadores) con fecha de entrega del conjunto. Desde v767 cada elevador pesa al menos 0.1 en su
  agrupación, y guardarla escribe solo lo que se cambió (no pisa lo que otra persona añadió a la vez).
- **Planificación de cuadrilla**: tablero semanal editable en sitio, vista por día con horarios,
  disponibilidad, cobertura, choques de turno y **plan vs real** contra lo fichado.
- **Ruta del día**: las obras en el mapa, ordenadas para ir a terreno, con navegación.
- **Avance por actividades y parte diario** (v512-v525): el técnico marca qué hizo contra un
  catálogo ponderado, o lo cuenta en texto y la app le **propone** qué acreditar; solo cuenta lo que
  él confirma. Desde v767, si guarda el mismo parte otra vez se le pregunta antes, y el asistente no
  lo duplica.
- **Localizaciones internas** (oficina, almacén, taller): se fichan y se les cargan gastos, pero
  **nunca** se facturan — su costo es estructura.
- **Archivos de la obra con revisiones** (v748): un informe, un certificado o una matriz puede tener
  versiones (Rev A, B, C…). La cuadrilla ve solo la vigente; la oficina guarda las anteriores, puede
  volver a una sin borrar nada, y antes de guardar se le dice quién verá la versión nueva. El expediente
  de entrega y los asistentes usan siempre la vigente.

**Seguridad y personal**
- **Pre-Start diario** digitalizado, con **firma dibujada** por asistente, PDF archivado y alarma
  automática si hay *near miss* o un control en NO. Quien llega después también firma.
- **Credenciales/tickets** por persona con vencimiento, documento y avisos automáticos, en dos niveles
  (v756): «Important» (vencida o a ≤ 30 días: también por correo/Telegram) y «Low» (a 2 meses, para planificar).
  Desde v757 la IA lee la foto de la credencial (tipo, número, clase, emisión, caducidad y el nombre impreso, ~1
  céntimo) y rellena el alta o la renovación; la persona lo comprueba y guarda.
- **Ausencias**: el equipo pide vacaciones o día libre y avisa de bajas; al aprobar se escribe solo
  en el planificador y se paga en la nómina.
  Desde v785 la oficina ve un **calendario del equipo** (personas × días, con cuánta gente queda disponible cada día) y
  puede **cerrar la empresa** unos días o dar un día libre a varias personas o a todos, también repetido (un RDO cada dos
  semanas). Antes de confirmar la app dice a quién no le alcanzan las vacaciones, qué obras se mueven y qué asignaciones
  del tablero se liberan. Los **festivos oficiales de NSW** (2026 y 2027) se cargan con un botón; no gastan vacaciones, no
  cuentan como día de obra en los plazos y se pagan solos, salvo a quien esté marcado como *casual*. Los días de vacaciones
  y de baja al año pueden ser distintos para cada persona. ⚠️ Solo NSW, y las reglas de cada award (los 28 días de aviso de
  un cierre) se recuerdan, no se comprueban.
  Desde v787 el tablero y las ausencias dicen siempre lo mismo: unas vacaciones puestas desde el tablero quedan registradas
  como tales, lo que alguien ha pedido se ve antes de asignarle trabajo, y lo que no cuadra sale en una lista para arreglarlo.
- **Fichaje de dos relojes** (jornada + proyecto) con corrección de olvidos revisada por el admin.

**Dinero**
- **Cotizaciones** desde un catálogo propio: se escribe la **ganancia** y el margen sale solo;
  aceptar una cotización **crea la obra** con su presupuesto y su precio pactado.
  Desde v764 no se guarda ni se envía una cotización sin importe, su PDF es solo el de lo guardado (con cambios
  sin guardar pide guardarlos), el impuesto y la nota de un borrador no cambian solos al ir y volver, cambiar la
  cantidad no estropea la ganancia, y «Refresh prices» trae solo importes y horas (y avisa si el catálogo pide
  más horas para lo mismo).
- **El oficio de cada persona** (v757): un servicio de mano de obra del catálogo con su **precio de venta** por
  hora (el costo/hora sigue aparte). Lo usan la cotización (horas × precio de venta), el precio que se propone al
  cerrar un trabajo sin precio (horas de cada uno × su oficio + recibos a costo) y la ganancia por hora de una obra.
- **Facturas** con impuesto, cobros parciales y PDF; **nóminas** con colilla en PDF.
  Desde v765 un cobro de 0, a una factura anulada o a una ya cobrada no se apunta, dos cobros seguidos no se
  pisan, una factura no sale nunca con otro cliente, y el parte de horas y el exporte contable dicen lo que no
  cuadra o no se pudo leer (un parte a medias no se descarga ni va a Xero). Una certificación con el neto en 0
  o menos no se emite, y el PDF de una vieja cuenta lo de su día. Desde v766 la colilla paga las horas
  EXACTAS del fichaje (la misma cifra en la obra, en Horas y en la nómina), una hora fichada tarde en un día
  de vacaciones ya pagado no paga ese día dos veces, y el super y la retención van al % de la colilla
  (un aporte fijo no se recalcula). Desde v768 cada cobro lleva una marca: si la conexión falla y se
  vuelve a pulsar, no se suma dos veces; y dos personas no pueden saldar la misma colilla ni emitir dos
  facturas, cotizaciones o certificaciones con el mismo número.
- **Costos por obra**: compras con recibo, mano de obra, presupuesto, órdenes de compra (dinero
  comprometido) y curva de gasto. Desde v764 una orden recibida por otro importe carga lo RECIBIDO, su gasto
  es siempre el suyo, y antes de crear un pedido igual a uno de hace minutos se pregunta. Desde v766 la
  cifra de cierre sale desde el 10 % de avance en la ficha, la cartera, Expenses y el asistente (antes, solo
  si lo gastado ya pasa del presupuesto, y entonces se dice como exceso), y «% used» es el de las obras con
  presupuesto.
- **P&L del grupo** con comparación contra el periodo anterior, rentabilidad por obra y
  **conciliación de mano de obra** (lo que pagas vs lo que cargas a las obras). Desde v765 las compras van
  sin el GST de sus recibos, como en el exporte contable, y la pantalla lo dice. Desde v766 la conciliación
  cuenta también los bonos y dietas de las colillas (cuadra con el P&L) y Horas avisa del DÍA con horas de
  obra sin jornada, aunque la semana cuadre.
- **Rastro de cambios** de todo lo que mueve dinero: quién tocó el margen, la tarifa o las fechas.

**Otros**
- **Inventario** de activos con etiqueta QR, movimientos, depreciación y alertas.
- **Contactos/CRM** de clientes, enlazado a obras, cotizaciones y facturas. Un cliente archivado se recupera desde el
  alta en vez de crear otro (v782).
- **Biblioteca técnica** de fotos, manuales y fichas, con buscador y taxonomía marca/modelo/sección.
- **Navegación como un navegador** (v755): «←» vuelve a la obra o la ficha que estaba abierta —desde v782, a su
  pestaña y con su filtro— y «→» deshace el «←»; el buscador de arriba encuentra también las tareas (v782); arriba, la ruta («Planning › Workers › Ana Torres») se pulsa para subir un nivel.
- **Asistente IA** por rol, con banco de manuales indexado.
- **Multi-empresa**: cada cliente es un grupo AISLADO, y desde v359 puede tener **su propio libro
  de Google**. La demo ya vive en uno aparte.
- **Interfaz en inglés** (idioma base) y móvil medido a 375 px para la cuenta de campo.

**La capa con IA y lo que llega del campo (v532-v729, 30/09 → 07/12/2026)**
- **El agente del parte diario** (v607-v612, v646, v649; Sonnet 5.5): lee el parte con el plan de la
  obra, lo ya acreditado y el documento del oficio, **pregunta** lo que no está claro, premarca lo
  evidente y deja el resto para el autor. Tiene **memoria** de lo que la oficina le corrige. ⚠️ Sigue
  la regla de siempre: **nada se acredita solo** — confirma el autor, o la oficina a los 2 días.
- **Dos asistentes que consultan y actúan** (v630-v645): el del campo (sus obras, su día, sus
  fotos) y el de la oficina (los datos de la empresa), que **proponen una acción con una tarjeta**
  y solo la hacen al pulsar Confirm.
- **El resumen del día** (v647-v651), en el Home y, a quien lo pida, **cada mañana** por correo o
  Telegram. Y el **Survey explicado en palabras** (v652): la app pone las cifras y el modelo las
  redacta; la oficina revisa el texto del cliente antes del PDF.
- **WhatsApp → COPEX** (v719-v724): lo que la cuadrilla y el constructor escriben en el grupo de la
  obra llega a COPEX —partes, pendientes, planos, preguntas del constructor— como **propuestas que
  una persona confirma**. Se capta en el PC de la oficina; la llave de la sesión nunca sale de ahí.
- **Lista de pendientes de la obra** («To-do», v615, v635, v747), compartida entre campo y oficina; desde
  v747 cada tarea puede decir **para quién y para cuándo** (la oficina o una persona de la cuadrilla, y una
  fecha): las de la oficina salen en el Home para marcarlas, las de cada uno en su obra, y lo vencido en rojo.
- **Daily False Car Checklist** (v636-v638, v717-v718): el formato en papel, digitalizado dentro del
  Pre-Start; lo hace el encargado. Y una regla del usuario: **sin el Pre-Start (y el false car)
  firmados no se ficha la salida** (v717). Desde v767 el Pre-Start ofrece las mismas obras que el fichaje
  (quien ficha en una obra puede hacer su Pre-Start), y toda fecha de la hoja se lee igual en toda la
  app, también la escrita «03/12/2026».
- **Trabajos que no son obra** (JOB-####, v726-v728): entregas, jaulas, andamios, reparaciones —
  con su precio, su coste, su factura y su ganancia, sin el plan de una instalación.
- **El dinero de la obra, más cerrado** (ciclos 1-7, v663-v706): la certificación **es** la factura
  (v702), los cobros van de COPEX a Xero con la factura aprobada (v704) y una sola definición del
  dinero de la obra en toda la app (v669). Desde v758, una **barra en la cabecera de cada obra** dice lo
  facturado, lo hecho sin facturar y el resto del contrato, todo sin GST (las obras a costo, sin total), con
  sus cifras que llevan a las facturas o a facturar (y avisa si una obra a costo va facturada por delante de
  lo trabajado, v759), y la lista de obras tiene la columna «Invoiced».
- **Un diseño propio** (v707-v716, v725, v733-v737, v760): marco, login con la marca, Home «Operations» para la
  oficina —donde lo que le toca hoy («Needs you today»: alarmas, pedidos atrasados, credenciales,
  ausencias, correcciones, partes, cobros, asignar…) se resuelve SIN salir del Home, con las mismas
  reglas de cada pantalla (v733), sin que la página salte al guardar y cabiendo en móvil y tableta
  (v734-v737: en la tableta, las cajas a partes iguales, la fecha final y el nombre entero de cada obra a la
  vista)—, los selectores de pestañas que en el teléfono van en filas REPARTIDAS de 44 px en vez de partir una
  palabra o dejar una opción suelta (v760), y manual de identidad visual (`IDENTIDAD_VISUAL.md`) que vigila un guardián.

## Roles (base del modelo de licencias)
- **Propietario**: dueño de la plataforma (COPEX). Ve todo, crea grupos (empresas) y administradores.
- **Administrador**: gestiona SU empresa/grupo (crea proyectos, asigna usuarios de campo, ve informes).
- **Campo**: técnico en obra. Actualiza avance de actividades, sube fotos, consulta documentos.

## Modelo de acceso ya implementado
- **Una sola sesión activa por cuenta** ("primero gana") → **no se pueden compartir cuentas** →
  base técnica para **vender licencias por usuario/tipo**.

## Estado actual

> Puesto al día por el chat técnico el **07/12/2026 (v729)**, auditado contra `HISTORIAL.md`. La
> vez anterior fue el 30/09 (v531). ⚠️ Entre medias, del 30/09 al 30/11, solo se subió el número de
> la línea del final para que el guardián diera verde: el texto seguía en v531 y decía, por
> ejemplo, que la capa con IA «aún no existe». Es la trampa que el propio guardián avisa (mide la
> forma, no el fondo), y esta vez la cometió el chat técnico.

Desplegado en Streamlit Cloud, funcional y en uso con datos reales. **v785**: 166 módulos, ~98.000
líneas y una **suite de ~390 guardianes en verde** que se corre entera antes de cada despliegue,
más una batería que rompe a propósito cada versión para probar que su guardián la caza. Backend en
Google Sheets + Drive. Desde v768 (22/12/2026), varias personas a la vez no se pisan: todo cambio o borrado
de UNA fila comprueba antes que en esa fila sigue lo que se quiere tocar (si no, la vuelve a buscar), las
altas que miran «¿ya existe?» lo miran y escriben sin que nadie se cuele en medio, y ningún ID ni número se
da sin leer la hoja (si no se puede leer, la pantalla dice que se reintente y no escribe nada). Si otra
escritura tiene ocupada la misma hoja más de 30 s, tampoco se escribe a ciegas: la pantalla pide
reintentarlo en un minuto.

✅ **Auditoría completa del código (22-23/12/2026, v769-v781).** 235 hallazgos, 8 de ellos críticos, revisados y
corregidos en trece entregas, cada una con su guardián. Lo que cambia para quien paga: lo de una empresa no puede acabar
en el libro de otra; un guardado que empieza acaba, y un segundo toque no lo repite; una hoja que no se pudo leer ya no
parece vacía; una hora se cuesta a la tarifa de SU día (subirla no reescribe las obras pasadas) y el parte de horas cuadra
con la nómina; la certificación pide el importe con GST y la retención no se cobra dos veces; el tablero respeta
vacaciones y bajas aprobadas; desactivar una cuenta cierra lo que tenga abierto; un Pre-Start sin su PDF se ve y se archiva
después; y un lote de WhatsApp que falla cuenta para el tope de gasto. Queda como está, por decisión del usuario, cómo
trata el Survey un BSR menor que BS: prepara una metodología nueva para ubicar el elevador en el hueco.

✅ **La capa con IA existe (v607-v652, octubre-noviembre de 2026)**: el agente del parte, los dos
asistentes, el resumen del día y el Survey explicado en palabras (ver «Funciones clave»). Todos con
Sonnet 5.5 y con la misma regla: **proponen, y una persona confirma**. Y desde v719, **WhatsApp**
entra en COPEX por el mismo camino.

✅ **El técnico cuenta el día con sus palabras, y la app propone el avance (v516-v525, 25-29/09).**
Escribe un parte en texto libre («Installed headers on L3, waiting on door frames»); la app lo lee
con un **vocabulario de obra de 339 términos** —sin IA, determinista— y propone qué actividades del
catálogo acreditar, citando la línea que lo respalda. **Nada se acredita solo**: todo sale
desmarcado y solo cuenta lo que el autor confirma (regla del usuario: *la app propone, no asume*).
El trabajo se fecha el día del parte, no el de confirmarlo, y se guarda lo propuesto y lo
rechazado para poder medir cuánto acierta antes de darle más autonomía. Medido contra **1.070
partes reales** de 11 obras: con 30 notas reservadas y etiquetadas antes de tocar nada, pasó de
acertar 8 a **22 de 40**, con un solo error seguro (23 desde v780). Fue la base de la capa con IA, que llegó en v607.

✅ **Probado en producción (28-30/09):** guardar el avance de una etapa bajó de **~9,5 s a 2,9 s** y
confirmar un parte tarda 2,2 s (v528). Tres fallos que ningún test veía se encontraron usando la app
de verdad y están arreglados: el selector de obra que se perdía (v526-v527), la caja del parte que no
se vaciaba al guardar (v529) y, en el Survey, **elegir otra solución activa dejaba la página en un
bucle sin fin desde el 19/07** (v530).

✅ **La app dice la verdad cuando algo no se guarda (v742, 13/12).** Una revisión externa de la app
encontró pantallas que decían «hecho» con la escritura fallida: un archivo subido a Drive que no salía
en Files, la nota de un técnico «enviada» que se perdía, o un reintento que creaba una obra o un gasto
DUPLICADO. Se corrigieron todos los caminos —en toda la app, ningún resultado fallido se ignora, y lo
vigila un guardián— y un fallo ahora se dice con la forma de arreglarlo (p. ej. «Retry registering»
con el MISMO archivo, sin subirlo dos veces).

⚠️ **Riesgo técnico vigilado (v531):** Streamlit anuncia que quitará una función que la app usa en
22 sitios (diagramas del survey, plomado, rieles…). Se fijó la versión exacta que corre en el Cloud
para que un reinicio no la actualice sola; y en v532 (30/09) se migraron los 22
usos, así que la app ya no depende de esa función.

✅ **El modelo de avance cambió de raíz (v512-v514, 22/09/2026).** Hasta aquí una obra medía contra
11 fases de una secuencia ideal y el técnico **estimaba** cuánto llevaba de cada una. Ahora mide
contra un **catálogo ponderado de 18 etapas y 173 actividades** sacado del conocimiento de campo de
COPEX, y el técnico **marca qué hizo**: el porcentaje sale solo, ponderado por lo que pesa cada
cosa. Una obra real salta de un lado a otro, así que el menú es deliberadamente independiente del
orden. ⚠️ Los pesos son provisionales y **se sellan con cada obra**, porque recalibrarlos movería el
avance de obras que ya están reclamando dinero. Es el cimiento de lo que viene: que el técnico
escriba en texto libre lo que hizo y eso cargue el cronograma solo.

✅ **La cadena del dinero está recorrida de punta a punta con datos reales (v511, 21/09/2026)**:
catálogo → cotización → obra → avance → reclamación → PDF → variación → retención → liberación, más
la propuesta desde el plano y el expediente de entrega. Hasta aquí cada módulo estaba verificado por
separado pero la cadena entera nunca se había probado, porque el catálogo del cliente de prueba
estaba vacío. ⚠️ Destapó un fallo que ningún test podía encontrar: al agotar la cuota de Google, la
app culpaba a la configuración («*Google Sheets is not configured*») de un problema pasajero.

⚠️ **La suite y el script de despliegue viven ahora DENTRO del repo** (`guardianes/`,
`backup_survey.ps1`, 20/09/2026). Antes estaban en una carpeta temporal y en el home: se arregló un
fallo del script y ese arreglo no dejaba rastro en ningún sitio.

**Lo que ya está resuelto** (y en v75 no lo estaba): login persistente por cookie, sesión única por
cuenta, aislamiento entre empresas con cerrojo en el código (no solo en la interfaz), un libro de
Google por cliente, zona horaria por grupo y la app entera en inglés.

**Lo que NO existe todavía, dicho sin adornos** — es la lista que decide si se puede vender:

| | |
|---|---|
| **Planes y asientos** | La hoja `Groups` no tiene ni una columna de plan o de tope. El modelo de precios por asiento **no se puede hacer cumplir hoy** |
| **Cobro** | No hay pasarela ni estado de suscripción |
| ~~**Identidad fiscal**~~ | ✅ **CERRADO en v483**: hasta entonces el PDF decía «TAX INVOICE» **sin ABN ni razón social**, o sea que los clientes emitían documentos incompletos ante la ATO. Ya se configuran por empresa, junto al plazo de pago |
| **Contabilidad** | ⚠️ **Parcial desde v483 (08/09/2026)**: hay **exportación a CSV** para Xero y MYOB (facturas y gastos, con el proyecto como categoría de seguimiento). **Desde v488 (15/09/2026) las facturas van a Xero por API**, y desde v495-v496 **los cobros vuelven de Xero a COPEX**, probado EN PRODUCCIÓN con un pago parcial; desde v704 (24/11/2026) **los cobros de COPEX van a Xero** con la factura aprobada. Falta: llevar por API los **gastos** y el **parte de horas**; MYOB sigue solo por CSV |
| **Nómina** | ⚠️ Sigue sin **STP ni interpretación de awards**, así que como nómina certificada no se puede vender. Lo que v484 añade es el puente: **parte de horas exportable** (jornada + ausencias pagadas, persona × día) para que lo procese un proveedor certificado. ⚠️ Y ese trabajo **no se tira decida lo que se decida** — conectar con un proveedor y renombrar el módulo a «costeo de mano de obra» necesitan los dos lo mismo primero |
| **Sin señal** | No funciona offline, y el campo trabaja en fosos y sótanos. ⚠️ Tras el estudio del 20/09/2026 este es **el hueco que define la arquitectura**: es el único de la lista que no se resuelve añadiendo una pantalla, porque Streamlit ejecuta en el servidor y una app que no arranca sin red no se arregla con un caché. Decidirlo (¿app nativa de captura? ¿solo pre-start y avance?) es una decisión de producto, no una tarea. **El 27/09/2026 el usuario decidió que el parte diario no trabaja sin conexión, de momento** (v519): la decisión de fondo sigue abierta |
| ~~**Cobro de obra**~~ | ✅ **CERRADO en v507-v508 (20/09/2026)**: variaciones, *progress claims* y retención. `valor = contrato + variaciones aprobadas`; `bruto = valor × avance − lo ya reclamado`; `neto = bruto − retención`. Una reclamación **congela** sus números y una variación *propuesta* no es dinero. **Completado en v510 (21/09/2026)**: el **PDF que se le manda al cliente** —con las variaciones aprobadas detalladas una a una— y la **liberación de la retención**, parcial, porque en AU va en dos mitades (*practical completion* y fin del periodo de defectos). ⚠️ El documento **no invoca ninguna ley**: el texto de *Security of Payment* cambia por estado y declararlo mal tiene efectos legales, así que lo pone quien sepa, en la nota |
| **Portal del cliente** | El constructor o la administración del edificio no puede ver nada. Desde v719-v724 lo que el constructor **escribe** en el grupo de WhatsApp de la obra (preguntas, planos) sí llega a COPEX, pero sigue sin poder ver nada |
| **Mantenimiento/AMC** | No existe, y **es deliberado**: es un mercado adyacente bien atendido |

**Lo construido entre v485 y v509** (15-20/09/2026), que es lo que mueve el argumento de venta:

- **Gestión de instalación, los cinco huecos cerrados** (v499-v505): el plan encadena actividades con
  **predecesoras y ruta crítica**; la fecha de fin sale de la **cadena** y no de una regla de tres
  (una obra con el 50% hecho y la actividad que bloquea sin empezar salía «en plazo» y son **+10 d**);
  hay **línea base** congelada para defender por qué se retrasó una entrega; cada actividad tiene
  **responsable**; y una **orden de compra bloquea** la actividad que espera ese material. Juntos
  responden qué va tarde, cuánto, contra qué plan, de quién es y por qué.
- **Expediente de entrega AS1735 / NSW DoE** (v506): trece ítems del estándar REAL de *practical
  completion*, cinco evidenciados con lo que la app ya guardaba y ocho de terceros que ⚠️ **nunca
  pasan por cálculo**. No certifica nada, y lo dice. Lo difícil de copiar no es juntar PDFs: es
  **cruzar** el registro técnico con el de personas y fechas.
- **Cotizar leyendo el plano** (v509): del PDF salen paradas, modelo y riel, y el catálogo dice qué
  ítem depende de cuál. ⚠️ Si el plano no lo dice, la línea entra en **cero y marcada** — nunca
  omitida, porque sub-cotizar en silencio se descubre al facturar, cuando ya se firmó.

⚠️ **Lo que bloquea a tres módulos a la vez, y no es código:** el catálogo de la empresa de prueba
está **vacío**. Sin artículos con su costo no hay cotización, ni propuesta desde el plano, ni base de
contrato para las reclamaciones. Es trabajo de datos del cliente, no de desarrollo, y conviene pedirlo
en la primera conversación de cada piloto.

**La cuota de Google Sheets ya no es el cuello de botella que se creía.** Desde v339 todas las hojas
de un libro se traen en **una sola llamada** cacheada y compartida; medido, el consumo sostenido está
muy por debajo del techo. Desde v482 la app **mide su propio consumo** y lo enseña en el panel del
propietario, así que la decisión de cambiar de base de datos se tomará con números y no por intuición.

## Decisiones estratégicas (actualizado 2026-07-13)

### 1. Modelo de pago
Suscripción mensual **por asiento**, con **dos tipos de licencia independientes** (admin/campo no van
atados en bloques fijos — cada uno tiene su propia curva de volumen):

**Asiento Admin**
| Tramo | Cantidad | Precio/mes |
|---|---|---|
| 1 | 1–2 | US$200 |
| 2 | 3–4 | US$170 (−15%) |
| 3 | 5+ | US$140 (−30%, tope de descuento) |

**Asiento Campo**
| Tramo | Cantidad | Precio/mes |
|---|---|---|
| 1 | 1–10 | US$50 |
| 2 | 11–20 | US$42.5 (−15%) |
| 3 | 21+ | US$35 (−30%, tope de descuento) |

- Moneda de referencia: **AUD** (mercado de arranque es Australia) — convertir cuando se defina el
  precio final de lista (aprox. Admin AUD 300/255/210, Campo AUD 75/64/52, sujeto a validación).
- **Mensaje de venta del asiento campo** (no vender como "app de fichaje cara"): reemplaza
  simultáneamente 3 cosas que hoy están dispersas o se pagan aparte — control de horas/asistencia,
  gestión de fotos/documentos por proyecto, y acceso técnico en terreno (plomadas/cortes/avance).
- **⚠️ Estos números son una hipótesis de valor, NO validados con clientes reales todavía.** Antes de
  publicarlos, probar en las conversaciones de los primeros pilotos (ver punto 4).

**⚠️ Lo que encontró el estudio del 20/09/2026 (brecha 3): el problema está en el asiento de CAMPO,
no en el de admin.** Está **1,5× a 2,5× por encima del mercado generalista**. Un contratista del ICP
—2 admin y 20 técnicos— pagaría del orden de **A$1.500/mes solo en asientos de campo**, antes del
primer admin; **AroFlo son ~A$960** por esos mismos 20, y en ServiceM8 esa cantidad de técnicos
directamente no entra en el precio. El asiento de admin, en cambio, se defiende solo: es donde está
el motor técnico que nadie más tiene.

- Salida recomendada: **campo incluido por tramos** — el asiento de admin trae N técnicos y se cobra
  el exceso. Alinea el precio con el TAMAÑO de la empresa en vez de castigar la adopción, que es lo
  que hace hoy cobrar por cada técnico que entra.
- Lo accionable ya, sin tocar un número: **separar el discurso de precio** entre los dos asientos
  antes de las conversaciones de piloto. Presentarlos juntos invita a comparar el total con una app
  de fichaje.
- ⚠️ **Y el límite de ese hallazgo:** los precios de la competencia salen de reseñas y comparadores,
  **no de propuestas reales** (Simpro ni publica tarifas), y **no se entrevistó a ningún cliente**.
  Compara precios de lista, no disposición a pagar.

### 2. Cliente ideal (ICP)
- **Perfil objetivo:** contratista con **2+ admin y 10+ técnicos de campo**, varios proyectos
  simultáneos — el que sufre de verdad la coordinación dispersa en Excel entre oficina y terreno.
- **No se cierra la puerta a instaladores chicos**: existe un plan de entrada más liviano (1 admin +
  3-4 campo) para bajar la fricción inicial; el crecimiento hacia el ICP ocurre naturalmente vía los
  tramos de volumen, no se fuerza un mínimo alto de entrada.
- Comprador típico: dueño/gerente de operaciones o de ingeniería.
- Disparador de compra: la empresa está creciendo más rápido de lo que puede coordinar a mano, o tuvo
  un error costoso reciente (corte mal hecho, atraso no detectado a tiempo).

### 3. Mercado y canal de arranque
- **Geografía inicial: Sydney, Australia** — decisión basada en que hay **red de contactos propia ya
  establecida** en el rubro ahí (no arranca de cero).
- **Canal: contacto directo / referidos** de esa red — no ferias, no canal Schindler, no marketing
  digital por ahora (bajo volumen de proveedores del rubro + alta confianza necesaria = venta referida
  convierte mejor que fría).
- **Sin filtrar pilotos por marca de elevador** — el mensaje de valor (ver punto 5) es el mismo para
  cualquier marca; Schindler solo tiene menos fricción operativa hoy por la auto-extracción del PDF,
  pero eso no es criterio de selección de clientes.
- **Oferta piloto propuesta:** primeros 2-3 clientes de la red con descuento fuerte (ej. 50%) o primer
  mes gratis, a cambio de feedback estructurado + autorización para usarlos como caso de referencia.
  Meta simple: ~5-10 conversaciones → 2-3 pilotos activos.

### 4. Diferenciación / competencia
**El diferenciador NO es el extractor de PDF de Schindler** (eso es solo una ventaja operativa — menos
carga manual de datos hoy, nada más). El diferenciador real es la **especialización técnica de
instalación de elevadores + la integración entre el cálculo técnico de terreno y la gestión del
proyecto** en una sola herramienta.

Investigación de mercado (2026-07-13) confirma un hueco real:
- **Categoría 1 — CRMs de servicio/mantenimiento** (FIELDBOSS, Lift Keeper, ElevatorPlus, Klipboard,
  eFLEXS, Field Force Tracker, BuildOps, Contractor+): pensados para negocios de mantenimiento/AMC;
  algunos tienen Gantt de avance de instalación, pero **ninguno hace cálculo técnico** (posicionamiento,
  plomada, corte de riel).
- **Categoría 2 — software de diseño/cálculo técnico** (CompuLift, FineLIFT/4M, Elevatorportal/Liwetec):
  hacen cálculos de ingeniería pero son herramientas **pre-fabricación para fabricantes/diseñadores**,
  sin conexión a gestión de proyecto/terreno.
- Nadie combina ambas cosas → hueco de mercado confirmado, no solo percibido.
- **Riesgo:** el módulo de gestión de proyecto solo (Gantt/curva S) sí compite de frente con jugadores
  grandes y financiados (FIELDBOSS, BuildOps) — el mensaje de venta debe anclar siempre en el motor
  técnico + la integración, nunca en el Gantt aislado. Y si el modelo se valida, Schindler u otro grande
  podría copiarlo — la ventaja real es velocidad para conseguir clientes y datos antes que ellos.

**Segundo estudio (20/09/2026) — el hueco sigue siendo real, y aparecieron tres brechas.** Estudio
completo en el documento [Estudio de mercado COPEX · septiembre
2026](https://claude.ai/code/artifact/06d37e72-4d84-4b3a-9db3-e6dc5c2c3083). Lo que cambió respecto
de julio:

1. **Sin señal** — la que ordena a las demás, porque **condiciona la arquitectura**: lo que se
   construya para campo antes de decidirlo puede haber que rehacerlo. Y es el argumento con el que se
   **pierde una demo de campo**. ⚠️ FIELDBOSS lo vende con nuestro mismo vocabulario y **no es
   folleto**: corre sobre Dynamics 365 con motor Resco, verificado en Microsoft Marketplace. El
   offline en campo es además **estándar de categoría** (ServiceTitan, Fieldwire, crewOS,
   Synchroteam), y los comparadores usan «sótanos sin señal» como el caso de manual — justo el
   nuestro.
2. **Cobro de obra** — ✅ **cerrada el mismo día (v507-v508)**. Se pierde más tarde que el offline,
   cuando el contratista ya está dentro y descubre que su reclamación mensual la sigue armando en
   Excel: duele después, pero duele.
3. **El precio** — ver el punto 1 de este documento: el asiento de campo, no el de admin.

**Y tres cosas que hoy no puede hacer NADIE del sector, ya construidas** (20/09/2026): el
**expediente de entrega** cruzando el registro técnico con el de personas y fechas (v506), el **cobro
de obra** ligado al avance real de las actividades (v507-v508) y **cotizar leyendo el plano** (v509).
Las tres nacen del mismo activo que nadie más tiene: la app ya extrae el PDF técnico y ya sabe quién
trabajó, cuándo y en qué. Son el argumento de venta, no funciones sueltas.

⚠️ **Lo que el estudio NO puede decir:** si un contratista de Sydney pagaría A$300 por un asiento de
admin, ni cuánto pesa de verdad el offline en una decisión de compra — o si es una objeción que se
resuelve con «el móvil funciona fuera del foso». Eso solo sale de las conversaciones de piloto.

### 5. Roadmap comercial de largo plazo (north star, no para los próximos 12 meses)
Visión: ir invadiendo más actividades del contratista para aumentar dependencia del servicio
(volverse el sistema de registro central) y usar la data acumulada para modelos cada vez más precisos
de proyección de instalación. Secuencia recomendada (cada paso aprovecha data que el módulo anterior
ya captura, no se construye todo en paralelo):

1. **Fase 1 (0-12 meses, foco actual):** consolidar pilotos técnicos + gestión de proyecto, generar
   data limpia y casos de referencia. Sin esto, ningún paso siguiente tiene base.
2. **Fase 2:** nómina/payroll (ya se capturan horas por proyecto vía fichaje — extensión natural) +
   gestión legal/compliance de documentos (extensión natural de Documentos/Drive) + costeo por proyecto
   (extensión natural de curva S/EVM).
   > ✅ **HECHA** (chat técnico, 08/09/2026). Las tres están construidas y desplegadas: nóminas con
   > colilla en PDF, credenciales con vencimiento y avisos, y costeo por obra con P&L y rentabilidad.
   > ⚠️ Con un matiz que importa para la venta: **la nómina no es certificada** — no envía STP ni
   > interpreta *awards*. Hay que decidir si se conecta a un proveedor o se posiciona como costeo de
   > mano de obra.
3. **Fase 3:** contabilidad — **integrar con Xero/MYOB** (estándar en Australia) en vez de construir
   módulo propio (alta complejidad regulatoria/fiscal, mejor no asumirla).
   > 🟡 **EMPEZADA (v483, 08/09/2026), y la decisión sigue siendo la correcta.** Están hechas la
   > **identidad fiscal** (ABN y razón social en la factura) y la **exportación a CSV** para los
   > dos, que cubre la mayor parte del dolor. Falta la **API**, y ahí la elección está tomada con
   > datos: **Xero** — ~60 % del mercado AU contra ~20-25 % de MYOB, y ⚠️ el archivo de MYOB
   > AccountRight puede vivir **en el escritorio del cliente**, donde su API solo responde en la
   > red local: una app en la nube no lo alcanza. Antes va lo que permite COBRAR (planes, asientos
   > y alta de cliente), que sigue sin existir.
   > 🟡 **2.2-A hecha (v484)**: hay parte de horas exportable. ⚠️ Y se descubrió algo que cambia el plan: **Xero Payroll AU no importa partes por CSV** —su propia petición de esa función sigue abierta—, así que conectar las horas con Xero exige la **API**, el mismo OAuth que las facturas. Se hacen de una.
   > ⚠️ Y la pregunta abierta que no decide el código: **nómina, ¿conectar o renombrar?** Sigue sin
   > STP ni interpretación de *awards*, así que como nómina no se puede vender. Las dos salidas
   > necesitan primero lo mismo —exportar el **parte de horas**, no la colilla—, así que ese trabajo
   > no se tira decida lo que decida.
4. **Fase 4 (requiere escala):** modelos predictivos de proyección de instalación con la data histórica
   acumulada — no vender esto antes de tener volumen real de proyectos. Posible feature premium futuro:
   benchmarking entre clientes (con anonimización, cuidando privacidad de datos).
   > ⏸ **APLAZADA a propósito (20/09/2026).** Se especificó el «escalón agentico» —que la app no solo
   > muestre el retraso sino que **recomiende qué hacer**: a quién mover, qué actividad adelantar, qué
   > pedir primero— y sería **reglas deterministas sobre los datos, no un modelo entrenado**. Se
   > frenó por una razón concreta, no por tiempo: **no hay obras terminadas sobre las que recomendar**.
   > Una recomendación sacada de un histórico vacío no es una recomendación, es una opinión con
   > interfaz. Se retoma cuando los pilotos hayan cerrado obras reales.

### 6. Pendiente para el chat técnico
- **Límites técnicos de los tramos de asientos** (cómo se implementan los planes/tramos de volumen y
  el enforcement de licencias) → se define en el chat técnico (CLAUDE.md) cuando se lleve esto a código.
- ⚠️ **Decidir el offline, y decidirlo PRIMERO** (brecha 1 del estudio del 20/09/2026). No es una
  tarea que se pueda encargar: es una decisión de producto con consecuencias de arquitectura —
  Streamlit ejecuta en el servidor, así que «que funcione sin red» no se arregla con un caché. Las
  opciones a evaluar en el chat técnico: app nativa de captura solo para lo de terreno (pre-start,
  avance, fotos) que sincroniza al recuperar señal, o asumir que el offline no es requisito y decirlo
  en la venta. Lo que no es opción es seguir construyendo pantallas de campo sin haberlo decidido.
  El 27/09/2026 se decidió una parte: **el parte diario, de momento, sin conexión no** (v519).
- ~~**Cerrar el flanco del cobro de obra**~~ → ✅ **hecho en v510 (21/09/2026)**.
- ~~**Migrar los 22 usos de `st.components.v1.html`**~~ → ✅ **hecho en v532 (30/09/2026)**.

## Cómo trabajan los dos chats
- **Estratégico** (este brief): negocio, precios, mercado, roadmap comercial.
- **Técnico** (CLAUDE.md): implementación. Cuando estrategia decida algo que requiera código
  (ej. planes/asientos, pasarela de pago), se lleva al chat técnico para construirlo.

---

## Mantenimiento de este documento

⚠️ Este brief llegó a estar **400 versiones desfasado** (decía «v75» en septiembre de 2026, con la
app en v481) y colocaba en «fase futura» tres módulos que llevaban meses desplegados. Un documento
de negocio que describe un producto que ya no existe hace tomar decisiones comerciales sobre una
foto vieja.

Cuando el chat técnico cierre algo que este documento da por pendiente, lo actualiza aquí **en el
mismo lote**, con la fecha. Y cuando alguien pregunte «¿qué falta?», la respuesta se audita contra
el repositorio, no contra la memoria de este fichero.

⚠️ **Y volvió a pasar**: entre el 14 y el 20/09/2026 se cerraron seis huecos de gestión de
instalación, el cobro de obra entero y dos oportunidades del estudio, y este documento seguía
diciendo v484. La regla de «actualizarlo en el mismo lote» **no se cumplió** — ni esta vez ni la
anterior. La conclusión honesta es que una regla que depende de que alguien se acuerde no es un
mecanismo.

✅ **Desde el 21/09/2026 hay un guardián: `guardianes/check_negocio_al_dia.py`.** Compara la
versión que declara la línea de abajo con `survey_app/VERSION` y **se pone rojo** cuando la
distancia pasa del número de versiones que `CLAUDE.md` mantiene a la vista (hoy 15, derivado del
propio fichero y no fijado a mano). Corre dentro de la suite, así que se ejecuta antes de cada
despliegue y no se puede ignorar.

⚠️ **Su límite, escrito para que el verde no tranquilice:** mide una FORMA — que el número
coincida—, no el fondo. Un verde significa «la versión está al día», **no** «el brief es cierto»:
no detecta que una fila de «lo que NO existe todavía» siga diciendo que falta algo construido ayer.
Esa tabla sigue siendo responsabilidad de quien cierra la versión. El guardián caza el desfase de
25 o de 400 versiones, que es el fallo que de verdad ocurrió dos veces.

⚠️ **Y por eso la línea de abajo es carga estructural, no decoración**: el guardián la lee. Si se
borra o se le cambia el formato, el resultado es ROJO —no verde—, a propósito: sin ella no se puede
saber a qué versión corresponde este documento.

⚠️ **Y pasó una tercera vez, por el otro lado (descubierto el 07/12/2026):** del 30/09 al 30/11 el
chat técnico solo subía el número de la línea de abajo para que el guardián diera verde, y el texto
se quedó en v531. El guardián no lo podía ver: mide la forma. Desde v729 la regla es que **subir esa
línea sin releer «Funciones clave» y «Estado actual» es mentir en el documento**: si no hay nada que
añadir, se dice así en la fila de la versión en `CLAUDE.md`.

*Última puesta al día del estado de hecho: 25/12/2026 (v532-v789).*
