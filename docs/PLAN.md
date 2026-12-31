# Plan y decisiones técnicas

No se empieza una fase con errores críticos en la anterior.

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Interfaz, carpetas, SQLite, registro de operaciones, recuperación, copias | Hecha |
| 2 | Lectores (PDF, Office), OCR, proveedores de IA, credenciales, clasificación, personas, bandeja con propuestas y vigilancia de carpeta | Hecha; probada por el usuario con Claude, sin probar con OpenAI ni Gemini |
| 3 | Duplicados, reorganización masiva con plan, simulación y aprobación | Hecha; probada por el usuario |
| 4 | Versiones, relaciones, cronología, búsqueda FTS5, por significado y en lenguaje natural | Hecha; probada por el usuario. La parte de IA, solo con respuestas simuladas |
| 5 | Vencimientos, alertas, notificaciones, estadísticas, copias avanzadas | Hecha; revisada por el usuario. La IA, solo con respuestas simuladas |
| 6 | Pruebas con documentos de ejemplo, optimización, instalador | Hecha; pendiente de que la pruebe el usuario |

## Reglas permanentes

- La IA nunca toca archivos: solo propone. Todo movimiento pasa por `security/transaction_manager.py`.
- Sin aprobación del usuario no se mueve, reorganiza ni borra nada, ni cambia la biblioteca.
- Las claves API van al Administrador de credenciales de Windows, nunca a `config.json` ni a los registros.
- El esquema solo cambia con migraciones nuevas de Alembic; las publicadas no se editan.

## Decisiones de la Fase 1

- **Primero el registro, luego el disco.** SQLite usa WAL con `synchronous=FULL`. Estados:
  `REGISTRADA → COPIADA → PUBLICADA → COMPLETADA`, o `FALLIDA`, `REVERTIDA`, `REVISION`.
- **Mismo disco:** renombrado atómico. **Otro disco:** copia temporal, hash, nombre definitivo, hash y solo
  entonces se borra el original.
- **El disco manda.** `conciliar` sirve tanto para un error como para un corte de corriente: decide según los
  archivos y hashes que encuentra. Si hay duda, marca `REVISION` y no borra nada.
- **Nunca se sobrescribe.** Si el nombre está ocupado se usa «nombre (2)».
- **Rutas relativas (`bib://`).** El historial y la opción de deshacer siguen valiendo tras una migración.
- **Identificador de biblioteca.** Evita dar por perdidos los documentos si el disco no está conectado o hay otro
  en su lugar.
- **Restaurar una copia no cambia la carpeta de la biblioteca**, para que no haya cambios silenciosos.
- **Una sola instancia**, para que un proceso no «recupere» operaciones en curso de otro.

## Decisiones de la Fase 2

- **Copiar antes que mover.** Mover exige confirmación en una ventana que dice de dónde desaparece el archivo.
- **Todo lo que dice la IA se valida** (`ai/classifier.py`): una carpeta fuera de la estructura acaba en
  `99_PENDIENTE_REVISION` con confianza baja. El texto del documento se trata como datos, no como instrucciones.
- **Proveedores** detrás de `ai/ai_provider.py`, con sus SDK oficiales. Los reintentos los hace cada SDK.
- **Presupuesto con reserva previa:** el coste estimado se anota antes de enviar, y así las consultas simultáneas no lo
  rebasan. Si no hay respuesta, se conserva la estimación.
- **Caché por contenido (SHA-256):** no se repite un análisis salvo que se pida.
- **OCR** con el motor Tesseract incluido en PyMuPDF; los idiomas están en `recursos/tessdata`.
- **Giro automático:** cada página se lee a tamaño reducido y, si no se entiende, en las otras tres posiciones; la mejor se
  lee en grande. «Se entiende» se mide con palabras y sílabas frecuentes, porque el OCR también devuelve letras de un texto boca
  abajo. Las lecturas guardadas antes de este cambio (método `OCR`) se repiten cuando se vuelven a necesitar.
- **Personas:** solo se vincula sin preguntar si el nombre coincide con una única persona. Ante la duda se crea una
  propuesta que indica a quién se parece. La lista de personas no se envía a la IA, pero sí los nombres de las carpetas, que pueden incluirlos.
- **Repaso conjunto (`organization/coherence.py`):** la IA ve cada documento por separado, así que la coherencia se decide
  después, en local y sin coste. Identidad y certificados personales van por persona; matrimonio y empadronamiento, a su
  carpeta fija; el resto se agrupa por tipo, emisor y persona, y manda lo que ya hay en la biblioteca. Se incluye el
  emisor para no juntar, por ejemplo, las facturas de la luz con las del agua. Lo que escribe el usuario no se toca.
- **No se adivinan dueños:** un documento de identidad sin titular va a `99_PENDIENTE_REVISION`. Unir «Luis Gil» con «Luis Gil
  Mora» solo se hace si no hay otro candidato, se avisa y queda fuera de «Aprobar confianza alta».
- **Nombres descriptivos:** se generan de la ficha solo si el nombre no contiene ninguna palabra con significado.
- **Corregir datos aprobados** se anota como operación `EDICION`, con los valores anteriores; no afecta al archivo.
- **Aprendizaje:** las 20 últimas carpetas corregidas se incluyen como ejemplos en cada consulta.
- **Cambios externos:** altas, traslados y ausencias se anotan solos en el índice; las ediciones las confirma el usuario.

## Decisiones de la Fase 3

- **Idénticos por SHA-256; parecidos, por texto o por aspecto.** Texto: proporción de palabras comunes, desde 0,80 (0,50 si
  alguno viene de OCR, que lee distinto cada foto). Aspecto: huella de 17×16 tonos en las 4 primeras páginas, desde 0,65 y con el
  mismo número de páginas; solo para fotos y escaneos. Los umbrales salen de medir documentos reales: los del mismo papel dieron
  0,54 o más en texto y 0,73 o más en aspecto; los distintos, como mucho 0,43 y 0,58.
- **«Parecido» es solo una propuesta.** Decir que son versiones lo hace el usuario.
- **Retirar no es borrar:** de la biblioteca va a la papelera; de la bandeja, a rechazados, sin tocar el origen. Antes se
  comprueba en el disco que la copia que se queda sigue intacta, y no se cambia una guardada por otra sin aprobar.
- **Buscar parejas no compara todo con todo**, pero da el mismo resultado: dos textos muy parecidos comparten por fuerza algunas de
  sus palabras menos comunes. Con 3000 documentos ya leídos tarda unos 6 segundos la primera vez.
- **La reorganización reutiliza `coherence.py`**, así que la biblioteca y la bandeja siguen las mismas reglas. No propone sacar nada
  a `99_PENDIENTE_REVISION`, y lo dudoso aparece sin marcar.
- **El plan se guarda antes de mover nada** (`planes`, `plan_elementos`). Tras un corte se continúa o se deshace: manda el
  historial de operaciones, no lo que el plan llegara a anotar.
- **Quitar carpetas vacías** es una operación registrada (`CARPETA`) y usa `rmdir`, que Windows rechaza si hay algo dentro.
- **Tipo por la línea `<<<`** de DNI, pasaportes y permisos: corrige a la IA sin otra consulta.

## Decisiones de la Fase 4

- **Buscador local por defecto, IA solo si se pide.** La frase se interpreta con reglas (`search/natural_language_search.py`) y se
  busca en un índice FTS5 que se pone al día solo antes de cada búsqueda. Lo que dice la ficha pesa más que una mención en el texto.
- **Sin vectores (*embeddings*).** Claude no los ofrece y un modelo local añadiría cientos de MB. La búsqueda por significado se hace con
  sinónimos y con los equivalentes que propone la IA.
- **La interpretación siempre se enseña**, y nada se descarta en silencio: se avisa de los documentos sin fecha y de las coincidencias parciales.
- **Preguntas:** la IA solo ve los documentos que el usuario acepta, 6 como máximo. Cada cita se busca en el texto guardado. Una
  respuesta sin fuentes no se presenta como respuesta.
- **Lo excluido sigue excluido** tras aprobarlo: la exclusión va unida al contenido (`no_ia|sha256` en `descartes`).
- **Relaciones:** las automáticas nacen como `PROPUESTA`. Una rechazada no vuelve a proponerse. En una `VERSION`, `b` es posterior a
  `a`; no se admiten círculos. «La más reciente» solo tiene en cuenta versiones confirmadas.
- **Códigos comunes:** pólizas, expedientes, matrículas… Se descartan fechas, teléfonos, importes, y los DNI por su letra de control.
- **Relaciones con IA:** recibe fichas, no el texto. La confianza baja se descarta.
- **Cronología:** solo usa la fecha del documento. Los que no la tienen van aparte, nunca con la de incorporación.
- **Listas:** ninguna columna se estira sola. El ancho es automático (`interface/columns.py`) hasta que el usuario lo cambia; el suyo se
  guarda en `config.json`. La vista previa (`interface/preview.py`) lee el archivo en el momento y no guarda nada.
- **Rendimiento** con 3000 documentos de unas 1500 palabras: 16 s la primera búsqueda, menos de 1 s las siguientes y 13 s buscar relaciones.

## Decisiones de la Fase 5

- **Ninguna fecha automática avisa sin confirmar.** Todas nacen `PENDIENTE`. `segura` solo es cierto si la fecha está en la línea `<<<` con
  sus dígitos de control correctos, o escrita con claridad en un documento digital. OCR, plazos calculados e IA siempre piden revisión.
- **Un aviso por documento físico:** dos fotos del mismo DNI no lo duplican (misma fecha, mismo concepto y mismos titulares). Con titulares
  distintos son dos, aunque la línea `<<<` coincida: unos gemelos pueden nacer y caducar el mismo día.
- **Lo cancelado se guarda** para no volver a proponerlo. Los documentos con una versión posterior confirmada no se proponen.
- **IA opcional:** recibe el texto, tras enseñar los nombres y el coste. Se descarta toda fecha cuya cita no esté en el documento.
- **Niveles de aviso:** se guarda la última antelación avisada, así que si el programa no se abrió ese día avisa el siguiente, una sola vez.
  Solo se marca si había dónde enseñar la notificación.
- **Sin servicio en segundo plano.** Con permiso, `HKCU\…\Run` ejecuta `main.py --avisos`: consulta, avisa y termina. No migra la base de datos
  ni toca nada si el programa está abierto.
- **Copia de los documentos** (`security/document_backup.py`): espejo incremental de archivos normales con lista de huellas. Cada archivo se
  comprueba al copiarlo. Nada se borra: pasa a `Retirados`. Antes de apartar se verifica que la biblioteca sigue conectada. Incluye el
  identificador de la biblioteca, para poder empezar en otro ordenador solo con la copia.
- **Estadísticas en tablas**, que se ordenan y se leen con exactitud.
- **Rendimiento** con 3000 documentos: 48 s la primera búsqueda de vencimientos, en segundo plano, y menos de 1 s las siguientes; 76 s la
  primera copia de 3000 archivos pequeños y 5 s si no hay cambios.

## Idiomas (versión 1.1.1.0)

- **Se guarda en español y se traduce al mostrar.** Base de datos, historial, carpetas y conceptos no cambian con el idioma, así que se puede
  cambiar cuando se quiera y los datos anteriores siguen valiendo.
- `i18n.py`: `tr()` traduce los textos de la pantalla (`textos_interfaz.py`); `mensaje()`, los que ya están redactados o guardados, por
  plantillas (`textos_mensajes.py`). Un texto sin traducción se ve en español; nunca falla.
- Las pruebas recorren todas las pantallas en inglés y en chino buscando español, y comprueban que no falte ningún mensaje del programa.
- Hay un manual por idioma (`docs/MANUAL*.html`) con sus capturas. Al cambiar uno hay que cambiar los tres: una prueba compara su estructura.
- La IA del buscador contesta en el idioma elegido (probado solo con respuestas simuladas). La clasificación sigue en español.

## Decisiones de la Fase 6

- **PyInstaller en carpeta, no en un solo archivo.** Un único `.exe` se descomprime en cada arranque y da más falsas alarmas de antivirus.
  Nuitka necesita un compilador de C y aquí no aporta nada: lo que tarda en arrancar son las bibliotecas.
- **Se dejan fuera** las piezas de PyMuPDF para analizar maquetación (onnxruntime, numpy…) y las de Qt que no se usan.
- **El programa empaquetado se prueba solo** (`diagnostico.py`, `--comprobar`): lee un documento de cada formato, uno por OCR y girado, busca
  dentro, detecta un vencimiento, copia, deshace y abre todas las pantallas en los tres idiomas. Si falla, no se crea el instalador.
- **Instalador por usuario** (Inno Setup), sin permisos de administrador. El `AppId` no puede cambiar: con él se reconoce la versión anterior.
- **Nada del usuario se borra** al actualizar o desinstalar. Al desinstalar solo se quita del inicio de Windows la entrada de avisos que abra
  esa copia. No se deja elegir como biblioteca la carpeta del programa.
- **Actualizaciones a petición.** El botón pregunta a GitHub cuál es la última versión publicada y abre la página de descarga, que es fija en el
  código. No descarga ni ejecuta nada por su cuenta: sin firma digital no se podría asegurar de quién es el archivo.
- **Rutas con tildes o letras chinas.** Tesseract no abre sus archivos en ellas (un usuario de Windows llamado José bastaba para quedarse sin OCR).
  Se le da la ruta corta de Windows y, si el disco no la tiene, una copia en `ProgramData`, que se quita al desinstalar.
- **Licencia AGPL-3.0**, la de PyMuPDF. El instalador lleva los textos de la licencia del programa y de las de sus componentes.
- **Sin firma digital:** es de pago. Windows puede pedir confirmación al abrir el instalador.

## Límites conocidos

- Que no se proponga una fecha no quiere decir que el documento no caduque: solo se reconocen las fórmulas habituales en español e inglés.
- Los días hábiles se cuentan de lunes a viernes, sin festivos ni agosto.
- La copia de los documentos no va cifrada, y «Retirados» crece hasta que el usuario la vacía.

- La API de cada proveedor se ha probado con un servidor simulado, no con cuentas reales.
- No se leen .doc, .xls, .pptx, .odt, .heic ni correos: se clasifican a mano. El OCR lee 10 páginas por PDF.
- Si la IA declina analizar un documento, no se reintenta con otro modelo.
- Una foto sin texto legible no se puede describir: a la IA solo se le envía texto, no la imagen.
- Un escaneo de varias páginas y sus páginas sueltas no se reconocen como duplicados. Una foto girada, solo si se ha leído su texto.
- Para comparar por texto, los escaneos tienen que haberse leído antes (al analizarlos); el aspecto se compara siempre.
- Deshacer una reorganización no borra las carpetas nuevas que creó, aunque queden vacías.
- La reorganización no deshace ni toca lo que se haya cambiado después a mano.
- El buscador local depende de una lista de sinónimos. Lo que no esté en ella se encuentra con la palabra exacta o con la IA.
- Las relaciones sin IA exigen un código común o un texto casi igual. Una cita y su informe, por ejemplo, no se enlazan solos.
- Un documento ya guardado solo se excluye de la IA con las palabras prohibidas, que también miran el nombre y la carpeta.
- El paso entre discos se prueba forzando el modo de copia en un solo disco, no con dos discos físicos.
- Deshacer no elimina las carpetas vacías que se hubieran creado.
- Cambiar solo mayúsculas o minúsculas de un nombre no está permitido.
- Las rutas de más de 259 caracteres se rechazan porque el Explorador no las abre bien.
- Las listas muestran un máximo de 500 filas (2000 en la bandeja de entrada).
