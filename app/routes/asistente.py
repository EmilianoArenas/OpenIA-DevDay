from flask import Blueprint, request, jsonify, current_app

from app.services.agents import ejecutar_red_agentes, ejecutar_rutina_autonoma
from app.services.codi_service import estado_integracion_pey

asistente_bp = Blueprint("asistente", __name__)


@asistente_bp.route("/api/asistente/estado", methods=["GET"])
def estado_red_agentes():
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    modelo = current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    return jsonify({
        "gemini_activo": bool(api_key),
        "modelo": modelo if api_key else "Motor Multi-Agente Local (configura GEMINI_API_KEY para LLM en vivo)",
        "pey": estado_integracion_pey(),
        "agentes": [
            {
                "id": "orquestador",
                "nombre": "Orquestador Central",
                "icono": "🧠",
                "rol": "Enruta intenciones y coordina sub-agentes especializados",
            },
            {
                "id": "inventario",
                "nombre": "Agente de Inventario",
                "icono": "📦",
                "rol": "Monitorea existencias, detecta stock crítico y ajusta catálogo",
            },
            {
                "id": "codi",
                "nombre": "Agente CoDi & Finanzas",
                "icono": "💳",
                "rol": "Genera cobros QR/Push vía API gratuita de pey y concilia caja",
            },
            {
                "id": "proveedores",
                "nombre": "Agente de Proveedores",
                "icono": "🤝",
                "rol": "Negocia por chat B2B, levanta órdenes de compra y liquida con CoDi",
            },
        ],
    }), 200


@asistente_bp.route("/api/negocios/<int:negocio_id>/asistente/chat", methods=["POST"])
def chat_red_agentes(negocio_id):
    datos = request.get_json(silent=True) or {}
    mensaje = str(datos.get("mensaje", "")).strip()
    historial = datos.get("historial") if isinstance(datos.get("historial"), list) else []

    if not mensaje:
        return jsonify({"error": "Escribe una instrucción para la red de agentes"}), 400

    resultado = ejecutar_red_agentes(
        negocio_id=negocio_id,
        mensaje=mensaje,
        historial=historial,
    )
    if "error" in resultado:
        return jsonify(resultado), 404

    return jsonify(resultado), 200


@asistente_bp.route("/api/negocios/<int:negocio_id>/asistente/autonomo", methods=["POST"])
def piloto_autonomo_agentes(negocio_id):
    resultado = ejecutar_rutina_autonoma(negocio_id=negocio_id)
    if "error" in resultado:
        return jsonify(resultado), 404
    return jsonify(resultado), 200
