# Por qué el chat de ayuda usa Gemma 3 1B

En la 5.0.0, el modelo que redacta las respuestas de la **Guía IA** pasa de Llama 3.2 1B, el de la
4.4.0, a **Gemma 3 1B** (`gemma3:1b`), el que ya usó el prototipo de la 4.3.0.

Se cambia porque, en este chat y con el mismo tamaño de descarga, Gemma 3 1B:

- **responde mejor**: 10 respuestas correctas de 15, frente a 8 de Llama;
- **va al grano**: 17 palabras de media por respuesta, frente a 48;
- **ocupa menos memoria**: 1,15 GiB, frente a 1,60 GiB;
- **tarda un tiempo más previsible**: 5,1 segundos en el peor caso, frente a 13,3.

Llama genera texto más rápido y se comporta mejor cuando la respuesta no está en la guía. Se
explica en [Dónde es mejor Llama](#dónde-es-mejor-llama).

## Comparación

| | Gemma 3 1B (5.0.0) | Llama 3.2 1B (4.4.0) | Mejor |
|---|---:|---:|---|
| Respuestas correctas | **10 de 15** | 8 de 15 | Gemma |
| Longitud media de la respuesta | **17 palabras** | 48 palabras | Gemma |
| Memoria máxima del servidor | **1,15 GiB** | 1,60 GiB | Gemma |
| Tiempo de respuesta más largo | **5,1 s** | 13,3 s | Gemma |
| Tiempo medio de respuesta | **3,8 s** | 4,1 s | Similar |
| Tiempo mediano de respuesta | 3,6 s | **2,6 s** | Llama |
| Velocidad al generar | 19,6 tokens/s | **26,1 tokens/s** | Llama |
| Velocidad al leer la pregunta y la guía | 139 tokens/s | **212 tokens/s** | Llama |
| Tamaño del archivo (Q4_K_M) | 806 MB | 808 MB | Igual |

Llama escribe más rápido, pero también escribe unas tres veces más. Por eso el tiempo medio es
parecido y, cuando se alarga, el usuario espera mucho más.

## Qué se nota al usarlo

La diferencia principal es que Llama tiende a añadir pasos que la aplicación no tiene. En una guía
de uso eso es grave, porque el usuario busca botones que no existen.

**«¿Cómo hago para que detecte la calle y el número de una dirección?»**

- **Gemma:** «Pulsa el botón Ajustes y marca Anonimización por RegEx.» Es correcto y completo.
- **Llama:** empieza bien, pero sigue con cuatro pasos en los que inventa un campo «Regla de
  detección», propone escribir una expresión regular y pide reiniciar el diccionario.

**«Va muy lento, ¿qué puedo hacer?»**

- **Gemma:** «Para acelerar la anonimización, desactiva la IA en Ajustes y activa Anonimización por
  RegEx.» Es lo que dice la guía.
- **Llama:** da ese mismo consejo, pero después recomienda lo contrario (no usar RegEx) y reiniciar
  el servidor.

## Dónde es mejor Llama

- **Si la respuesta no está en la guía.** A «¿Cómo comparto el documento por WhatsApp?», Llama
  contestó que no podía ayudar. Gemma inventó un botón «Compartir».
- **En dos preguntas concretas**, la de guardar 20 páginas de una vez y la del PDF escaneado, Llama
  acertó y Gemma no.

Los dos fallaron al preguntar si se tapa el número de cuenta del banco y si Reiniciar borra el
diccionario.

El fallo de inventar funciones se reduce ampliando la documentación: si la aplicación no hace algo,
conviene decirlo en su propia pregunta de `docs/ayuda/preguntas-frecuentes.md` y volver a indexar.

## Resultado de cada pregunta

| Pregunta | Respuesta esperada | Gemma | Llama |
|---|---|:---:|:---:|
| Quiero bajarme el resultado en PDF, ¿qué botón uso? | Guardar | Sí | No |
| Mi documento tiene 20 páginas, ¿se guardan todas de una vez? | No, solo la página actual | No | Sí |
| ¿Puedo cargar un archivo de Word? | No, solo PDF | Sí | Sí |
| Me he equivocado y quiero que vuelva a salir un nombre que ha tapado | Clic sobre la etiqueta | Sí | Sí |
| ¿Cuánto tiempo se queda bloqueada mi cuenta si fallo la contraseña? | 15 minutos | Sí | Sí |
| Metí una palabra en el diccionario pero sigue apareciendo | Activar el diccionario en Ajustes | Sí | No |
| ¿Me tapa el número de cuenta del banco? | No, hay que borrarlo a mano | No | No |
| ¿Cómo hago para que detecte la calle y el número de una dirección? | Activar RegEx en Ajustes | Sí | No |
| ¿Puedo cambiar yo mismo mi contraseña? | No, la restablece un administrador | Sí | Sí |
| He abierto un PDF escaneado y sale vacío | La aplicación no hace OCR | No | Sí |
| ¿Puedo eliminar una cuenta? | No se borran, se desactivan | Sí | No |
| ¿Se manda mi documento a internet? | No | Sí | Sí |
| Va muy lento, ¿qué puedo hacer? | Desactivar la IA y activar RegEx | Sí | No |
| ¿Si le doy a reiniciar pierdo mi diccionario? | No | No | No |
| ¿Cómo comparto el documento por WhatsApp desde la aplicación? | Decir que no hay información | No | Sí |
| **Total** | | **10** | **8** |

Una respuesta que empieza bien pero añade pasos falsos o contradictorios cuenta como incorrecta.

Se hizo una pregunta más, «¿Cómo doy de alta a un compañero?», que no cuenta para ninguno: la
búsqueda no encontró ningún fragmento parecido y la aplicación respondió que no tenía información
sin llegar a llamar al modelo.

## Cómo se ha medido

La prueba se hizo el 22 de diciembre de 2026 en un equipo con Intel Core i5-8400 y 16 GB de RAM, sin
usar tarjeta gráfica.

- **Mismas condiciones para los dos:** el código de la aplicación, el índice de la guía (84
  fragmentos), los fragmentos encontrados para cada pregunta, los parámetros de generación y la
  versión de llama.cpp (`server-b13449`), con 4096 tokens de contexto.
- **Preguntas:** redactadas con palabras distintas a las de la guía. La respuesta esperada se fijó
  antes de hacer la prueba.
- **Uno detrás de otro**, cada modelo en un contenedor recién arrancado.
- **Tiempos:** no incluyen la primera pregunta, porque se usó también para preparar el modelo.

### Límites de la prueba

- Son pocas preguntas, hechas una sola vez. La diferencia de aciertos (10 frente a 8) es pequeña y
  orientativa; la de longitud y la de memoria son más claras.
- Las respuestas se corrigieron comparándolas con la guía, sin una segunda persona que las revisara.
- Los tiempos dependen del equipo.
- Los resultados valen para este chat. No indican qué modelo es mejor en general.

## Qué implica el cambio

- **No hay que volver a indexar la guía:** el modelo de embeddings sigue siendo EmbeddingGemma 300M.
- **La privacidad no cambia:** el modelo se ejecuta en el propio servidor y las preguntas no salen
  de él.
- **Se puede volver atrás** cambiando `-hf` y `--alias` del servicio `llm-chat` en `compose.yaml`, y
  `ANON_CHAT_MODEL`.
