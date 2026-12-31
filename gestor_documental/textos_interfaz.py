"""Textos de la pantalla: español → (inglés, chino simplificado). `{0}`, `{1}`… son los datos, por orden."""

TEXTOS: dict[str, tuple[str, str]] = {
    "Permitir el análisis con IA en la nube": (
        "Allow analysis with cloud AI",
        "允许使用云端 AI 分析"),
    "Un término por línea, por ejemplo:\nconfidencial\ntestamento": (
        "One term per line, for example:\nconfidencial\ntestamento",
        "每行一个词，例如：\nconfidencial\ntestamento"),
    "Proveedor": (
        "Provider",
        "服务商"),
    "Modelo": (
        "Model",
        "模型"),
    "Ver disponibles": (
        "Show available",
        "查看可用模型"),
    "Borrar clave": (
        "Delete key",
        "删除密钥"),
    "Clave API": (
        "API key",
        "API 密钥"),
    "Precio por millón de tokens": (
        "Price per million tokens",
        "每百万 token 价格"),
    "entrada": (
        "input",
        "输入"),
    "salida": (
        "output",
        "输出"),
    "Presupuesto mensual": (
        "Monthly budget",
        "每月预算"),
    "consultas al día": (
        "requests per day",
        "次/天"),
    "a la vez": (
        "at a time",
        "个同时进行"),
    "Máximo de caracteres por documento": (
        "Maximum characters per document",
        "每个文档的最大字符数"),
    "No enviar si el nombre, la\ncarpeta o el texto contienen": (
        "Do not send if the name,\nfolder or text contains",
        "名称、文件夹或正文\n包含以下词时不发送"),
    "Guardar": (
        "Save",
        "保存"),
    "Caracteres": (
        "Characters",
        "字符数"),
    "Consulta": (
        "Request",
        "请求时间"),
    "Coste": (
        "Cost",
        "费用"),
    "Estado": (
        "Status",
        "状态"),
    "Tokens": (
        "Tokens",
        "Token"),
    "Este mes: {0} $ · Hoy: {1} consultas": (
        "This month: {0} $ · Today: {1} requests",
        "本月：{0} $ · 今天：{1} 次请求"),
    "Se envía a {0}: el nombre del archivo, el texto extraído, los nombres de tus carpetas (que pueden incluir nombres de personas) y tus últimas correcciones. No se envían los archivos ni las rutas del equipo.\n{1}": (
        "Sent to {0}: the file name, the extracted text, the names of your folders (which may include people's names) and your latest corrections. The files themselves and the paths on this computer are not sent.\n{1}",
        "发送给 {0} 的内容：文件名、提取的文字、您的文件夹名称（可能包含人名）以及您最近的更正。不会发送文件本身，也不会发送本机路径。\n{1}"),
    "Guardada en Windows (escribe otra para cambiarla)": (
        "Stored in Windows (type another one to change it)",
        "已保存在 Windows 中（输入新的即可更换）"),
    "Pega aquí la clave API": (
        "Paste the API key here",
        "在此粘贴 API 密钥"),
    "Escribe antes la clave API.": (
        "Enter the API key first.",
        "请先输入 API 密钥。"),
    "Conexión correcta: {0} modelos disponibles. Si eliges uno sin precio conocido, escribe tú su precio para que funcione el presupuesto.": (
        "Connection OK: {0} models available. If you choose one without a known price, enter its price yourself so that the budget works.",
        "连接成功：有 {0} 个可用模型。如果选择没有已知价格的模型，请自行填写价格，预算控制才能生效。"),
    "¿Borrar de Windows la clave de este proveedor?": (
        "Delete this provider's key from Windows?",
        "从 Windows 中删除该服务商的密钥？"),
    "Indica el modelo y sus precios: sin ellos no se puede controlar el gasto.": (
        "Enter the model and its prices: without them spending cannot be controlled.",
        "请填写模型及其价格：否则无法控制费用。"),
    "Al analizar, el texto de tus documentos saldrá de este ordenador hacia {0}.\n\n{1}\n\nSolo se enviarán los que analices tú. ¿Activarlo?": (
        "When you run an analysis, the text of your documents will leave this computer and go to {0}.\n\n{1}\n\nOnly the ones you choose to analyse will be sent. Turn it on?",
        "分析时，您文档的文字将离开本机发送给 {0}。\n\n{1}\n\n只会发送您选择分析的文档。是否启用？"),
    "Envío de documentos a la nube": (
        "Sending documents to the cloud",
        "向云端发送文档"),
    "Configuración de IA guardada.": (
        "AI settings saved.",
        "AI 设置已保存。"),
    "Editar vencimiento": (
        "Edit due date",
        "编辑到期日"),
    "Nuevo vencimiento": (
        "New due date",
        "新建到期日"),
    "Abrir el documento": (
        "Open the document",
        "打开文档"),
    "DD/MM/AAAA": (
        "DD/MM/YYYY",
        "日/月/年"),
    "Cada {0} meses": (
        "Every {0} months",
        "每 {0} 个月"),
    "{0} (lo general)": (
        "{0} (the general setting)",
        "{0}（通用设置）"),
    "Días antes de la fecha, separados por comas. 0 es el mismo día. Vacío: lo de Configuración.": (
        "Days before the date, separated by commas. 0 is the same day. Empty: the value in Settings.",
        "提前的天数，用逗号分隔。0 表示当天。留空则使用“设置”中的值。"),
    "Fecha": (
        "Date",
        "日期"),
    "Persona": (
        "Person",
        "人员"),
    "Qué vence": (
        "What is due",
        "到期事项"),
    "Avisar con (días)": (
        "Remind me (days before)",
        "提前提醒（天）"),
    "Notas": (
        "Notes",
        "备注"),
    "Se repite": (
        "Repeats",
        "重复"),
    "Guardar y confirmar": (
        "Save and confirm",
        "保存并确认"),
    "Volver": (
        "Back",
        "返回"),
    "Escribe la fecha como DD/MM/AAAA.": (
        "Enter the date as DD/MM/YYYY.",
        "请按 日/月/年 的格式输入日期，例如 31/12/2027。"),
    "Alertas y vencimientos": (
        "Alerts and due dates",
        "提醒与到期"),
    "El programa propone fechas; solo avisa de las que tú confirmas. Compruébalas en el documento, a la derecha.": (
        "The program suggests dates; it only reminds you of the ones you confirm. Check them in the document on the right.",
        "程序会建议日期，但只对您确认过的日期发出提醒。请对照右侧的文档核对。"),
    "Activas": (
        "Active",
        "进行中"),
    "Por confirmar": (
        "To be confirmed",
        "待确认"),
    "Confirmadas": (
        "Confirmed",
        "已确认"),
    "Resueltas": (
        "Resolved",
        "已处理"),
    "Canceladas": (
        "Cancelled",
        "已取消"),
    "Buscar con IA…": (
        "Search with AI…",
        "用 AI 查找…"),
    "Buscar vencimientos": (
        "Find due dates",
        "查找到期日"),
    "Mostrar": (
        "Show",
        "显示"),
    "Nueva…": (
        "New…",
        "新建…"),
    "Poner su fecha…": (
        "Enter its date…",
        "填写日期…"),
    "Documento": (
        "Document",
        "文档"),
    "Faltan": (
        "Time left",
        "剩余时间"),
    "Fiabilidad": (
        "Reliability",
        "可靠性"),
    "Abrir": (
        "Open",
        "打开"),
    "Editar…": (
        "Edit…",
        "编辑…"),
    "Devolver a pendiente": (
        "Back to pending",
        "恢复为待确认"),
    "Cancelar alerta": (
        "Cancel alert",
        "取消提醒"),
    "Confirmar": (
        "Confirm",
        "确认"),
    "Resuelta": (
        "Resolved",
        "已处理"),
    " y {0} más": (
        " and {0} more",
        "，另有 {0} 个"),
    "No se ha podido leer la caducidad de: {0}{1}.": (
        "The expiry date could not be read from: {0}{1}.",
        "无法读取以下文档的有效期：{0}{1}。"),
    "Clara": (
        "Clear",
        "清晰"),
    "Escrita por ti": (
        "Entered by you",
        "由您填写"),
    "Necesita revisión": (
        "Needs checking",
        "需要核对"),
    "vencimiento": (
        "due date",
        "个到期日"),
    "vencimientos": (
        "due dates",
        "个到期日"),
    ", {0} por confirmar.": (
        ", {0} to be confirmed.",
        "，{0} 个待确认。"),
    "No hay nada que mostrar. «Buscar vencimientos» lee tus documentos en este equipo, sin coste.": (
        "Nothing to show. “Find due dates” reads your documents on this computer, free of charge.",
        "没有可显示的内容。“查找到期日”会在本机读取您的文档，不产生费用。"),
    " Lo propone la IA.": (
        " Suggested by the AI.",
        " 由 AI 建议。"),
    "NECESITA REVISIÓN. ": (
        "NEEDS CHECKING. ",
        "需要核对。"),
    "\nNotas: {0}": (
        "\nNotes: {0}",
        "\n备注：{0}"),
    "\nAvisos: {0}.": (
        "\nReminders: {0}.",
        "\n提醒：{0}。"),
    "el mismo día": (
        "on the day",
        "当天"),
    "{0} días antes": (
        "{0} days before",
        "提前 {0} 天"),
    "Selecciona antes una fila.": (
        "Select a row first.",
        "请先选择一行。"),
    " por confirmar.": (
        " to be confirmed.",
        "待确认。"),
    "fecha nueva": (
        "new date",
        "个新日期"),
    "fechas nuevas": (
        "new dates",
        "个新日期"),
    "No se han encontrado fechas nuevas.": (
        "No new dates were found.",
        "没有找到新的日期。"),
    "\n\n{0} con problemas:\n": (
        "\n\n{0} with problems:\n",
        "\n\n{0}有问题：\n"),
    "documento": (
        "document",
        "个文档"),
    "documentos": (
        "documents",
        "个文档"),
    "{0} quedan fuera porque los has excluido de la IA.\n": (
        "{0} are left out because you excluded them from AI.\n",
        "有 {0} 个文档因您已设为不发送给 AI 而跳过。\n"),
    "No hay documentos nuevos que enviar a la IA.\n{0}": (
        "There are no new documents to send to the AI.\n{0}",
        "没有新的文档需要发送给 AI。\n{0}"),
    "\n… y {0} más": (
        "\n… and {0} more",
        "\n…另有 {0} 个"),
    "Se enviará a la IA el TEXTO de {0}:\n\n{1}\n\n{2}Coste máximo aproximado: {3} USD.\n\nLo que encuentre quedará por confirmar. ¿Continuar?": (
        "The TEXT of {0} will be sent to the AI:\n\n{1}\n\n{2}Approximate maximum cost: {3} USD.\n\nWhatever it finds will be left for you to confirm. Continue?",
        "将把 {0}的正文发送给 AI：\n\n{1}\n\n{2}预计最高费用：{3} 美元。\n\n找到的内容将等待您确认。是否继续？"),
    "Buscar vencimientos con IA": (
        "Find due dates with AI",
        "用 AI 查找到期日"),
    "Estas fechas no son seguras:\n\n{0}\n\n¿Las has comprobado en el documento?": (
        "These dates are not certain:\n\n{0}\n\nHave you checked them in the document?",
        "这些日期不确定：\n\n{0}\n\n您已对照文档核对过了吗？"),
    "Fechas por revisar": (
        "Dates to check",
        "需要核对的日期"),
    "Creada la siguiente: ": (
        "Next one created: ",
        "已创建下一次："),
    "Selecciona una sola fila para editarla.": (
        "Select a single row to edit it.",
        "请只选择一行进行编辑。"),
    "Esta alerta no está unida a ningún documento.": (
        "This alert is not linked to any document.",
        "此提醒没有关联任何文档。"),
    "Ver todo el texto de las columnas": (
        "Show the full text of the columns",
        "显示各列的完整内容"),
    "Volver al ancho automático": (
        "Back to automatic width",
        "恢复自动列宽"),
    "Clic para ordenar por esta columna; otro clic invierte el orden": (
        "Click to sort by this column; click again to reverse the order",
        "点击按此列排序；再次点击则反向排序"),
    "Error inesperado ({0}). El detalle técnico está en el registro.": (
        "Unexpected error ({0}). The technical details are in the log.",
        "意外错误（{0}）。技术细节已写入日志。"),
    "No se ha podido completar": (
        "Could not be completed",
        "未能完成"),
    "\n… y {0} más (ver Historial)": (
        "\n… and {0} more (see History)",
        "\n…另有 {0} 个（见“历史记录”）"),
    "Terminado con incidencias": (
        "Finished with problems",
        "已完成，但有问题"),
    "{0}: {1}. Con problemas: {2}.\n\n{3}{4}": (
        "{0}: {1}. With problems: {2}.\n\n{3}{4}",
        "{0}：{1}。有问题：{2}。\n\n{3}{4}"),
    "No se encuentra {0}. Usa «Comprobar integridad» en Recuperación.": (
        "{0} cannot be found. Use “Check integrity” in Recovery.",
        "找不到 {0}。请使用“恢复与回收站”中的“检查完整性”。"),
    "Es un programa o acceso directo: por seguridad no se ejecuta desde aquí. Se mostrará en el Explorador.": (
        "This is a program or a shortcut: for safety it is not run from here. It will be shown in Windows Explorer.",
        "这是程序或快捷方式：为安全起见不会从这里运行，将在资源管理器中显示。"),
    "Comparar": (
        "Compare",
        "比较"),
    "Cerrar": (
        "Close",
        "关闭"),
    "Se van a MOVER {0} archivo(s).\n\nDejarán de estar en:\n{1}\n\ny pasarán a:\n{2}\n\n¿Continuar?": (
        "{0} file(s) will be MOVED.\n\nThey will no longer be in:\n{1}\n\nand will go to:\n{2}\n\nContinue?",
        "将移动 {0} 个文件。\n\n它们将不再位于：\n{1}\n\n而会移到：\n{2}\n\n是否继续？"),
    "Los archivos saldrán de su carpeta actual": (
        "The files will leave their current folder",
        "文件将离开当前文件夹"),
    "Editar datos": (
        "Edit details",
        "编辑信息"),
    "Cambia los datos, no el archivo. Su nombre y su carpeta se cambian con «Renombrar…» y «Mover a…».": (
        "This changes the details, not the file. To change its name or folder use “Rename…” and “Move to…”.",
        "只更改信息，不更改文件。要更改名称或文件夹，请使用“重命名…”和“移动到…”。"),
    "Asunto": (
        "Subject",
        "主题"),
    "Tipo": (
        "Type",
        "类型"),
    "Organismo": (
        "Organisation",
        "机构"),
    "Personas": (
        "People",
        "人员"),
    "Ana Ruiz; Luis Gil (relacionada)": (
        "Ana Ruiz; Luis Gil (related)",
        "Ana Ruiz; Luis Gil (相关)"),
    "Cancelar": (
        "Cancel",
        "取消"),
    "Explorador documental": (
        "Document browser",
        "文档浏览"),
    "Los cambios que hagas en el Explorador de Windows se detectan al entrar aquí o con «Actualizar». Para ordenar la lista, haz clic en el título de una columna.": (
        "Changes you make in Windows Explorer are detected when you come here or with “Refresh”. To sort the list, click a column heading.",
        "您在 Windows 资源管理器中所做的更改，会在进入此页或点击“刷新”时检测到。点击列标题可排序。"),
    "Filtrar por nombre, carpeta, tipo, organismo o asunto…": (
        "Filter by name, folder, type, organisation or subject…",
        "按名称、文件夹、类型、机构或主题筛选…"),
    "Vencimiento…": (
        "Due date…",
        "到期日…"),
    "Relacionados…": (
        "Linked…",
        "关联文档…"),
    "Actualizar": (
        "Refresh",
        "刷新"),
    "Mostrar en el Explorador": (
        "Show in Explorer",
        "在资源管理器中显示"),
    "Editar datos…": (
        "Edit details…",
        "编辑信息…"),
    "Mover a…": (
        "Move to…",
        "移动到…"),
    "Renombrar…": (
        "Rename…",
        "重命名…"),
    "Enviar a la papelera": (
        "Send to bin",
        "移到回收站"),
    "añadidos": (
        "added",
        "个已添加"),
    "cambiados de sitio": (
        "moved elsewhere",
        "个已换位置"),
    "recuperados": (
        "recovered",
        "个已恢复"),
    "{0} ya no están en el disco": (
        "{0} are no longer on the disk",
        "{0} 个已不在磁盘上"),
    "{0} editados (pulsa «Actualizar» para revisarlos)": (
        "{0} edited (press “Refresh” to review them)",
        "{0} 个已被编辑（点击“刷新”查看）"),
    "{0} · Cambios externos: {1}": (
        "{0} · External changes: {1}",
        "{0} · 外部更改：{1}"),
    "{0} documento(s) tienen un contenido distinto del registrado:\n\n{1}\n\n¿Los has editado tú? Si aceptas, se registrará su versión actual. Si no, revísalos: podrían estar dañados.": (
        "{0} document(s) have different content from what was recorded:\n\n{1}\n\nDid you edit them? If you accept, their current version will be recorded. If not, check them: they may be damaged.",
        "{0} 个文档的内容与登记的不同：\n\n{1}\n\n是您编辑的吗？如果接受，将登记当前版本。如果不是，请检查：文件可能已损坏。"),
    "Documentos modificados": (
        "Modified documents",
        "已修改的文档"),
    " (se muestran los {0} primeros; usa el filtro)": (
        " (showing the first {0}; use the filter)",
        "（显示前 {0} 个；请使用筛选）"),
    "Selecciona un único documento para anotar cuándo vence.": (
        "Select a single document to note when it is due.",
        "请只选择一个文档来记录到期日。"),
    "Selecciona un único documento para ver los que están relacionados.": (
        "Select a single document to see the ones linked to it.",
        "请只选择一个文档来查看其关联文档。"),
    "Carpeta (puedes escribir una nueva):": (
        "Folder (you can type a new one):",
        "文件夹（可输入新的）："),
    "Mover documentos": (
        "Move documents",
        "移动文档"),
    "su carpeta actual en la biblioteca": (
        "their current folder in the library",
        "文档库中的当前文件夹"),
    "Movidos": (
        "Moved",
        "已移动"),
    "Selecciona un único documento para editar sus datos.": (
        "Select a single document to edit its details.",
        "请只选择一个文档来编辑信息。"),
    "Selecciona un único documento para renombrarlo.": (
        "Select a single document to rename it.",
        "请只选择一个文档来重命名。"),
    "Nuevo nombre:": (
        "New name:",
        "新名称："),
    "Renombrar": (
        "Rename",
        "重命名"),
    "¿Enviar {0} documento(s) a la papelera?\n\nPodrás restaurarlos desde Recuperación.": (
        "Send {0} document(s) to the bin?\n\nYou can restore them from Recovery.",
        "将 {0} 个文档移到回收站？\n\n您可以从“恢复与回收站”中还原。"),
    "Enviados a la papelera": (
        "Sent to the bin",
        "已移到回收站"),
    "Bandeja de entrada": (
        "Inbox",
        "收件箱"),
    "Biblioteca": (
        "Library",
        "文档库"),
    "Duplicados": (
        "Duplicates",
        "重复文件"),
    "«Idénticos» son el mismo archivo repetido. «Parecidos» puede ser el mismo papel escaneado dos veces, pero también dos documentos distintos hechos con el mismo modelo: compáralos antes de decidir. Nada se borra: lo de la biblioteca va a la papelera y lo de tu carpeta de origen no se toca.": (
        "“Identical” means the same file repeated. “Similar” may be the same paper scanned twice, but also two different documents made from the same template: compare them before deciding. Nothing is deleted: library files go to the bin, and those in your source folder are not touched.",
        "“完全相同”是同一文件的重复。“相似”可能是同一份纸张扫描了两次，也可能是用同一模板制作的两份不同文档：请先比较再决定。不会删除任何内容：文档库中的文件会移到回收站，来源文件夹中的文件不会改动。"),
    "Archivo": (
        "File",
        "文件"),
    "Carpeta": (
        "Folder",
        "文件夹"),
    "Dónde está": (
        "Where it is",
        "所在位置"),
    "Parecido": (
        "Similarity",
        "相似度"),
    "Tamaño": (
        "Size",
        "大小"),
    "Buscar duplicados": (
        "Find duplicates",
        "查找重复文件"),
    "Retirar repetidos idénticos de la bandeja…": (
        "Remove identical repeats from the inbox…",
        "从收件箱移除完全相同的重复项…"),
    "No son duplicados": (
        "Not duplicates",
        "不是重复文件"),
    "Retirar la seleccionada…": (
        "Remove the selected one…",
        "移除所选…"),
    "Son versiones…": (
        "They are versions…",
        "是不同版本…"),
    "Quedarme solo con esta…": (
        "Keep only this one…",
        "只保留这个…"),
    "No se han encontrado duplicados.": (
        "No duplicates were found.",
        "没有找到重复文件。"),
    "Idénticos": (
        "Identical",
        "完全相同"),
    "Parecidos": (
        "Similar",
        "相似"),
    "{0} · {1} archivos": (
        "{0} · {1} files",
        "{0} · {1} 个文件"),
    "Grupos idénticos: {0} · Parecidos: {1}. «Buscar duplicados» examina también lo que se haya añadido desde la última búsqueda.": (
        "Identical groups: {0} · Similar: {1}. “Find duplicates” also examines anything added since the last search.",
        "完全相同的组：{0} · 相似的组：{1}。“查找重复文件”也会检查上次查找之后新增的内容。"),
    "Selecciona archivos de un solo grupo.": (
        "Select files from a single group.",
        "请选择同一组中的文件。"),
    "Selecciona un único archivo.": (
        "Select a single file.",
        "请只选择一个文件。"),
    "¿No volver a avisar de que estos archivos se parecen?\n\n{0}": (
        "Stop reporting that these files look alike?\n\n{0}",
        "以后不再提示这些文件相似？\n\n{0}"),
    "Selecciona dos documentos distintos que ya estén en la biblioteca (con Ctrl).": (
        "Select two different documents that are already in the library (with Ctrl).",
        "请选择已在文档库中的两个不同文档（按住 Ctrl）。"),
    "Se guardarán los dos y quedarán enlazados así:\n\nVersión anterior: {0}\nVersión posterior: {1}\n\nSi el orden no es ese, luego puedes cambiarlo en «Relaciones» → «Corregir». ¿Continuar?": (
        "Both will be kept and linked like this:\n\nEarlier version: {0}\nLater version: {1}\n\nIf the order is wrong, you can change it afterwards in “Links” → “Correct”. Continue?",
        "两个文档都会保留，并按如下方式关联：\n\n较早版本：{0}\n较新版本：{1}\n\n如果顺序不对，之后可在“关联”→“更正”中修改。是否继续？"),
    "Tiene que quedar al menos una copia de cada grupo.": (
        "At least one copy of each group must remain.",
        "每组至少要保留一份。"),
    "\n\n⚠ No son archivos idénticos. Comprueba antes que lo que retiras no contiene nada que falte en lo que se queda.": (
        "\n\n⚠ These files are not identical. First check that what you remove contains nothing missing from what stays.",
        "\n\n⚠ 这些文件并不完全相同。请先确认要移除的文件中没有保留文件所缺少的内容。"),
    "Se queda:\n{0}\n\nSe retira:\n{1}\n\nLo de la biblioteca irá a la papelera. Lo de la bandeja se marcará como rechazado y el archivo seguirá en su carpeta.{2}\n\n¿Continuar?": (
        "Stays:\n{0}\n\nRemoved:\n{1}\n\nLibrary files will go to the bin. Inbox files will be marked as rejected and stay in their folder.{2}\n\nContinue?",
        "保留：\n{0}\n\n移除：\n{1}\n\n文档库中的文件会移到回收站。收件箱中的文件会标记为已拒绝，文件仍留在原文件夹。{2}\n\n是否继续？"),
    "Retirados": (
        "Removed",
        "已移除"),
    "No hay archivos idénticos repetidos en la bandeja.": (
        "There are no identical repeats in the inbox.",
        "收件箱中没有完全相同的重复文件。"),
    "Hay {0} archivos de la bandeja que son copia exacta de otro que se queda:\n\n{1}\n\nSe marcarán como rechazados. No se borra ni se mueve ningún archivo de tu carpeta de origen. ¿Continuar?": (
        "There are {0} inbox files that are an exact copy of another one that stays:\n\n{1}\n\nThey will be marked as rejected. No file in your source folder is deleted or moved. Continue?",
        "收件箱中有 {0} 个文件与另一个将保留的文件完全相同：\n\n{1}\n\n它们将标记为已拒绝。不会删除或移动来源文件夹中的任何文件。是否继续？"),
    "{0} archivos repetidos retirados de la bandeja.": (
        "{0} repeated files removed from the inbox.",
        "已从收件箱移除 {0} 个重复文件。"),
    "Historial de operaciones": (
        "Operation history",
        "操作历史"),
    "Todo lo que el programa ha hecho con tus archivos (últimas 500 operaciones).": (
        "Everything the program has done with your files (last 500 operations).",
        "程序对您的文件所做的一切（最近 500 次操作）。"),
    "Destino": (
        "Destination",
        "目标位置"),
    "Lote": (
        "Batch",
        "批次"),
    "Motivo": (
        "Reason",
        "原因"),
    "Operación": (
        "Operation",
        "操作"),
    "Origen": (
        "Source",
        "原位置"),
    "Resultado": (
        "Result",
        "结果"),
    "Selecciona una operación para ver todos sus datos.": (
        "Select an operation to see all its details.",
        "选择一项操作以查看全部信息。"),
    "Deshacer todo el lote": (
        "Undo the whole batch",
        "撤销整个批次"),
    "Deshacer operación": (
        "Undo operation",
        "撤销操作"),
    "Operación {0} ({1}) · {2}\nResultado: {3}\nDe: {4}\nA: {5}\nSHA-256: {6}": (
        "Operation {0} ({1}) · {2}\nResult: {3}\nFrom: {4}\nTo: {5}\nSHA-256: {6}",
        "操作 {0}（{1}）· {2}\n结果：{3}\n从：{4}\n到：{5}\nSHA-256：{6}"),
    "Selecciona una única operación completada de incorporación, copia, movimiento, papelera o restauración.": (
        "Select a single completed operation of type addition, copy, move, bin or restore.",
        "请只选择一项已完成的加入、复制、移动、回收站或还原操作。"),
    "¿Deshacer la operación {0}?\n\nEl archivo volverá a:\n{1}": (
        "Undo operation {0}?\n\nThe file will go back to:\n{1}",
        "撤销操作 {0}？\n\n文件将回到：\n{1}"),
    "la papelera (el original no se movió)": (
        "the bin (the original was not moved)",
        "回收站（原文件没有移动过）"),
    "{0}\n\n¿Deshacer de todos modos conservando la versión modificada?": (
        "{0}\n\nUndo anyway, keeping the modified version?",
        "{0}\n\n仍要撤销并保留修改后的版本吗？"),
    "Selecciona una operación que pertenezca a un lote.": (
        "Select an operation that belongs to a batch.",
        "请选择属于某个批次的操作。"),
    "¿Deshacer todas las operaciones del lote {0}?": (
        "Undo all the operations in batch {0}?",
        "撤销批次 {0} 中的所有操作？"),
    "Deshechas": (
        "Undone",
        "已撤销"),
    "Inicio": (
        "Home",
        "首页"),
    "Resumen": (
        "Summary",
        "概览"),
    "Estadísticas": (
        "Statistics",
        "统计"),
    "Operaciones recientes": (
        "Recent operations",
        "最近的操作"),
    "Próximos vencimientos": (
        "Upcoming due dates",
        "即将到期"),
    "Documentos": (
        "Documents",
        "文档数"),
    "Repartir por": (
        "Break down by",
        "统计方式"),
    "Hay una reorganización a medias ({0} de {1}). Entra en «Reorganización» para continuarla o deshacerla.": (
        "A reorganisation is unfinished ({0} of {1}). Go to “Reorganise” to continue or undo it.",
        "有一次整理尚未完成（{0}/{1}）。请到“整理”中继续或撤销。"),
    "Consultas": (
        "Requests",
        "请求次数"),
    "Mes": (
        "Month",
        "月份"),
    "{0} $ en total.": (
        "{0} $ in total.",
        "共 {0} $。"),
    "Un documento de varias personas cuenta en cada una.": (
        "A document with several people counts once for each.",
        "涉及多人的文档会为每个人各计一次。"),
    "{0} documentos, {1}.": (
        "{0} documents, {1}.",
        "{0} 个文档，{1}。"),
    "Nada entra en la biblioteca hasta que lo apruebas. Al aprobar se guarda una copia y el original se queda donde está.": (
        "Nothing enters the library until you approve it. Approving saves a copy, and the original stays where it is.",
        "未经您批准，任何文件都不会进入文档库。批准时会保存一份副本，原文件留在原处。"),
    "Carpeta propuesta": (
        "Suggested folder",
        "建议的文件夹"),
    "Confianza": (
        "Confidence",
        "可信度"),
    "Nombre nuevo": (
        "New name",
        "新名称"),
    "Mostrar también rechazados y ya incorporados": (
        "Also show rejected and already added",
        "同时显示已拒绝和已加入的"),
    "Más acciones": (
        "More actions",
        "更多操作"),
    "Repetir el análisis (tiene coste)": (
        "Repeat the analysis (has a cost)",
        "重新分析（会产生费用）"),
    "Ver qué se enviaría a la IA": (
        "See what would be sent to the AI",
        "查看将发送给 AI 的内容"),
    "Posponer": (
        "Postpone",
        "推迟"),
    "Rechazar": (
        "Reject",
        "拒绝"),
    "No enviar nunca a la IA": (
        "Never send to the AI",
        "永不发送给 AI"),
    "Devolver a pendientes": (
        "Back to pending",
        "恢复为待处理"),
    "Aprobar y MOVER (quita el original)…": (
        "Approve and MOVE (removes the original)…",
        "批准并移动（不保留原文件）…"),
    "Analizar con IA": (
        "Analyse with AI",
        "用 AI 分析"),
    "Aprobar confianza alta…": (
        "Approve high confidence…",
        "批准高可信度的…"),
    "Aprobar y copiar": (
        "Approve and copy",
        "批准并复制"),
    "Puedes escribir una subcarpeta nueva, por ejemplo 06_VIVIENDA/Luz": (
        "You can type a new subfolder, for example 06_VIVIENDA/Luz",
        "可输入新的子文件夹，例如 06_VIVIENDA/Luz"),
    "Nombre que tendrá en la biblioteca. El original no se cambia al copiar.": (
        "The name it will have in the library. Copying does not change the original.",
        "在文档库中使用的名称。复制时不会更改原文件。"),
    "Nombre": (
        "Name",
        "名称"),
    "{0}: no se ha guardado un dato. ": (
        "{0}: one detail was not saved. ",
        "{0}：有一项信息未保存。"),
    "Selecciona un archivo": (
        "Select a file",
        "请选择一个文件"),
    "{0} archivos seleccionados": (
        "{0} files selected",
        "已选择 {0} 个文件"),
    "Escribe una carpeta para usarla en todos, o déjala vacía para respetar la propuesta de cada uno.": (
        "Type a folder to use it for all of them, or leave it empty to keep the suggestion for each one.",
        "输入文件夹可用于全部所选文件；留空则保留各自的建议。"),
    "Confianza: {0}": (
        "Confidence: {0}",
        "可信度：{0}"),
    "Motivo: {0}": (
        "Reason: {0}",
        "原因：{0}"),
    "Resumen: {0}": (
        "Summary: {0}",
        "摘要：{0}"),
    "⚠ El nombre no dice qué es: rellena el tipo y el asunto, o escribe tú un nombre.": (
        "⚠ The name does not say what it is: fill in the type and subject, or type a name yourself.",
        "⚠ 名称没有说明内容：请填写类型和主题，或自行输入名称。"),
    "⚠ La fecha es dudosa: compruébala.": (
        "⚠ The date is doubtful: check it.",
        "⚠ 日期不确定：请核对。"),
    "Con los datos que has escrito se guardará como:\n\n{0}/{1}\n\n¿Aprobar?": (
        "With the details you entered it will be saved as:\n\n{0}/{1}\n\nApprove?",
        "根据您填写的信息，将保存为：\n\n{0}/{1}\n\n是否批准？"),
    "Buscando archivos…": (
        "Looking for files…",
        "正在查找文件…"),
    "{0} archivos": (
        "{0} files",
        "{0} 个文件"),
    "se muestran {0}": (
        "showing {0}",
        "显示 {0} 个"),
    "{0} todavía copiándose o bloqueados": (
        "{0} still being copied or locked",
        "{0} 个仍在复制或被占用"),
    "escribe tu nombre en Configuración para que lo tuyo vaya a 01_PERSONAL": (
        "enter your name in Settings so that your own documents go to 01_PERSONAL",
        "请在“设置”中填写您的姓名，您本人的文档才会归入 01_PERSONAL"),
    "Selecciona antes uno o varios archivos.": (
        "Select one or more files first.",
        "请先选择一个或多个文件。"),
    "Contenido que se enviaría a la IA": (
        "Content that would be sent to the AI",
        "将发送给 AI 的内容"),
    "Se volverán a enviar {0} documento(s) a la IA, con su coste, y se sustituirán las propuestas actuales. ¿Continuar?": (
        "{0} document(s) will be sent to the AI again, at a cost, and the current suggestions will be replaced. Continue?",
        "将再次把 {0} 个文档发送给 AI（会产生费用），并替换现有建议。是否继续？"),
    "No hay archivos pendientes de analizar en la selección.": (
        "There are no files waiting to be analysed in the selection.",
        "所选内容中没有待分析的文件。"),
    "Se enviará el texto de {0} documentos al proveedor de IA. Coste máximo aproximado: {1} USD. Puedes pausar con «Cancelar» y seguir luego. ¿Continuar?": (
        "The text of {0} documents will be sent to the AI provider. Approximate maximum cost: {1} USD. You can pause with “Cancel” and carry on later. Continue?",
        "将把 {0} 个文档的文字发送给 AI 服务商。预计最高费用：{1} 美元。可点击“取消”暂停，以后再继续。是否继续？"),
    "Analizados": (
        "Analysed",
        "已分析"),
    "la biblioteca": (
        "the library",
        "文档库"),
    "No hay propuestas de confianza alta con fecha segura.": (
        "There are no high-confidence suggestions with a certain date.",
        "没有日期确定的高可信度建议。"),
    "Se copiarán a la biblioteca {0} documentos:\n\n{1}{2}\n\n¿Aprobar?": (
        "{0} documents will be copied to the library:\n\n{1}{2}\n\nApprove?",
        "将把 {0} 个文档复制到文档库：\n\n{1}{2}\n\n是否批准？"),
    "Incorporados": (
        "Added",
        "已加入"),
    "Gestor documental inteligente": (
        "Smart document manager",
        "智能文档管理器"),
    "Reorganización": (
        "Reorganise",
        "整理"),
    "Buscador inteligente": (
        "Smart search",
        "智能搜索"),
    "Cronología": (
        "Timeline",
        "时间线"),
    "Relaciones": (
        "Links",
        "关联"),
    "Historial": (
        "History",
        "历史记录"),
    "Recuperación y papelera": (
        "Recovery and bin",
        "恢复与回收站"),
    "Configuración": (
        "Settings",
        "设置"),
    "Manual de uso": (
        "User manual",
        "使用手册"),
    "La copia de los documentos ha terminado con {0} problemas. Ábrela en «Recuperación y papelera» y pulsa «Copiar ahora» para verlos.": (
        "The document backup finished with {0} problems. Open it in “Recovery and bin” and press “Back up now” to see them.",
        "文档备份已完成，但有 {0} 个问题。请在“恢复与回收站”中点击“立即备份”查看。"),
    "No se ha podido copiar los documentos: {0}": (
        "The documents could not be backed up: {0}",
        "无法备份文档：{0}"),
    "No se ha podido abrir el manual. Debería estar en {0}": (
        "The manual could not be opened. It should be at {0}",
        "无法打开手册。它应位于 {0}"),
    "Listo": (
        "Ready",
        "就绪"),
    "Trabajando…": (
        "Working…",
        "处理中…"),
    "Hay una operación en curso. Espera a que termine o cancélala antes de cerrar.": (
        "An operation is in progress. Wait for it to finish or cancel it before closing.",
        "有操作正在进行。请等待完成或先取消，再关闭程序。"),
    "Gestor documental": (
        "Document manager",
        "文档管理器"),
    "Gestor documental: vencimientos": (
        "Document manager: due dates",
        "文档管理器：到期提醒"),
    "Las personas nuevas aparecen como propuestas al aprobar documentos. Dos personas pueden llamarse igual: tú decides si se unen.": (
        "New people appear as suggestions when you approve documents. Two people can have the same name: you decide whether to merge them.",
        "批准文档时，新的人员会作为建议出现。两个人可能同名：是否合并由您决定。"),
    "Alias": (
        "Aliases",
        "别名"),
    "Familia": (
        "Family",
        "家庭关系"),
    "Posible duplicada de": (
        "Possible duplicate of",
        "可能与此人重复"),
    "Papel": (
        "Role",
        "角色"),
    "Selecciona una persona para ver su cronología.": (
        "Select a person to see their timeline.",
        "选择一个人以查看其时间线。"),
    "Cambiar titular / relacionada": (
        "Switch holder / related",
        "切换 持有人/相关人"),
    "Separar a otra persona…": (
        "Split off to another person…",
        "分离给另一个人…"),
    "Añadir alias…": (
        "Add alias…",
        "添加别名…"),
    "Familiar…": (
        "Relative…",
        "亲属…"),
    "Unir con…": (
        "Merge with…",
        "合并…"),
    "Cronología de {0}": (
        "Timeline of {0}",
        "{0} 的时间线"),
    "{0} (nº {1}, {2} doc.)": (
        "{0} (no. {1}, {2} docs)",
        "{0}（编号 {1}，{2} 个文档）"),
    "Nombre completo:": (
        "Full name:",
        "全名："),
    "Nueva persona": (
        "New person",
        "新建人员"),
    "Añadir alias": (
        "Add alias",
        "添加别名"),
    "Otra forma en que aparece su nombre:": (
        "Another way their name appears:",
        "姓名的另一种写法："),
    "Unir personas": (
        "Merge people",
        "合并人员"),
    "«{0}» es la misma persona que:": (
        "“{0}” is the same person as:",
        "“{0}”与以下是同一人："),
    "Los documentos y alias de «{0}» pasarán a «{1}». ¿Son la misma persona?": (
        "The documents and aliases of “{0}” will go to “{1}”. Are they the same person?",
        "“{0}”的文档和别名将归入“{1}”。他们是同一个人吗？"),
    "Relación familiar": (
        "Family relationship",
        "家庭关系"),
    "«{0}» es familiar de:": (
        "“{0}” is a relative of:",
        "“{0}”的亲属是："),
    "«{0}» es … de «{1}» (madre, hijo…):": (
        "“{0}” is the … of “{1}” (mother, son…):",
        "“{0}”是“{1}”的…（母亲、儿子…）："),
    "Selecciona los documentos que pertenecen a otra persona.": (
        "Select the documents that belong to another person.",
        "请选择属于另一个人的文档。"),
    "Los {0} documentos elegidos pasarán a una persona nueva. Nombre:": (
        "The {0} chosen documents will go to a new person. Name:",
        "所选的 {0} 个文档将归入新的人员。姓名："),
    "Separar": (
        "Split off",
        "分离"),
    "Cargando…": (
        "Loading…",
        "正在加载…"),
    "No se puede mostrar.": (
        "Cannot be shown.",
        "无法显示。"),
    "Vista previa": (
        "Preview",
        "预览"),
    "Enviado": (
        "Sent",
        "移入时间"),
    "Ubicación anterior": (
        "Previous location",
        "原位置"),
    "Papelera": (
        "Bin",
        "回收站"),
    "Eliminar definitivamente…": (
        "Delete permanently…",
        "永久删除…"),
    "Restaurar": (
        "Restore",
        "还原"),
    "Situación": (
        "Situation",
        "情况"),
    "Compara el índice con los archivos reales leyendo su contenido. No modifica nada.": (
        "Compares the index with the actual files by reading their content. It changes nothing.",
        "读取文件内容，将索引与实际文件进行比较。不做任何更改。"),
    "Ajustar el índice…": (
        "Adjust the index…",
        "调整索引…"),
    "Integridad": (
        "Integrity",
        "完整性"),
    "Comprobar integridad": (
        "Check integrity",
        "检查完整性"),
    "Operaciones en revisión": (
        "Operations to review",
        "待检查的操作"),
    "Casos en los que el programa no pudo decidir con seguridad. No se ha borrado nada: revisa ambas rutas y, si hace falta, comprueba la integridad para actualizar el índice.": (
        "Cases where the program could not decide safely. Nothing has been deleted: check both paths and, if needed, check integrity to update the index.",
        "程序无法安全判断的情况。没有删除任何内容：请检查两个路径，必要时运行“检查完整性”以更新索引。"),
    "Copia": (
        "Copy",
        "复制"),
    "Copias del índice": (
        "Index backups",
        "索引备份"),
    "Contienen índice, metadatos, historial y configuración; no los documentos.": (
        "They contain the index, details, history and settings; not the documents.",
        "包含索引、信息、历史和设置；不包含文档本身。"),
    "Restaurar desde un archivo…": (
        "Restore from a file…",
        "从文件还原…"),
    "Restaurar esta copia…": (
        "Restore this backup…",
        "还原此备份…"),
    "Crear copia ahora": (
        "Create backup now",
        "立即创建备份"),
    " días": (
        " days",
        " 天"),
    "Solo cuando yo lo pida": (
        "Only when I ask",
        "仅在我要求时"),
    "Archivo y problema": (
        "File and problem",
        "文件与问题"),
    "Copiar sola al abrir el programa, cada": (
        "Back up automatically when opening the program, every",
        "打开程序时自动备份，每隔"),
    "Elegir carpeta…": (
        "Choose folder…",
        "选择文件夹…"),
    "Copia de los documentos": (
        "Document backup",
        "文档备份"),
    "Guarda en otra carpeta, mejor en un disco externo, todos los documentos de la biblioteca como archivos normales, y una copia del índice. Solo se copia lo nuevo. Lo que quites de la biblioteca no se borra de la copia: pasa a su carpeta «Retirados».": (
        "Saves all the library documents as ordinary files in another folder, preferably on an external drive, plus a copy of the index. Only new items are copied. Anything you remove from the library is not deleted from the backup: it goes to its “Retirados” folder.",
        "将文档库中的所有文档以普通文件形式保存到另一个文件夹（最好在外接硬盘上），并附带索引副本。只复制新增内容。您从文档库移除的内容不会从备份中删除，而是移到备份的“Retirados”文件夹。"),
    "Comprobar la copia": (
        "Check the backup",
        "检查备份"),
    "Recuperar los que faltan…": (
        "Recover missing ones…",
        "恢复缺失的文档…"),
    "Copiar ahora": (
        "Back up now",
        "立即备份"),
    "Desconocida": (
        "Unknown",
        "未知"),
    "Restaurados": (
        "Restored",
        "已还原"),
    "Eliminación definitiva": (
        "Permanent deletion",
        "永久删除"),
    "Vas a borrar {0} documento(s) del disco. El programa NO podrá recuperarlos\ny solo quedarán en la copia de los documentos, si la has hecho.\n\nEscribe ELIMINAR para continuar:": (
        "You are about to delete {0} document(s) from the disk. The program will NOT be able to recover them,\nand they will only remain in the document backup, if you have made one.\n\nType DELETE to continue:",
        "即将从磁盘删除 {0} 个文档。程序将无法恢复它们，\n只有您做过文档备份时，备份中才会保留。\n\n请输入 DELETE 以继续："),
    "ELIMINAR": (
        "DELETE",
        "DELETE"),
    "Falta: no está en el disco": (
        "Missing: not on the disk",
        "缺失：不在磁盘上"),
    "Contenido distinto del registrado": (
        "Content differs from what was recorded",
        "内容与登记的不同"),
    "Movido fuera del programa (antes {0})": (
        "Moved outside the program (previously {0})",
        "在程序之外被移动（原为 {0}）"),
    "Sin registrar en el índice": (
        "Not recorded in the index",
        "未登记在索引中"),
    "Vuelve a estar en el disco": (
        "Back on the disk",
        "重新出现在磁盘上"),
    "No se puede leer": (
        "Cannot be read",
        "无法读取"),
    "{0} archivos comprobados. ": (
        "{0} files checked. ",
        "已检查 {0} 个文件。"),
    "Todo correcto.": (
        "Everything is correct.",
        "一切正常。"),
    "{0} diferencias.": (
        "{0} differences.",
        "{0} 处差异。"),
    "Se añadirán al índice {0} archivos y se actualizará la ruta de {1}. {2} quedarán marcados como ausentes.\n\nNo se moverá ni borrará ningún archivo. ¿Continuar?": (
        "{0} files will be added to the index and the path of {1} will be updated. {2} will be marked as missing.\n\nNo file will be moved or deleted. Continue?",
        "将向索引添加 {0} 个文件，更新 {1} 个文件的路径，并将 {2} 个标记为缺失。\n\n不会移动或删除任何文件。是否继续？"),
    "{0} archivos tienen un contenido distinto del registrado.\n\nSi los has editado tú, acepta el cambio. Si no, responde No y revísalos: podrían estar dañados.\n\n¿Aceptar su contenido actual?": (
        "{0} files have different content from what was recorded.\n\nIf you edited them, accept the change. If not, answer No and check them: they may be damaged.\n\nAccept their current content?",
        "{0} 个文件的内容与登记的不同。\n\n如果是您编辑的，请接受更改。如果不是，请选择“否”并检查：文件可能已损坏。\n\n接受当前内容吗？"),
    "Índice ajustado: {0} cambios. Vuelve a comprobar para confirmarlo.": (
        "Index adjusted: {0} changes. Check again to confirm.",
        "索引已调整：{0} 处更改。请再次检查以确认。"),
    "Copia creada y verificada.": (
        "Backup created and verified.",
        "备份已创建并验证。"),
    "El índice y el historial volverán al momento de esa copia. Tus documentos no se tocan.\n\nAntes se guardará una copia del estado actual. ¿Continuar?": (
        "The index and the history will go back to the moment of that backup. Your documents are not touched.\n\nA backup of the current state will be saved first. Continue?",
        "索引和历史记录将回到该备份的时间点。您的文档不会改动。\n\n会先保存当前状态的备份。是否继续？"),
    "Copia restaurada. Comprueba ahora la integridad para detectar los cambios posteriores a esa copia.": (
        "Backup restored. Now check integrity to detect changes made after that backup.",
        "备份已还原。请检查完整性，以发现该备份之后的更改。"),
    "Copia del índice": (
        "Index backup",
        "索引备份"),
    "Copias (*.zip)": (
        "Backups (*.zip)",
        "备份 (*.zip)"),
    "Todavía no has elegido dónde guardarla. Hasta entonces, tus documentos solo están en la biblioteca.": (
        "You have not chosen where to keep it yet. Until then, your documents are only in the library.",
        "您还没有选择备份位置。在此之前，您的文档只存在于文档库中。"),
    "No se encuentra {0}. ¿Está conectado el disco?": (
        "{0} cannot be found. Is the drive connected?",
        "找不到 {0}。硬盘已连接吗？"),
    "Aún no hay una copia completa.": (
        "There is no complete backup yet.",
        "还没有完整的备份。"),
    "En {0}\n": (
        "In {0}\n",
        "位于 {0}\n"),
    "Última copia completa: {0}": (
        "Last complete backup: {0}",
        "上次完整备份：{0}"),
    "Dónde guardar la copia de los documentos": (
        "Where to keep the document backup",
        "选择文档备份的保存位置"),
    "Esa carpeta está en el mismo disco que la biblioteca. Sirve contra borrados, pero no si el disco se estropea.": (
        "That folder is on the same drive as the library. It protects against deletions, but not if the drive fails.",
        "该文件夹与文档库在同一硬盘上。可防误删，但硬盘损坏时无法保护。"),
    "Copiados y comprobados: {0}. Sin cambios: {1}. Cambiados de sitio: {2}. Apartados en «Retirados»: {3}.": (
        "Copied and checked: {0}. Unchanged: {1}. Relocated: {2}. Set aside in “Retirados”: {3}.",
        "已复制并核对：{0}。无变化：{1}。更改位置：{2}。移到“Retirados”：{3}。"),
    "\n\n{0}; están en la lista.": (
        "\n\n{0}; see the list.",
        "\n\n{0}；详见列表。"),
    "archivo no se ha podido copiar": (
        "file could not be copied",
        "个文件无法复制"),
    "archivos no se han podido copiar": (
        "files could not be copied",
        "个文件无法复制"),
    "documento correcto": (
        "document is correct",
        "个文档正确"),
    "documentos correctos": (
        "documents are correct",
        "个文档正确"),
    "{0} en la copia.": (
        "{0} in the backup.",
        "备份中有 {0}。"),
    " {0} con problemas: pulsa «Copiar ahora» para volver a copiarlos.": (
        " {0} with problems: press “Back up now” to copy them again.",
        " {0} 个有问题：点击“立即备份”重新复制。"),
    "No falta en la biblioteca ningún documento que esté en la copia.": (
        "No document in the backup is missing from the library.",
        "备份中的文档在文档库中都存在。"),
    "Faltan en la biblioteca y están en la copia:\n\n{0}\n\n¿Volver a ponerlos en su sitio? No se sustituye ningún archivo.": (
        "Missing from the library but present in the backup:\n\n{0}\n\nPut them back in place? No file is replaced.",
        "文档库中缺失，但备份中存在：\n\n{0}\n\n要放回原处吗？不会替换任何文件。"),
    " Con problemas: {0}.": (
        " With problems: {0}.",
        " 有问题：{0}。"),
    "Recuperados: {0}.": (
        "Recovered: {0}.",
        "已恢复：{0}。"),
    "sin fecha": (
        "no date",
        "无日期"),
    "Enlazar con otro documento": (
        "Link to another document",
        "关联到另一个文档"),
    "Escribe parte del nombre, la carpeta o el tipo…": (
        "Type part of the name, folder or type…",
        "输入名称、文件夹或类型的一部分…"),
    "Fecha doc.": (
        "Doc. date",
        "文档日期"),
    "El que elijas…": (
        "The one you choose…",
        "您选择的文档…"),
    "Enlazar": (
        "Link",
        "关联"),
    "Documentos relacionados": (
        "Linked documents",
        "关联文档"),
    "Qué es": (
        "What it is",
        "关系"),
    "Enlazar con otro…": (
        "Link to another…",
        "关联其他文档…"),
    "No están relacionados": (
        "Not linked",
        "没有关联"),
    "Fecha del documento: {0}.": (
        "Document date: {0}.",
        "文档日期：{0}。"),
    "⚠ No es la última versión. La más reciente es «{0}».": (
        "⚠ This is not the latest version. The most recent is “{0}”.",
        "⚠ 这不是最新版本。最新的是“{0}”。"),
    "Es la versión más reciente.": (
        "This is the most recent version.",
        "这是最新版本。"),
    "Todavía no tiene documentos relacionados. Puedes enlazarlo a mano o buscarlos en «Relaciones».": (
        "It has no linked documents yet. You can link it by hand or look for them in “Links”.",
        "还没有关联文档。可以手动关联，或在“关联”中查找。"),
    "Documentos del mismo asunto y versiones de un mismo documento. El programa propone y tú decides. Aquí nunca se mueve, sustituye ni borra ningún archivo.": (
        "Documents about the same matter and versions of the same document. The program suggests and you decide. No file is ever moved, replaced or deleted here.",
        "同一事项的文档，以及同一文档的不同版本。程序提出建议，由您决定。这里不会移动、替换或删除任何文件。"),
    "Por revisar": (
        "To review",
        "待检查"),
    "Todas": (
        "All",
        "全部"),
    "Buscar relaciones": (
        "Find links",
        "查找关联"),
    "Del documento": (
        "Of the document",
        "对应文档"),
    "Corregir": (
        "Correct",
        "更正"),
    "Solo están relacionados": (
        "They are only related",
        "仅有关联"),
    "El primero es una versión posterior del segundo": (
        "The first is a later version of the second",
        "第一个是第二个的较新版本"),
    "El primero es una versión anterior del segundo": (
        "The first is an earlier version of the second",
        "第一个是第二个的较早版本"),
    "Abrir los dos": (
        "Open both",
        "打开两个"),
    "Relacionado": (
        "Related",
        "有关联"),
    "Versión posterior": (
        "Later version",
        "较新版本"),
    "{0} en la lista.": (
        "{0} in the list.",
        "列表中有 {0} 项。"),
    "No hay nada que mostrar. «Buscar relaciones» no tiene coste; con IA se encuentran más.": (
        "Nothing to show. “Find links” is free; with AI more are found.",
        "没有可显示的内容。“查找关联”不产生费用；使用 AI 可找到更多。"),
    " Lo propone el programa.": (
        " Suggested by the program.",
        " 由程序建议。"),
    " para revisar.": (
        " to review.",
        "待检查。"),
    "No se han encontrado relaciones nuevas.": (
        "No new links were found.",
        "没有找到新的关联。"),
    "propuesta nueva": (
        "new suggestion",
        "个新建议"),
    "propuestas nuevas": (
        "new suggestions",
        "个新建议"),
    "La IA ya ha revisado todos los documentos con datos. No hay nada nuevo que enviar.": (
        "The AI has already reviewed every document with details. There is nothing new to send.",
        "AI 已检查过所有有信息的文档，没有新内容需要发送。"),
    "Se enviarán a la IA {0} y, para compararlas, las de otros ya revisados: tipo, asunto, emisor, fecha, personas, nombre del archivo y resumen. No se envía su contenido.\n\n": (
        "{0} will be sent to the AI and, for comparison, those of others already reviewed: type, subject, issuer, date, people, file name and summary. Their content is not sent.\n\n",
        "将向 AI 发送 {0}，并附上已检查过的其他文档的信息以便比较：类型、主题、签发方、日期、人员、文件名和摘要。不会发送文档正文。\n\n"),
    "ficha de documento": (
        "document record",
        "个文档的信息"),
    "fichas de documentos": (
        "document records",
        "个文档的信息"),
    "{0} quedan fuera porque los has excluido de la IA o no se ha podido leer su texto para comprobarlo.\n": (
        "{0} are left out because you excluded them from AI or their text could not be read to check it.\n",
        "有 {0} 个被跳过，因为您已设为不发送给 AI，或无法读取其文字进行核查。\n"),
    "Coste máximo aproximado: {0} USD.\n\n¿Continuar?": (
        "Approximate maximum cost: {0} USD.\n\nContinue?",
        "预计最高费用：{0} 美元。\n\n是否继续？"),
    "{0} ya estaban confirmadas. ¿Quitarlas de todos modos? No se volverán a proponer.": (
        "{0} were already confirmed. Remove them anyway? They will not be suggested again.",
        "其中 {0} 项已确认。仍要移除吗？以后不会再建议。"),
    "Selecciona una sola fila para corregirla.": (
        "Select a single row to correct it.",
        "请只选择一行进行更正。"),
    "Mover, renombrar o unir una carpeta": (
        "Move, rename or merge a folder",
        "移动、重命名或合并文件夹"),
    "Pasa a ser": (
        "Becomes",
        "变为"),
    "Preparar el plan": (
        "Prepare the plan",
        "准备方案"),
    "Elige una carpeta que ya exista para unirlas, o escribe una nueva para renombrarla o cambiarla de sitio (por ejemplo 06_VIVIENDA/Luz). Todavía no se moverá nada.": (
        "Choose an existing folder to merge them, or type a new one to rename or relocate it (for example 06_VIVIENDA/Luz). Nothing will be moved yet.",
        "选择已有文件夹即可合并；输入新文件夹则重命名或更改位置（例如 06_VIVIENDA/Luz）。现在还不会移动任何内容。"),
    "Prepara un plan para ordenar lo que ya está en la biblioteca. Primero ves qué pasaría; no se mueve nada hasta que lo apruebas, y después se puede deshacer entero.": (
        "Prepares a plan to tidy up what is already in the library. First you see what would happen; nothing is moved until you approve it, and afterwards it can all be undone.",
        "为整理文档库中的现有内容准备方案。您先查看结果；未经批准不会移动任何内容，之后也可以全部撤销。"),
    "Continuar": (
        "Continue",
        "继续"),
    "Dejarlo como está": (
        "Leave it as it is",
        "保持现状"),
    "Deshacer entera…": (
        "Undo it all…",
        "全部撤销…"),
    "Proponer mejoras": (
        "Suggest improvements",
        "建议改进"),
    "Mover o unir una carpeta…": (
        "Move or merge a folder…",
        "移动或合并文件夹…"),
    "Carpeta actual": (
        "Current folder",
        "当前文件夹"),
    "Carpeta nueva": (
        "New folder",
        "新文件夹"),
    "Comprobación": (
        "Check",
        "检查"),
    "Pulsa «Proponer mejoras» para revisar la biblioteca. No tiene coste: no usa la IA.": (
        "Press “Suggest improvements” to review the library. It is free: it does not use AI.",
        "点击“建议改进”检查文档库。不产生费用：不使用 AI。"),
    "Quitar las carpetas que queden vacías (nunca las principales)": (
        "Remove folders left empty (never the main ones)",
        "移除变空的文件夹（主文件夹除外）"),
    "Ejecutar lo marcado…": (
        "Carry out the ticked ones…",
        "执行勾选的更改…"),
    "No volver a proponer": (
        "Do not suggest again",
        "不再建议"),
    "Marcar o desmarcar todo": (
        "Tick or untick all",
        "全选或全不选"),
    "Ver resultado previsto": (
        "See the expected result",
        "查看预期结果"),
    "Última reorganización ({0}): {1}, {2} de {3} documentos movidos.": (
        "Last reorganisation ({0}): {1}, {2} of {3} documents moved.",
        "上次整理（{0}）：{1}，已移动 {2}/{3} 个文档。"),
    " Decide qué hacer con ella antes de empezar otra.": (
        " Decide what to do with it before starting another.",
        " 开始新的整理之前，请先决定如何处理它。"),
    "La biblioteca está ordenada: no hay nada que proponer.": (
        "The library is tidy: there is nothing to suggest.",
        "文档库井然有序，没有需要建议的内容。"),
    "(la misma)": (
        "(the same)",
        "（不变）"),
    "(el mismo)": (
        "(the same)",
        "（不变）"),
    "Correcto": (
        "Correct",
        "正常"),
    "{0} de {1} cambios marcados.": (
        "{0} of {1} changes ticked.",
        "已勾选 {0}/{1} 项更改。"),
    " {0} no se pueden hacer: mira la columna «Comprobación».": (
        " {0} cannot be done: see the “Check” column.",
        " {0} 项无法执行：请看“检查”列。"),
    " Selecciona una fila para ver el motivo.": (
        " Select a row to see the reason.",
        " 选择一行可查看原因。"),
    " Los dudosos aparecen sin marcar: revísalos.": (
        " Doubtful ones appear unticked: check them.",
        " 不确定的项目默认不勾选：请核对。"),
    "De: {0}/{1}\nA: {2}/{3}\n{4}. {5}": (
        "From: {0}/{1}\nTo: {2}/{3}\n{4}. {5}",
        "从：{0}/{1}\n到：{2}/{3}\n{4}。{5}"),
    "Selecciona antes las filas que no quieres volver a ver.": (
        "First select the rows you do not want to see again.",
        "请先选择以后不想再看到的行。"),
    "{0}: {1} → {2} documentos": (
        "{0}: {1} → {2} documents",
        "{0}：{1} → {2} 个文档"),
    "… y {0} carpetas más": (
        "… and {0} more folders",
        "…另有 {0} 个文件夹"),
    "Ninguna carpeta gana ni pierde documentos: solo cambian nombres.": (
        "No folder gains or loses documents: only names change.",
        "各文件夹的文档数量不变：只更改名称。"),
    "Resultado previsto": (
        "Expected result",
        "预期结果"),
    "Comprobación superada. Se van a cambiar {0} documentos de carpeta o de nombre:\n\n{1}\n\nAntes se hará una copia de seguridad del índice y después se podrá deshacer todo. ¿Ejecutar?": (
        "Check passed. {0} documents will change folder or name:\n\n{1}\n\nA backup of the index will be made first, and afterwards everything can be undone. Go ahead?",
        "检查通过。将更改 {0} 个文档的文件夹或名称：\n\n{1}\n\n会先备份索引，之后可以全部撤销。是否执行？"),
    "Aprobar la reorganización": (
        "Approve the reorganisation",
        "批准整理"),
    "Terminado y verificado: {0} documentos en su nuevo sitio.": (
        "Finished and verified: {0} documents in their new place.",
        "已完成并验证：{0} 个文档已在新位置。"),
    "Movidos y verificados": (
        "Moved and verified",
        "已移动并验证"),
    "Lo ya movido se queda en su sitio nuevo y el resto donde está. ¿Continuar?": (
        "What has already moved stays in its new place and the rest stays where it is. Continue?",
        "已移动的留在新位置，其余的保持原处。是否继续？"),
    "Los documentos movidos volverán a la carpeta y al nombre que tenían. ¿Deshacer la reorganización?": (
        "The moved documents will go back to the folder and name they had. Undo the reorganisation?",
        "已移动的文档将恢复原来的文件夹和名称。撤销这次整理吗？"),
    "Devueltos": (
        "Put back",
        "已放回"),
    "Reorganización deshecha: {0} documentos devueltos a su sitio.": (
        "Reorganisation undone: {0} documents put back in place.",
        "整理已撤销：{0} 个文档已放回原处。"),
    "Escribe como hablas: «última analítica de Ana», «facturas de luz de 2025», «contrato del piso». Busca también dentro del texto de los documentos.": (
        "“Search” is free and looks for Spanish words, because your documents are in Spanish: “pasaporte Ana”, “factura luz 2025”. To write in English, use “Search or ask with AI”.",
        "“搜索”不产生费用，但因为文档是西班牙语的，只能查找西班牙语词语，例如“pasaporte Ana”、“factura luz 2025”。要用中文输入，请使用“用 AI 搜索或提问”。"),
    "¿Qué documento buscas?": (
        "Which document are you looking for?",
        "您在找哪个文档？"),
    "Buscar o preguntar con IA": (
        "Search or ask with AI",
        "用 AI 搜索或提问"),
    "Entiende mejor la frase y puede responder preguntas. Tiene un pequeño coste.": (
        "Understands the sentence better, in any language, and can answer questions. It has a small cost.",
        "能更好地理解句子（可用任何语言），并能回答问题。会产生少量费用。"),
    "Buscar": (
        "Search",
        "搜索"),
    "Por qué aparece": (
        "Why it appears",
        "出现原因"),
    "Leer documentos pendientes": (
        "Read pending documents",
        "读取未读文档"),
    "Leer ": (
        "Read ",
        "读取 "),
    "documento pendiente": (
        "pending document",
        "个未读文档"),
    "documentos pendientes": (
        "pending documents",
        "个未读文档"),
    "Hasta que se lean, solo se encuentran por su nombre y su ficha. Se hace en tu equipo.": (
        "Until they are read, they are only found by their name and details. This is done on your computer.",
        "在读取之前，只能按名称和信息找到它们。读取在您的电脑上进行。"),
    "He entendido: {0}": (
        "Understood as: {0}",
        "理解为：{0}"),
    "Parece una pregunta. Estos son los documentos; para que te la responda, pulsa «Buscar o preguntar con IA».": (
        "This looks like a question. These are the documents; to get an answer, press “Search or ask with AI”.",
        "这看起来是一个问题。以下是相关文档；要得到回答，请点击“用 AI 搜索或提问”。"),
    " (se muestran los {0} primeros)": (
        " (showing the first {0})",
        "（显示前 {0} 个）"),
    "No se ha encontrado nada. Prueba con otra palabra o con menos.": (
        "Nothing was found. Try another word, or fewer words.",
        "没有找到。请换一个词或减少词语。"),
    "Interpretando la búsqueda…": (
        "Interpreting the search…",
        "正在理解搜索内容…"),
    "Para responder haría falta leer algún documento, y no hay ninguno con texto que se pueda enviar.": (
        "Answering would require reading some document, and there is none with text that can be sent.",
        "回答需要读取文档，但没有可发送文字的文档。"),
    "\n\n{0} más no se enviarán porque los has excluido de la IA.": (
        "\n\n{0} more will not be sent because you excluded them from AI.",
        "\n\n另有 {0} 个不会发送，因为您已设为不发送给 AI。"),
    "Para responder se enviará a la IA el texto de estos documentos:\n\n{0}{1}\n\nCoste máximo aproximado: {2} USD. ¿Continuar?": (
        "To answer, the text of these documents will be sent to the AI:\n\n{0}{1}\n\nApproximate maximum cost: {2} USD. Continue?",
        "为了回答，将把以下文档的文字发送给 AI：\n\n{0}{1}\n\n预计最高费用：{2} 美元。是否继续？"),
    "Consultar los documentos": (
        "Consult the documents",
        "查阅文档"),
    "Leyendo los documentos para responder…": (
        "Reading the documents to answer…",
        "正在阅读文档以便回答…"),
    "No he encontrado la respuesta en tus documentos. {0}": (
        "I have not found the answer in your documents. {0}",
        "在您的文档中没有找到答案。{0}"),
    "Abrir {0}": (
        "Open {0}",
        "打开 {0}"),
    "  ⚠ Esta cita no aparece tal cual en el documento: compruébala.": (
        "  ⚠ This quotation does not appear word for word in the document: check it.",
        "  ⚠ 这段引文与文档原文不完全一致：请核对。"),
    "Respuesta de la IA a partir de tus documentos. Comprueba el original antes de fiarte de un dato importante.": (
        "AI answer based on your documents. Check the original before relying on anything important.",
        "AI 根据您的文档作出的回答。重要信息请先核对原件。"),
    "Selecciona antes un documento.": (
        "Select a document first.",
        "请先选择一个文档。"),
    "Leídos: {0}. No se han podido leer {1}:\n\n": (
        "Read: {0}. {1} could not be read:\n\n",
        "已读取：{0}。有 {1} 个无法读取：\n\n"),
    "Configuración inicial": (
        "Initial setup",
        "初始设置"),
    "Bienvenido al gestor documental": (
        "Welcome to the document manager",
        "欢迎使用文档管理器"),
    "Elige la carpeta donde dejas los documentos por organizar y la carpeta que será tu biblioteca definitiva. En la biblioteca se crearán las carpetas temáticas iniciales (01_PERSONAL, 02_FAMILIA…). Ahora no se moverá ningún documento.": (
        "Choose the folder where you leave documents to be organised and the folder that will be your permanent library. The initial topic folders (01_PERSONAL, 02_FAMILIA…) will be created in the library, with Spanish names. No document will be moved now.",
        "请选择存放待整理文档的文件夹，以及作为正式文档库的文件夹。文档库中会创建初始主题文件夹（01_PERSONAL、02_FAMILIA…），名称为西班牙语。现在不会移动任何文档。"),
    "Carpeta de origen": (
        "Source folder",
        "来源文件夹"),
    "Elegir…": (
        "Choose…",
        "选择…"),
    "Empezar": (
        "Start",
        "开始"),
    "Salir": (
        "Exit",
        "退出"),
    "Elige las dos carpetas.": (
        "Choose both folders.",
        "请选择这两个文件夹。"),
    "Nombre y apellidos": (
        "First name and surnames",
        "姓名"),
    "Tus documentos personales irán a 01_PERSONAL y los de los demás, a 02_FAMILIA": (
        "Your personal documents will go to 01_PERSONAL and other people's to 02_FAMILIA",
        "您本人的文档归入 01_PERSONAL，其他人的归入 02_FAMILIA"),
    "Cambiar…": (
        "Change…",
        "更改…"),
    "Migrar…": (
        "Migrate…",
        "迁移…"),
    "Segunda ubicación de copias": (
        "Second backup location",
        "第二备份位置"),
    "Quitar": (
        "Remove",
        "移除"),
    "Copias automáticas que se conservan": (
        "Automatic backups to keep",
        "保留的自动备份数量"),
    "Días entre copias automáticas": (
        "Days between automatic backups",
        "自动备份间隔天数"),
    "Tu nombre completo": (
        "Your full name",
        "您的全名"),
    "Separa tus documentos de los de tu familia. No se envía a la IA.": (
        "Separates your documents from your family's. It is not sent to the AI.",
        "用于区分您和家人的文档。不会发送给 AI。"),
    "Detectar automáticamente los archivos nuevos de la carpeta de origen": (
        "Automatically detect new files in the source folder",
        "自动检测来源文件夹中的新文件"),
    "Datos internos del programa: {0}": (
        "Internal program data: {0}",
        "程序内部数据：{0}"),
    "Mostrar notificaciones de Windows mientras el programa está abierto": (
        "Show Windows notifications while the program is open",
        "程序打开时显示 Windows 通知"),
    "Avisar también al iniciar Windows, sin abrir el programa": (
        "Also remind me when Windows starts, without opening the program",
        "Windows 启动时也提醒，无需打开程序"),
    "Días antes de cada vencimiento, separados por comas. 0 es el mismo día.": (
        "Days before each due date, separated by commas. 0 is the same day.",
        "每个到期日之前的天数，用逗号分隔。0 表示当天。"),
    "Al entrar en Windows se consultan tus vencimientos, se enseña el aviso si toca y se cierra. No se queda en marcha. Añade una entrada al inicio de tu usuario de Windows, que se quita al desmarcarla.": (
        "When you sign in to Windows your due dates are checked, a reminder is shown if needed, and it closes. It does not stay running. It adds an entry to your Windows user's startup, which is removed when you untick the box.",
        "登录 Windows 时会检查到期日，需要时显示提醒，然后关闭，不会一直运行。它会在您的 Windows 用户启动项中添加一项，取消勾选即可移除。"),
    "Carpetas y copias": (
        "Folders and backups",
        "文件夹与备份"),
    "Inteligencia artificial": (
        "Artificial intelligence",
        "人工智能"),
    "Avisos": (
        "Reminders",
        "提醒"),
    "(ninguna)": (
        "(none)",
        "（无）"),
    "ATENCIÓN: vas a cambiar la ubicación de toda tu biblioteca.\n\nAfecta a referencias, índice, historial y organización. Se hará así:\n  1. Comprobar el espacio disponible.\n  2. Copia de seguridad del índice.\n  3. Copiar y verificar todos los archivos.\n  4. Cambiar a la nueva carpeta.\n\nLa carpeta actual NO se borra y puedes cancelar mientras se copia. ¿Continuar?": (
        "WARNING: you are about to change the location of your whole library.\n\nThis affects references, index, history and organisation. It will be done like this:\n  1. Check the available space.\n  2. Back up the index.\n  3. Copy and verify all the files.\n  4. Switch to the new folder.\n\nThe current folder is NOT deleted and you can cancel while copying. Continue?",
        "注意：即将更改整个文档库的位置。\n\n这会影响引用、索引、历史和组织方式。步骤如下：\n  1. 检查可用空间。\n  2. 备份索引。\n  3. 复制并验证所有文件。\n  4. 切换到新文件夹。\n\n不会删除当前文件夹，复制过程中可以取消。是否继续？"),
    "Cambio de biblioteca": (
        "Change of library",
        "更改文档库"),
    "Nueva carpeta (debe estar vacía)": (
        "New folder (must be empty)",
        "新文件夹（必须为空）"),
    "La biblioteca pasará a:\n{0}\n\n¿Empezar la migración?": (
        "The library will move to:\n{0}\n\nStart the migration?",
        "文档库将迁移到：\n{0}\n\n开始迁移吗？"),
    "{0} archivos copiados y verificados.\n\nLa carpeta anterior sigue en {1}. Bórrala tú cuando estés seguro.": (
        "{0} files copied and verified.\n\nThe previous folder is still at {1}. Delete it yourself when you are sure.",
        "已复制并验证 {0} 个文件。\n\n原文件夹仍在 {1}。确认无误后请自行删除。"),
    "({0} de {1}) {2}": (
        "({0} of {1}) {2}",
        "（{0}/{1}）{2}"),
    "Tus documentos por la fecha que figura en ellos, no por la del archivo. Los que no tienen fecha van aparte.": (
        "Your documents by the date written on them, not the file's date. Those without a date are listed separately.",
        "按文档上写明的日期排列，而不是文件日期。没有日期的单独列出。"),
    "Palabras del asunto, el nombre o el resumen": (
        "Words from the subject, name or summary",
        "主题、名称或摘要中的词语"),
    "DD/MM/AAAA o un año": (
        "DD/MM/YYYY or a year",
        "日/月/年 或年份"),
    "Categoría": (
        "Category",
        "类别"),
    "Desde": (
        "From",
        "从"),
    "Hasta": (
        "To",
        "到"),
    "Quitar filtros": (
        "Clear filters",
        "清除筛选"),
    "Incorporado": (
        "Added",
        "加入时间"),
    "Empezar por los más antiguos": (
        "Oldest first",
        "从最早的开始"),
    "Cualquiera": (
        "Any",
        "任意"),
    "Sin fecha en el documento": (
        "No date in the document",
        "文档中没有日期"),
    " con fecha": (
        " with a date",
        "有日期"),
    "{0} sin ella (puedes ponérsela con «Editar datos…» en el Explorador documental)": (
        "{0} without one (you can add it with “Edit details…” in the Document browser)",
        "{0} 个没有日期（可在“文档浏览”中用“编辑信息…”填写）"),
    "con un periodo elegido no salen los que no tienen fecha": (
        "with a period chosen, those without a date are not shown",
        "选择时间段后，不显示没有日期的文档"),
    "«{0}» no es una fecha válida y no se aplica": (
        "“{0}” is not a valid date and is not applied",
        "“{0}”不是有效日期，未应用"),
    "se muestran los {0} primeros": (
        "showing the first {0}",
        "显示前 {0} 个"),
    "Confirmada": (
        "Confirmed",
        "已确认"),
    "Cancelada": (
        "Cancelled",
        "已取消"),
    "Caducidad de DNI": (
        "DNI (ID card) expiry",
        "DNI（身份证）到期"),
    "Caducidad de pasaporte": (
        "Passport expiry",
        "护照到期"),
    "Caducidad de permiso de conducir": (
        "Driving licence expiry",
        "驾照到期"),
    "Renovación de seguro": (
        "Insurance renewal",
        "保险续保"),
    "ITV": (
        "ITV (vehicle inspection)",
        "ITV（车辆年检）"),
    "Fin de contrato": (
        "End of contract",
        "合同到期"),
    "Fin de garantía": (
        "End of warranty",
        "保修到期"),
    "Revisión periódica": (
        "Periodic check",
        "定期检查"),
    "Plazo administrativo": (
        "Administrative deadline",
        "行政期限"),
    "No se repite": (
        "Does not repeat",
        "不重复"),
    "Cada mes": (
        "Every month",
        "每月"),
    "Cada 3 meses": (
        "Every 3 months",
        "每 3 个月"),
    "Cada 6 meses": (
        "Every 6 months",
        "每 6 个月"),
    "Cada año": (
        "Every year",
        "每年"),
    "Cada 2 años": (
        "Every 2 years",
        "每 2 年"),
    "Cada 4 años": (
        "Every 4 years",
        "每 4 年"),
    "Cada 5 años": (
        "Every 5 years",
        "每 5 年"),
    "Cada 10 años": (
        "Every 10 years",
        "每 10 年"),
    "Datos corregidos": (
        "Details corrected",
        "信息已更正"),
    "Carpeta vacía retirada": (
        "Empty folder removed",
        "已移除空文件夹"),
    "En revisión": (
        "Under review",
        "待检查"),
    "Reversión": (
        "Reversal",
        "撤销"),
    "Incorporación": (
        "Addition",
        "加入"),
    "Movimiento": (
        "Move",
        "移动"),
    "Restauración": (
        "Restore",
        "还原"),
    "Eliminación": (
        "Deletion",
        "删除"),
    "Registro": (
        "Registration",
        "登记"),
    "Reubicación": (
        "Relocation",
        "位置变更"),
    "Actualización": (
        "Update",
        "更新"),
    "Migración": (
        "Migration",
        "迁移"),
    "Ausencia": (
        "Missing",
        "缺失"),
    "Reaparición": (
        "Reappearance",
        "重新出现"),
    "Registrada": (
        "Recorded",
        "已登记"),
    "Copiada": (
        "Copied",
        "已复制"),
    "Publicada": (
        "Published",
        "已就位"),
    "Completada": (
        "Completed",
        "已完成"),
    "Fallida": (
        "Failed",
        "失败"),
    "Revertida": (
        "Reverted",
        "已撤销"),
    "usuario": (
        "user",
        "用户"),
    "Gasto de IA por mes": (
        "AI spending by month",
        "每月 AI 费用"),
    "Carpeta principal": (
        "Main folder",
        "主文件夹"),
    "Tipo de documento": (
        "Document type",
        "文档类型"),
    "Organismo o empresa": (
        "Organisation or company",
        "机构或公司"),
    "Año del documento": (
        "Document year",
        "文档年份"),
    "(sin dato)": (
        "(no data)",
        "（无数据）"),
    "(raíz)": (
        "(root)",
        "（根目录）"),
    "Documentos organizados": (
        "Organised documents",
        "已整理的文档"),
    "Pendientes en la entrada": (
        "Waiting in the inbox",
        "收件箱待处理"),
    "Vencidos o en 30 días": (
        "Overdue or within 30 days",
        "已过期或 30 天内到期"),
    "Fechas por confirmar": (
        "Dates to confirm",
        "待确认的日期"),
    "Grupos de duplicados": (
        "Groups of duplicates",
        "重复文件组"),
    "En la papelera": (
        "In the bin",
        "回收站中"),
    "Operaciones fallidas": (
        "Failed operations",
        "失败的操作"),
    "Gasto de IA este mes": (
        "AI spending this month",
        "本月 AI 费用"),
    "Pendiente": (
        "Pending",
        "待处理"),
    "Propuesta lista": (
        "Suggestion ready",
        "建议已就绪"),
    "Error": (
        "Error",
        "错误"),
    "Excluido de la IA": (
        "Excluded from AI",
        "不发送给 AI"),
    "Pospuesto": (
        "Postponed",
        "已推迟"),
    "Rechazado": (
        "Rejected",
        "已拒绝"),
    "Ya en la biblioteca": (
        "Already in the library",
        "已在文档库中"),
    "titular": (
        "holder",
        "持有人"),
    "relacionada": (
        "related",
        "相关"),
    "Titular": (
        "Holder",
        "持有人"),
    "Relacionada": (
        "Related",
        "相关"),
    "Alta": (
        "High",
        "高"),
    "Media": (
        "Medium",
        "中"),
    "Baja": (
        "Low",
        "低"),
    "Propuesta": (
        "Suggested",
        "建议"),
    "Selecciona un documento para verlo aquí.": (
        "Select a document to see it here.",
        "选择一个文档即可在此查看。"),
    "Es una versión posterior": (
        "It is a later version",
        "是较新版本"),
    "Es una versión anterior": (
        "It is an earlier version",
        "是较早版本"),
    "Versión anterior": (
        "Earlier version",
        "较早版本"),
    "a medias": (
        "unfinished",
        "未完成"),
    "terminada": (
        "finished",
        "已完成"),
    "deshecha": (
        "undone",
        "已撤销"),
    "cerrada sin terminar": (
        "closed unfinished",
        "未完成即关闭"),
    "Manual": (
        "Manual",
        "手动"),
    "Correcta": (
        "Successful",
        "成功"),
    "En curso": (
        "In progress",
        "进行中"),
    "Versión {0}": (
        "Version {0}",
        "版本 {0}"),
    "Buscar actualizaciones": (
        "Check for updates",
        "检查更新"),
    "No hay ninguna versión más reciente.": (
        "There is no newer version.",
        "没有更新的版本。"),
    "Hay una versión nueva: {0}. Tienes la {1}.\n\nSe abrirá la página de descarga. Descarga el instalador, cierra el programa y ábrelo: tus documentos y tu configuración se conservan.\n\n¿Abrir la página?": (
        "There is a new version: {0}. You have {1}.\n\nThe download page will open. Download the installer, close the program and run it: your documents and settings are kept.\n\nOpen the page?",
        "有新版本：{0}。您当前的版本是 {1}。\n\n将打开下载页面。请下载安装程序，关闭本程序后运行它：您的文档和设置都会保留。\n\n是否打开页面？"),
    "Automatica": (
        "Automatic",
        "自动"),
    "Antes de restaurar": (
        "Before restoring",
        "还原之前"),
    "Con documentos": (
        "With the documents",
        "随文档备份"),
    "Antes de migrar": (
        "Before migrating",
        "迁移之前"),
    "Antes de reorganizar": (
        "Before reorganising",
        "整理之前"),
    "Antes de actualizar": (
        "Before updating",
        "更新之前"),
    "El archivo no está en su sitio.": (
        "The file is not in its place.",
        "文件不在原位置。"),
    "El archivo está vacío.": (
        "The file is empty.",
        "文件为空。"),
    "No hay vista previa para este archivo. Ábrelo para verlo.": (
        "There is no preview for this file. Open it to see it.",
        "此文件没有预览。请打开查看。"),
}
