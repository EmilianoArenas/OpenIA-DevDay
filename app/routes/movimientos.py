from decimal import Decimal, InvalidOperation
from datetime import datetime

from flask import Blueprint, request, jsonify

from app import db
from app.models.negocio import Negocio
from app.models.movimiento import Movimiento
from app.services.finanzas_service import obtener_resumen

movimientos_bp = Blueprint("movimientos", __name__)


@movimientos_bp.route("/api/negocios/<int:negocio_id>/movimientos",methods=["POST"])
def crear_movimiento(negocio_id):

    datos = request.get_json(silent=True) or {}

    negocio = db.session.get(Negocio, negocio_id)

    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    tipo = datos.get("tipo")
    descripcion = datos.get("descripcion", "").strip()
    categoria = datos.get("categoria", "").strip()
    metodo_pago = datos.get("metodo_pago", "efectivo")

    if tipo not in ["ingreso", "gasto"]:
        return jsonify({"error": "Tipo de movimiento inválido"}), 400

    if not descripcion or not categoria:
        return jsonify({
            "error": "La descripción y categoría son obligatorias"
        }), 400

    try:
        monto = Decimal(str(datos.get("monto", "")))

        if not monto.is_finite() or monto <= 0:
            raise InvalidOperation

        monto = monto.quantize(Decimal("0.01"))

    except (InvalidOperation, ValueError):
        return jsonify({"error": "Monto inválido"}), 400

    if len(metodo_pago) > 30:
        return jsonify({"error": "Método de pago demasiado largo"}), 400

    fecha = datetime.now()

    if datos.get("fecha"):
        try:
            fecha = datetime.fromisoformat(datos["fecha"])
        except (ValueError, TypeError):
            return jsonify({"error": "Fecha inválida"}), 400

    movimiento = Movimiento(
        negocio_id=negocio_id,
        tipo=tipo,
        monto=monto,
        descripcion=descripcion,
        categoria=categoria,
        metodo_pago=metodo_pago,
        fecha=fecha
    )

    try:
        db.session.add(movimiento)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": "Movimiento registrado correctamente",
        "movimiento": {
            "id": movimiento.id,
            "tipo": movimiento.tipo,
            "monto": str(movimiento.monto),
            "descripcion": movimiento.descripcion,
            "categoria": movimiento.categoria,
            "metodo_pago": movimiento.metodo_pago,
            "fecha": movimiento.fecha.isoformat()
        }
    }), 201


@movimientos_bp.route("/api/negocios/<int:negocio_id>/movimientos",methods=["GET"])
def listar_movimientos(negocio_id):

    negocio = db.session.get(Negocio, negocio_id)

    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    movimientos = Movimiento.query.filter_by(negocio_id=negocio_id
    ).order_by(
        Movimiento.fecha.desc()).all()

    return jsonify([
        {
            "id": m.id,
            "tipo": m.tipo,
            "monto": str(m.monto),
            "descripcion": m.descripcion,
            "categoria": m.categoria,
            "metodo_pago": m.metodo_pago,
            "fecha": m.fecha.isoformat()
        }
        for m in movimientos
    ])


@movimientos_bp.route("/api/negocios/<int:negocio_id>/resumen",methods=["GET"])

def resumen_financiero(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)

    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    resumen = obtener_resumen(negocio_id)

    return jsonify(resumen)

@movimientos_bp.route("/api/negocios/<int:negocio_id>/movimientos/<int:movimiento_id>",methods=["PUT"])
def actualizar_movimiento(negocio_id,movimiento_id):
    datos=request.get_json(silent=True) or{}
    movimiento=Movimiento.query.filter_by(
        id=movimiento_id,
        negocio_id=negocio_id
    ).first()
    
    if not movimiento:
        return jsonify({
            "error":"Movimiento no encontrado"
        }),404
    
    #Conservar los valores anteriores si no se envia un campo
    tipo=datos.get("tipo",movimiento.tipo)
    descripcion = datos.get("descripcion", movimiento.descripcion)
    categoria = datos.get("categoria", movimiento.categoria)
    metodo_pago = datos.get("metodo_pago", movimiento.metodo_pago)
    
    if not all(isinstance(valor, str) for valor in [
        tipo, descripcion, categoria, metodo_pago
    ]):
        return jsonify({"error": "Los datos de texto son inválidos"}), 400
    
    descripcion=descripcion.strip()
    categoria = categoria.strip()
    metodo_pago = metodo_pago.strip()
    
    if tipo not in ["ingreso", "gasto"]:
        return jsonify({"error": "Tipo de movimiento inválido"}), 400

    if not descripcion or not categoria:
        return jsonify({
            "error": "La descripción y categoría son obligatorias"
        }), 400

    if len(metodo_pago) > 30:
        return jsonify({"error": "Método de pago demasiado largo"}), 400
    
    
    try:
        monto = Decimal(str(datos.get("monto", movimiento.monto)))

        if not monto.is_finite() or monto <= 0:
            raise InvalidOperation

        monto = monto.quantize(Decimal("0.01"))

    except (InvalidOperation, ValueError):
        return jsonify({"error": "Monto inválido"}), 400

    fecha = movimiento.fecha

    if "fecha" in datos:
        try:
            fecha = datetime.fromisoformat(datos["fecha"])
        except (ValueError, TypeError):
            return jsonify({"error": "Fecha inválida"}), 400

    movimiento.tipo = tipo
    movimiento.descripcion = descripcion
    movimiento.categoria = categoria
    movimiento.metodo_pago = metodo_pago
    movimiento.monto = monto
    movimiento.fecha = fecha

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": "Movimiento actualizado correctamente",
        "movimiento": {
            "id": movimiento.id,
            "tipo": movimiento.tipo,
            "monto": str(movimiento.monto),
            "descripcion": movimiento.descripcion,
            "categoria": movimiento.categoria,
            "metodo_pago": movimiento.metodo_pago,
            "fecha": movimiento.fecha.isoformat()
        }
    }), 200
    
    
@movimientos_bp.route(
    "/api/negocios/<int:negocio_id>/movimientos/<int:movimiento_id>",
    methods=["DELETE"]
)
def eliminar_movimiento(negocio_id, movimiento_id):

    movimiento = Movimiento.query.filter_by(
        id=movimiento_id,
        negocio_id=negocio_id
    ).first()

    if not movimiento:
        return jsonify({"error": "Movimiento no encontrado"}), 404

    try:
        db.session.delete(movimiento)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": "Movimiento eliminado correctamente"
    }), 200