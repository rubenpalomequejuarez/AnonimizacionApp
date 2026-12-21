# Preguntas frecuentes

<!--
Documento para el chat de ayuda (Guía IA). Se indexa con:
    python -m server.rag_index indexar docs/ayuda
Normas para editarlo:
  - Cada pregunta va en un título ### y su respuesta debajo: cada una es un fragmento.
  - Cada respuesta necesita al menos 20 palabras; si no, el indexador la descarta.
  - Escribe las preguntas como las haría un usuario y repite en la respuesta el nombre
    exacto de los botones, para que la búsqueda las encuentre.
  - Empieza por la respuesta directa (Sí, No, Pulsa...) y trata un solo tema: el modelo es
    pequeño y, si una respuesta menciona varias opciones, las mezcla.
  - Si la aplicación no hace algo, dilo en su propia pregunta. Si falta, el modelo lo inventa.
  - Tras cualquier cambio, vuelve a indexar.
-->

## Sobre la aplicación

### ¿Para qué sirve esta aplicación?

La aplicación sirve para anonimizar documentos PDF: abre el documento, detecta los datos personales del texto y los sustituye por etiquetas como [NOMBRE] o [DNI]. Así el documento se puede compartir sin exponer datos personales, como exige el RGPD.

### ¿Qué datos personales detecta?

Detecta nombres de personas, lugares, organizaciones, fechas, profesiones, edades, correos electrónicos, direcciones web, teléfonos, DNI y NIE. Las direcciones postales solo se detectan con el método Anonimización por RegEx, y las palabras de tu diccionario, con el método Diccionario personalizado. Los dos se activan en Ajustes.

### ¿Detecta el IBAN, la cuenta bancaria, la matrícula o el número de expediente?

No. La aplicación no tiene un tipo de dato para el IBAN, las cuentas bancarias, las tarjetas, las matrículas ni los números de expediente. Búscalos tú al revisar cada página y bórralos a mano en el panel derecho.

### ¿Detecta las direcciones postales, como la calle y el número?

Sí, pero solo con el método Anonimización por RegEx, que viene desactivado. Pulsa el botón Ajustes y marca Anonimización por RegEx: las calles, avenidas y plazas se sustituyen por la etiqueta [DIRECCION].

### ¿Por qué no tacha ciudades como Sevilla o Madrid?

La IA no tacha las capitales andaluzas, Madrid, Barcelona, Valencia, Andalucía ni España cuando aparecen solas, para no llenar el texto de etiquetas. Si necesitas ocultar una de ellas, añádela al diccionario y activa Diccionario personalizado en Ajustes.

### ¿La anonimización es fiable al cien por cien?

No. La detección automática puede pasar por alto algún dato o marcar algo que no es un dato personal. Revisa siempre el resultado antes de compartir el documento: la responsabilidad final de que no quede ningún dato personal es de quien lo comparte.

### ¿Se guardan mis documentos en el servidor?

No. El texto se analiza en el servidor de la propia aplicación, con modelos de inteligencia artificial que se ejecutan en él, sin enviarlo a servicios externos. La aplicación registra quién hace cada acción, pero nunca guarda el contenido de los documentos.

### ¿Se modifica mi PDF original?

No. La aplicación solo lee el PDF que abres y nunca lo modifica: tu archivo original se queda igual en tu equipo, con todos sus datos. El resultado anonimizado se descarga como un archivo nuevo al pulsar Guardar.

## Acceso y sesión

### ¿Cómo entro en la aplicación?

Escribe el usuario y la contraseña que te haya dado un administrador y pulsa Entrar. Si quieres comprobar lo que escribes, el icono del ojo junto a la contraseña la muestra mientras la tecleas.

### He olvidado mi contraseña, ¿qué hago?

La aplicación no tiene opción de recuperar la contraseña por correo. Pide a un administrador que te la restablezca desde el panel de Administración; después podrás entrar con la nueva contraseña que te indique.

### Me dice que la cuenta está bloqueada, ¿por qué?

Después de 5 intentos fallidos de inicio de sesión, la cuenta se bloquea durante 15 minutos como medida de seguridad. Espera ese tiempo y vuelve a intentarlo con la contraseña correcta, o pide a un administrador que te la restablezca.

### ¿Cuánto dura la sesión y por qué me ha vuelto a pedir la contraseña?

La sesión caduca después de 8 horas sin usar la aplicación, y entonces vuelve a aparecer la pantalla de inicio de sesión. También ocurre si un administrador ha restablecido tu contraseña, porque eso cierra todas tus sesiones abiertas.

### ¿Cómo cierro la sesión?

Pulsa el botón Cerrar sesión de la barra superior. Guarda antes el resultado, porque al salir se cierra el documento. Es recomendable cerrar la sesión al terminar, sobre todo en un equipo compartido: si no, sigue abierta hasta 8 horas.

### No puedo entrar y la contraseña es correcta, ¿qué pasa?

Es posible que un administrador haya desactivado tu cuenta. Las cuentas desactivadas no pueden iniciar sesión y, si estaban dentro, quedan fuera en su siguiente clic. Contacta con un administrador para que la vuelva a activar.

### ¿Cómo cambio mi contraseña?

Desde la aplicación no puedes cambiar tu propia contraseña. Pide a un administrador que te la restablezca desde la pestaña Usuarios del panel de Administración. La contraseña debe tener al menos 8 caracteres.

## Abrir documentos

### ¿Cómo abro un documento?

Pulsa el botón Abrir PDF de la barra superior y elige el archivo en tu equipo. El texto de la primera página aparece en el panel izquierdo y, en el panel derecho, ese mismo texto ya anonimizado con los métodos activos en Ajustes.

### ¿Puedo abrir un Word u otro tipo de archivo?

No, solo se pueden abrir archivos PDF que contengan texto. La aplicación no abre documentos de Word, imágenes ni otros formatos. Si tienes un documento en otro formato, guárdalo primero como PDF desde el programa con el que lo creaste.

### ¿Puedo abrir o anonimizar varios documentos a la vez?

No. La aplicación trabaja con un solo PDF cada vez. Cuando termines con un documento, guarda el resultado y pulsa Abrir PDF para elegir el siguiente, que sustituye al que estaba abierto.

### ¿Hay un tamaño máximo de PDF o un límite de páginas?

No, la aplicación no fija un tamaño máximo de archivo ni un límite de páginas. Se procesa solo la página que estás viendo, así que un documento largo no tarda más en cada página; tarda más una página con mucho texto.

### He abierto un PDF y no aparece ningún texto, ¿por qué?

Seguramente es un PDF escaneado: cada página es una imagen y no contiene texto que se pueda leer. La aplicación no reconoce texto en imágenes (no hace OCR). Necesitas una versión del PDF generada digitalmente o pasada antes por un programa de OCR.

### ¿Cómo paso de una página a otra?

Usa los botones de página anterior y siguiente que hay en cada panel; el indicador muestra la página actual y el total, por ejemplo 2 / 5. La aplicación trabaja página a página: al cambiar de página, la nueva se anonimiza automáticamente.

## Anonimizar

### ¿Qué diferencia hay entre lo que aparece al abrir el PDF y el botón Anonimizar?

Al abrir el PDF o cambiar de página, el panel derecho muestra directamente la página anonimizada, sin preguntar nada. El botón Anonimizar inicia en cambio una revisión guiada: te muestra cada dato detectado y decides uno por uno si se anonimiza o no.

### ¿Cómo funciona la revisión del botón Anonimizar?

Por cada dato detectado se abre una ventana que muestra el texto y la etiqueta que lo reemplazará. Pulsa Anonimizar para sustituirlo o Dejar como está para conservarlo. Si pulsas Cancelar, terminan las preguntas y los datos que falten por revisar se anonimizan.

### ¿Qué significan las etiquetas como [NOMBRE] o [TEL]?

Cada etiqueta indica el tipo de dato que había: [NOMBRE] persona, [LUGAR] lugar, [ORGANIZACION] organización, [FECHA] fecha, [PROFESION] profesión, [EDAD] edad, [EMAIL] correo o web, [TEL] teléfono, [DNI] DNI o NIE, [DIRECCION] dirección postal y [CENSURADO] palabra de tu diccionario.

### ¿Qué significa la etiqueta [CENSURADO]?

La etiqueta [CENSURADO] indica que esa palabra está guardada en el diccionario, en tu lista personal o en la de palabras globales. Aparece solo cuando el método Diccionario personalizado está activo en Ajustes.

### ¿Por qué las etiquetas tienen colores distintos?

El color indica qué método detectó el dato: inteligencia artificial, expresiones regulares o diccionario. La leyenda que hay encima del panel derecho muestra qué color corresponde a cada método. Si varios métodos detectan el mismo dato, se usa el de la IA.

### ¿Cómo quito una etiqueta o deshago una anonimización hecha por error?

Haz clic sobre la etiqueta en el panel derecho, por ejemplo sobre [NOMBRE], y el texto original vuelve a aparecer en su lugar. Funciona con cualquier etiqueta, la haya puesto la IA, el método RegEx o el diccionario.

### ¿Puedo editar el texto anonimizado a mano?

Sí. Haz clic dentro del texto del panel derecho y escribe o borra directamente, como en un editor de texto; no hay que pulsar ningún botón. Guarda antes de cambiar de página o de modificar los Ajustes, porque entonces se pierden los cambios hechos a mano.

### He vuelto a una página y han desaparecido mis decisiones, ¿por qué?

La aplicación trabaja página a página. Al cambiar de página se vuelve a anonimizar automáticamente y se pierden las decisiones de Dejar como está y las etiquetas quitadas a mano. Por eso conviene revisar y guardar cada página antes de pasar a la siguiente.

### No ha tachado un dato personal (un nombre, un teléfono, un DNI), ¿qué hago?

Bórralo a mano en el panel derecho: haz clic en el texto y elimínalo. Si es una palabra que se repite en tus documentos, añádela al diccionario. Si es un teléfono, un DNI o una dirección, activa Anonimización por RegEx en Ajustes para que se detecten más.

### Ha anonimizado algo que no es un dato personal, ¿qué hago?

Haz clic sobre la etiqueta en el panel derecho y el texto original vuelve a aparecer. Si ocurre a menudo con un tipo de dato que no necesitas, desmárcalo en Ajustes. Si es una palabra de tu diccionario, bórrala desde el botón Diccionario.

### Me aparece el mensaje "No se pudo anonimizar", ¿qué significa?

Significa que el servidor no ha podido procesar la página, por ejemplo por un problema de conexión o porque el servicio se está reiniciando. Espera unos segundos y vuelve a pulsar Anonimizar; si el error continúa, avisa a un administrador.

### ¿Por qué ha desaparecido la firma electrónica del texto?

Es intencionado. Con la IA o el método RegEx, la aplicación elimina del resultado los datos de la firma electrónica, como el nombre del firmante y el código de verificación, sin poner ninguna etiqueta. Tu PDF original no cambia.

## Ajustes y métodos de anonimización

### ¿Qué métodos de anonimización hay y cuál uso?

Usa la IA: es el método más preciso, el recomendado y el que viene activado. Hay otros dos en Ajustes: RegEx, más rápido pero menos preciso, y Diccionario personalizado, que tacha solo las palabras guardadas. Puedes combinarlos.

### ¿Qué es RegEx?

RegEx significa expresiones regulares: reglas que reconocen datos por su forma, por ejemplo nueve cifras seguidas para un teléfono. Es un método rápido, útil para teléfonos, DNI, correos, fechas y direcciones. Se activa en Ajustes, marcando Anonimización por RegEx.

### ¿Puedo combinar la IA, RegEx y el diccionario?

Sí. En el botón Ajustes puedes activar uno, dos o los tres métodos a la vez, y sus resultados se combinan. Una combinación habitual es la IA junto con las expresiones regulares, y el diccionario para palabras concretas de tus documentos.

### ¿Cómo elijo qué tipos de datos anonimiza la IA?

Pulsa el botón Ajustes y, debajo de Anonimización con IA, marca o desmarca los tipos: nombre, lugar, organización, fecha, profesión, edad, email, teléfono y DNI. El cambio se aplica al momento en la página que estás viendo.

### ¿Se guardan mis Ajustes para la próxima vez?

No. Al recargar la página, los Ajustes vuelven a su estado inicial: la IA activada, con todos los tipos de dato marcados, y los métodos RegEx y Diccionario personalizado desactivados. Revísalos al empezar a trabajar.

### He desactivado todos los métodos y el texto sale sin anonimizar, ¿es normal?

Sí. Si no hay ningún método activo en Ajustes, el panel derecho muestra el texto original tal cual, sin etiquetas. Activa al menos un método, por ejemplo la IA, para que la aplicación vuelva a detectar datos personales.

## Diccionario

### ¿Para qué sirve el diccionario?

El diccionario guarda palabras o frases que quieres tachar siempre, como nombres propios que aparecen a menudo en tus documentos. Para que se tachen, activa Diccionario personalizado en Ajustes, porque viene desactivado. Cada palabra se sustituye por la etiqueta [CENSURADO].

### ¿Cómo añado una palabra a mi diccionario para que se tache siempre?

Selecciona la palabra con el ratón en cualquiera de los dos paneles, haz clic derecho sobre ella, elige Añadir al diccionario y acepta el mensaje. Para que se tache, comprueba que Diccionario personalizado está marcado en Ajustes.

### He añadido una palabra al diccionario y no se tacha, ¿por qué?

Lo más probable es que el método Diccionario personalizado esté desactivado, que es como viene al entrar. Pulsa el botón Ajustes y márcalo. El diccionario tacha palabras completas, sin distinguir mayúsculas: "Ana" no tacha "Mariana".

### ¿Cómo veo o borro las palabras de mi diccionario?

Pulsa el botón Diccionario de la barra superior. Verás la lista de tus palabras y de las globales. Para borrar una de las tuyas, pulsa el botón de eliminar que tiene al lado; el texto se vuelve a anonimizar sin esa palabra.

### ¿Qué son las palabras globales del diccionario?

Son palabras que se aplican a los documentos de todos los usuarios. En la lista del Diccionario llevan la etiqueta "global" y, si no eres administrador, un candado en lugar del botón de borrar, porque solo un administrador puede eliminarlas.

### ¿Puedo añadir una palabra para todos los usuarios (palabra global)?

No. La aplicación no tiene ningún botón para añadir palabras globales, ni siquiera para los administradores: lo que se añade con clic derecho queda solo en el diccionario de quien lo añade. Consulta con el equipo técnico que mantiene la aplicación.

### ¿Mis palabras del diccionario las ven otros usuarios?

No. Las palabras que añades tú solo se aplican a tus documentos y solo las ves tú. Los administradores sí pueden ver y gestionar las palabras de todos los usuarios, y las palabras globales se aplican a todo el mundo.

### ¿Qué palabras no conviene añadir al diccionario?

Evita palabras muy cortas o muy comunes, como "de", "sol" o "casa": el diccionario las tacha en cualquier contexto en que aparezcan, y el documento puede quedar ilegible. Añade solo nombres o términos concretos que identifiquen a alguien.

## Buscar texto

### ¿Cómo busco una palabra en el documento?

Escribe la palabra en el cuadro Buscar texto, encima del panel derecho. Las coincidencias se resaltan en los dos paneles mientras escribes, solo en la página actual. Pulsa la tecla Escape para borrar la búsqueda. No distingue mayúsculas de minúsculas.

## Guardar, imprimir y reiniciar

### ¿Cómo descargo o guardo el documento ya anonimizado?

Para descargar el documento anonimizado, pulsa el botón Guardar de la barra superior y elige el formato: Guardar como PDF, Guardar como TXT o Guardar como JSON. El archivo se descarga en la carpeta de descargas de tu navegador y contiene solo la página que estás viendo.

### ¿Se guarda el documento entero o solo una página?

Se guarda el resultado de la página que estás viendo en el panel derecho. Para un documento de varias páginas, revisa y guarda cada página antes de pasar a la siguiente, porque al cambiar de página se pierden las decisiones manuales.

### ¿El PDF guardado conserva el formato del original?

No. El PDF que genera la aplicación contiene solo el texto anonimizado, sin el diseño, las imágenes ni las tablas del documento original. Si necesitas conservar el formato, usa el texto guardado como referencia para preparar la versión final.

### El PDF guardado está cortado y le falta texto, ¿qué hago?

Usa Guardar como TXT, que siempre contiene el texto completo de la página. Al guardar como PDF solo caben unas 44 líneas: si la página tiene más texto, el final no aparece. Comprueba siempre el PDF antes de compartirlo.

### ¿Qué contiene el archivo JSON y puedo compartirlo?

Contiene los datos personales originales, así que no lo compartas como documento anonimizado. Junto al texto anonimizado guarda cada palabra original, su tipo y el método que la detectó, además de la fecha y el número de página. Sirve para revisar el resultado internamente.

### Al guardar me dice "No hay texto para guardar", ¿por qué?

El panel derecho está vacío: todavía no has abierto ningún PDF, o el PDF no tiene texto porque es escaneado. Abre un documento con el botón Abrir PDF y comprueba que aparece texto antes de guardar.

### ¿Cómo imprimo el resultado?

Pulsa el botón Imprimir de la barra superior. Se abre una ventana con el texto anonimizado de la página actual y el diálogo de impresión del navegador, donde puedes elegir la impresora o guardar como PDF.

### Al imprimir me dice que el navegador ha bloqueado la ventana, ¿qué hago?

El navegador ha bloqueado la ventana emergente de impresión. Permite las ventanas emergentes para esta aplicación desde el icono que aparece en la barra de direcciones del navegador y vuelve a pulsar Imprimir.

### ¿Qué hace el botón Reiniciar?

Reiniciar cierra el documento abierto y borra el resultado, sin pedir confirmación. Lo que no hayas guardado se pierde, así que guarda antes si quieres conservarlo. No borra tu diccionario ni cambia los Ajustes.

### ¿Cómo activo el modo oscuro?

Pulsa el botón Modo oscuro de la barra superior para cambiar entre el tema claro y el oscuro. La aplicación recuerda tu preferencia y la mantiene la próxima vez que entres desde el mismo navegador.

## Administración

### ¿Quién puede usar el panel de Administración?

Solo los usuarios con rol de administrador ven el botón Administración en la barra superior. Los usuarios normales no tienen acceso al panel ni a la gestión de cuentas, estadísticas o monitor de recursos.

### ¿Cómo creo una cuenta de usuario?

Pulsa Administración y, en la pestaña Usuarios, rellena el formulario Nuevo usuario: nombre, contraseña de al menos 8 caracteres, la misma contraseña repetida y rol. Pulsa Crear usuario. El nombre admite de 3 a 32 letras sin tildes, números, puntos y guiones.

### ¿Cómo hago administrador a un usuario o le cambio el rol?

Pulsa Administración y, en la pestaña Usuarios, busca la fila de la persona y elige admin en la lista de la columna Rol. El cambio se guarda al momento. Para quitarle el permiso, elige user. Solo puede hacerlo un administrador.

### ¿Cómo desactivo o borro una cuenta?

Las cuentas no se borran, se desactivan. En Administración, pestaña Usuarios, desmarca la casilla de la columna Activo en la fila de la persona. Queda fuera de la aplicación en su siguiente clic y no puede volver a entrar hasta que la reactives.

### ¿Cómo restablezco la contraseña de un usuario?

En Administración, pestaña Usuarios, pulsa Restablecer en la fila del usuario, escribe la nueva contraseña dos veces y pulsa Guardar contraseña. Las sesiones abiertas de ese usuario se cierran y tendrá que entrar con la nueva.

### ¿Puedo quitarme el rol de administrador o desactivarme a mí mismo?

No. Un administrador no puede quitarse el rol ni desactivar su propia cuenta, y la aplicación siempre exige que quede al menos un administrador activo. Si necesitas ese cambio, pídeselo a otro administrador.

### ¿Qué muestra la pestaña Estadísticas?

Muestra datos sobre las cuentas: el número total, las activas, las desactivadas, los administradores activos y las altas de los últimos 30 días. No muestra cuántos documentos se han anonimizado ni qué ha hecho cada persona.

### ¿Dónde veo quién ha usado la aplicación?

No se puede ver desde la aplicación, ni siquiera en el panel de Administración. El servidor guarda un registro de accesos y acciones de cada usuario, sin el contenido de los documentos; pídelo al equipo técnico que mantiene la aplicación.

### ¿Qué es el indicador de CPU y RAM de la esquina?

Es el monitor de recursos, visible solo para administradores en la esquina inferior izquierda. Muestra el uso de CPU y memoria del servidor de la aplicación y de la web, actualizado cada segundo. La barra se pone ámbar al 70 % y roja al 90 %.

## Guía IA (este asistente)

### ¿Qué es la Guía IA?

Es este asistente: responde preguntas sobre cómo usar la aplicación a partir de la guía de usuario y de estas preguntas frecuentes. Funciona con modelos de inteligencia artificial que se ejecutan en el propio servidor, sin enviar tus preguntas a servicios externos.

### ¿Puedo fiarme de las respuestas de la Guía IA?

Las respuestas se basan en la guía de usuario, pero el asistente puede equivocarse o resumir mal. Si algún paso no encaja con lo que ves en pantalla, consulta la guía de usuario o pregunta a un administrador.

### ¿La Guía IA puede anonimizar o revisar mis documentos?

No. La Guía IA solo responde dudas sobre el uso de la aplicación y no tiene acceso a los documentos que abres. Para anonimizar, usa los botones Abrir PDF y Anonimizar de la barra superior.

## Problemas frecuentes

### Me aparece "No se puede conectar con el servidor", ¿qué hago?

La web no consigue comunicarse con el servidor de la aplicación. Comprueba tu conexión a la red, espera unos segundos y vuelve a intentarlo. Si el mensaje continúa, el servicio puede estar detenido: avisa a un administrador.

### La aplicación va muy lenta o tarda mucho en anonimizar, ¿es normal?

Sí. La IA es el método más preciso pero también el más lento, sobre todo en páginas con mucho texto. Si necesitas rapidez y solo buscas teléfonos, DNI o fechas, desactiva la IA en Ajustes y activa Anonimización por RegEx.
