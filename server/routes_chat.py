"""API del chat de ayuda (ver server/rag.py).

GET  /chat/status   → si la guía está indexada y con cuántos trozos
POST /chat/message  → {"question": str, "history": [...]} → {"answer": str}

El índice no se gestiona desde la web: se crea con python -m server.rag_index.
En la auditoría solo se registran longitudes y números, nunca el texto. Qué fragmentos
se han usado no se envía al navegador: al usuario no le aporta nada.
"""
from flask import Blueprint, g, jsonify, request

from . import audit, rag
from .config import RAG_MAX_QUESTION, RAG_MODE
from .errors import PeticionInvalida

chat_bp = Blueprint("chat", __name__, url_prefix="/chat")


@chat_bp.route("/status", methods=["GET"])
def status():
    indice = rag.leer_indice()
    return jsonify({
        "indexed": bool(indice and indice.get("trozos")),
        "chunks": len(indice.get("trozos", [])) if indice else 0,
        "documents": indice.get("documentos", []) if indice else [],
        "mode": RAG_MODE,
    })


@chat_bp.route("/message", methods=["POST"])
def message():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        raise PeticionInvalida("Escribe una pregunta.")
    question = question.strip()
    if len(question) > RAG_MAX_QUESTION:
        raise PeticionInvalida(f"La pregunta es demasiado larga (máximo {RAG_MAX_QUESTION} caracteres).")
    history = data.get("history")
    history = history if isinstance(history, list) else []

    audit.log_event("chat_question", user=g.user["username"], question_length=len(question))
    result = rag.responder(question, history)
    audit.log_event("chat_answer", user=g.user["username"], source_count=len(result["fuentes"]))
    return jsonify({"answer": result["respuesta"]})
