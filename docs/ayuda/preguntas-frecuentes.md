# Preguntas frecuentes

<!--
Documento para el chat de ayuda (Guía IA). Se indexa con:
    python -m server.rag_index indexar docs/ayuda
Normas para editarlo:
  - Cada pregunta va en un título ### y su respuesta debajo: cada una es un fragmento.
  - Cada respuesta necesita al menos 20 palabras; si no, el indexador la descarta.
  - Escribe las preguntas como las haría un usuario y repite en la respuesta el nombre
    exacto de los botones, para que la búsqueda las encuentre.
  - Tras cualquier cambio, vuelve a indexar.
-->

## Sobre la aplicación

### ¿Para qué sirve esta aplicación?

La aplicación sirve para anonimizar documentos PDF: abre el documento, detecta los datos personales del texto y los sustituye por etiquetas como [NOMBRE] o [DNI]. Así el documento se puede compartir sin exponer datos personales, como exige el RGPD.

### ¿Qué datos personales detecta?

Detecta nombres de personas, lugares, organizaciones, fechas, profesiones, edades, correos electrónicos y direcciones web, teléfonos, DNI y NIE, y direcciones postales. Además, tacha las palabras que tengas guardadas en tu diccionario personal y las palabras globales del diccionario.

### ¿La anonimización es fiable al cien por cien?

No. La detección automática puede pasar por alto algún dato o marcar algo que no es un dato personal. Revisa siempre el resultado antes de compartir el documento: la responsabilidad final de que no quede ningún dato personal es de quien lo comparte.

### ¿Se guardan mis documentos en el servidor?

No. El texto se analiza en el servidor de la propia aplicación, con modelos de inteligencia artificial que se ejecutan en él, sin enviarlo a servicios externos. La aplicación registra quién hace cada acción, pero nunca guarda el contenido de los documentos.

## Acceso y sesión

### ¿Cómo entro en la aplicación?

Escribe el usuario y la contraseña que te haya dado un administrador y pulsa Entrar. Si quieres comprobar lo que escribes, el icono del ojo junto a la contraseña la muestra mientras la tecleas.

### He olvidado mi contraseña, ¿qué hago?

La aplicación no tiene opción de recuperar la contraseña por correo. Pide a un administrador que te la restablezca desde el panel de Administración; después podrás entrar con la nueva contraseña que te indique.

### Me dice que la cuenta está bloqueada, ¿por qué?

Después de 5 intentos fallidos de inicio de sesión, la cuenta se bloquea durante 15 minutos como medida de seguridad. Espera ese tiempo y vuelve a intentarlo con la contraseña correcta, o pide a un administrador que te la restablezca.

### ¿Por qué me ha vuelto a pedir el usuario y la contraseña?

La sesión dura 8 horas; pasado ese tiempo la aplicación vuelve a mostrar la pantalla de inicio de sesión. También ocurre si un administrador ha restablecido tu contraseña, porque eso cierra todas tus sesiones abiertas.

### ¿Cómo cierro la sesión?

Pulsa el botón Cerrar sesión de la barra superior. Es recomendable hacerlo al terminar, sobre todo en un equipo compartido, porque si no la sesión sigue abierta hasta que pasan 8 horas.

### No puedo entrar y la contraseña es correcta, ¿qué pasa?

Es posible que un administrador haya desactivado tu cuenta. Las cuentas desactivadas no pueden iniciar sesión y, si estaban dentro, quedan fuera en su siguiente clic. Contacta con un administrador para que la vuelva a activar.

### ¿Cómo cambio mi contraseña?

Desde la aplicación no puedes cambiar tu propia contraseña. Pide a un administrador que te la restablezca desde la pestaña Usuarios del panel de Administración. La contraseña debe tener al menos 8 caracteres.

## Abrir documentos

### ¿Cómo abro un documento?

Pulsa el botón Abrir PDF de la barra superior y elige el archivo en tu equipo. El texto de la primera página aparece en el panel izquierdo y, en el panel derecho, ese mismo texto ya anonimizado con los métodos activos en Ajustes.

### ¿Qué tipos de archivo puedo abrir?

Solo archivos PDF que contengan texto. La aplicación no abre documentos de Word, imágenes ni otros formatos; si tienes un documento en otro formato, guárdalo primero como PDF desde el programa con el que lo creaste.

### He abierto un PDF y no aparece ningún texto, ¿por qué?

Seguramente es un PDF escaneado: cada página es una imagen y no contiene texto que se pueda leer. La aplicación no reconoce texto en imágenes (no hace OCR). Necesitas una versión del PDF generada digitalmente o pasada antes por un programa de OCR.

### ¿Cómo paso de una página a otra?

Usa los botones de página anterior y siguiente que hay en cada panel; el indicador muestra la página actual y el total, por ejemplo 2 / 5. La aplicación trabaja página a página: al cambiar de página, la nueva se anonimiza automáticamente.

## Anonimizar

### ¿Qué diferencia hay entre lo que aparece al abrir el PDF y el botón Anonimizar?

Al abrir el PDF o cambiar de página, el panel derecho muestra directamente la página anonimizada, sin preguntar nada. El botón Anonimizar inicia en cambio una revisión guiada: te muestra cada dato detectado y decides uno por uno si se anonimiza o no.

### ¿Cómo funciona la revisión del botón Anonimizar?

Por cada dato detectado se abre una ventana que muestra la entidad y la etiqueta por la que se reemplazará. Elige Anonimizar para sustituirla, Dejar como está para conservarla, o Cancelar para terminar la revisión con lo que lleves decidido.

### ¿Qué significan las etiquetas como [NOMBRE] o [TEL]?

Cada etiqueta indica el tipo de dato que había: [NOMBRE] persona, [LUGAR] lugar, [ORGANIZACION] organización, [FECHA] fecha, [PROFESION] profesión, [EDAD] edad, [EMAIL] correo o web, [TEL] teléfono, [DNI] DNI o NIE, [DIRECCION] dirección postal y [CENSURADO] palabra de tu diccionario.

### ¿Por qué las etiquetas tienen colores distintos?

El color indica qué método detectó el dato: inteligencia artificial, expresiones regulares o diccionario. La leyenda que hay encima del panel derecho muestra qué color corresponde a cada método. Si varios métodos detectan el mismo dato, se usa el de la IA.

### He anonimizado algo por error, ¿cómo lo deshago?

En el panel derecho, haz clic derecho sobre la etiqueta, por ejemplo [NOMBRE], y elige Quitar anonimización. El texto original vuelve a aparecer en su lugar. Puedes hacerlo con cualquier etiqueta, la haya detectado la IA, una expresión regular o el diccionario.

### He vuelto a una página y han desaparecido mis decisiones, ¿por qué?

La aplicación trabaja página a página. Al cambiar de página se vuelve a anonimizar automáticamente y se pierden las decisiones de Dejar como está y las etiquetas quitadas a mano. Por eso conviene revisar y guardar cada página antes de pasar a la siguiente.

### La aplicación no ha detectado un dato personal, ¿qué hago?

Primero, comprueba en Ajustes que ese tipo de dato está marcado en la lista de la IA. Para formatos fijos, como teléfonos o DNI, activa también las expresiones regulares. Si es una palabra concreta que se repite en tus documentos, añádela a tu diccionario para que se tache siempre.

### Ha anonimizado algo que no es un dato personal, ¿qué hago?

Quita esa etiqueta con clic derecho y Quitar anonimización, o elige Dejar como está durante la revisión del botón Anonimizar. Si ocurre a menudo con un tipo de dato que no necesitas, desmárcalo en Ajustes. Si es una palabra de tu diccionario, bórrala desde el botón Diccionario.

### Me aparece el mensaje "No se pudo anonimizar", ¿qué significa?

Significa que el servidor no ha podido procesar la página, por ejemplo por un problema de conexión o porque el servicio se está reiniciando. Espera unos segundos y vuelve a pulsar Anonimizar; si el error continúa, avisa a un administrador.

## Ajustes y métodos de anonimización

### ¿Qué métodos de anonimización hay y cuál uso?

En Ajustes hay tres métodos. La IA es el más preciso y viene activado. Las expresiones regulares son más rápidas pero menos precisas, y funcionan bien con formatos fijos como teléfonos, correos, fechas o DNI. El diccionario tacha solo las palabras guardadas.

### ¿Puedo usar varios métodos a la vez?

Sí. En el botón Ajustes puedes activar uno, dos o los tres métodos a la vez, y sus resultados se combinan. Una combinación habitual es la IA junto con las expresiones regulares, y el diccionario para palabras concretas de tus documentos.

### ¿Cómo elijo qué tipos de datos anonimiza la IA?

En el botón Ajustes, dentro de Anonimización con IA, marca o desmarca los tipos: nombre, lugar, organización, fecha, profesión, edad, email, teléfono y DNI. La IA solo buscará los tipos marcados; los cambios se aplican la próxima vez que anonimices.

### He desactivado todos los métodos y el texto sale sin anonimizar, ¿es normal?

Sí. Si no hay ningún método activo en Ajustes, el panel derecho muestra el texto original tal cual, sin etiquetas. Activa al menos un método, por ejemplo la IA, para que la aplicación vuelva a detectar datos personales.

## Diccionario

### ¿Para qué sirve el diccionario?

El diccionario guarda palabras o frases que quieres que se tachen siempre, como nombres propios que aparecen a menudo en tus documentos. Las palabras del diccionario se sustituyen por la etiqueta [CENSURADO] cuando el método Diccionario está activo en Ajustes.

### ¿Cómo añado una palabra al diccionario?

Selecciona la palabra o frase con el ratón, haz clic derecho sobre la selección y elige Añadir al diccionario. Confirma el mensaje y, a partir de entonces, esa palabra se tachará automáticamente cada vez que anonimices con el método Diccionario activo.

### ¿Cómo veo o borro las palabras de mi diccionario?

Pulsa el botón Diccionario de la barra superior. Verás la lista de tus palabras y de las globales. Para borrar una de las tuyas, pulsa el botón de eliminar que tiene al lado; el texto se vuelve a anonimizar sin esa palabra.

### ¿Qué son las palabras globales del diccionario?

Son palabras que añade un administrador y se aplican a todos los usuarios. En la lista del Diccionario llevan la etiqueta "global" y un candado en lugar del botón de borrar, porque solo un administrador puede eliminarlas.

### ¿Mis palabras del diccionario las ven otros usuarios?

No. Las palabras que añades tú solo se aplican a tus documentos y solo las ves tú. Los administradores sí pueden ver y gestionar las palabras de todos los usuarios, y las palabras globales se aplican a todo el mundo.

### ¿Qué palabras no conviene añadir al diccionario?

Evita palabras muy cortas o muy comunes, como "de", "sol" o "casa": el diccionario las tacha en cualquier contexto en que aparezcan, y el documento puede quedar ilegible. Añade solo nombres o términos concretos que identifiquen a alguien.

## Buscar texto

### ¿Cómo busco una palabra en el documento?

Escribe la palabra en el cuadro Buscar texto. Las coincidencias de la página actual se resaltan en el texto. La búsqueda no distingue mayúsculas de minúsculas y no busca dentro de las etiquetas de anonimización, como [NOMBRE].

## Guardar, imprimir y reiniciar

### ¿Cómo guardo el documento anonimizado?

Pulsa el botón Guardar de la barra superior y elige el formato en el menú: Guardar como PDF, Guardar como TXT o Guardar como JSON. El archivo se descarga en la carpeta de descargas de tu navegador.

### ¿Se guarda el documento entero o solo una página?

Se guarda el resultado de la página que estás viendo en el panel derecho. Para un documento de varias páginas, revisa y guarda cada página antes de pasar a la siguiente, porque al cambiar de página se pierden las decisiones manuales.

### ¿El PDF guardado conserva el formato del original?

No. El PDF que genera la aplicación contiene solo el texto anonimizado, sin el diseño, las imágenes ni las tablas del documento original. Si necesitas conservar el formato, usa el texto guardado como referencia para preparar la versión final.

### ¿Qué contiene el archivo JSON?

El JSON incluye el texto anonimizado, la fecha de exportación, el número de página, los métodos activos y, para cada palabra, si se anonimizó, de qué tipo era y qué método la detectó. Sirve para revisar o procesar el resultado con otras herramientas.

### Al guardar me dice "No hay texto para guardar", ¿por qué?

El panel derecho está vacío: todavía no has abierto ningún PDF, o el PDF no tiene texto porque es escaneado. Abre un documento con el botón Abrir PDF y comprueba que aparece texto antes de guardar.

### ¿Cómo imprimo el resultado?

Pulsa el botón Imprimir de la barra superior. Se abre una ventana con el texto anonimizado de la página actual y el diálogo de impresión del navegador, donde puedes elegir la impresora o guardar como PDF.

### Al imprimir me dice que el navegador ha bloqueado la ventana, ¿qué hago?

El navegador ha bloqueado la ventana emergente de impresión. Permite las ventanas emergentes para esta aplicación desde el icono que aparece en la barra de direcciones del navegador y vuelve a pulsar Imprimir.

### ¿Qué hace el botón Reiniciar?

Reiniciar devuelve la aplicación al estado inicial: cierra el documento abierto y descarta todos los cambios que no hayas guardado. Úsalo para empezar de cero con otro documento; si quieres conservar el resultado, guárdalo antes.

### ¿Cómo activo el modo oscuro?

Pulsa el botón Modo oscuro de la barra superior para cambiar entre el tema claro y el oscuro. La aplicación recuerda tu preferencia y la mantiene la próxima vez que entres desde el mismo navegador.

## Administración

### ¿Quién puede usar el panel de Administración?

Solo los usuarios con rol de administrador ven el botón Administración en la barra superior. Los usuarios normales no tienen acceso al panel ni a la gestión de cuentas, estadísticas o monitor de recursos.

### ¿Cómo creo una cuenta de usuario?

En Administración, pestaña Usuarios, rellena el formulario Nuevo usuario: nombre, contraseña de al menos 8 caracteres, repetición de la contraseña y rol (user o admin). Pulsa Crear usuario y comunica la contraseña a la persona por un canal seguro.

### ¿Cómo desactivo o borro una cuenta?

Las cuentas no se borran, se desactivan. En Administración, pestaña Usuarios, desmarca la casilla de la columna Activo en la fila de la persona. Queda fuera de la aplicación en su siguiente clic y no puede volver a entrar hasta que la reactives.

### ¿Cómo restablezco la contraseña de un usuario?

En Administración, pestaña Usuarios, pulsa Restablecer en la fila del usuario, escribe la nueva contraseña dos veces y pulsa Guardar contraseña. Las sesiones abiertas de ese usuario se cierran y tendrá que entrar con la nueva.

### ¿Puedo quitarme el rol de administrador o desactivarme a mí mismo?

No. Un administrador no puede quitarse el rol ni desactivar su propia cuenta, y la aplicación siempre exige que quede al menos un administrador activo. Si necesitas ese cambio, pídeselo a otro administrador.

### ¿Qué muestra la pestaña Estadísticas?

La pestaña Estadísticas del panel de Administración muestra el número total de cuentas, las activas, las desactivadas, los administradores activos y las altas de los últimos 30 días.

### ¿Qué es el indicador de CPU y RAM de la esquina?

Es el monitor de recursos, visible solo para administradores en la esquina inferior izquierda. Muestra el uso de CPU y memoria del servidor de la aplicación y de la web, actualizado cada segundo. La barra se pone ámbar al 70 % y roja al 90 %.

## Guía IA (este asistente)

### ¿Qué es la Guía IA?

Es este asistente: responde preguntas sobre cómo usar la aplicación a partir de la guía de usuario y de estas preguntas frecuentes. Funciona con modelos de inteligencia artificial que se ejecutan en el propio servidor, sin enviar tus preguntas a servicios externos.

### ¿Puedo fiarme de las respuestas de la Guía IA?

Las respuestas se basan en la documentación, pero el asistente puede equivocarse o resumir mal. Debajo de cada respuesta aparecen las fuentes consultadas; si algo no encaja con lo que ves en pantalla, consulta la guía de usuario o a un administrador.

### ¿La Guía IA puede anonimizar o revisar mis documentos?

No. La Guía IA solo responde dudas sobre el uso de la aplicación y no tiene acceso a los documentos que abres. Para anonimizar, usa los botones Abrir PDF y Anonimizar de la barra superior.

## Problemas frecuentes

### Me aparece "No se puede conectar con el servidor", ¿qué hago?

La web no consigue comunicarse con el servidor de la aplicación. Comprueba tu conexión a la red, espera unos segundos y vuelve a intentarlo. Si el mensaje continúa, el servicio puede estar detenido: avisa a un administrador.

### La anonimización tarda mucho, ¿es normal?

La IA es el método más preciso pero también el más lento, sobre todo en páginas con mucho texto. Si necesitas rapidez y el documento tiene sobre todo datos con formato fijo, como teléfonos o DNI, prueba a usar solo las expresiones regulares en Ajustes.
