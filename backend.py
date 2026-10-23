import os
import re
import json
import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
from transformers import pipeline

# ============================================================
# APP
# ============================================================

app = Flask(__name__)
CORS(app)


# ============================================================
# ARCHIVOS DE DATOS
# ============================================================

DICTIONARY_FILE     = "dictionary.json"
NOMBRES_FILE        = "nombres.json"
LUGARES_FILE        = "lugares.json"
ORGANIZACIONES_FILE = "organizaciones.json"
FECHAS_FILE         = "fechas.json"

FILE_MAP = {
    "nombres":        NOMBRES_FILE,
    "lugares":        LUGARES_FILE,
    "organizaciones": ORGANIZACIONES_FILE,
    "fechas":         FECHAS_FILE,
}


# ============================================================
# CARGA DE MODELOS
# ============================================================

print("⏳ Cargando modelo NER...")
ner = pipeline(
    "ner",
    model="BSC-LT/roberta_model_for_anonimization",
    aggregation_strategy="simple"
)
print("✅ Modelo NER cargado")

try:
    import spacy
    nlp = spacy.load("es_core_news_lg")
    print("✅ spaCy cargado")
except Exception:
    nlp = None
    print("⚠️ spaCy no disponible")

# ============================================================
# CARGA DE PRESIDIO
# ============================================================

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_anonymizer import AnonymizerEngine
    from presidio_anonymizer.entities import OperatorConfig

    # Configurar motor NLP con spaCy en español
    provider = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "es", "model_name": "es_core_news_lg"}]
    })
    nlp_engine = provider.create_engine()
    presidio_analyzer  = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["es"])
    presidio_anonymizer = AnonymizerEngine()
    PRESIDIO_DISPONIBLE = True
    print("✅ Presidio cargado")
except Exception as ex:
    PRESIDIO_DISPONIBLE = False
    presidio_analyzer   = None
    presidio_anonymizer = None
    print(f"⚠️ Presidio no disponible: {ex}")

# Mapa de entidades Presidio → etiquetas propias
PRESIDIO_ENTITY_MAP = {
    "PERSON":            "[NOMBRE]",
    "LOCATION":          "[LUGAR]",
    "ORGANIZATION":      "[ORGANIZACION]",
    "EMAIL_ADDRESS":     "[EMAIL]",
    "PHONE_NUMBER":      "[TEL]",
    "DATE_TIME":         "[FECHA]",
    "NRP":               "[NOMBRE]",
    "CREDIT_CARD":       "[CENSURADO]",
    "IBAN_CODE":         "[CENSURADO]",
    "IP_ADDRESS":        "[CENSURADO]",
    "URL":               "[EMAIL]",
    "ES_NIF":            "[DNI]",
    "ES_NIE":            "[DNI]",
    "ES_NUMERO_CUENTA":  "[CENSURADO]",
}


# ============================================================
# EXPRESIONES REGULARES
# ============================================================

REGEX_PROFESIONES = re.compile(
    r'\b(m[eé]dico|doctora?|enfermero|enfermera|ingeniero|ingeniera|'
    r'abogado|abogada|profesor|profesora|arquitecto|arquitecta|'
    r'polic[ií]a|bombero|bombera|programador|programadora|'
    r'psic[oó]logo|psic[oó]loga|fisioterapeuta|farmac[eé]utico|'
    r'farmac[eé]utica|dentista|veterinario|veterinaria|maestro|maestra|'
    r'juez|jueza|fiscal|notario|notaria|dise[ñn]ador|dise[ñn]adora|'
    r'periodista|economista|bi[oó]logo|bi[oó]loga|qu[ií]mico|qu[ií]mica|'
    r'f[ií]sico|f[ií]sica|matem[aá]tico|matem[aá]tica|historiador|'
    r'historiadora|escritor|escritora|actor|actriz|m[uú]sico|'
    r'director|directora|gerente|administrativo|administrativa|contable|'
    r'electricista|fontanero|fontanera|carp[ií]ntero|carp[ií]ntera|'
    r'mec[aá]nico|mec[aá]nica|conductor|conductora|piloto|marinero|'
    r'marinera|militar|soldado|sargento|teniente|coronel|general)\b',
    re.IGNORECASE
)

REGEX_DIRECCIONES = re.compile(
    r'(?i)\b(calle|c/\.?|avda?\.?|avenida|plaza|pza?\.?|paseo|'
    r'carretera|ctra?\.?|camino|ronda|traves[ií]a|urbanizaci[oó]n|urb\.?|'
    r'polígono|pol\.?|barrio|bº|sector|v[ií]a)\s*\.?\s*'
    r'[a-záéíóúñA-ZÁÉÍÓÚÑ][a-záéíóúñA-ZÁÉÍÓÚÑ0-9\s\-,\.ªº]{2,60}'
    r'(?:\s*[,\-–]\s*\d{1,4}\s*[a-záéíóúA-ZÁÉÍÓÚ]?'
    r'(?:\s*[,\-–]\s*\d{1,2}[ªº]?)?)?'
)

REGEX_CP_CIUDAD = re.compile(
    r'(?<!\d)(0[1-9]|[1-4]\d|5[0-2])\d{3}(?!\d)'
    r'(?:\s+[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑA-Za-záéíóúñ\s\-]{2,30})?'
)

REGEX_CIUDAD_MAYUS = re.compile(
    r'(?<=\d{5}\s)[A-ZÁÉÍÓÚÑ]{3,}(?:\s[A-ZÁÉÍÓÚÑ]{3,}){0,3}\b'
)

REGEX_URL = re.compile(
    r'(?:https?://)'
    r'[a-zA-Z0-9][a-zA-Z0-9\-\.]*\.[a-zA-Z]{2,6}'
    r'(?:/[^\s]*)?'
    r'|'
    r'(?:www\.)'
    r'[a-zA-Z0-9][a-zA-Z0-9\-\.]*\.[a-zA-Z]{2,6}'
    r'(?:/[^\s]*)?'
    r'|'
    r'[a-zA-Z0-9][a-zA-Z0-9\-]*'
    r'\.[a-zA-Z0-9][a-zA-Z0-9\-]+'
    r'\.[a-zA-Z]{2,6}'
    r'(?:/[^\s]*)?'
)

REGEX_TELEFONO = re.compile(
    r'(?<!\d)'
    r'(\+34[\s\-]?)?'
    r'[6-9]\d{2}'
    r'[\s\-]?\d{3}'
    r'[\s\-]?\d{3}'
    r'(?!\d)',
    re.IGNORECASE
)

REGEX_DNI = re.compile(r'(?<!\d)\d{8}[A-HJ-NP-TV-Z](?!\d)', re.IGNORECASE)
REGEX_NIE = re.compile(r'(?<![A-Z])[XYZ]\d{7}[A-HJ-NP-TV-Z](?!\d)', re.IGNORECASE)

REGEX_FECHA_NUMERICA = re.compile(
    r'(?<!\d)\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}(?!\d)'
)
REGEX_FECHA_LITERAL = re.compile(
    r'\b\d{1,2}\s+(de\s+)?(enero|febrero|marzo|abril|mayo|junio|julio|agosto|'
    r'septiembre|octubre|noviembre|diciembre)(\s+de\s+\d{2,4})?\b',
    re.IGNORECASE
)

REGEX_EDAD  = re.compile(r'\b\d{1,3}\s+años?(\s+de\s+edad)?\b', re.IGNORECASE)
REGEX_EMAIL = re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b')
REGEX_CP    = re.compile(r'(?<!\d)(0[1-9]|[1-4]\d|5[0-2])\d{3}(?!\d)')


# ============================================================
# PALABRAS EXCLUIDAS DEL NER
# ============================================================

PALABRAS_EXCLUIDAS = {
    'el','la','los','las','un','una','unos','unas','de','del','al',
    'en','con','por','para','sin','sobre','ante','bajo','me','mi',
    'se','su','yo','tu','él','ella','nos','es','son','soy','fue',
    'enero','febrero','marzo','abril','mayo','junio','julio','agosto',
    'septiembre','octubre','noviembre','diciembre',
    'lunes','martes','miércoles','jueves','viernes','sábado','domingo',
    'resolución','orden','decreto','ley','artículo','disposición',
    'boletín','boja','boe','bop','anexo','expediente','procedimiento',
    'consejería','delegación','dirección','subdirección','servicio',
    'sección','negociado','unidad','departamento','ministerio',
    'junta','diputación','ayuntamiento','gobierno','estado',
    'administración','entidad','organismo','institución','fundación',
    'tribunal','juzgado','sala','magistrado','letrado',
    'convocatoria','subvención','concesión','modalidad','programa',
    'formación','empleo','trabajo','empresa','contrato','acuerdo',
    'bases','reguladoras','concurrencia','competitiva','materia',
    'profesional','ocupadas','trabajadoras','personas','desempleadas',
    'previstas','publicación','oficial','número','fecha','página',
    'primero','segundo','tercero','cuarto','quinto','sexto',
    'andalucía','españa','madrid','barcelona','valencia','sevilla',
    'málaga','granada','córdoba','huelva','jaén','cádiz','almería',
}


# ============================================================
# UTILIDADES — ARCHIVOS JSON
# ============================================================

def load_json_list(filepath):
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_json_list(filepath, data):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_dictionary():
    return load_json_list(DICTIONARY_FILE)

def save_dictionary(words):
    save_json_list(DICTIONARY_FILE, words)

def build_regex_from_list(words):
    if not words:
        return None
    sorted_words = sorted(words, key=len, reverse=True)
    pattern = '|'.join(re.escape(w) for w in sorted_words)
    return re.compile(
        r'(?<![a-zA-ZáéíóúñÁÉÍÓÚÑ])(' + pattern + r')(?![a-zA-ZáéíóúñÁÉÍÓÚÑ])',
        re.IGNORECASE
    )

def apply_json_lists(text):
    nombres = load_json_list(NOMBRES_FILE)
    lugares = load_json_list(LUGARES_FILE)
    orgs    = load_json_list(ORGANIZACIONES_FILE)

    if nombres:
        rx = build_regex_from_list(nombres)
        if rx: text = rx.sub('[NOMBRE]', text)
    if lugares:
        rx = build_regex_from_list(lugares)
        if rx: text = rx.sub('[LUGAR]', text)
    if orgs:
        rx = build_regex_from_list(orgs)
        if rx: text = rx.sub('[ORGANIZACION]', text)

    return text


# ============================================================
# ELIMINACIÓN DE FIRMA DIGITAL
# ============================================================

def remove_firma(text):
    text = re.sub(
        r'Puede verificar la integridad de este documento.*?'
        r'(?:indicando el c[oó]digo de VERIFICACI[OÓ]N|VERIFICACI[OÓ]N)\s*',
        '', text, flags=re.IGNORECASE | re.DOTALL
    )
    text = re.sub(
        r'C[oó]digo Seguro de verificaci[oó]n:.*?'
        r'(?:de firma electr[oó]nica\.?|electr[oó]nica\.)\s*',
        '', text, flags=re.IGNORECASE | re.DOTALL
    )
    text = re.sub(
        r'FIRMADO\s+POR\s+[A-ZÁÉÍÓÚÑ\s\.]+(?:FECHA\s+)?\d{2}/\d{2}/\d{4}',
        '', text, flags=re.IGNORECASE
    )
    text = re.sub(r'\b[A-Za-z0-9+/]{20,}={0,2}\b', '', text)
    text = re.sub(r'Es copia aut[eé]ntica de documento electr[oó]nico', '', text, flags=re.IGNORECASE)
    text = re.sub(r'Correo-e:\s*\S+@\S+', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# ============================================================
# ANONIMIZACIÓN CON IA (Transformers + spaCy)
# ============================================================

def anonymize_text(text, tipos_permitidos=None):
    if tipos_permitidos is None:
        tipos_permitidos = {'NOMBRE','LUGAR','ORGANIZACION','FECHA','PROFESION','EDAD','EMAIL','TEL','DNI'}

    if not text:
        return ""

    text = remove_firma(text)
    reemplazos = []
    usados     = []

    def sin_overlap(s, e):
        return all(e <= s2 or s >= e2 for s2, e2 in usados)

    def añadir(s, e, label):
        tipo = label.strip('[]')
        if tipo not in tipos_permitidos:
            return
        texto = text[s:e].lower().strip()
        if texto in PALABRAS_EXCLUIDAS:
            return
        if sin_overlap(s, e):
            reemplazos.append((s, e, label))
            usados.append((s, e))

    if 'NOMBRE' in tipos_permitidos or 'LUGAR' in tipos_permitidos or 'ORGANIZACION' in tipos_permitidos:
        try:
            entidades = ner(text)
            for ent in entidades:
                start = ent['start']
                end   = ent['end']
                label = ent['entity_group']
                score = ent.get('score', 0)
                if score < 0.80:
                    continue
                if label == 'PER' and 'NOMBRE' in tipos_permitidos:
                    añadir(start, end, '[NOMBRE]')
                elif label == 'LOC' and 'LUGAR' in tipos_permitidos:
                    añadir(start, end, '[LUGAR]')
                elif label == 'ORG' and 'ORGANIZACION' in tipos_permitidos:
                    añadir(start, end, '[ORGANIZACION]')
        except Exception as e:
            print(f"⚠️ Error en NER: {e}")

    if nlp and ('NOMBRE' in tipos_permitidos or 'LUGAR' in tipos_permitidos or 'ORGANIZACION' in tipos_permitidos):
        try:
            doc = nlp(text)
            for ent in doc.ents:
                if ent.label_ in ("PER", "PERSON") and 'NOMBRE' in tipos_permitidos:
                    añadir(ent.start_char, ent.end_char, '[NOMBRE]')
                elif ent.label_ in ("LOC", "GPE") and 'LUGAR' in tipos_permitidos:
                    añadir(ent.start_char, ent.end_char, '[LUGAR]')
                elif ent.label_ == "ORG" and 'ORGANIZACION' in tipos_permitidos:
                    añadir(ent.start_char, ent.end_char, '[ORGANIZACION]')
        except Exception as e:
            print(f"⚠️ Error en spaCy: {e}")

    if 'PROFESION' in tipos_permitidos:
        for m in REGEX_PROFESIONES.finditer(text):
            añadir(m.start(), m.end(), '[PROFESION]')

    if 'DIRECCION' in tipos_permitidos:
        for m in REGEX_DIRECCIONES.finditer(text):
            añadir(m.start(), m.end(), '[DIRECCION]')

    if 'LUGAR' in tipos_permitidos:
        for m in REGEX_CP_CIUDAD.finditer(text):
            añadir(m.start(), m.end(), '[LUGAR]')

    resultado = text
    for s, e, label in sorted(reemplazos, key=lambda x: x[0], reverse=True):
        resultado = resultado[:s] + label + resultado[e:]

    if 'EDAD' in tipos_permitidos:
        resultado = REGEX_EDAD.sub('[EDAD]', resultado)
    if 'FECHA' in tipos_permitidos:
        resultado = REGEX_FECHA_LITERAL.sub('[FECHA]', resultado)
        resultado = REGEX_FECHA_NUMERICA.sub('[FECHA]', resultado)
    if 'EMAIL' in tipos_permitidos:
        resultado = REGEX_URL.sub('[EMAIL]', resultado)
        resultado = REGEX_EMAIL.sub('[EMAIL]', resultado)
    if 'TEL' in tipos_permitidos:
        resultado = REGEX_TELEFONO.sub('[TEL]', resultado)
    if 'DNI' in tipos_permitidos:
        resultado = REGEX_NIE.sub('[DNI]', resultado)
        resultado = REGEX_DNI.sub('[DNI]', resultado)

    resultado = re.sub(r'(\[[A-ZÁÉÍÓÚÑ]+\])(\s*\1)+', r'\1', resultado)
    resultado = re.sub(r'\s+', ' ', resultado).strip()

    return resultado


# ============================================================
# ANONIMIZACIÓN SOLO CON REGEX
# ============================================================

def anonymize_text_regex(text):
    if not text:
        return ""

    text      = remove_firma(text)
    resultado = text

    resultado = REGEX_URL.sub('[EMAIL]', resultado)
    resultado = REGEX_EMAIL.sub('[EMAIL]', resultado)
    resultado = REGEX_TELEFONO.sub('[TEL]', resultado)
    resultado = REGEX_NIE.sub('[DNI]', resultado)
    resultado = REGEX_DNI.sub('[DNI]', resultado)
    resultado = REGEX_FECHA_LITERAL.sub('[FECHA]', resultado)
    resultado = REGEX_FECHA_NUMERICA.sub('[FECHA]', resultado)
    resultado = REGEX_EDAD.sub('[EDAD]', resultado)
    resultado = REGEX_DIRECCIONES.sub('[DIRECCION]', resultado)
    resultado = REGEX_CP_CIUDAD.sub('[LUGAR]', resultado)
    resultado = REGEX_CIUDAD_MAYUS.sub('[LUGAR]', resultado)
    resultado = REGEX_PROFESIONES.sub('[PROFESION]', resultado)
    resultado = apply_json_lists(resultado)

    resultado = re.sub(r'(\[[A-ZÁÉÍÓÚÑ]+\])(\s*\1)+', r'\1', resultado)
    resultado = re.sub(r'\s+', ' ', resultado).strip()

    return resultado


# ============================================================
# ANONIMIZACIÓN CON PRESIDIO
# ============================================================

def anonymize_text_presidio(text):
    """Anonimización usando Microsoft Presidio."""
    if not text:
        return ""
    if not PRESIDIO_DISPONIBLE:
        return text

    text = remove_firma(text)

    try:
        resultados = presidio_analyzer.analyze(
            text=text,
            language="es",
            entities=list(PRESIDIO_ENTITY_MAP.keys())
        )

        # Ordenar por posición de mayor a menor para no desplazar índices
        resultados = sorted(resultados, key=lambda x: x.start, reverse=True)

        resultado = text
        for r in resultados:
            etiqueta = PRESIDIO_ENTITY_MAP.get(r.entity_type, '[CENSURADO]')
            texto_orig = resultado[r.start:r.end].lower().strip()
            if texto_orig in PALABRAS_EXCLUIDAS:
                continue
            resultado = resultado[:r.start] + etiqueta + resultado[r.end:]

        resultado = re.sub(r'(\[[A-ZÁÉÍÓÚÑ]+\])(\s*\1)+', r'\1', resultado)
        resultado = re.sub(r'\s+', ' ', resultado).strip()
        return resultado

    except Exception as e:
        print(f"⚠️ Error en Presidio: {e}")
        return text


# ============================================================
# RUTAS API — ANONIMIZACIÓN
# ============================================================

@app.route('/anonymize', methods=['POST'])
def anonymize():
    try:
        data = request.get_json()
        text = data.get('text', '')
        tipos_permitidos = set(data.get('tipos', [
            'NOMBRE','LUGAR','ORGANIZACION','FECHA','PROFESION',
            'EDAD','EMAIL','TEL','DNI'
        ]))
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        result = anonymize_text(text, tipos_permitidos)
        result = apply_json_lists(result)
        return jsonify({"anonymizedText": result})
    except Exception as e:
        print("❌ ERROR /anonymize:", e)
        return jsonify({"error": str(e)}), 500


@app.route('/anonymize-regex', methods=['POST'])
def anonymize_regex():
    try:
        data = request.get_json()
        text = data.get('text', '')
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        return jsonify({"anonymizedText": anonymize_text_regex(text)})
    except Exception as e:
        print("❌ ERROR /anonymize-regex:", e)
        return jsonify({"error": str(e)}), 500


@app.route('/anonymize-dictionary', methods=['POST'])
def anonymize_dictionary():
    try:
        data = request.get_json()
        text = data.get('text', '')
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        dictionary = load_dictionary()
        for palabra in dictionary:
            if palabra.strip():
                text = re.sub(re.escape(palabra), '[CENSURADO]', text, flags=re.IGNORECASE)
        return jsonify({"anonymizedText": text})
    except Exception as e:
        print("❌ ERROR /anonymize-dictionary:", e)
        return jsonify({"error": str(e)}), 500


@app.route('/anonymize-presidio', methods=['POST'])
def anonymize_presidio():
    try:
        data = request.get_json()
        text = data.get('text', '')
        if not text:
            return jsonify({"error": "Texto vacío"}), 400
        if not PRESIDIO_DISPONIBLE:
            return jsonify({"error": "Presidio no está instalado"}), 503
        return jsonify({"anonymizedText": anonymize_text_presidio(text)})
    except Exception as e:
        print("❌ ERROR /anonymize-presidio:", e)
        return jsonify({"error": str(e)}), 500


@app.route('/presidio-status', methods=['GET'])
def presidio_status():
    return jsonify({"disponible": PRESIDIO_DISPONIBLE})


# ============================================================
# RUTAS API — DICCIONARIO
# ============================================================

@app.route('/get-dictionary', methods=['GET'])
def get_dictionary():
    return jsonify(load_dictionary())


@app.route('/add-to-dictionary', methods=['POST'])
def add_to_dictionary():
    word = request.get_json().get('word', '').strip()
    if word:
        d = load_dictionary()
        if word.lower() not in [w.lower() for w in d]:
            d.append(word)
            save_dictionary(d)
    return jsonify({"message": "Añadido"})


@app.route('/remove-from-dictionary', methods=['POST'])
def remove_from_dictionary():
    word = request.get_json().get('word', '').strip()
    if word:
        d = load_dictionary()
        d = [w for w in d if w.lower() != word.lower()]
        save_dictionary(d)
    return jsonify({"message": "Eliminado"})


# ============================================================
# RUTAS API — LISTAS JSON
# ============================================================

@app.route('/get-list/<tipo>', methods=['GET'])
def get_list(tipo):
    if tipo not in FILE_MAP:
        return jsonify({"error": "Tipo inválido"}), 400
    return jsonify(load_json_list(FILE_MAP[tipo]))


@app.route('/add-to-list/<tipo>', methods=['POST'])
def add_to_list(tipo):
    if tipo not in FILE_MAP:
        return jsonify({"error": "Tipo inválido"}), 400
    word = request.get_json().get('word', '').strip()
    if word:
        lst = load_json_list(FILE_MAP[tipo])
        if word.lower() not in [w.lower() for w in lst]:
            lst.append(word)
            save_json_list(FILE_MAP[tipo], lst)
    return jsonify({"message": "Añadido"})


@app.route('/remove-from-list/<tipo>', methods=['POST'])
def remove_from_list(tipo):
    if tipo not in FILE_MAP:
        return jsonify({"error": "Tipo inválido"}), 400
    word = request.get_json().get('word', '').strip()
    if word:
        lst = load_json_list(FILE_MAP[tipo])
        lst = [w for w in lst if w.lower() != word.lower()]
        save_json_list(FILE_MAP[tipo], lst)
    return jsonify({"message": "Eliminado"})


# ============================================================
# RUTA RAÍZ
# ============================================================

@app.route('/', methods=['GET'])
def home():
    return "Backend funcionando ✅"


# ============================================================
# ENTRADA
# ============================================================

if __name__ == '__main__':
    print("🚀 Servidor en http://127.0.0.1:5000")
    app.run(debug=True, port=5000)  