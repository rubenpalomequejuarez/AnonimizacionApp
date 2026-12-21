# Guía de Usuario

## Visor de PDF & Anonimización

**Visor de PDF & Anonimización** es una aplicación diseñada para la visualización, edición y
protección de documentos en formato PDF. Su finalidad principal es facilitar la identificación
y anonimización de información sensible, contribuyendo al cumplimiento de la normativa
vigente en materia de privacidad y protección de datos, especialmente en entornos
profesionales, administrativos y jurídicos.

La herramienta permite cargar documentos PDF y visualizar su contenido de forma
simultánea tanto en su formato original como en una versión editable. A partir de este punto,
el usuario puede aplicar procesos de anonimización que detectan automáticamente
entidades como nombres propios, direcciones u otros datos de carácter personal,
sustituyéndolos por etiquetas genéricas que garantizan la confidencialidad de la información
sin comprometer la estructura del documento.

El sistema ofrece distintos modos de funcionamiento. Por un lado, incorpora un método
basado en inteligencia artificial, que proporciona una mayor precisión en la detección de
entidades complejas. Por otro lado, dispone de un sistema basado en expresiones
regulares, orientado a escenarios más simples donde se prioriza la rapidez de
procesamiento. Y, por último, un diccionario personalizado con el que cada usuario puede
automatizar la censura de los términos que le interesen. Los tres métodos se pueden
combinar, y el usuario puede revisar cada detección de manera individual antes de
confirmar su anonimización, lo que permite un control exhaustivo sobre el resultado final.

Entre sus principales funcionalidades destacan:

- Edición directa del texto anonimizado
- Revisión guiada de entidades, una a una
- Diccionario personalizable para automatizar sustituciones frecuentes
- Búsqueda de texto dentro del documento
- Opciones de guardado en distintos formatos e impresión
- Reinicio del proceso de trabajo
- Interfaz adaptable con modo claro y modo oscuro
- Acceso mediante usuario y contraseña, con distintos niveles de permiso

Gracias a su diseño intuitivo, la aplicación está orientada a usuarios con distintos niveles de
experiencia, permitiendo trabajar de forma ágil, eficiente y segura con documentos que
contienen información confidencial. Se presenta como una solución especialmente útil en
ámbitos como la administración pública, el sector legal o cualquier entorno en el que la
protección de datos sea un requisito esencial.

A diferencia de la primera versión, la aplicación ya no se abre libremente: ahora es
necesario iniciar sesión con un usuario y una contraseña, y lo que cada persona guarda en
su diccionario le pertenece a ella. Esto se explica con más detalle en el punto 5.

---

## 1. Inicio de sesión

Al acceder a la dirección de la aplicación, lo primero que se muestra no es el visor, sino una
pantalla de acceso. Hay que introducir el usuario y la contraseña que le haya facilitado la
persona administradora de la herramienta.

![Pantalla de inicio de sesión](img/guia-login.png)

El icono del ojo, junto al campo de contraseña, permite mostrarla u ocultarla mientras se
escribe, para comprobar que no haya errores antes de pulsar **Entrar**.

Si la contraseña se introduce mal 5 veces seguidas, la cuenta se bloquea durante 15 minutos
por motivos de seguridad. En ese caso basta con esperar ese tiempo y volver a intentarlo.

Una vez dentro, la sesión permanece abierta mientras se usa la aplicación con normalidad.
Para salir, se usa el botón **Cerrar sesión** de la cabecera (ver punto siguiente). Tras
8 horas sin usar la aplicación, la sesión caduca y vuelve a mostrarse la pantalla de acceso.

---

## 2. Interfaz de la Aplicación

La interfaz principal de la aplicación se estructura en diferentes secciones claramente
diferenciadas. En la parte superior izquierda se encuentra el logotipo institucional junto con
el nombre de la aplicación. A su derecha se dispone una barra de herramientas que reúne
las principales funcionalidades, y a continuación el nombre del usuario con sesión iniciada.

![Interfaz principal de la aplicación](img/guia-interfaz-principal.png)

### Botones para trabajar con el documento

- **Abrir PDF**: Permite seleccionar y cargar un documento en formato PDF para su
  posterior tratamiento.
- **Anonimizar**: Inicia el proceso de detección de datos sensibles. Durante este
  proceso, se muestran las distintas entidades detectadas, ofreciendo la posibilidad de
  anonimizar o mantener cada una de ellas. Si se cancela, las que falten se anonimizan.
- **Guardar**: Descarga el texto anonimizado de la página actual en formato `.txt`, `.pdf`
  o `.json`. El `.json` incluye también los datos originales: no debe compartirse como
  documento anonimizado.
- **Imprimir**: Envía a impresión el texto anonimizado de la página actual.
- **Reiniciar**: Cierra el documento y descarta el resultado, sin pedir confirmación.

### Botones de configuración, ayuda y cuenta

- **Diccionario**: Accede a una lista de términos personalizados añadidos por el usuario,
  permitiendo su consulta y eliminación.
- **Guía IA**: Abre un asistente que responde dudas sobre el uso de la aplicación.
- **Modo oscuro**: Cambia la apariencia de la interfaz a un tema oscuro, facilitando la
  visualización en entornos con baja iluminación. La preferencia se recuerda la próxima
  vez que se entre.
- **Ajustes**: Permite seleccionar el modo de anonimización entre distintas opciones
  disponibles, como inteligencia artificial, expresiones regulares o el uso del
  diccionario personalizado.
- **Administración**: Solo visible para los usuarios con permisos de administrador.
  Abre un panel para gestionar las cuentas de la aplicación (ver punto 6).
- **Nombre de usuario y Cerrar sesión**: A la derecha de la barra se muestra el usuario
  que ha iniciado sesión, con la etiqueta "admin" junto a su nombre si tiene ese
  permiso. El botón **Cerrar sesión** finaliza la sesión actual y vuelve a la pantalla de
  acceso.

---

## 3. Botón de ajustes

En el botón de ajustes se encuentra la anonimización por inteligencia artificial, por
expresiones regulares (RegEx) y por diccionario. Se pueden activar uno o varios métodos a
la vez, y combinarlos entre sí.

![Panel de ajustes con los métodos de anonimización](img/guia-ajustes.png)

- **Anonimización con IA**: usa un modelo de inteligencia artificial (Transformers +
  spaCy) para detectar entidades con alta precisión. Es el método recomendado y el
  que viene activado por defecto. Además, se puede elegir qué tipos de entidad
  anonimizar (nombre, lugar, organización, fecha, profesión, edad, email, teléfono o
  DNI), desmarcando los que no interesen.
- **Anonimización por RegEx**: usa expresiones regulares. Es más rápido, pero menos
  preciso que la IA; resulta útil para formatos muy reconocibles (teléfonos, correos,
  fechas, DNI, etc.). Es el único método que detecta direcciones postales.
- **Diccionario personalizado**: anonimiza únicamente las palabras que el propio
  usuario (o un administrador, si son de ámbito general) haya guardado en su
  diccionario.

Los cambios se aplican al momento en la página que se está viendo. Al recargar la página,
los ajustes vuelven a su estado inicial: solo la IA activada.

---

## 4. Área de Trabajo

La aplicación presenta dos áreas principales de trabajo, divididas en dos paneles.

### Panel izquierdo (visualización del PDF)

En esta sección se muestra el texto original de la página, sin imágenes ni formato. Desde aquí, el usuario puede interactuar
con el contenido seleccionando texto para añadirlo al diccionario de anonimización. También
dispone de controles de navegación que permiten desplazarse entre las distintas páginas
del documento.

### Panel derecho (texto editable y anonimizado)

En esta área se presenta el texto procesado. Se puede editar directamente, haciendo clic
en él y escribiendo. Los cambios hechos a mano se pierden al cambiar de página, así que
conviene guardar antes. Entre sus funcionalidades se incluyen:

- Añadir palabras al diccionario personalizado
- Eliminar la anonimización de un término, haciendo clic sobre su etiqueta, para restaurar
  el texto original
- Buscar palabras específicas mediante una barra de búsqueda
- Navegar por el contenido mediante scroll
- Cambiar de página utilizando los controles inferiores

Las etiquetas de anonimización se muestran con un color distinto según el método que las
haya detectado (IA, RegEx o Diccionario), tal y como indica la leyenda situada encima del
panel derecho.

---

## 5. El diccionario personalizado

Para añadir una palabra, se selecciona en el texto, se hace clic derecho sobre ella y se elige
**Añadir al diccionario**. Para que se tache, el método **Diccionario personalizado** debe
estar activado en **Ajustes**. El botón **Diccionario** sirve para consultar la lista y borrar.

Cada palabra pertenece a quien la añadió y no afecta a los documentos de otras personas,
salvo las palabras globales.

En la lista del diccionario, las palabras que no se pueden eliminar (por ser globales) se muestran con un pequeño candado en lugar del botón de borrar.

---

## 6. Administración (solo para administradores)

Los usuarios con permisos de administrador ven un botón adicional, **Administración**, en la
cabecera. Desde ahí se puede:

- Consultar la lista de usuarios de la aplicación, su rol y si están activos.
- Dar de alta nuevos usuarios, cambiar su rol y restablecer contraseñas.
- Activar o desactivar cuentas.
- Consultar un resumen de las cuentas: total, activas, desactivadas, administradores y altas
  recientes.

Esta sección queda reservada para el personal encargado de gestionar la aplicación; el
resto de usuarios no la ve ni puede acceder a ella.

---

En conjunto, la aplicación proporciona un entorno completo para la gestión, revisión y
anonimización de documentos, combinando automatización y control manual para
garantizar resultados precisos y adaptados a las necesidades de cada usuario.
