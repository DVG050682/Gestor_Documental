"""Mensajes que redacta el programa y que se guardan en español.

Español → (inglés, chino simplificado). `{0}` es un dato que no se toca; `{0#}`, un número o una fecha; `{0*}`, otro mensaje de
esta lista; `{0@}`, otro mensaje sin puntuación; `{0;}`, varios separados por «; ».
"""

MENSAJES: dict[str, tuple[str, str]] = {
    "Claude Opus 5.6 exige que Anthropic conserve los datos 30 días.": (
        "Claude Opus 5.6 requires Anthropic to keep the data for 30 days.",
        "Claude Opus 5.6 要求 Anthropic 将数据保留 30 天。"),
    "Se pide a OpenAI que no almacene las respuestas; puede conservar registros de seguridad según sus condiciones.": (
        "OpenAI is asked not to store the responses; it may keep security logs under its terms.",
        "已要求 OpenAI 不存储回答；它可能根据其条款保留安全日志。"),
    "ATENCIÓN: en el nivel gratuito Google usa lo que envías para mejorar sus productos. Para documentos personales utiliza una cuenta de pago.": (
        "WARNING: on the free tier Google uses what you send to improve its products. For personal documents use a paid account.",
        "注意：使用免费版时，Google 会用您发送的内容改进其产品。个人文档请使用付费账户。"),
    "El proveedor de IA configurado no existe.": (
        "The configured AI provider does not exist.",
        "所设置的 AI 服务商不存在。"),
    "El análisis con IA está desactivado. Actívalo en Configuración.": (
        "AI analysis is turned off. Turn it on in Settings.",
        "AI 分析未启用。请在“设置”中启用。"),
    "Falta la clave API del proveedor. Añádela en Configuración.": (
        "The provider's API key is missing. Add it in Settings.",
        "缺少服务商的 API 密钥。请在“设置”中添加。"),
    "Se ha alcanzado el máximo de consultas de hoy (Configuración).": (
        "Today's maximum number of requests has been reached (Settings).",
        "已达到今天的请求上限（见“设置”）。"),
    "La consulta superaría el presupuesto mensual de {0} USD (gastado: {1}).": (
        "The request would exceed the monthly budget of {0} USD (spent: {1}).",
        "此请求将超出每月 {0} 美元的预算（已用：{1}）。"),
    "Error inesperado al consultar la IA ({0}).": (
        "Unexpected error when querying the AI ({0}).",
        "请求 AI 时发生意外错误（{0}）。"),
    "El programa se cerró durante la consulta": (
        "The program was closed during the request",
        "请求过程中程序被关闭"),
    "La IA ha devuelto una respuesta que no se puede interpretar.": (
        "The AI returned a response that cannot be interpreted.",
        "AI 返回的内容无法解析。"),
    "El proveedor ha rechazado la clave API o no tiene permisos.": (
        "The provider rejected the API key or it lacks permissions.",
        "服务商拒绝了 API 密钥，或密钥权限不足。"),
    "La cuenta del proveedor no tiene saldo.": (
        "The provider account has no credit.",
        "服务商账户余额不足。"),
    "El modelo configurado no existe o no está disponible para tu cuenta.": (
        "The configured model does not exist or is not available for your account.",
        "所设置的模型不存在，或您的账户无法使用。"),
    "El proveedor ha limitado las solicitudes o la cuenta no tiene saldo. Inténtalo más tarde.": (
        "The provider has limited requests or the account has no credit. Try again later.",
        "服务商限制了请求，或账户余额不足。请稍后再试。"),
    "El servicio del proveedor falla en este momento. Inténtalo más tarde.": (
        "The provider's service is failing right now. Try again later.",
        "服务商的服务目前出现故障。请稍后再试。"),
    "El proveedor ha rechazado la solicitud (código {0}).": (
        "The provider rejected the request (code {0}).",
        "服务商拒绝了请求（代码 {0}）。"),
    "El proveedor de IA ha tardado demasiado en responder.": (
        "The AI provider took too long to answer.",
        "AI 服务商响应超时。"),
    "No hay conexión con el proveedor de IA. El resto del programa sigue funcionando.": (
        "There is no connection to the AI provider. The rest of the program still works.",
        "无法连接 AI 服务商。程序的其他功能仍可使用。"),
    "La IA ha declinado responder sobre este contenido.": (
        "The AI declined to answer about this content.",
        "AI 拒绝就此内容作答。"),
    "La respuesta de la IA ha quedado incompleta ({0}).": (
        "The AI response was incomplete ({0}).",
        "AI 的回答不完整（{0}）。"),
    "La respuesta de la IA no tiene el formato esperado.": (
        "The AI response does not have the expected format.",
        "AI 的回答不符合预期格式。"),
    "La carpeta propuesta no era válida.": (
        "The suggested folder was not valid.",
        "建议的文件夹无效。"),
    "El documento dice: «{0}»": (
        "The document says: “{0}”",
        "文档写道：“{0}”"),
    "CALCULADA por la IA porque el documento dice: «{0}»": (
        "CALCULATED by the AI because the document says: “{0}”",
        "由 AI 推算，因为文档写道：“{0}”"),
    "La IA no ha completado la respuesta ({0*}).": (
        "The AI did not complete the response ({0*}).",
        "AI 未完成回答（{0*}）。"),
    "sin motivo": (
        "no reason given",
        "未说明原因"),
    "La respuesta de la IA ha quedado incompleta.": (
        "The AI response was incomplete.",
        "AI 的回答不完整。"),
    "dentro de {0#} días": (
        "in {0#} days",
        "{0#} 天后"),
    "hace {0#} días": (
        "{0#} days ago",
        "{0#} 天前"),
    "Escribe los días de antelación separados por comas, por ejemplo: 60, 30, 7, 0.": (
        "Enter the days in advance separated by commas, for example: 60, 30, 7, 0.",
        "请输入提前的天数，用逗号分隔，例如：60, 30, 7, 0。"),
    " (por confirmar)": (
        " (to be confirmed)",
        "（待确认）"),
    "{0*}: {1#}, {2*} (por confirmar)": (
        "{0*}: {1#}, {2*} (to be confirmed)",
        "{0*}：{1#}，{2*}（待确认）"),
    "⚠ {0*}: {1#}, {2*} (por confirmar)": (
        "⚠ {0*}: {1#}, {2*} (to be confirmed)",
        "⚠ {0*}：{1#}，{2*}（待确认）"),
    "{0*}: {1#}, {2*}": (
        "{0*}: {1#}, {2*}",
        "{0*}：{1#}，{2*}"),
    "⚠ {0*}: {1#}, {2*}": (
        "⚠ {0*}: {1#}, {2*}",
        "⚠ {0*}：{1#}，{2*}"),
    "venció {0*}": (
        "expired {0*}",
        "{0*}已到期"),
    "hoy": (
        "today",
        "今天"),
    "mañana": (
        "tomorrow",
        "明天"),
    "ayer": (
        "yesterday",
        "昨天"),
    "Búsqueda en pausa: {0#} de {1#}. Lo encontrado se conserva.": (
        "Search paused: {0#} of {1#}. What was found is kept.",
        "查找已暂停：{0#}/{1#}。已找到的内容会保留。"),
    "Buscando fechas: {0#} de {1#}": (
        "Looking for dates: {0#} of {1#}",
        "正在查找日期：{0#}/{1#}"),
    "Búsqueda en pausa. Las propuestas encontradas se conservan.": (
        "Search paused. The suggestions found are kept.",
        "查找已暂停。已找到的建议会保留。"),
    "Buscando fechas con IA: {0#} de {1#}": (
        "Looking for dates with AI: {0#} of {1#}",
        "正在用 AI 查找日期：{0#}/{1#}"),
    "Escribe qué vence.": (
        "Enter what is due.",
        "请填写到期事项。"),
    "La fecha no es válida.": (
        "The date is not valid.",
        "日期无效。"),
    "La has escrito tú.": (
        "Entered by you.",
        "由您填写。"),
    "Esa alerta ya no existe.": (
        "That alert no longer exists.",
        "该提醒已不存在。"),
    "Fecha corregida por ti; antes, {0#}. {1*}": (
        "Date corrected by you; previously {0#}. {1*}",
        "日期由您更正；原为 {0#}。{1*}"),
    "Se repite cada {0#} meses.": (
        "Repeats every {0#} months.",
        "每 {0#} 个月重复。"),
    "DNI": (
        "DNI (ID card)",
        "DNI（身份证）"),
    "NIE": (
        "NIE (foreigner ID)",
        "NIE（外国人身份号）"),
    "TIE": (
        "TIE (residence card)",
        "TIE（居留卡）"),
    "pasaporte": (
        "passport",
        "护照"),
    "Pasaporte": (
        "passport",
        "护照"),
    "permiso de residencia": (
        "residence permit",
        "居留许可"),
    "tarjeta de residencia": (
        "residence card",
        "居留卡"),
    "permiso de conducir": (
        "driving licence",
        "驾照"),
    "documento de identidad": (
        "identity document",
        "身份证件"),
    "Caducidad de {0@}": (
        "Expiry of {0@}",
        "{0@}到期"),
    "Caducidad de DNI": (
        "DNI (ID card) expiry",
        "DNI（身份证）到期"),
    "Caducidad de pasaporte": (
        "Passport expiry",
        "护照到期"),
    "Caducidad de permiso de conducir": (
        "Driving licence expiry",
        "驾照到期"),
    "ITV": (
        "ITV (vehicle inspection)",
        "ITV（车辆年检）"),
    "Revisión periódica": (
        "Periodic check",
        "定期检查"),
    "Plazo administrativo": (
        "Administrative deadline",
        "行政期限"),
    "Fin de garantía": (
        "End of warranty",
        "保修到期"),
    "Renovación de seguro": (
        "Insurance renewal",
        "保险续保"),
    "Vencimiento de pago": (
        "Payment due",
        "付款到期"),
    "Fin de contrato": (
        "End of contract",
        "合同到期"),
    "Revisión": (
        "Check-up",
        "检查"),
    "Cita": (
        "Appointment",
        "预约"),
    "Fin de plazo": (
        "Deadline",
        "期限截止"),
    "Vencimiento de {0@}": (
        "Due date of {0@}",
        "{0@}到期"),
    "Caducidad": (
        "Expiry",
        "到期"),
    "Leída de la línea «<<<» del documento; sus dígitos de control son correctos.": (
        "Read from the “<<<” line of the document; its check digits are correct.",
        "读取自文档的“<<<”行；校验位正确。"),
    "CALCULADA a partir de la fecha del documento ({0#}) porque dice: «{1}»": (
        "CALCULATED from the document date ({0#}) because it says: “{1}”",
        "根据文档日期（{0#}）推算，因为文档写道：“{1}”"),
    "CALCULADA a partir de la fecha del documento ({0#}) porque dice: «{1}». No tiene en cuenta los festivos": (
        "CALCULATED from the document date ({0#}) because it says: “{1}”. It does not take public holidays into account",
        "根据文档日期（{0#}）推算，因为文档写道：“{1}”。未考虑节假日"),
    "Esta opción solo existe en Windows.": (
        "This option only exists on Windows.",
        "此选项仅在 Windows 中可用。"),
    "{0*} ({1}): {2*}": (
        "{0*} ({1}): {2*}",
        "{0*}（{1}）：{2*}"),
    "Tienes un vencimiento": (
        "You have one due date",
        "您有一项即将到期"),
    "Tienes {0#} vencimientos": (
        "You have {0#} due dates",
        "您有 {0#} 项到期提醒"),
    "y {0#} más": (
        "and {0#} more",
        "另有 {0#} 项"),
    "La base de datos se actualizará al abrir el programa.": (
        "The database will be updated when the program is opened.",
        "打开程序时将更新数据库。"),
    "formato inesperado": (
        "unexpected format",
        "格式不符"),
    "valor no válido en «{0}»": (
        "invalid value in “{0}”",
        "“{0}”的值无效"),
    "No se puede leer la configuración ({0}): {1*}.\nNo se ha modificado nada. Corrige o aparta ese archivo y vuelve a abrir el programa.": (
        "The settings cannot be read ({0}): {1*}.\nNothing has been changed. Fix or set aside that file and open the program again.",
        "无法读取设置（{0}）：{1*}。\n未做任何更改。请修正或移走该文件，然后重新打开程序。"),
    "La base de datos {0} está dañada: {1}": (
        "The database {0} is damaged: {1}",
        "数据库 {0} 已损坏：{1}"),
    "La base de datos fue creada por una versión más reciente del programa. Actualiza la aplicación; no se ha modificado nada.": (
        "The database was created by a newer version of the program. Update the application; nothing has been changed.",
        "数据库由更新版本的程序创建。请更新程序；未做任何更改。"),
    "La base de datos está cerrada.": (
        "The database is closed.",
        "数据库已关闭。"),
    "No se puede leer el contenido de archivos «{0*}». Puedes clasificarlo a mano.": (
        "The content of “{0*}” files cannot be read. You can classify it by hand.",
        "无法读取“{0*}”文件的内容。您可以手动分类。"),
    "sin extensión": (
        "no extension",
        "无扩展名"),
    "El archivo es demasiado grande para leer su contenido.": (
        "The file is too large to read its content.",
        "文件过大，无法读取内容。"),
    "No se ha podido leer el contenido ({0}).": (
        "The content could not be read ({0}).",
        "无法读取内容（{0}）。"),
    "El texto se ha recortado por su longitud.": (
        "The text was shortened because of its length.",
        "文字过长，已截短。"),
    "No se ha encontrado texto.": (
        "No text was found.",
        "没有找到文字。"),
    "El archivo no está en su sitio.": (
        "The file is not in its place.",
        "文件不在原位置。"),
    "El archivo está vacío.": (
        "The file is empty.",
        "文件为空。"),
    "No hay vista previa para este archivo. Ábrelo para verlo.": (
        "There is no preview for this file. Open it to see it.",
        "此文件没有预览。请打开查看。"),
    "Búsqueda cancelada. Lo ya examinado se conserva.": (
        "Search cancelled. What has already been examined is kept.",
        "查找已取消。已检查的部分会保留。"),
    "Examinando {0#} de {1#}: {2}": (
        "Examining {0#} of {1#}: {2}",
        "正在检查 {0#}/{1#}：{2}"),
    "ya está en la biblioteca, en {0}": (
        "is already in the library, in {0}",
        "已在文档库的 {0} 中"),
    "también en la bandeja": (
        "also in the inbox",
        "也在收件箱中"),
    "Idéntico": (
        "Identical",
        "完全相同"),
    "Muy parecido": (
        "Very similar",
        "非常相似"),
    "{0*} a «{1}» ({2*}). Míralo en Duplicados.": (
        "{0*} to “{1}” ({2*}). See it in Duplicates.",
        "与“{1}”{0*}（{2*}）。请在“重复文件”中查看。"),
    "{0*} a «{1}» ({2*}) y {3#} más. Míralo en Duplicados.": (
        "{0*} to “{1}” ({2*}) and {3#} more. See it in Duplicates.",
        "与“{1}”{0*}（{2*}），另有 {3#} 个。请在“重复文件”中查看。"),
    "Son idénticos: el contenido es exactamente el mismo.": (
        "They are identical: the content is exactly the same.",
        "完全相同：内容一模一样。"),
    "Se parecen por su aspecto. Al menos uno no tiene el texto leído, así que compáralos a la vista.": (
        "They look alike. At least one has not had its text read, so compare them by eye.",
        "外观相似。至少有一个尚未读取文字，请目视比较。"),
    "Solo en «{0}»:\n{1*}\n\nSolo en «{2}»:\n{3*}\n\nEn fotos y escaneos muchas diferencias son errores de lectura, no cambios reales.": (
        "Only in “{0}”:\n{1*}\n\nOnly in “{2}”:\n{3*}\n\nIn photos and scans many differences are reading errors, not real changes.",
        "仅在“{0}”中：\n{1*}\n\n仅在“{2}”中：\n{3*}\n\n对于照片和扫描件，许多差异是识别错误，而非真正的更改。"),
    "(nada)": (
        "(nothing)",
        "（无）"),
    "Son archivos idénticos: su contenido es exactamente el mismo.": (
        "They are identical files: their content is exactly the same.",
        "这些文件完全相同：内容一模一样。"),
    "Tiene que quedar al menos una copia de cada grupo.": (
        "At least one copy of each group must remain.",
        "每组至少要保留一份。"),
    "La copia que se queda todavía no está en la biblioteca. Apruébala antes en la bandeja.": (
        "The copy that stays is not in the library yet. Approve it in the inbox first.",
        "要保留的那份还不在文档库中。请先在收件箱中批准。"),
    "La copia que se iba a conservar no está disponible o ha cambiado. No se ha retirado nada.": (
        "The copy that was going to be kept is not available or has changed. Nothing has been removed.",
        "要保留的那份不可用或已更改。没有移除任何内容。"),
    "El documento ocupa demasiado al descomprimirse.": (
        "The document takes up too much space when decompressed.",
        "文档解压后过大。"),
    "El documento está dañado o protegido con contraseña.": (
        "The document is damaged or password-protected.",
        "文档已损坏或受密码保护。"),
    "Solo se han leído las primeras {0#} filas de alguna hoja.": (
        "Only the first {0#} rows of some sheet were read.",
        "某些工作表只读取了前 {0#} 行。"),
    "El archivo está dañado o no es del tipo que indica su extensión ({0}).": (
        "The file is damaged or is not the type its extension says ({0}).",
        "文件已损坏，或类型与扩展名不符（{0}）。"),
    "El PDF está protegido con contraseña.": (
        "The PDF is password-protected.",
        "PDF 受密码保护。"),
    "{0#} páginas no se han leído por el límite de tamaño.": (
        "{0#} pages were not read because of the size limit.",
        "因大小限制，有 {0#} 页未读取。"),
    "Se ha probado a leerlo en las cuatro posiciones y apenas hay texto.": (
        "It was read in all four orientations and there is hardly any text.",
        "已尝试四个方向读取，几乎没有文字。"),
    "El nombre debe terminar en {0}.": (
        "The name must end in {0}.",
        "名称必须以 {0} 结尾。"),
    "Escribe un nombre.": (
        "Enter a name.",
        "请输入名称。"),
    "los documentos de matrimonio van juntos": (
        "marriage documents go together",
        "婚姻文件放在一起"),
    "los empadronamientos van juntos": (
        "town-hall registration certificates go together",
        "住址登记（empadronamiento）文件放在一起"),
    "no se sabe de quién es; escribe la persona en la ficha": (
        "it is not known whose it is; enter the person in the details",
        "不清楚属于谁；请在信息中填写人员"),
    "tiene varios titulares; elige tú la carpeta": (
        "it has several holders; choose the folder yourself",
        "有多位持有人；请自行选择文件夹"),
    "los documentos personales van en la carpeta de cada persona": (
        "personal documents go in each person's folder",
        "个人文件放在各人的文件夹中"),
    "{0*}; comprueba que «{1}» es {2*}": (
        "{0*}; check that “{1}” is {2*}",
        "{0*}；请确认“{1}”是{2*}"),
    "el titular del programa": (
        "the owner of this program",
        "本程序的使用者"),
    "igual que otros documentos parecidos": (
        "the same as other similar documents",
        "与其他类似文档相同"),
    "Carpeta unificada: {0*}.": (
        "Folder unified: {0*}.",
        "已统一文件夹：{0*}。"),
    "Carpeta unificada: {0*}. La IA había propuesto {1}.": (
        "Folder unified: {0*}. The AI had suggested {1}.",
        "已统一文件夹：{0*}。AI 原建议 {1}。"),
    "Revisa la carpeta: {0*}.": (
        "Check the folder: {0*}.",
        "请检查文件夹：{0*}。"),
    "«{0}» no es un nombre válido en Windows.": (
        "“{0}” is not a valid name in Windows.",
        "“{0}”在 Windows 中不是有效名称。"),
    "Aprobado por el usuario": (
        "Approved by the user",
        "由用户批准"),
    "Aprobado por el usuario. IA ({0*}): {1}": (
        "Approved by the user. AI ({0*}): {1}",
        "由用户批准。AI（{0*}）：{1}"),
    "alta": (
        "high",
        "高"),
    "media": (
        "medium",
        "中"),
    "baja": (
        "low",
        "低"),
    "El archivo ya no está en la carpeta de origen.": (
        "The file is no longer in the source folder.",
        "文件已不在来源文件夹中。"),
    "El archivo ha cambiado. Actualiza la bandeja y vuelve a revisarlo.": (
        "The file has changed. Refresh the inbox and check it again.",
        "文件已更改。请刷新收件箱并重新检查。"),
    "Este documento NO se enviará: está excluido.": (
        "This document will NOT be sent: it is excluded.",
        "不会发送此文档：已排除。"),
    "Este documento NO se enviará: está excluido por el término «{0}».": (
        "This document will NOT be sent: it is excluded by the term “{0}”.",
        "不会发送此文档：因包含“{0}”而被排除。"),
    "Analizados {0#} de {1#}": (
        "Analysed {0#} of {1#}",
        "已分析 {0#}/{1#}"),
    "Análisis detenido: {0*}": (
        "Analysis stopped: {0*}",
        "分析已停止：{0*}"),
    "Está excluido del análisis o ya está en la biblioteca.": (
        "It is excluded from analysis or already in the library.",
        "它已被排除分析，或已在文档库中。"),
    "No enviado: contiene «{0}».": (
        "Not sent: contains “{0}”.",
        "未发送：包含“{0}”。"),
    "No se ha encontrado texto que analizar. Clasifícalo a mano.": (
        "No text to analyse was found. Classify it by hand.",
        "没有找到可分析的文字。请手动分类。"),
    "Texto obtenido por OCR: revisa los datos.": (
        "Text obtained by OCR: check the details.",
        "文字由 OCR 识别：请核对信息。"),
    "Solo se ha enviado el principio y el final del texto.": (
        "Only the beginning and end of the text were sent.",
        "只发送了文字的开头和结尾。"),
    "La fecha del documento no es válida.": (
        "The document date is not valid.",
        "文档日期无效。"),
    "falta elegir la carpeta de destino.": (
        "the destination folder has not been chosen.",
        "尚未选择目标文件夹。"),
    "ya hay un documento idéntico en la biblioteca.": (
        "there is already an identical document in the library.",
        "文档库中已有完全相同的文档。"),
    "{0*} (antes «{1*}»)": (
        "{0*} (previously “{1*}”)",
        "{0*}（原为“{1*}”）"),
    "Datos corregidos: {0;}": (
        "Details corrected: {0;}",
        "信息已更正：{0;}"),
    "vacío": (
        "empty",
        "空"),
    "vacía": (
        "empty",
        "空"),
    "ninguna": (
        "none",
        "无"),
    "tipo": (
        "type",
        "类型"),
    "asunto": (
        "subject",
        "主题"),
    "organismo": (
        "organisation",
        "机构"),
    "fecha": (
        "date",
        "日期"),
    "personas": (
        "people",
        "人员"),
    "Solo datos": (
        "Details only",
        "仅信息"),
    "No se puede identificar la biblioteca {0}: {1}": (
        "The library {0} cannot be identified: {1}",
        "无法识别文档库 {0}：{1}"),
    "No se encuentra la biblioteca en {0}. ¿Está conectado el disco?": (
        "The library cannot be found at {0}. Is the drive connected?",
        "在 {0} 找不到文档库。硬盘已连接吗？"),
    "La carpeta {0} no contiene la biblioteca esperada. No se ha tocado nada.": (
        "The folder {0} does not contain the expected library. Nothing has been touched.",
        "文件夹 {0} 中不是预期的文档库。未做任何改动。"),
    "Ruta de biblioteca no válida.": (
        "Invalid library path.",
        "文档库路径无效。"),
    "Elige una carpeta dentro de la biblioteca.": (
        "Choose a folder inside the library.",
        "请选择文档库内的文件夹。"),
    "Esa carpeta apunta fuera de la biblioteca.": (
        "That folder points outside the library.",
        "该文件夹指向文档库之外。"),
    "La nueva carpeta debe estar vacía.": (
        "The new folder must be empty.",
        "新文件夹必须为空。"),
    "{0#} archivos tendrían una ruta demasiado larga en esa carpeta.": (
        "{0#} files would have too long a path in that folder.",
        "在该文件夹中，有 {0#} 个文件的路径会过长。"),
    "No hay espacio suficiente: hacen falta {0#} MB.": (
        "Not enough space: {0#} MB are needed.",
        "空间不足：需要 {0#} MB。"),
    "Cambio de carpeta de la biblioteca": (
        "Change of library folder",
        "更改文档库文件夹"),
    "Migración cancelada. La biblioteca sigue en su sitio.": (
        "Migration cancelled. The library is still in its place.",
        "迁移已取消。文档库仍在原处。"),
    "La verificación ha fallado en {0}.": (
        "Verification failed for {0}.",
        "{0} 验证失败。"),
    "La biblioteca cambió durante la migración. Cierra los documentos abiertos y vuelve a intentarlo.": (
        "The library changed during the migration. Close any open documents and try again.",
        "迁移过程中文档库发生了变化。请关闭打开的文档后重试。"),
    "Quedan restos en {0}": (
        "Leftovers remain in {0}",
        "{0} 中有残留文件"),
    "{0#} archivos verificados. La carpeta antigua se conserva en {1}": (
        "{0#} files verified. The old folder is kept at {1}",
        "已验证 {0#} 个文件。旧文件夹保留在 {1}"),
    "No se encuentra la carpeta de origen {0}": (
        "The source folder {0} cannot be found",
        "找不到来源文件夹 {0}"),
    "El documento ya no está disponible. Actualiza la lista.": (
        "The document is no longer available. Refresh the list.",
        "该文档已不可用。请刷新列表。"),
    "Documento {0#}": (
        "Document {0#}",
        "文档 {0#}"),
    "El archivo ya está dentro de la biblioteca.": (
        "The file is already inside the library.",
        "该文件已在文档库中。"),
    "Incorporado manualmente a {0}": (
        "Added by hand to {0}",
        "手动加入 {0}"),
    "{0} ya está en esa carpeta.": (
        "{0} is already in that folder.",
        "{0} 已在该文件夹中。"),
    "Movido manualmente a {0}": (
        "Moved by hand to {0}",
        "手动移动到 {0}"),
    "El nombre debe conservar la extensión {0}": (
        "The name must keep the extension {0}",
        "名称必须保留扩展名 {0}"),
    "Renombrado manualmente": (
        "Renamed by hand",
        "手动重命名"),
    "Enviado a la papelera": (
        "Sent to the bin",
        "已移到回收站"),
    "Restaurado de la papelera": (
        "Restored from the bin",
        "已从回收站还原"),
    "Incorporar {0#} a {1}": (
        "Add {0#} to {1}",
        "将 {0#} 个加入 {1}"),
    "Mover {0#} a {1}": (
        "Move {0#} to {1}",
        "将 {0#} 个移动到 {1}"),
    "Enviar {0#} a la papelera": (
        "Send {0#} to the bin",
        "将 {0#} 个移到回收站"),
    "Restaurar {0#} de la papelera": (
        "Restore {0#} from the bin",
        "从回收站还原 {0#} 个"),
    "Aprobar {0#} documentos": (
        "Approve {0#} documents",
        "批准 {0#} 个文档"),
    "Reorganizar {0#} documentos": (
        "Reorganise {0#} documents",
        "整理 {0#} 个文档"),
    "hay dos carpetas con nombres equivalentes": (
        "there are two folders with equivalent names",
        "有两个名称等效的文件夹"),
    "el nombre actual no describe el documento": (
        "the current name does not describe the document",
        "当前名称没有说明文档内容"),
    "No existe la carpeta {0}.": (
        "The folder {0} does not exist.",
        "文件夹 {0} 不存在。"),
    "El destino es la misma carpeta.": (
        "The destination is the same folder.",
        "目标就是同一个文件夹。"),
    "Una carpeta no se puede mover dentro de sí misma.": (
        "A folder cannot be moved inside itself.",
        "不能把文件夹移动到它自身内部。"),
    "Carpeta {0} → {1}": (
        "Folder {0} → {1}",
        "文件夹 {0} → {1}"),
    "Esa carpeta no contiene documentos.": (
        "That folder contains no documents.",
        "该文件夹中没有文档。"),
    "Comprobación cancelada. No se ha movido nada.": (
        "Check cancelled. Nothing has been moved.",
        "检查已取消。没有移动任何内容。"),
    "Comprobando {0#} de {1#}: {2}": (
        "Checking {0#} of {1#}: {2}",
        "正在检查 {0#}/{1#}：{2}"),
    "El documento ya no está donde estaba": (
        "The document is no longer where it was",
        "文档已不在原处"),
    "Ya está en su sitio": (
        "It is already in its place",
        "已在正确位置"),
    "El archivo ha cambiado; acéptalo antes con «Actualizar» en el Explorador": (
        "The file has changed; accept it first with “Refresh” in the Document browser",
        "文件已更改；请先在“文档浏览”中点击“刷新”并接受"),
    "La ruta nueva sería demasiado larga para Windows": (
        "The new path would be too long for Windows",
        "新路径对 Windows 来说过长"),
    "Se guardará como «{0}»: ese nombre ya existe": (
        "It will be saved as “{0}”: that name already exists",
        "将保存为“{0}”：原名称已存在"),
    "El archivo no está en el disco": (
        "The file is not on the disk",
        "文件不在磁盘上"),
    "Está abierto en otro programa": (
        "It is open in another program",
        "正被其他程序打开"),
    "No hay ningún movimiento marcado que se pueda hacer.": (
        "There is no ticked move that can be carried out.",
        "没有可执行的已勾选移动。"),
    "Hay una reorganización sin terminar. Continúala, deshazla o ciérrala antes.": (
        "There is an unfinished reorganisation. Continue it, undo it or close it first.",
        "有一次整理尚未完成。请先继续、撤销或关闭它。"),
    "Reorganización en pausa: {0#} de {1#}. Puedes continuarla o deshacerla.": (
        "Reorganisation paused: {0#} of {1#}. You can continue it or undo it.",
        "整理已暂停：{0#}/{1#}。您可以继续或撤销。"),
    "Moviendo {0#} de {1#}: {2}": (
        "Moving {0#} of {1#}: {2}",
        "正在移动 {0#}/{1#}：{2}"),
    "Correcto": (
        "Correct",
        "正常"),
    "Verificando el resultado…": (
        "Verifying the result…",
        "正在验证结果…"),
    "no se ha podido verificar en su nueva ubicación": (
        "it could not be verified in its new location",
        "无法在新位置验证"),
    "ha cambiado de sitio desde que se hizo el plan; no se ha movido": (
        "it has changed place since the plan was made; it was not moved",
        "制定方案后位置已变化；未移动"),
    "ha cambiado desde que se hizo el plan; no se ha movido": (
        "it has changed since the plan was made; it was not moved",
        "制定方案后文件已更改；未移动"),
    "Reorganización: {0*}": (
        "Reorganisation: {0*}",
        "整理：{0*}"),
    "«{0}» no es un nombre de persona válido.": (
        "“{0}” is not a valid person's name.",
        "“{0}”不是有效的人名。"),
    "Esa persona ya no existe. Actualiza la lista.": (
        "That person no longer exists. Refresh the list.",
        "该人员已不存在。请刷新列表。"),
    "Elige dos personas distintas.": (
        "Choose two different people.",
        "请选择两个不同的人。"),
    "Selecciona los documentos que pertenecen a la otra persona.": (
        "Select the documents that belong to the other person.",
        "请选择属于另一个人的文档。"),
    "Elige dos personas distintas y el parentesco.": (
        "Choose two different people and the relationship.",
        "请选择两个不同的人及其关系。"),
    "Relacionado": (
        "Related",
        "有关联"),
    "Versión posterior": (
        "Later version",
        "较新版本"),
    "Versión anterior": (
        "Earlier version",
        "较早版本"),
    "⚠ Hay una versión más reciente: {0}": (
        "⚠ There is a more recent version: {0}",
        "⚠ 有更新的版本：{0}"),
    "Documentos relacionados: {0#}": (
        "Linked documents: {0#}",
        "关联文档：{0#}"),
    "Documentos relacionados: {0#} ({1#} por revisar)": (
        "Linked documents: {0#} ({1#} to review)",
        "关联文档：{0#}（{1#} 个待检查）"),
    "Los dos mencionan: {0}": (
        "Both mention: {0}",
        "两者都提到：{0}"),
    "Tienen casi el mismo nombre y uno indica que es otra versión": (
        "They have almost the same name and one says it is another version",
        "名称几乎相同，其中一个标明是另一版本"),
    "Puede estar relacionado con {0}.": (
        "It may be related to {0}.",
        "可能与 {0} 有关。"),
    "Puede estar relacionado con {0} y {1#} más.": (
        "It may be related to {0} and {1#} more.",
        "可能与 {0} 及另外 {1#} 个文档有关。"),
    "Buscando relaciones: consulta {0#} de {1#}": (
        "Looking for links: request {0#} of {1#}",
        "正在查找关联：第 {0#}/{1#} 次请求"),
    "Eso contradice otra versión ya confirmada: el orden quedaría en círculo.": (
        "That contradicts another confirmed version: the order would go round in a circle.",
        "这与另一个已确认的版本矛盾：顺序会形成循环。"),
    "Un documento no se puede relacionar consigo mismo.": (
        "A document cannot be linked to itself.",
        "文档不能与自身关联。"),
    "Enlazados a mano": (
        "Linked by hand",
        "手动关联"),
    "No hay ningún documento con texto que consultar para responder.": (
        "There is no document with text to consult for an answer.",
        "没有可供查阅以作答的文字文档。"),
    "La IA no ha dado una respuesta.": (
        "The AI did not give an answer.",
        "AI 没有给出回答。"),
    "del {0#} al {1#}": (
        "from {0#} to {1#}",
        "从 {0#} 到 {1#}"),
    "desde el {0#}": (
        "from {0#}",
        "从 {0#} 起"),
    "hasta el {0#}": (
        "until {0#}",
        "截至 {0#}"),
    "con vencimiento pasado o en los próximos 90 días": (
        "due in the past or within the next 90 days",
        "已过期或 90 天内到期"),
    "primero lo más reciente": (
        "most recent first",
        "最新的在前"),
    "primero lo más antiguo": (
        "oldest first",
        "最早的在前"),
    "persona: {0}": (
        "person: {0}",
        "人员：{0}"),
    "todos los documentos": (
        "all documents",
        "所有文档"),
    "Lectura en pausa: {0#} de {1#}. Lo leído se conserva.": (
        "Reading paused: {0#} of {1#}. What was read is kept.",
        "读取已暂停：{0#}/{1#}。已读取的内容会保留。"),
    "Leyendo {0#} de {1#}: {2}": (
        "Reading {0#} of {1#}: {2}",
        "正在读取 {0#}/{1#}：{2}"),
    "Solo salen los que tienen una fecha en «Alertas y vencimientos».": (
        "Only those with a date in “Alerts and due dates” are shown.",
        "只显示在“提醒与到期”中有日期的文档。"),
    "Ningún documento cumple todo lo que has escrito. Estos cumplen una parte.": (
        "No document meets everything you typed. These meet part of it.",
        "没有文档符合您输入的全部条件。以下符合其中一部分。"),
    "{0#} documentos coinciden, pero no tienen fecha y no se han incluido.": (
        "{0#} documents match but have no date and were not included.",
        "有 {0#} 个文档匹配，但没有日期，因此未列入。"),
    "1 documento coincide, pero no tiene fecha y no se ha incluido.": (
        "1 document matches but has no date and was not included.",
        "有 1 个文档匹配，但没有日期，因此未列入。"),
    "no aparece «{0}»": (
        "“{0}” does not appear",
        "未出现“{0}”"),
    "«{0}» en la ficha": (
        "“{0}” in the details",
        "信息中有“{0}”"),
    "en el texto: «{0}»": (
        "in the text: “{0}”",
        "正文中：“{0}”"),
    "fecha: {0#}": (
        "date: {0#}",
        "日期：{0#}"),
    "nombre: {0}": (
        "name: {0}",
        "名称：{0}"),
    "carpeta: {0}": (
        "folder: {0}",
        "文件夹：{0}"),
    "tipo: {0}": (
        "type: {0}",
        "类型：{0}"),
    "organismo: {0}": (
        "organisation: {0}",
        "机构：{0}"),
    "asunto: {0}": (
        "subject: {0}",
        "主题：{0}"),
    "personas: {0}": (
        "people: {0}",
        "人员：{0}"),
    "{0} (titular)": (
        "{0} (holder)",
        "{0}（持有人）"),
    "{0} (relacionada)": (
        "{0} (related)",
        "{0}（相关）"),
    "está en la biblioteca": (
        "it is in the library",
        "在文档库中"),
    "No se pudo guardar la copia en {0}: {1}": (
        "The backup could not be saved in {0}: {1}",
        "无法将备份保存到 {0}：{1}"),
    "el contenido no coincide con el manifiesto": (
        "the content does not match the manifest",
        "内容与清单不符"),
    "La copia {0} no es válida: {1*}": (
        "The backup {0} is not valid: {1*}",
        "备份 {0} 无效：{1*}"),
    "La base de datos está en uso; inténtalo de nuevo.": (
        "The database is in use; try again.",
        "数据库正在使用；请重试。"),
    "No se puede acceder al Administrador de credenciales de Windows.": (
        "The Windows Credential Manager cannot be accessed.",
        "无法访问 Windows 凭据管理器。"),
    "No se ha podido guardar la clave en Windows.": (
        "The key could not be saved in Windows.",
        "无法将密钥保存到 Windows。"),
    "No se ha podido borrar la clave de Windows.": (
        "The key could not be deleted from Windows.",
        "无法从 Windows 删除密钥。"),
    "No existe la carpeta {0}": (
        "The folder {0} does not exist",
        "文件夹 {0} 不存在"),
    "la biblioteca": (
        "the library",
        "文档库"),
    "la carpeta de origen": (
        "the source folder",
        "来源文件夹"),
    "los datos internos del programa": (
        "the program's internal data",
        "程序内部数据"),
    "La copia no puede estar dentro de {0*}, ni al revés. Elige otra carpeta, mejor en otro disco.": (
        "The backup cannot be inside {0*}, or the other way round. Choose another folder, preferably on another drive.",
        "备份不能位于{0*}之内，反之亦然。请选择其他文件夹，最好在另一块硬盘上。"),
    "No se encuentra la carpeta de la copia de los documentos ({0}). ¿Está conectado el disco?": (
        "The document backup folder cannot be found ({0}). Is the drive connected?",
        "找不到文档备份文件夹（{0}）。硬盘已连接吗？"),
    "Elige antes la carpeta donde guardar la copia.": (
        "First choose the folder where the backup will be kept.",
        "请先选择保存备份的文件夹。"),
    "No se encuentra {0}. ¿Está conectado el disco?": (
        "{0} cannot be found. Is the drive connected?",
        "找不到 {0}。硬盘已连接吗？"),
    "Ya se está haciendo una copia de los documentos.": (
        "A document backup is already in progress.",
        "正在进行文档备份。"),
    "En {0} hay una copia de otra biblioteca. Elige otra carpeta.": (
        "{0} contains a backup of another library. Choose another folder.",
        "{0} 中有另一个文档库的备份。请选择其他文件夹。"),
    "No hay espacio suficiente en {0}: hacen falta {1#} MB.": (
        "Not enough space in {0}: {1#} MB are needed.",
        "{0} 空间不足：需要 {1#} MB。"),
    "Copia en pausa: {0#} de {1#}. Lo copiado se conserva.": (
        "Backup paused: {0#} of {1#}. What was copied is kept.",
        "备份已暂停：{0#}/{1#}。已复制的内容会保留。"),
    "Copiando documentos: {0#} de {1#} · {2}": (
        "Copying documents: {0#} of {1#} · {2}",
        "正在复制文档：{0#}/{1#} · {2}"),
    "la ruta sería demasiado larga": (
        "the path would be too long",
        "路径会过长"),
    "la copia no coincide con el original": (
        "the copy does not match the original",
        "副本与原文件不符"),
    "Se ha desconectado el disco de la copia. Lo ya copiado se conserva.": (
        "The backup drive was disconnected. What was already copied is kept.",
        "备份硬盘已断开。已复制的内容会保留。"),
    "No se encuentra la copia de los documentos. ¿Está conectado el disco?": (
        "The document backup cannot be found. Is the drive connected?",
        "找不到文档备份。硬盘已连接吗？"),
    "Comprobación cancelada.": (
        "Check cancelled.",
        "检查已取消。"),
    "Comprobando la copia: {0#} de {1#}": (
        "Checking the backup: {0#} of {1#}",
        "正在检查备份：{0#}/{1#}"),
    "falta o está dañado": (
        "missing or damaged",
        "缺失或已损坏"),
    "Recuperando {0}": (
        "Recovering {0}",
        "正在恢复 {0}"),
    "ya hay otro archivo en su sitio": (
        "there is already another file in its place",
        "原位置已有其他文件"),
    "la copia no coincide": (
        "the copy does not match",
        "副本不符"),
    "El gestor documental ya está abierto.": (
        "The document manager is already open.",
        "文档管理器已经打开。"),
    "Esta operación no se puede deshacer.": (
        "This operation cannot be undone.",
        "此操作无法撤销。"),
    "Deshaz antes la operación {0#}, que es posterior.": (
        "First undo operation {0#}, which is later.",
        "请先撤销较晚的操作 {0#}。"),
    "{0} se ha modificado después de la operación.": (
        "{0} was modified after the operation.",
        "{0} 在该操作之后被修改过。"),
    "Deshacer la operación {0#}": (
        "Undo operation {0#}",
        "撤销操作 {0#}"),
    "El lote no tiene operaciones que deshacer.": (
        "The batch has no operations to undo.",
        "该批次没有可撤销的操作。"),
    "Deshacer el lote {0#}": (
        "Undo batch {0#}",
        "撤销批次 {0#}"),
    "Operación {0#}: {1*}": (
        "Operation {0#}: {1*}",
        "操作 {0#}：{1*}"),
    "Solo índice": (
        "Index only",
        "仅索引"),
    "Archivo existente añadido al índice": (
        "Existing file added to the index",
        "现有文件已加入索引"),
    "Movido fuera del programa": (
        "Moved outside the program",
        "在程序之外被移动"),
    "El archivo vuelve a estar en el disco": (
        "The file is back on the disk",
        "文件重新出现在磁盘上"),
    "Borrado o movido fuera del programa": (
        "Deleted or moved outside the program",
        "在程序之外被删除或移动"),
    "Cambio aceptado; hash anterior {0}": (
        "Change accepted; previous hash {0}",
        "已接受更改；原哈希值 {0}"),
    "No se encuentra el archivo {0}": (
        "The file {0} cannot be found",
        "找不到文件 {0}"),
    "La ruta de destino es demasiado larga para Windows: {0}": (
        "The destination path is too long for Windows: {0}",
        "目标路径对 Windows 来说过长：{0}"),
    "No se puede leer {0}: {1}": (
        "{0} cannot be read: {1}",
        "无法读取 {0}：{1}"),
    "{0*} [contenido modificado desde el último registro]": (
        "{0*} [content modified since it was last recorded]",
        "{0*} [内容自上次登记后已修改]"),
    "Ya existe un archivo en {0}": (
        "There is already a file at {0}",
        "{0} 已存在文件"),
    "La eliminación definitiva requiere escribir ELIMINAR.": (
        "Permanent deletion requires typing DELETE.",
        "永久删除需要输入 DELETE。"),
    "Solo se puede eliminar un documento que esté en la papelera.": (
        "Only a document that is in the bin can be deleted.",
        "只能删除回收站中的文档。"),
    "Eliminación definitiva confirmada por el usuario": (
        "Permanent deletion confirmed by the user",
        "用户已确认永久删除"),
    "Eliminado definitivamente": (
        "Permanently deleted",
        "已永久删除"),
    "No se pudo eliminar: {0}": (
        "Could not be deleted: {0}",
        "无法删除：{0}"),
    "Carpeta que ha quedado vacía al reorganizar": (
        "Folder left empty after reorganising",
        "整理后变空的文件夹"),
    "Carpeta vacía retirada": (
        "Empty folder removed",
        "已移除空文件夹"),
    "La carpeta se conserva: {0}": (
        "The folder is kept: {0}",
        "文件夹保留：{0}"),
    "El documento tiene una operación sin terminar. Reinicia el programa para recuperarla.": (
        "The document has an unfinished operation. Restart the program to recover it.",
        "该文档有未完成的操作。请重新启动程序以恢复。"),
    "El archivo cambió durante el movimiento; se ha devuelto a su sitio.": (
        "The file changed during the move; it was put back in its place.",
        "移动过程中文件发生变化；已放回原处。"),
    "No hay espacio suficiente en el disco de destino.": (
        "There is not enough space on the destination drive.",
        "目标硬盘空间不足。"),
    "La copia no coincide con el original (¿se está modificando?).": (
        "The copy does not match the original (is it being modified?).",
        "副本与原文件不符（文件是否正在被修改？）。"),
    "La verificación del archivo en destino ha fallado.": (
        "Verification of the destination file failed.",
        "目标文件验证失败。"),
    "El original cambió durante el movimiento; se conserva.": (
        "The original changed during the move; it is kept.",
        "移动过程中原文件发生变化；已保留。"),
    "Interrumpida": (
        "Interrupted",
        "已中断"),
    "Confirmada al recuperar": (
        "Confirmed on recovery",
        "恢复时已确认"),
    "{0*}. La biblioteca sigue en {1}; puede quedar una copia parcial en {2}": (
        "{0*}. The library is still in {1}; a partial copy may remain in {2}",
        "{0*}。文档库仍在 {1}；{2} 中可能残留部分副本"),
    "{0*}. La carpeta se conserva": (
        "{0*}. The folder is kept",
        "{0*}。文件夹已保留"),
    "{0*}. Sigue en la papelera": (
        "{0*}. It is still in the bin",
        "{0*}。仍在回收站中"),
    "{0*}. El original sigue en su sitio": (
        "{0*}. The original is still in its place",
        "{0*}。原文件仍在原处"),
    "Copia verificada al recuperar": (
        "Copy verified on recovery",
        "恢复时已验证副本"),
    "{0*}. El original cambió durante el movimiento; se conservan ambos archivos": (
        "{0*}. The original changed during the move; both files are kept",
        "{0*}。移动过程中原文件发生变化；两个文件均保留"),
    "Movimiento verificado al recuperar": (
        "Move verified on recovery",
        "恢复时已验证移动"),
    "Recuperado desde la copia temporal": (
        "Recovered from the temporary copy",
        "已从临时副本恢复"),
    "{0*}. No se encuentra una copia verificada; revisa ambas rutas. No se ha borrado nada": (
        "{0*}. No verified copy was found; check both paths. Nothing has been deleted",
        "{0*}。找不到已验证的副本；请检查两个路径。没有删除任何内容"),
    "No existe la carpeta de origen {0}": (
        "The source folder {0} does not exist",
        "来源文件夹 {0} 不存在"),
    "La carpeta de origen y la biblioteca no pueden estar una dentro de otra.": (
        "The source folder and the library cannot be one inside the other.",
        "来源文件夹和文档库不能互相包含。"),
    "Esa carpeta contiene los datos internos del programa. Elige otra.": (
        "That folder contains the program's internal data. Choose another.",
        "该文件夹包含程序内部数据。请选择其他文件夹。"),
    "Ahí está instalado el programa. Elige otra carpeta.": (
        "The program is installed there. Choose another folder.",
        "该位置是程序的安装文件夹。请选择其他文件夹。"),
    "No se ha podido consultar si hay una versión nueva. Prueba más tarde.": (
        "Could not check whether there is a new version. Try again later.",
        "无法检查是否有新版本。请稍后再试。"),
    "No se ha podido consultar si hay una versión nueva. Comprueba la conexión.": (
        "Could not check whether there is a new version. Check your connection.",
        "无法检查是否有新版本。请检查网络连接。"),
    "La nueva biblioteca no puede estar dentro de la actual, ni al revés.": (
        "The new library cannot be inside the current one, or the other way round.",
        "新文档库不能位于当前文档库之内，反之亦然。"),
    "La biblioteca ya está configurada: usa la migración.": (
        "The library is already configured: use the migration.",
        "文档库已设置：请使用迁移功能。"),
    "Se han revisado {0#} operaciones interrumpidas. Consulta el historial.": (
        "{0#} interrupted operations were reviewed. See the history.",
        "已检查 {0#} 项中断的操作。请查看历史记录。"),
    "Se han revisado {0#} operaciones interrumpidas; {1#} quedan pendientes hasta que el disco o el archivo estén disponibles.": (
        "{0#} interrupted operations were reviewed; {1#} are pending until the drive or file is available.",
        "已检查 {0#} 项中断的操作；{1#} 项待硬盘或文件可用后处理。"),
}
