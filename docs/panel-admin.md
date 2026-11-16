# Panel de administración

Rama: `feature/panel-admin`

En este documento explico los cambios que he hecho para añadir un panel de administración a la aplicación, más o menos en el orden en que los fui haciendo. La idea es que quien lo lea pueda entender qué se ha tocado y por qué.

De momento hay dos partes terminadas:

- Fase 1: gestión de usuarios.
- Fase 2: estadísticas.

La fase 3 (palabras globales) está pendiente; la comento al final.

---

## 1. Por qué hacía falta

Hasta ahora los usuarios solo se podían gestionar con el script `manage_users.py` desde la consola del servidor. Para crear una cuenta, cambiar una contraseña o desactivar a alguien había que entrar en la máquina, y eso no es práctico para quien administra la herramienta.

El objetivo era poder hacer todo eso desde la propia web. El script lo he mantenido porque sigue haciendo falta para crear el primer administrador, y viene bien tenerlo como respaldo.

Antes de empezar decidí estas cosas:

- El panel es un modal con pestañas, como los de Diccionario y Ajustes, y se abre con un botón "Administración" en la cabecera que solo ven los admins. Así no hacía falta tocar Vite ni Docker.
- Los usuarios no se borran, solo se desactivan. Si se borraran se perdería el rastro en la auditoría y sus palabras del diccionario se quedarían sin dueño.
- Para restablecer una contraseña, el admin escribe la nueva (dos veces, mínimo 8 caracteres), igual que con el script.
- Un admin no se puede quitar permisos a sí mismo y siempre tiene que quedar al menos un admin activo, para que nadie pueda dejar la aplicación sin administrador.
- Lo hice por fases para poder probar cada parte antes de seguir con la siguiente.

Algo que tuve muy en cuenta: ocultar el botón no protege nada. La comprobación de verdad se hace en el servidor. Si alguien que no es admin llama a cualquier ruta `/admin/...`, el servidor responde 403 y lo apunta en la auditoría, aunque lo haga desde la consola del navegador.

---

## 2. Lo que ya existía y he reutilizado

Buena parte de lo necesario ya estaba en el proyecto, así que el trabajo ha sido sobre todo conectar piezas:

- `server/users.py` ya tenía las funciones para crear usuarios y cambiar el rol, la contraseña y el estado activo. Son las mismas que usa `manage_users.py`.
- `server/auth.py` ya protegía todas las rutas por defecto, así que cualquier ruta nueva exige sesión sin hacer nada más. Además, en cada petición vuelve a comprobar al usuario contra `users.json`, de modo que si lo desactivas o le cambias la contraseña, su sesión se cierra sola.
- `audit.log_event()` para registrar eventos.
- En el frontend: `fetchApi` / `fetchApiStatus` para las peticiones y `mostrarToast` para los avisos.
- En los tests: la fixture `env` con `env.login()` y `env.make_user()`.

---

## 3. Fase 1: gestión de usuarios

### 3.1. Admin activo (`server/users.py`)

He añadido una función `_is_active_admin()` y he modificado `_update()`, que es la función que usan `set_role`, `set_active` y `set_password`. Antes de guardar, mira si el usuario que se cambia era admin activo y, si después del cambio no queda ninguno, lanza un `UserError` y no guarda nada.

La regla la puse en `users.py` y no en las rutas para que también se aplique al script. Va dentro del lock que ya había, así que dos peticiones a la vez no pueden saltársela.

### 3.2. Rutas del panel (`server/routes_admin.py`, nuevo)

He creado un blueprint con prefijo `/admin`:

| Ruta | Qué hace |
|---|---|
| `GET /admin/users` | Lista de usuarios (sin hashes de contraseña) |
| `POST /admin/users` | Crea un usuario: `{username, password, role}` |
| `POST /admin/users/<usuario>/role` | Cambia el rol: `{role}` |
| `POST /admin/users/<usuario>/active` | Activa o desactiva: `{active: true/false}` |
| `POST /admin/users/<usuario>/password` | Cambia la contraseña: `{password}` |

Algunas cosas de cómo está hecho:

- Un `before_request` del blueprint comprueba que el usuario sea admin. Si no lo es, devuelve 403 y registra un evento `forbidden`. Como va a nivel de blueprint, cualquier ruta que se añada después queda protegida igual.
- Los errores de validación (`UserError`) se convierten en un 400 con el mensaje, que ya estaba escrito en español y listo para mostrar.
- Si el admin intenta quitarse el rol o desactivarse a sí mismo, recibe un 400 con "No puedes quitarte permisos a ti mismo".
- Cuando una acción sale bien, la respuesta incluye la lista de usuarios actualizada, así la tabla se repinta sin hacer otra petición.
- Cada acción deja un evento en la auditoría (`admin_user_create`, `admin_user_role`, `admin_user_active`, `admin_user_password`) con quién lo hizo y sobre qué usuario. La contraseña no se guarda nunca.
- Solo he usado GET y POST porque es lo que usa el resto de la API y lo que soporta `fetchApiStatus`.

El blueprint se registra en `backend.py` junto a los demás. El orden queda así: sin sesión devuelve 401, con sesión pero sin ser admin devuelve 403, y si eres admin se ejecuta la ruta.

### 3.3. Tests (`tests/test_backend.py`)

He añadido estos tests:

- Un usuario normal recibe 403 en todas las rutas del panel, no se cambia nada y queda registrado el intento.
- La lista de usuarios no incluye hashes.
- El admin puede crear usuarios, cambiarles el rol y activarlos o desactivarlos.
- Al cambiar la contraseña de un usuario, su sesión abierta deja de valer.
- Errores de validación: usuario repetido, nombre no válido, contraseña corta, rol que no existe, etc.
- El admin no puede quitarse permisos a sí mismo.
- Siempre queda al menos un admin activo.
- En la auditoría aparece el usuario afectado, pero no la contraseña.
- Si se promueve a un usuario, puede entrar al panel en la siguiente petición; si se desactiva, pierde la sesión.

También tuve que cambiar `test_cli_manage_users`, porque desactivaba al único admin y eso ahora ya no se puede. Ahora comprueba que el script lo rechaza, crea un segundo admin y entonces lo desactiva.

El test que ya existía `test_todas_las_rutas_exigen_sesion` recorre todas las rutas, así que las nuevas quedaron cubiertas sin tener que hacer nada.

### 3.4. HTML (`index.html`)

- Un botón `#boton-admin` en la barra de arriba, que empieza oculto con `hidden`.
- Un modal `#modal-admin` que reutiliza las clases del modal de Ajustes. Dentro tiene:
  - las pestañas Usuarios, Estadísticas y Palabras (al principio solo se veía Usuarios);
  - la tabla de usuarios;
  - el formulario para crear un usuario;
  - una sección para restablecer la contraseña, que solo aparece al pulsar "Restablecer" en una fila.
- He puesto los atributos de accesibilidad básicos (`role="dialog"`, `role="tab"`, `aria-selected`, `aria-label` en los controles).

### 3.5. Lógica del panel (`src/ui/admin.js`, nuevo)

- `actualizarVisibilidadAdmin(user)` enseña el botón solo si el usuario es admin.
- `limpiarAdmin()` se llama al cerrar sesión o cuando caduca: cierra el modal, vacía la tabla, borra los formularios (para que no se queden contraseñas escritas) y oculta el botón.
- El modal se cierra con la X, haciendo clic fuera o con Escape, igual que los otros.
- La tabla se construye con `createElement` y `textContent`, no con `innerHTML`, porque los nombres de usuario los escribe la gente y podrían llevar HTML.
- En cada fila hay un desplegable para el rol, una casilla de activo y un botón "Restablecer". En tu propia fila aparece la etiqueta "tú" y los tres controles están desactivados. El de la contraseña lo desactivé porque, si te la cambias a ti mismo, se te cierra la sesión de golpe. Para eso está `manage_users.py passwd`.
- Todas las acciones pasan por una función `enviarAccion()`:
  - desactiva el botón mientras espera la respuesta (así un doble clic no manda dos peticiones);
  - si va bien, muestra un aviso y repinta la tabla;
  - si el servidor da error, muestra el mensaje y vuelve a cargar la tabla para que el control no se quede con un valor que no se ha guardado;
  - si falla la conexión, avisa "No se puede conectar con el servidor".
- Antes de enviar compruebo que las dos contraseñas coincidan y que tengan al menos 8 caracteres, para avisar rápido. El servidor lo vuelve a comprobar todo igualmente. El mínimo de 8 y la lista de roles están copiados de `server/config.py`, y lo he dejado indicado en un comentario.

En `src/auth.js` se llama a `actualizarVisibilidadAdmin()` al entrar y a `limpiarAdmin()` al salir, y he añadido el modal a la lista de modales que se cierran al cerrar sesión. En `src/main.js` solo he añadido el import.

### 3.6. Estilos (`src/style.css`)

Aquí me encontré un problema: el botón de Administración se veía para todos los usuarios aunque tuviera `hidden`. Era porque la clase `.boton` pone `display: inline-flex` y eso pisa al atributo `hidden`. Lo arreglé con una regla general al principio del CSS:

```css
[hidden] { display: none !important; }
```

Así `hidden` funciona siempre, también en las pestañas y secciones que vienen después.

El resto son estilos para las pestañas, la tabla, los formularios y los botones. He reutilizado la base del modal de Ajustes y las variables de color que ya había, así que funciona también en modo oscuro.

### 3.7. Script de consola (`manage_users.py`)

Solo he cambiado el comentario del principio, que decía "hasta que exista el panel de admin". Ahora explica que el panel es la forma normal de hacerlo y que el script sirve para crear el primer admin y como respaldo.

### 3.8. Avisar cuando la cuenta está desactivada

Esto salió al probar el panel. Si un usuario desactivado intentaba entrar, le salía "Usuario o contraseña incorrectos", y si lo desactivabas con la sesión abierta le salía "La sesión ha caducado". En ningún caso sabía qué había pasado.

La dificultad era que, si el mensaje "cuenta desactivada" sale con cualquier contraseña, sirve para averiguar qué usuarios existen. Por eso solo se muestra cuando la contraseña es correcta, es decir, al propio usuario:

- Usuario que no existe o contraseña incorrecta: "Usuario o contraseña incorrectos" (como antes).
- Contraseña correcta pero cuenta desactivada: 403 con "Tu cuenta está desactivada. Contacta con un administrador."
- Sesión abierta y se desactiva la cuenta: en la siguiente acción vuelve al login con "Tu cuenta ha sido desactivada. Contacta con un administrador."
- Si además se le había cambiado la contraseña, su sesión vieja ya no demuestra que sea él, así que sale el mensaje normal.

Cambios que hice para esto:

- En `server/users.py`, una función nueva `check_credentials()` que comprueba la contraseña sin mirar si la cuenta está activa. Siempre compara contra un hash (uno falso si el usuario no existe) para que el tiempo de respuesta no dé pistas. `verify_login()` sigue existiendo y ahora la usa por dentro.
- En `server/auth.py`, una función `_session_user()` que devuelve el usuario de la sesión y, si no vale, el motivo. La usan el login, `/session` y la comprobación general de rutas. Los mensajes están en dos constantes. Entrar con la contraseña correcta en una cuenta desactivada se registra como `login_disabled` y no cuenta como intento fallido para el bloqueo.
- En `src/api.js`, la función que se ejecuta con un 401 ahora recibe la respuesta del servidor.
- En `src/auth.js`, si la respuesta indica que la cuenta está desactivada, se muestra ese mensaje en el login. En el formulario de login no hizo falta tocar nada porque ya mostraba el error del servidor.

El test antiguo `test_usuario_desactivado_pierde_la_sesion` lo sustituí por seis tests que comprueban cada uno de los casos de arriba y lo del bloqueo.

### 3.9. Archivos que he tocado en la fase 1

- Nuevos: `server/routes_admin.py`, `src/ui/admin.js`.
- Modificados: `server/users.py`, `server/auth.py`, `backend.py`, `index.html`, `src/auth.js`, `src/api.js`, `src/main.js`, `src/style.css`, `tests/test_backend.py`, `manage_users.py`.

### 3.10. Cosas que cambian para el usuario

- Ya no se puede dejar la aplicación sin ningún admin activo, ni desde la web ni con el script.
- Los usuarios normales no notan nada nuevo, salvo el aviso de cuenta desactivada.
- Un usuario desactivado que pone bien su contraseña recibe un 403 con el motivo, en lugar del 401 de antes.

### 3.11. Pruebas

```text
python -m pytest -q tests/     -> 46 passed, 1 failed
npx vite build                 -> sin errores
```

El test que falla es `test_clave_secreta_se_crea_una_vez_con_permisos_restringidos`. Ya fallaba antes de mis cambios: comprueba permisos de archivo de Linux que en Windows no se aplican.

También lo probé a mano y todo funcionó bien:

1. Como admin aparece el botón y se pueden crear usuarios, cambiarles el rol, desactivarlos y cambiarles la contraseña.
2. Al desactivar a alguien o cambiarle la contraseña, su sesión abierta en otro navegador se cierra.
3. Como usuario normal no aparece el botón, y `fetch('/api/admin/users')` desde la consola devuelve 403.
4. En la fila propia del admin los controles están desactivados.
5. Al cerrar sesión y volver a entrar, el panel aparece vacío y sin contraseñas escritas.
6. En `audit.jsonl` salen los eventos `admin_user_*` sin contraseñas.
7. Se ve bien en modo oscuro y con la ventana estrecha.

---

## 4. Fase 2: estadísticas

### 4.1. Qué se muestra

Al final decidimos empezar solo con un resumen de usuarios y un periodo fijo de 30 días:

- Usuarios (total de cuentas)
- Activos
- Desactivados
- Administradores activos
- Altas nuevas en los últimos 30 días

El resumen de usuarios en realidad no depende de fechas, así que los 30 días solo se aplican a las altas nuevas, que se cuentan con la fecha de creación de cada usuario. Para esta fase no hace falta leer `audit.jsonl`. Las estadísticas de accesos o de anonimizaciones las he dejado para más adelante.

### 4.2. Backend

- En `server/config.py` he añadido `STATS_PERIOD_DAYS = 30`. El servidor lo manda en la respuesta, así el frontend no tiene que tener el número copiado.
- `server/stats.py` (nuevo) hace los cálculos. No usa Flask, igual que `users.py`, para que se pueda probar por separado:
  - `_parse_ts()` convierte las fechas de `users.json` a `datetime`. Si una fecha falta o está mal, se ignora.
  - `user_summary()` hace los recuentos.
  - `summary()` devuelve todo junto con el periodo. Se le puede pasar la fecha actual (`now`) para los tests, y si viene sin zona horaria la toma como UTC.
- En `server/routes_admin.py`, la ruta `GET /admin/stats`. Queda protegida por la misma comprobación de admin que el resto, y solo devuelve números, ningún nombre.


### 4.3. Tests

He añadido `env.stats` a la fixture de `tests/conftest.py` y una función `_set_created()` en los tests para cambiar la fecha de alta de un usuario y simular cuentas antiguas o fechas rotas. Los tests nuevos comprueban:

- Que un usuario normal recibe 403.
- Que los números salen bien con usuarios activos, desactivados, un admin desactivado (que no cuenta), un alta antigua y una fecha rota.
- Que un alta de hace 29 días cuenta como nueva y una de hace 31 no.

### 4.4. Frontend

- En `index.html` he quitado el `hidden` de la pestaña Estadísticas y he añadido su contenido: un título y un contenedor para las tarjetas. También he añadido `aria-controls` en las pestañas y `aria-labelledby` en los paneles.
- `src/ui/adminStats.js` (nuevo) pide `/admin/stats` y pinta una tarjeta por cada cifra. Las tarjetas están definidas en una lista, así que añadir una es añadir una línea.
  - Si falta algún dato, la tarjeta muestra "—" en vez de 0, porque un 0 parecería un dato real.
  - Los números se formatean en español.
  - Si se cierra la sesión mientras llega la respuesta, no se pinta nada.
- En `src/ui/admin.js` he añadido un objeto `CARGAR_PANEL` que dice qué función carga cada pestaña. Esa función se llama cada vez que se abre la pestaña, así los números siempre están actualizados. Al cerrar sesión, el panel vuelve a la pestaña Usuarios. La misma comprobación de "si la sesión se ha cerrado, no pintar" la añadí también a la tabla de usuarios.

### 4.5. Estilos

Para cinco números no tenía sentido meter una librería de gráficos, así que son tarjetas simples en una rejilla que se adapta al ancho de la pantalla. Cada una tiene la etiqueta en gris, el número grande y, en la de altas nuevas, una nota con el periodo. Usan las variables de color del proyecto y se ven bien en modo oscuro.

### 4.6. Archivos que he tocado en la fase 2

- Nuevos: `server/stats.py`, `src/ui/adminStats.js`.
- Modificados: `server/config.py`, `server/routes_admin.py`, `src/ui/admin.js`, `index.html`, `src/style.css`, `tests/conftest.py`, `tests/test_backend.py`.

### 4.7. Pruebas

```text
python -m pytest -q tests/     -> 49 passed
npx vite build                 -> sin errores
```

---

## 5. A decidir.

- Palabras globales: una pestaña para ver, filtrar, añadir y borrar palabras del diccionario y de las listas, tanto globales como de cada usuario. Las rutas ya existen en `server/routes_lists.py`, así que sería sobre todo trabajo de frontend: quitar el `hidden` de la pestaña, montar su panel y añadir su función a `CARGAR_PANEL`.


Cualquier ruta nueva dentro de `/admin` queda protegida automáticamente por la comprobación de admin del blueprint.
