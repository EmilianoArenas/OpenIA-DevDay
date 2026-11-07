import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from secrets import token_hex

from flask import Blueprint, request, jsonify

from app import db
from app.models.negocio import Negocio
from app.models.producto import Producto
from app.models.pago import Pago
from app.models.proveedor import Proveedor, OrdenCompra, MensajeProveedor
from app.services.codi_service import solicitar_cobro_codi, liquidar_pago_codi
from app.services.agents import simular_respuesta_proveedor

proveedores_bp = Blueprint("proveedores", __name__)


@proveedores_bp.route("/api/negocios/<int:negocio_id>/proveedores", methods=["GET"])
def listar_proveedores(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    proveedores = Proveedor.query.filter_by(
        negocio_id=negocio_id
    ).order_by(Proveedor.nombre.asc()).all()

    return jsonify([p.to_dict() for p in proveedores]), 200


@proveedores_bp.route("/api/negocios/<int:negocio_id>/proveedores", methods=["POST"])
def crear_proveedor(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    datos = request.get_json(silent=True) or {}
    nombre = str(datos.get("nombre", "")).strip()
    telefono_codi = "".join(ch for ch in str(datos.get("telefono_codi", "")) if ch.isdigit())

    if not nombre:
        return jsonify({"error": "El nombre del proveedor es obligatorio"}), 400
    if len(telefono_codi) < 10:
        return jsonify({"error": "Ingresa un teléfono CoDi válido de 10 dígitos"}), 400

    try:
        horas = max(1, int(datos.get("tiempo_entrega_horas", 24)))
    except (TypeError, ValueError):
        horas = 24

    proveedor = Proveedor(
        negocio_id=negocio_id,
        nombre=nombre[:120],
        contacto_nombre=str(datos.get("contacto_nombre", "")).strip()[:100] or None,
        categoria=str(datos.get("categoria", "Insumos")).strip()[:60] or "Insumos",
        telefono_codi=telefono_codi[:20],
        clabe=str(datos.get("clabe", "")).strip()[:20] or None,
        email=str(datos.get("email", "")).strip()[:120] or None,
        tiempo_entrega_horas=horas,
        notas=str(datos.get("notas", "")).strip()[:255] or None,
    )
    db.session.add(proveedor)
    db.session.commit()

    return jsonify({
        "mensaje": "Proveedor registrado exitosamente",
        "proveedor": proveedor.to_dict(),
    }), 201


@proveedores_bp.route("/api/negocios/<int:negocio_id>/ordenes", methods=["GET"])
def listar_ordenes(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    ordenes = OrdenCompra.query.filter_by(
        negocio_id=negocio_id
    ).order_by(OrdenCompra.fecha_creacion.desc()).all()

    return jsonify([o.to_dict() for o in ordenes]), 200


@proveedores_bp.route("/api/negocios/<int:negocio_id>/ordenes", methods=["POST"])
def crear_orden_compra(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    datos = request.get_json(silent=True) or {}
    proveedor_id = datos.get("proveedor_id")
    if not proveedor_id:
        return jsonify({"error": "Selecciona un proveedor"}), 400

    proveedor = Proveedor.query.filter_by(id=int(proveedor_id), negocio_id=negocio_id).first()
    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    items_raw = datos.get("items") or []
    items_validados = []
    total = Decimal("0.00")

    for it in items_raw:
        pid = it.get("producto_id")
        cantidad = int(it.get("cantidad", 0))
        if not pid or cantidad <= 0:
            continue
        prod = Producto.query.filter_by(id=int(pid), negocio_id=negocio_id).first()
        if not prod:
            return jsonify({"error": f"Producto {pid} no encontrado"}), 404
        costo_u = Decimal(str(it.get("costo_unitario") or prod.costo_compra)).quantize(Decimal("0.01"))
        subtotal = (costo_u * Decimal(cantidad)).quantize(Decimal("0.01"))
        total += subtotal
        items_validados.append({
            "producto_id": prod.id,
            "nombre": prod.nombre,
            "cantidad": cantidad,
            "costo_unitario": float(costo_u),
            "subtotal": float(subtotal),
        })

    if not items_validados:
        try:
            monto_directo = Decimal(str(datos.get("total", "0"))).quantize(Decimal("0.01"))
            if monto_directo <= 0:
                raise InvalidOperation
            total = monto_directo
            concepto_libre = str(datos.get("concepto", "Insumos generales")).strip()
            items_validados.append({
                "producto_id": None,
                "nombre": concepto_libre,
                "cantidad": 1,
                "costo_unitario": float(monto_directo),
                "subtotal": float(monto_directo),
            })
        except (InvalidOperation, ValueError):
            return jsonify({"error": "Agrega al menos un producto válido a la orden"}), 400

    folio = f"OC-{datetime.now(timezone.utc).strftime('%m%d')}-{token_hex(2).upper()}"
    notas = str(datos.get("notas", "")).strip()[:255] or None

    orden = OrdenCompra(
        negocio_id=negocio_id,
        proveedor_id=proveedor.id,
        folio=folio,
        estado="enviada",
        total=total,
        items_json=json.dumps(items_validados, ensure_ascii=False),
        notas=notas,
        creada_por_agente=False,
    )
    db.session.add(orden)
    db.session.flush()

    resumen_txt = ", ".join(f"{i['cantidad']}x {i['nombre']}" for i in items_validados)
    msg = MensajeProveedor(
        negocio_id=negocio_id,
        proveedor_id=proveedor.id,
        orden_id=orden.id,
        remitente="vendedor",
        canal="portal_b2b",
        contenido=(
            f"📦 Nueva Orden {folio}: {resumen_txt} por un total de ${total:.2f} MXN. "
            + (f"Nota: {notas}" if notas else "Favor de confirmar disponibilidad para pago CoDi.")
        ),
    )
    db.session.add(msg)
    db.session.commit()

    return jsonify({
        "mensaje": "Orden de compra enviada al proveedor",
        "orden": orden.to_dict(),
    }), 201


@proveedores_bp.route("/api/negocios/<int:negocio_id>/ordenes/<int:orden_id>/pagar-codi", methods=["POST"])
def pagar_orden_codi(negocio_id, orden_id):
    orden = OrdenCompra.query.filter_by(id=orden_id, negocio_id=negocio_id).first()
    if not orden:
        return jsonify({"error": "Orden no encontrada"}), 404

    if orden.estado in ("pagada", "recibida", "cancelada"):
        return jsonify({"error": f"La orden ya se encuentra en estado '{orden.estado}'"}), 409

    datos = request.get_json(silent=True) or {}
    liquidar_inmediato = bool(datos.get("liquidar_ahora", True))

    negocio = db.session.get(Negocio, negocio_id)
    proveedor = orden.proveedor

    if orden.pago_id and orden.pago:
        pago = orden.pago
    else:
        referencia = f"CODI-B2B-{orden.folio}"
        concepto = f"Orden {orden.folio} - {proveedor.nombre}"
        respuesta_codi = solicitar_cobro_codi(
            negocio=negocio,
            monto=orden.total,
            concepto=concepto,
            referencia=referencia,
            tipo_cobro="push",
            celular_destino=proveedor.telefono_codi,
            direccion="pago_proveedor",
        )
        pago = Pago(
            negocio_id=negocio_id,
            proveedor_id=proveedor.id,
            monto=orden.total,
            concepto=concepto[:255],
            referencia=referencia,
            estado="pendiente",
            modo=respuesta_codi["modo"],
            tipo_cobro="push",
            direccion="pago_proveedor",
            celular_destino=proveedor.telefono_codi,
            external_id=respuesta_codi["external_id"],
            codi_payload=respuesta_codi["codi_payload"],
        )
        db.session.add(pago)
        db.session.flush()
        orden.pago_id = pago.id
        db.session.commit()

    resultado_liq = None
    if liquidar_inmediato and pago.estado == "pendiente":
        resultado_liq = liquidar_pago_codi(pago)

    return jsonify({
        "mensaje": (
            f"Pago CoDi liquidado al proveedor ({pago.tracking_code})"
            if pago.estado == "confirmado"
            else "Solicitud CoDi Push enviada al proveedor"
        ),
        "orden": orden.to_dict(),
        "pago": pago.to_dict(),
        "liquidacion": resultado_liq,
    }), 200


@proveedores_bp.route("/api/negocios/<int:negocio_id>/ordenes/<int:orden_id>/recibir", methods=["POST"])
def recibir_mercancia_orden(negocio_id, orden_id):
    """Marca la orden como recibida y suma automáticamente todas las unidades al inventario."""
    orden = OrdenCompra.query.filter_by(id=orden_id, negocio_id=negocio_id).first()
    if not orden:
        return jsonify({"error": "Orden no encontrada"}), 404

    if orden.estado == "recibida":
        return jsonify({"error": "Esta orden ya fue ingresada al inventario"}), 409

    productos_actualizados = []
    for item in orden.obtener_items():
        pid = item.get("producto_id")
        cant = int(item.get("cantidad", 0))
        if pid and cant > 0:
            prod = Producto.query.filter_by(id=int(pid), negocio_id=negocio_id).first()
            if prod:
                prod.stock_actual += cant
                productos_actualizados.append(prod.to_dict())

    orden.estado = "recibida"
    orden.fecha_recepcion = datetime.now(timezone.utc)

    msg = MensajeProveedor(
        negocio_id=negocio_id,
        proveedor_id=orden.proveedor_id,
        orden_id=orden.id,
        remitente="vendedor",
        canal="portal_b2b",
        contenido=f"📥 Mercancía de la orden {orden.folio} recibida completa e ingresada a inventario. ¡Gracias!",
    )
    db.session.add(msg)
    db.session.commit()

    return jsonify({
        "mensaje": "Mercancía recibida y sumada automáticamente al inventario",
        "orden": orden.to_dict(),
        "productos_actualizados": productos_actualizados,
    }), 200


@proveedores_bp.route("/api/negocios/<int:negocio_id>/proveedores/<int:proveedor_id>/mensajes", methods=["GET"])
def listar_mensajes_proveedor(negocio_id, proveedor_id):
    proveedor = Proveedor.query.filter_by(id=proveedor_id, negocio_id=negocio_id).first()
    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    mensajes = MensajeProveedor.query.filter_by(
        negocio_id=negocio_id,
        proveedor_id=proveedor_id,
    ).order_by(MensajeProveedor.fecha.asc()).all()

    return jsonify([m.to_dict() for m in mensajes]), 200


@proveedores_bp.route("/api/negocios/<int:negocio_id>/proveedores/<int:proveedor_id>/mensajes", methods=["POST"])
def enviar_mensaje_vendedor(negocio_id, proveedor_id):
    proveedor = Proveedor.query.filter_by(id=proveedor_id, negocio_id=negocio_id).first()
    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado"}), 404

    datos = request.get_json(silent=True) or {}
    contenido = str(datos.get("contenido", "")).strip()
    if not contenido:
        return jsonify({"error": "El mensaje no puede estar vacío"}), 400

    msg = MensajeProveedor(
        negocio_id=negocio_id,
        proveedor_id=proveedor_id,
        remitente="vendedor",
        canal=str(datos.get("canal", "portal_b2b"))[:30],
        contenido=contenido,
    )
    db.session.add(msg)
    db.session.commit()

    return jsonify({
        "mensaje": "Mensaje enviado",
        "registro": msg.to_dict(),
    }), 201


@proveedores_bp.route("/api/negocios/<int:negocio_id>/proveedores/<int:proveedor_id>/simular-respuesta", methods=["POST"])
def endpoint_simular_respuesta_proveedor(negocio_id, proveedor_id):
    resultado = simular_respuesta_proveedor(negocio_id=negocio_id, proveedor_id=proveedor_id)
    if "error" in resultado:
        return jsonify(resultado), 404
    return jsonify(resultado), 200
