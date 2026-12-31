# Gestor documental inteligente

Aplicación de escritorio para Windows 10/11 que organiza documentos personales y familiares.
Los documentos son archivos normales en carpetas normales: puedes usarlos sin el programa.

**Versión 1.2.0.0 · Fase 6 de 6 (pruebas y distribución) · en pruebas.**

| Fase | Estado de prueba |
|---|---|
| 1 a 4: infraestructura, clasificación, duplicados, reorganización, búsqueda y relaciones | Pruebas automáticas correctas y probadas por el usuario |
| 5: vencimientos, avisos, estadísticas y copia de los documentos | Pruebas automáticas correctas y revisada por el usuario. Su parte de IA y la de la fase 4, solo con respuestas simuladas |
| 5.1: programa en español, inglés y chino simplificado | Pruebas automáticas correctas; traducciones pendientes de que las revise una persona que hable esos idiomas |
| 6: instalador, actualizaciones y comprobación del programa empaquetado | Pruebas automáticas correctas; pendiente de que la pruebe el usuario |

OpenAI y Gemini no se han probado con cuentas reales.
Ver [docs/PLAN.md](docs/PLAN.md).

**¿Cómo se usa?** Abre [docs/MANUAL.html](docs/MANUAL.html) con doble clic: explica cada pantalla, botón y opción.
También en inglés ([MANUAL.en.html](docs/MANUAL.en.html)) y en chino ([MANUAL.zh.html](docs/MANUAL.zh.html)).

## Instalar

Descarga `GestorDocumental-…-instalador.exe` de [la última versión publicada](https://github.com/DVG050682/Gestor_Documental/releases/latest) y ábrelo. Funciona en Windows 10 (1809 o posterior) y 11 de 64 bits, sin permisos de administrador y sin
instalar nada más. No lleva firma comercial, así que Windows puede pedir confirmación («Más información» → «Ejecutar de todas formas»).
Instalar una versión nueva encima conserva la configuración y el índice; desinstalar no toca los documentos.

La primera vez pide la carpeta de origen y la de la biblioteca. Para probar sin riesgo, usa dos carpetas vacías con copias de documentos.

### Desde el código fuente

En PowerShell, dentro de esta carpeta (probado con Python 3.14):

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python main.py

### Crear el instalador

    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python instalador\construir.py

Necesita además [Inno Setup 7](https://jrsoftware.org/isdl.php). Empaqueta el programa, lo prueba ya empaquetado con documentos ficticios y
deja el instalador en `dist/`. El número de versión sale de `gestor_documental/__init__.py`.

## Qué hace hoy

- Se puede usar en español, inglés o chino simplificado (Configuración → «Idioma · Language · 语言»). Los nombres de las carpetas siguen en español.
- Detecta los archivos de la carpeta de origen y los muestra en la bandeja. Nada entra sin tu aprobación.
- Lee PDF, Word (.docx), Excel (.xlsx), texto e imágenes, con OCR en español e inglés sin instalar nada más.
- Con IA (opcional), propone tipo, fecha, organismo, personas y carpeta, con su confianza y motivo.
- Agrupa en la misma carpeta los documentos parecidos y pone un nombre descriptivo a los que no lo tienen (`78954.jpg`).
- Encuentra archivos idénticos y parecidos, y deja elegir cuál conservar. Retirar nunca es borrar.
- Propone cómo ordenar la biblioteca y mueve o une carpetas: plan, comprobación, copia de seguridad, aprobación y vuelta atrás.
- Busca con frases corrientes («última nómina», «facturas de luz de 2025»), también dentro del texto, sin conexión ni coste.
- Con IA (opcional), responde preguntas citando el documento y la frase de donde sale la respuesta.
- Propone documentos relacionados y versiones; decides tú y ningún archivo cambia.
- Cronología por la fecha del documento, con filtros por persona, categoría, tipo, organismo, asunto y periodo.
- Encuentra caducidades y plazos, dice de dónde sale cada fecha y avisa con notificaciones de Windows de las que confirmas.
- **Copia por defecto**: el original se queda en su sitio. Mover es una acción aparte que siempre avisa.
- Crea propuestas de personas; puedes confirmarlas, unirlas, separarlas, añadir alias y parentescos.
- Mueve, renombra, corrige los datos, filtra y abre documentos, y detecta los cambios que hagas en el Explorador de Windows.
- Registra cada operación y permite deshacerla, sola o por lote.
- Papelera propia; el borrado definitivo exige escribir `ELIMINAR`.
- Al arrancar, resuelve las operaciones interrumpidas por un cierre o un corte de luz.
- Comprueba la integridad y reconstruye el índice a partir de los archivos.
- Copias de seguridad verificadas del índice, el historial y la configuración.
- Copia completa de los documentos en otro disco: solo lo nuevo, comprobada y sin borrar nada.
- Migra la biblioteca a otra carpeta sin borrar la antigua.

**La copia de los documentos hay que activarla** en «Recuperación y papelera»; mientras tanto, solo se copia el índice.

## Activar la IA

En **Configuración → Inteligencia artificial** elige proveedor (Claude, OpenAI o Gemini) y modelo, pega tu clave API,
marca la casilla y guarda. «Ver disponibles» comprueba la conexión.

- La clave se guarda en el Administrador de credenciales de Windows, no en archivos.
- Se envían el nombre del archivo, el texto extraído, los nombres de tus carpetas (pueden incluir
  nombres de personas) y tus últimas correcciones.
  «Más acciones → Ver qué se enviaría a la IA» enseña el contenido exacto.
- Al preguntar en el buscador se envía el texto de hasta 6 documentos, tras enseñarte cuáles. Al buscar relaciones con IA,
  solo las fichas. Al buscar vencimientos con IA, el texto de los documentos que aceptes.
- Puedes excluir documentos sueltos o por palabras. Es una comprobación literal: revisa lo muy sensible a mano.
- Hay presupuesto mensual y máximo de consultas al día. El gasto se calcula con los precios que figuren en
  Configuración; la factura del proveedor es la que vale.
- Con Gemini, usa una cuenta de pago: en la gratuita Google aprovecha el contenido para mejorar sus productos.

## Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Base de datos (incluye el texto extraído, sin cifrar), configuración, copias, registro técnico | `%LOCALAPPDATA%\GestorDocumental` |
| Documentos | La biblioteca que elijas |
| Papelera e identificador de la biblioteca | `.gestor_documental` dentro de la biblioteca (no la borres) |

La variable `GESTOR_DOCUMENTAL_DATOS` permite usar otra carpeta de datos, por ejemplo para pruebas.

## Licencia

Copyright (C) 2026 DAVIDVG2K. Software libre con licencia [GNU AGPL 3.0](LICENSE): puedes usarlo, modificarlo y repartirlo, pero quien lo
reparta, modificado o no, debe ofrecer también su código con esta misma licencia. Se entrega sin ninguna garantía.

Se eligió esta licencia porque la usa PyMuPDF, que lee los PDF y las imágenes. Los demás componentes conservan la suya (PySide6, LGPL 3.0);
sus textos se instalan con el programa, en la carpeta `licencias`.

## Pruebas

    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python tests\ejecutar.py

Solo usan documentos ficticios en carpetas temporales. Incluyen procesos que mueren de verdad
a mitad de un movimiento.
