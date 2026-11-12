"""Carga de modelos de IA (NER y spaCy). Se ejecuta una sola vez al importar."""
from transformers import pipeline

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
