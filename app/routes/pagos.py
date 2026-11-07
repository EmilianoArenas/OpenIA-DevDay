import json
from decimal import Decimal, InvalidOperation
from secrets import token_urlsafe

from flask import Blueprint, request, jsonify, send_file

from app import db
from app.models.negocio import Negocio
from app.models.pago import Pago
from app.models.producto import Producto
from app.services.qr_service import generar_qr_pago
from app.services.codi_service import (
    estado_integracion_pey,
    solicitar_cobro_codi,
    consultar_estado_pago_pey,
    liquidar_pago_codi,
    verificar_firma_webhook,
)

pagos_bp = Blueprint("pagos", __name__)


@pagos_bp.route("/api/pey/estado", methods=["GET"])
def consultar_estado_pey():
    return jsonify(estado_integracion_pey()), 200


@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos", methods=["POST"])
def crear_pago(negocio_id):
    datos = request.get_json(silent=True) or {}

    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    tipo_cobro = str(datos.get("tipo_cobro", "qr")).strip().lower()
    if tipo_cobro not in ("qr", "push"):
        return jsonify({"error": "Tipo de cobro inválido; usa 'qr' o 'push'"}), 400

    direccion = str(datos.get("direccion", "cobro_cliente")).strip().lower()
    if direccion not in ("cobro_cliente", "pago_proveedor"):
        return jsonify({"error": "Dirección de pago inválida"}), 400

    celular_destino = "".join(ch for ch in str(datos.get("celular_destino", "") or "") if ch.isdigit())
    if tipo_cobro == "push" and len(celular_destino) < 10:
        return jsonify({"error": "Para cobro CoDi Push ingresa un celular válido de 10 dígitos"}), 400

    items_entrada = datos.get("items") or []
    items_validados = []
    subtotal_items = Decimal("0.00")

    if isinstance(items_entrada, list) and items_entrada:
        for item in items_entrada:
            pid = item.get("producto_id")
            cant = int(item.get("cantidad", 0))
            if not pid or cant <= 0:
                continue
            producto = Producto.query.filter_by(id=int(pid), negocio_id=negocio_id, activo=True).first()
            if not producto:
                return jsonify({"error": f"Producto {pid} no encontrado"}), 404
            if direccion == "cobro_cliente" and producto.stock_actual < cant:
                return jsonify({
                    "error": f"Stock insuficiente para '{producto.nombre}' (disponible: {producto.stock_actual})"
                }), 400
            precio_u = Decimal(str(producto.precio_venta))
            subtotal_items += precio_u * Decimal(cant)
            items_validados.append({
                "producto_id": producto.id,
                "nombre": producto.nombre,
                "cantidad": cant,
                "precio_unitario": float(precio_u),
            })

    concepto = datos.get("concepto")
    if (not concepto or not str(concepto).strip()) and items_validados:
        resumen_nombres = ", ".join(f"{it['cantidad']}x {it['nombre']}" for it in items_validados)
        concepto = f"Venta CoDi: {resumen_nombres}"[:255]

    if not isinstance(concepto, str) or not concepto.strip():
        return jsonify({"error": "El concepto es obligatorio"}), 400

    concepto = concepto.strip()
    if len(concepto) > 255:
        return jsonify({"error": "El concepto es demasiado largo"}), 400

    monto_raw = datos.get("monto")
    if (monto_raw is None or str(monto_raw).strip() == "") and subtotal_items > 0:
        monto = subtotal_items.quantize(Decimal("0.01"))
    else:
        try:
            monto = Decimal(str(monto_raw if monto_raw is not None else ""))
            if not monto.is_finite() or monto <= 0:
                raise InvalidOperation
            monto = monto.quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            return jsonify({"error": "Monto inválido"}), 400

    prefijo = "CODI-PUSH-" if tipo_cobro == "push" else "CODI-"
    referencia = prefijo + token_urlsafe(6).upper().replace("-", "").replace("_", "")[:10]

    try:
        respuesta_codi = solicitar_cobro_codi(
            negocio=negocio,
            monto=monto,
            concepto=concepto,
            referencia=referencia,
            tipo_cobro=tipo_cobro,
            celular_destino=celular_destino or None,
            direccion=direccion,
        )
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    pago = Pago(
        negocio_id=negocio_id,
        proveedor_id=datos.get("proveedor_id"),
        monto=monto,
        concepto=concepto,
        referencia=referencia,
        estado="pendiente",
        modo=respuesta_codi["modo"],
        tipo_cobro=tipo_cobro,
        direccion=direccion,
        celular_destino=celular_destino or None,
        external_id=respuesta_codi["external_id"],
        codi_payload=respuesta_codi["codi_payload"],
        items_json=json.dumps(items_validados, ensure_ascii=False) if items_validados else None,
    )

    try:
        db.session.add(pago)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "mensaje": respuesta_codi["mensaje_proveedor_api"],
        "pago": pago.to_dict(),
    }), 201


@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos", methods=["GET"])
def listar_pagos(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    pagos = Pago.query.filter_by(
        negocio_id=negocio_id
    ).order_by(
        Pago.fecha_creacion.desc()
    ).all()

    return jsonify([pago.to_dict() for pago in pagos]), 200


@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/confirmar-demo", methods=["POST"])
def confirmar_pago_demo(negocio_id, pago_id):
    pago = Pago.query.filter_by(
        id=pago_id,
        negocio_id=negocio_id
    ).first()

    if not pago:
        return jsonify({"error": "Pago no encontrado"}), 404

    if pago.estado != "pendiente":
        return jsonify({"error": "El pago ya no está pendiente"}), 409

    resultado = liquidar_pago_codi(pago)

    return jsonify({
        "mensaje": "Pago CoDi liquidado y conciliado exitosamente",
        "pago_id": pago.id,
        "estado": pago.estado,
        "modo": pago.modo,
        "tracking_code": resultado.get("tracking_code"),
        "alertas_stock": resultado.get("alertas_stock", []),
        "pago": resultado.get("pago"),
    }), 200


@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/sincronizar-pey", methods=["POST"])
def sincronizar_pago_pey(negocio_id, pago_id):
    """Consulta en vivo en api.pey.mx si el QR o Push CoDi ya fue pagado en el banco."""
    pago = Pago.query.filter_by(id=pago_id, negocio_id=negocio_id).first()
    if not pago:
        return jsonify({"error": "Pago no encontrado"}), 404

    if pago.estado == "confirmado":
        return jsonify({
            "pagado": True,
            "mensaje": "Este pago ya se encuentra confirmado.",
            "pago": pago.to_dict(),
        }), 200

    try:
        resultado = consultar_estado_pago_pey(pago)
        return jsonify(resultado), 200
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 400


@pagos_bp.route("/api/webhooks/pey", methods=["POST"])
def webhook_pey_codi():
    """
    Endpoint receptor de Webhooks en tiempo real de la API gratuita de pey (CoDi).
    Soporta tanto el esquema oficial de pey (`codi.qr.payment_received` / `codi.pn.payment_received`
    con `codiQrId` / `transactionId` y cabecera `webhook-signature`) como el simulador local.
    """
    raw_body = request.get_data()
    firma = (
        request.headers.get("webhook-signature")
        or request.headers.get("X-Signature")
        or request.headers.get("X-Pey-Signature", "")
    )
    if not verificar_firma_webhook(raw_body, firma):
        return jsonify({"error": "Firma de webhook inválida"}), 401

    payload = request.get_json(silent=True) or {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload

    referencia = data.get("reference") or data.get("referencia")
    external_id = (
        data.get("codiQrId")
        or data.get("transactionId")
        or data.get("external_id")
        or data.get("id")
    )
    pago_id = data.get("pago_id")
    tracking_code = (
        data.get("trackingCode")
        or data.get("tracking_code")
        or data.get("transactionId")
    )
    event_type = payload.get("type") or payload.get("eventType") or "codi.qr.payment_received"
    status = str(data.get("status", "PAID")).upper()

    pago = None
    if pago_id:
        pago = db.session.get(Pago, int(pago_id))
    if not pago and referencia:
        pago = Pago.query.filter_by(referencia=referencia).first()
    if not pago and external_id:
        pago = Pago.query.filter_by(external_id=external_id).first()

    if not pago:
        return jsonify({"error": "Transacción CoDi no localizada"}), 404

    if status in ("CANCELLED", "REJECTED", "EXPIRED"):
        if pago.estado == "pendiente":
            pago.estado = "cancelado" if status != "EXPIRED" else "expirado"
            db.session.commit()
        return jsonify({
            "mensaje": f"Webhook procesado: pago marcado como {pago.estado}",
            "pago": pago.to_dict(),
        }), 200

    resultado = liquidar_pago_codi(pago, tracking_code=tracking_code)
    return jsonify({
        "mensaje": "Webhook CoDi (pey) procesado y liquidado en tiempo real",
        "evento": event_type,
        "tracking_code": resultado.get("tracking_code") or pago.tracking_code,
        "ya_procesado": resultado.get("ya_procesado", False),
        "alertas_stock": resultado.get("alertas_stock", []),
        "pago": resultado.get("pago"),
    }), 200


@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/cancelar", methods=["POST"])
def cancelar_pago(negocio_id, pago_id):
    pago = Pago.query.filter_by(
        id=pago_id,
        negocio_id=negocio_id
    ).first()

    if not pago:
        return jsonify({"error": "Pago no encontrado"}), 404

    if pago.estado != "pendiente":
        return jsonify({"error": "Solo se pueden cancelar pagos pendientes"}), 409

    pago.estado = "cancelado"
    db.session.commit()

    return jsonify({
        "mensaje": "Solicitud cancelada",
        "estado": pago.estado
    }), 200


@pagos_bp.route("/api/negocios/<int:negocio_id>/pagos/<int:pago_id>/qr", methods=["GET"])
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
        download_name=f"codi-{pago.referencia}.png"
    )
