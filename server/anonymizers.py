"""Lógica de anonimización: IA (Transformers + spaCy) y expresiones regulares."""
import re

from .config import (
    NOMBRES_FILE, LUGARES_FILE, ORGANIZACIONES_FILE,
    PALABRAS_EXCLUIDAS,
)
from .models import ner, nlp
from .patterns import (
    REGEX_PROFESIONES, REGEX_DIRECCIONES, REGEX_CP_CIUDAD, REGEX_CIUDAD_MAYUS,
    REGEX_URL, REGEX_TELEFONO, REGEX_DNI, REGEX_NIE, REGEX_FECHA_NUMERICA,
    REGEX_FECHA_LITERAL, REGEX_EDAD, REGEX_EMAIL,
)
from .storage import build_regex_from_list
from .wordlists import load_words


# Antes, cada tipo tenía su propio if y sus llamadas a sub(). Ahora se agrupan
# los patrones y etiquetas por tipo para que el bucle de anonymize_text aplique
# solo las reglas permitidas. Se conserva el orden original de aplicación,
# también cuando un tipo tiene varios patrones.
REGLAS_REGEX = (
    ('EDAD', ((REGEX_EDAD, '[EDAD]'),)),
    ('FECHA', (
        (REGEX_FECHA_LITERAL, '[FECHA]'),
        (REGEX_FECHA_NUMERICA, '[FECHA]'),
    )),
    ('EMAIL', (
        (REGEX_URL, '[EMAIL]'),
        (REGEX_EMAIL, '[EMAIL]'),
    )),
    ('TEL', ((REGEX_TELEFONO, '[TEL]'),)),
    ('DNI', (
        (REGEX_NIE, '[DNI]'),
        (REGEX_DNI, '[DNI]'),
    )),
)


# ============================================================
# LISTAS JSON
# ============================================================

def apply_json_lists(text, usuario=None):
    nombres = load_words(NOMBRES_FILE, usuario)
    lugares = load_words(LUGARES_FILE, usuario)
    orgs    = load_words(ORGANIZACIONES_FILE, usuario)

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

    for tipo, reglas in REGLAS_REGEX:
        if tipo in tipos_permitidos:
            for patron, etiqueta in reglas:
                resultado = patron.sub(etiqueta, resultado)

    resultado = re.sub(r'(\[[A-ZÁÉÍÓÚÑ]+\])(\s*\1)+', r'\1', resultado)
    resultado = re.sub(r'\s+', ' ', resultado).strip()

    return resultado


# ============================================================
# ANONIMIZACIÓN SOLO CON REGEX
# ============================================================

def anonymize_text_regex(text, usuario=None):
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
    resultado = apply_json_lists(resultado, usuario)

    resultado = re.sub(r'(\[[A-ZÁÉÍÓÚÑ]+\])(\s*\1)+', r'\1', resultado)
    resultado = re.sub(r'\s+', ' ', resultado).strip()

    return resultado
