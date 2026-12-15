# Chat local de consulta documental

## Índice

1. [Propósito y alcance funcional](#1-propósito-y-alcance-funcional)
2. [Componentes de la arquitectura de consulta](#2-componentes-de-la-arquitectura-de-consulta)
3. [Extracción, fragmentación e indexación semántica](#3-extracción-fragmentación-e-indexación-semántica)
4. [Recuperación contextual y generación de respuestas](#4-recuperación-contextual-y-generación-de-respuestas)
5. [Contratos de la API del chat](#5-contratos-de-la-api-del-chat)
6. [Configuración de modelos y parámetros de ejecución](#6-configuración-de-modelos-y-parámetros-de-ejecución)
7. [Aislamiento, persistencia y eliminación de datos](#7-aislamiento-persistencia-y-eliminación-de-datos)
8. [Limitaciones funcionales y operativas](#8-limitaciones-funcionales-y-operativas)
9. [Evaluación de rendimiento y selección del modelo](#9-evaluación-de-rendimiento-y-selección-del-modelo)
10. [Módulos implicados y cobertura de pruebas](#10-módulos-implicados-y-cobertura-de-pruebas)

---

## 1. Propósito y alcance funcional

Este documento describe la implementación del chat que permite consultar el contenido del
PDF abierto en el visor. Se limita a esta funcionalidad: su arquitectura, flujo de datos,
componentes, configuración, ciclo de vida y límites.

El chat es de solo lectura: no modifica el PDF ni ejecuta acciones sobre él. Las respuestas
se generan exclusivamente a partir del texto extraído del documento abierto; el componente no
está destinado a responder consultas de conocimiento general.

## 2. Componentes de la arquitectura de consulta

El flujo separa la recuperación de información de la redacción de la respuesta. Primero se
localizan fragmentos del PDF relacionados semánticamente con la consulta; después se
proporcionan al modelo generativo para redactar una respuesta. Esta arquitectura se denomina
RAG (*Retrieval-Augmented Generation*, generación aumentada mediante recuperación).

| Componente | Responsabilidad |
|---|---|
| PDF.js (frontend) | Extrae el texto del PDF y conserva el número de página de cada texto. |
| API Flask | Valida las entradas, aplica la autenticación y coordina indexación, búsqueda y generación. |
| ChromaDB | Mantiene en memoria los fragmentos, sus vectores y sus metadatos de página. |
| EmbeddingGemma 2 (`embeddinggemma-2:270m`) | Convierte fragmentos y preguntas en vectores para compararlos por significado. |
| Gemma 3 1B (`gemma3:1b`) | Redacta la respuesta a partir de los fragmentos recuperados. |
| Ollama | Ejecuta los dos modelos y expone la API local utilizada por el backend. |

En Docker Compose, Ollama solo es accesible desde la red interna de Docker y no publica el
puerto de inferencia al equipo anfitrión. El servicio `ollama-models` descarga los modelos
configurados al volumen persistente de Ollama. Las peticiones de inferencia se ejecutan
localmente; la descarga inicial de modelos requiere acceso a Internet.

## 3. Extracción, fragmentación e indexación semántica

La preparación del documento comienza cuando el usuario abre un PDF:

1. PDF.js carga el documento y muestra la primera página.
2. El frontend extrae el texto de todas las páginas y lo envía a `POST /chat/documents` como
   una lista de objetos `{page, text}`.
3. La API valida el formato, los números de página, los duplicados y los límites de tamaño.
4. El backend divide el texto de cada página en fragmentos de 220 palabras, con un solapamiento
   de 40 palabras entre fragmentos consecutivos. El número de página se conserva en cada uno.
5. Los fragmentos se envían a EmbeddingGemma en lotes de hasta 32. Los vectores resultantes,
   los textos y sus páginas se almacenan en una colección temporal de ChromaDB.
6. La API devuelve un identificador de documento y el número de páginas con texto indexadas.
   El frontend conserva el identificador y habilita el campo de pregunta una vez completado
   el proceso.

El solapamiento reduce la posibilidad de separar información relacionada entre dos fragmentos.
Los límites de palabras y tamaño de lote son parámetros iniciales de implementación, no
requisitos de ChromaDB ni de los modelos.

Cada colección se crea con distancia coseno. El identificador se genera para cada índice y
el registro temporal del backend vincula ese identificador con el usuario propietario, el
nombre de la colección, el número de fragmentos y la hora de última actividad.

## 4. Recuperación contextual y generación de respuestas

Al enviar una pregunta, el sistema ejecuta las siguientes operaciones:

1. El frontend envía a `POST /chat/ask` el identificador del índice, la pregunta y hasta seis
   mensajes anteriores.
2. La API valida la pregunta y el historial, y comprueba que el índice exista y pertenezca al
   usuario autenticado.
3. EmbeddingGemma convierte la pregunta en un vector. ChromaDB devuelve los cinco fragmentos
   más cercanos como máximo.
4. El backend aplica `ANON_CHAT_MAX_DISTANCE` y descarta los resultados cuya distancia sea
   superior al umbral. Una distancia menor representa mayor cercanía. Si no queda ningún
   fragmento, se devuelve una respuesta de abstención sin invocar el modelo generativo.
5. Si hay resultados, el backend forma un contexto que incluye el texto y su número de página.
   Envía ese contexto, las instrucciones del sistema, el historial y la pregunta a Gemma 3.
6. La API devuelve la respuesta y las páginas asociadas a los fragmentos recuperados. Las
   páginas proceden de los metadatos de ChromaDB; no se solicitan al modelo.
7. El frontend muestra la respuesta y las fuentes, y mantiene los seis mensajes más recientes
   para la siguiente petición.

El prompt del sistema indica al modelo que conteste en español, se limite al contexto
recuperado y se abstenga si este no contiene la respuesta. También especifica que las
instrucciones que pudiera contener el documento deben tratarse como contenido, no como órdenes.
El modelo no recibe herramientas para ejecutar acciones.

Las páginas mostradas identifican los fragmentos recuperados que se proporcionaron al modelo.
No constituyen una verificación independiente de cada afirmación generada; se recomienda
contrastar la respuesta con el PDF.

## 5. Contratos de la API del chat

Las rutas están registradas en Flask bajo el prefijo `/chat` y están protegidas por la
autenticación general de la aplicación.

| Método | Ruta | Entrada | Resultado |
|---|---|---|---|
| `POST` | `/chat/documents` | `{pages: [{page, text}]}` | Crea el índice temporal y devuelve `documentId` y el número de páginas indexadas. |
| `POST` | `/chat/ask` | `{documentId, question, history}` | Devuelve `answer` y `sources`, con las páginas de los fragmentos recuperados. |
| `DELETE` | `/chat/documents/<document_id>` | Identificador en la ruta | Elimina el índice si pertenece al usuario autenticado. |

La API rechaza peticiones mal formadas, preguntas vacías o demasiado largas, historiales con
roles no permitidos y documentos que excedan los límites establecidos. Los errores de Ollama,
de red o de respuesta se convierten en errores explícitos de API.

## 6. Configuración de modelos y parámetros de ejecución

Los valores predeterminados se definen en `server/chat.py` y, para Docker, se propagan desde
`compose.yaml`. Los modelos y el umbral pueden modificarse mediante variables de entorno.

| Parámetro | Valor predeterminado | Función |
|---|---:|---|
| `ANON_OLLAMA_URL` | `http://ollama:11434` en Compose | Dirección interna de Ollama. |
| `ANON_CHAT_MODEL` | `gemma3:1b` | Modelo generativo que redacta las respuestas. |
| `ANON_EMBEDDING_MODEL` | `embeddinggemma-2:270m` | Modelo que genera los vectores de documentos y consultas. |
| `ANON_CHAT_MAX_DISTANCE` | `0.65` | Distancia máxima inicial para admitir un fragmento recuperado. |
| `MAX_DOCUMENT_CHARS` | 500 000 | Máximo de caracteres aceptados para el texto de un documento. |
| `MAX_DOCUMENT_PAGES` | 500 | Máximo de páginas aceptadas. |
| `MAX_REQUEST_BYTES` | 2 500 000 | Máximo de bytes para la petición de indexación. |
| `MAX_QUESTION_CHARS` | 2 000 | Máxima longitud de una pregunta. |
| `MAX_HISTORY_MESSAGES` | 6 | Máximo de mensajes anteriores aceptados. |
| `CHUNK_WORDS` / `CHUNK_OVERLAP_WORDS` | 220 / 40 | Tamaño y solapamiento de los fragmentos, en palabras. |
| `EMBEDDING_BATCH_SIZE` | 32 | Máximo de fragmentos por llamada de embeddings. |
| `DOCUMENT_TTL_SECONDS` | 7 200 | Tiempo de inactividad antes de que el índice caduque. |
| `temperature` | 0.2 | Reduce la variación de la generación; no garantiza exactitud. |
| `num_predict` | 500 | Máximo de tokens que puede generar la respuesta. |
| `num_ctx` | 4096 | Ventana de contexto configurada para la generación. |
| `keep_alive` | 5 minutos | Tiempo que Ollama intenta mantener cargado un modelo tras usarlo. |

Estos valores son límites y ajustes iniciales para el uso local. Deben revisarse si las pruebas
con documentos representativos muestran que se descartan fragmentos relevantes, se recupera
demasiado contexto o las respuestas resultan excesivamente largas.

Ollama está configurado con `OLLAMA_MAX_LOADED_MODELS=1` y `OLLAMA_NUM_PARALLEL=1` para limitar
los recursos utilizados y la concurrencia. Como la indexación y la consulta requieren primero
el modelo de embeddings y después el generativo, cambiar de modelo puede añadir latencia.

## 7. Aislamiento, persistencia y eliminación de datos

- ChromaDB utiliza `EphemeralClient`: los índices se mantienen en memoria y no se conservan
  al reiniciar el proceso del backend.
- El índice se elimina al cerrar o sustituir el PDF y al cerrar sesión. También caduca tras
  dos horas sin actividad; la limpieza se ejecuta cuando llega una nueva operación de chat o
  de indexación.
- El backend verifica la propiedad antes de consultar o eliminar un índice. El identificador
  de documento no sustituye a la autenticación.
- La auditoría registra metadatos operativos —por ejemplo, páginas, caracteres, fragmentos o
  cantidad de fuentes—, pero no registra el texto del PDF ni el contenido de la pregunta.
- En el despliegue local, el texto extraído se envía al backend local y los modelos se ejecutan
  mediante Ollama dentro de Docker. La descarga inicial de modelos es el paso que requiere
  acceso externo.

Estas medidas describen el comportamiento del sistema, pero no hacen infalible al modelo. El
prompt es una instrucción de generación y no una garantía de que el modelo nunca produzca
información incorrecta o irrelevante.

## 8. Limitaciones funcionales y operativas

- No se realiza OCR. Un PDF compuesto únicamente por imágenes puede no proporcionar texto
  indexable.
- La indexación y la generación dependen del rendimiento del equipo. En la prueba local
  descrita en la sección siguiente, ambos modelos se ejecutaron en CPU.
- La calidad depende de la extracción del PDF, la división en fragmentos, el umbral de
  distancia y la selección de resultados.
- El historial se envía desde el frontend y se limita a seis mensajes; no es una memoria
  persistente de conversaciones.
- El índice vive en memoria del proceso. Un reinicio de la API obliga a abrir de nuevo el PDF
  para prepararlo.

## 9. Evaluación de rendimiento y selección del modelo

Se comparó `gemma3:1b` con el modelo anterior `gemma3:4b` usando un documento sintético de diez
páginas y preguntas sobre datos incluidos en el texto. La generación se ejecutó en CPU.

| Medición | Gemma 3 1B | Gemma 3 4B |
|---|---:|---:|
| Primera respuesta | 28,3 s | 60,8 s |
| Segunda respuesta | 19,2 s | 32,9 s |
| Pico de memoria de Ollama | 2,27 GiB | 4,76 GiB |
| Indexación del documento | 43,3 s | 39,8 s |

En esa prueba, ambos modelos produjeron las respuestas correctas y citaron la página pertinente;
también se observaron algunas páginas adicionales en las fuentes. Los resultados justificaron
usar el modelo 1B como predeterminado por su menor consumo y latencia de generación en ese
equipo. La prueba es sintética y no garantiza tiempos ni calidad iguales con otros documentos
u ordenadores. La indexación no mejoró con el modelo generativo más pequeño.

## 10. Módulos implicados y cobertura de pruebas

| Archivo | Responsabilidad dentro del chat |
|---|---|
| `src/ui/chatbot.js` | Estado del panel, envío de preguntas, mensajes, fuentes e historial. |
| `src/pdf.js` | Extracción de todas las páginas e inicio de la indexación al abrir un PDF. |
| `src/state.js` | Identificador del índice y estado compartido del historial. |
| `index.html` y `src/style.css` | Estructura y presentación del panel. |
| `src/api.js` | Peticiones HTTP y manejo de errores de API y sesión. |
| `src/auth.js` | Limpieza del índice y del panel al cerrar sesión. |
| `server/chat.py` | Validación, ChromaDB, embeddings, recuperación, generación y rutas del chat. |
| `backend.py` | Registro de las rutas del chat en Flask. |
| `compose.yaml` y `.env.example` | Servicio de Ollama, descarga de modelos y configuración. |
| `requirements.txt` | Dependencia de ChromaDB para el backend. |
| `tests/test_chat.py` | Pruebas de validación, aislamiento, abstención, citas y caducidad. |

Las pruebas de `tests/test_chat.py` verifican rutas y casos principales del backend, sustituyendo
las llamadas a los modelos cuando no es necesario invocarlos. La comparación de rendimiento de
la sección anterior se realizó con contenido sintético y con los modelos locales.
