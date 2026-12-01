# Visor PDF & Anonimización

Aplicación web para abrir un PDF, revisar su texto y sustituir los datos personales por
etiquetas como `[NOMBRE]` o `[DNI]`, de forma que el documento se pueda compartir sin
incumplir el RGPD. Está hecha para la Consejería de Transformación Digital de la Junta de
Andalucía.

**Versión 3.0.0** · [Registro de cambios](CHANGELOG.md) ·
[Todas las versiones](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases)

> Esta es la versión de partida, tal como la recibió el equipo actual. No tiene cuentas de
> usuario: cualquiera con acceso al puerto puede usarla. La más reciente está en la página de
> [versiones](https://github.com/rubenpalomequejuarez/AnonimizacionApp/releases).

## Qué hace

- Detecta nombres, lugares, organizaciones, fechas, profesiones, edades, correos, teléfonos,
  DNI y direcciones con cuatro métodos combinables: IA, expresiones regulares, diccionario y
  Presidio.
- Pregunta entidad por entidad antes de anonimizar, y cualquier etiqueta se puede deshacer
  con un clic.
- Exporta el resultado a PDF, TXT o JSON, o lo imprime.
- Tiene modo oscuro.

## Requisitos

- Python 3.10 o superior.
- Node.js 18 o superior.
- Unos 4 GB de RAM libres para el modelo de IA.

Esta versión no trae Docker ni `requirements.txt`: las dependencias se instalan a mano.

## Instalación

Backend, en una terminal:

```bash
python -m venv venv
venv\Scripts\activate            # Windows
source venv/bin/activate         # Linux / macOS
pip install flask flask-cors torch transformers
python backend.py
```

Tarda entre 15 y 60 segundos en arrancar mientras carga el modelo. Queda escuchando en
`http://127.0.0.1:5000`.

Hay dos extras opcionales. El backend los usa si están instalados y, si no, sigue sin ellos:

```bash
# spaCy, como refuerzo de la IA
pip install spacy
python -m spacy download es_core_news_lg

# Presidio, el cuarto método de anonimización
pip install presidio-analyzer presidio-anonymizer
```

Frontend, en otra terminal:

```bash
npm install
npm run dev
```

Entra en **http://localhost:5173**.

Si Hugging Face limitara las descargas del modelo, define la variable de entorno `HF_TOKEN`
con tu token antes de arrancar el backend.

## Guía de uso

### La pantalla principal

A la izquierda está el texto del PDF original y a la derecha el resultado anonimizado.

| Botón | Para qué |
|---|---|
| **Abrir PDF** | Carga un documento |
| **Anonimizar** | Detecta los datos personales y pregunta uno por uno si se tachan |
| **Guardar** | Exporta el resultado a `.pdf`, `.txt` o `.json` |
| **Imprimir** | Imprime el resultado |
| **Reiniciar** | Vuelve al estado inicial y descarta los cambios |
| **Diccionario** | Muestra las palabras guardadas y permite borrarlas |
| **Modo oscuro** | Cambia el tema |
| **Ajustes** | Elige los métodos de anonimización y los tipos de dato |

### Anonimizar un documento

1. Pulsa **Abrir PDF** y elige el archivo.
2. Pulsa **Anonimizar**. Por cada dato detectado puedes elegir *Anonimizar*, *Dejar como
   está* o *Cancelar*.
3. Si una etiqueta no debería estar, haz clic derecho sobre ella y quita la anonimización.
4. Cuando el resultado te convenza, pulsa **Guardar** o **Imprimir**.

### Métodos de anonimización

En **Ajustes** puedes activar uno o varios a la vez:

- **IA**: el modelo `BSC-LT/roberta_model_for_anonimization`. Es el más preciso.
- **Expresiones regulares**: más rápido y menos preciso, para formatos fijos.
- **Diccionario**: tacha las palabras guardadas en `dictionary.json`.
- **Presidio**: el motor de Microsoft. Solo aparece disponible si está instalado.

### El diccionario

Selecciona un texto y, con clic derecho, añádelo al diccionario. En esta versión el
diccionario es **común para todos**: una palabra que añade una persona se tacha en los
documentos de cualquiera.

## Limitaciones conocidas

- **No hay cuentas ni contraseñas.** Cualquiera que llegue al puerto puede usarla, y no queda
  registro de quién hace qué.
- **El servidor arranca con el depurador de Flask encendido** y con CORS abierto a cualquier
  origen. No debe exponerse fuera del propio equipo.
- **El modelo de IA solo lee unas 400 palabras por página.** Lo que queda al final no se
  analiza y no se avisa.
- **La firma digital no se quita del PDF que se muestra**, porque el frontend llama a una ruta
  (`/redact-firma`) que no existe en el backend. Del texto anonimizado sí se quita.
