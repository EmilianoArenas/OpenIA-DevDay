
from decimal import Decimal, InvalidOperation
from secrets import token_urlsafe
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify

from app import db
from app.models.negocio import Negocio
from app.models.pago import Pago
from app.models.movimiento import Movimiento

from flask import send_file
from app.services.qr_service import generar_qr_pago



pagos_bp = Blueprint("pagos", __name__)


# Crear una solicitud de pago de demostración
@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos",methods=["POST"])
def crear_pago(negocio_id):

    datos = request.get_json(silent=True) or {}

    negocio = db.session.get(Negocio, negocio_id)

    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    concepto = datos.get("concepto")

    if not isinstance(concepto, str) or not concepto.strip():
        return jsonify({"error": "El concepto es obligatorio"}), 400

    concepto = concepto.strip()

    if len(concepto) > 255:
        return jsonify({"error": "El concepto es demasiado largo"}), 400

    try:
        monto = Decimal(str(datos.get("monto", "")))

        if not monto.is_finite() or monto <= 0:
            raise InvalidOperation

        monto = monto.quantize(Decimal("0.01"))#2 decimales

    except (InvalidOperation, ValueError):
        return jsonify({"error": "Monto inválido"}), 400

    referencia = "DEMO-" + token_urlsafe(12)

    pago = Pago(
        negocio_id=negocio_id,
        monto=monto,
        concepto=concepto,
        referencia=referencia,
        estado="pendiente",
        modo="demo"
    )

    try:
        db.session.add(pago)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": "Solicitud de pago creada en modo demostración",
        "pago": {
            "id": pago.id,
            "monto": str(pago.monto),
            "concepto": pago.concepto,
            "referencia": pago.referencia,
            "estado": pago.estado,
            "modo": pago.modo,
            "fecha_creacion": pago.fecha_creacion.isoformat()
        }
    }), 201


# Consultar los pagos de un negocio
@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos",methods=["GET"])
def listar_pagos(negocio_id):

    negocio = db.session.get(Negocio, negocio_id)

    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    pagos = Pago.query.filter_by(
        negocio_id=negocio_id
    ).order_by(
        Pago.fecha_creacion.desc()
    ).all()

    return jsonify([
        {
            "id": pago.id,
            "monto": str(pago.monto),
            "concepto": pago.concepto,
            "referencia": pago.referencia,
            "estado": pago.estado,
            "modo": pago.modo,
            "fecha_creacion": pago.fecha_creacion.isoformat(),
            "fecha_confirmacion": (
                pago.fecha_confirmacion.isoformat()
                if pago.fecha_confirmacion else None
            )
        }
        for pago in pagos
    ]), 200


# Simular la confirmación de un pago
@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/confirmar-demo",methods=["POST"])
def confirmar_pago_demo(negocio_id, pago_id):

    pago = Pago.query.filter_by(
        id=pago_id,
        negocio_id=negocio_id
    ).first()

    if not pago:
        return jsonify({"error": "Pago no encontrado"}), 404

    if pago.modo != "demo":
        return jsonify({"error": "Este pago no es de demostración"}), 400

    if pago.estado != "pendiente":
        return jsonify({
            "error": "El pago ya no está pendiente"
        }), 409

    try:
        pago.estado = "confirmado"
        pago.fecha_confirmacion = datetime.now(timezone.utc)

        # Registrar el ingreso una sola vez al confirmar
        movimiento = Movimiento(
            negocio_id=negocio_id,
            tipo="ingreso",
            monto=pago.monto,
            descripcion=f"Pago demo: {pago.concepto}",
            categoria="Pagos",
            metodo_pago="demo",
            fecha=pago.fecha_confirmacion
        )

        db.session.add(movimiento)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": "Pago confirmado en modo demostración",
        "pago_id": pago.id,
        "estado": pago.estado,
        "modo": pago.modo
    }), 200


# Cancelar una solicitud de pago pendiente
@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/cancelar",methods=["POST"])
def cancelar_pago(negocio_id, pago_id):

    pago = Pago.query.filter_by(
        id=pago_id,
        negocio_id=negocio_id
    ).first()

    if not pago:
        return jsonify({"error": "Pago no encontrado"}), 404

    if pago.estado != "pendiente":
        return jsonify({
            "error": "Solo se pueden cancelar pagos pendientes"
        }), 409

    pago.estado = "cancelado"

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": "Solicitud cancelada",
        "estado": pago.estado
    }), 200
    
    

@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/qr",methods=["GET"])
def obtener_qr_pago(negocio_id, pago_id):

    pago = Pago.query.filter_by(
        id=pago_id,
        negocio_id=negocio_id
    ).first()

    if not pago:
        return jsonify({"error": "Pago no encontrado"}), 404

    imagen = generar_qr_pago(pago)

    return send_file(
        imagen,
        mimetype="image/png",
        download_name=f"pago-demo-{pago.id}.png"
    )

