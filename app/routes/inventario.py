from decimal import Decimal, InvalidOperation
from secrets import token_hex
from flask import Blueprint, request, jsonify

from app import db
from app.models.negocio import Negocio
from app.models.producto import Producto
from app.models.proveedor import Proveedor

inventario_bp = Blueprint("inventario", __name__)


@inventario_bp.route("/api/negocios/<int:negocio_id>/productos", methods=["GET"])
def listar_productos(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    solo_bajo = request.args.get("stock_bajo", "").lower() in ("1", "true", "yes")
    busqueda = request.args.get("q", "").strip()

    query = Producto.query.filter_by(negocio_id=negocio_id, activo=True)
    if busqueda:
        patron = f"%{busqueda}%"
        query = query.filter(
            (Producto.nombre.ilike(patron))
            | (Producto.sku.ilike(patron))
            | (Producto.categoria.ilike(patron))
        )

    productos = query.order_by(Producto.nombre.asc()).all()
    if solo_bajo:
        productos = [p for p in productos if p.stock_bajo]

    return jsonify([p.to_dict() for p in productos]), 200


@inventario_bp.route("/api/negocios/<int:negocio_id>/productos", methods=["POST"])
def crear_producto(negocio_id):
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return jsonify({"error": "Negocio no encontrado"}), 404

    datos = request.get_json(silent=True) or {}
    nombre = str(datos.get("nombre", "")).strip()
    if not nombre:
        return jsonify({"error": "El nombre del producto es obligatorio"}), 400

    sku = str(datos.get("sku", "")).strip() or f"SKU-{token_hex(3).upper()}"
    categoria = str(datos.get("categoria", "General")).strip() or "General"
    unidad = str(datos.get("unidad", "pieza")).strip() or "pieza"

    try:
        precio_venta = Decimal(str(datos.get("precio_venta", "0"))).quantize(Decimal("0.01"))
        costo_compra = Decimal(str(datos.get("costo_compra", "0"))).quantize(Decimal("0.01"))
        if precio_venta < 0 or costo_compra < 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Precios inválidos"}), 400

    try:
        stock_actual = max(0, int(datos.get("stock_actual", 0)))
        stock_minimo = max(0, int(datos.get("stock_minimo", 5)))
    except (TypeError, ValueError):
        return jsonify({"error": "Valores de stock inválidos"}), 400

    proveedor_id = datos.get("proveedor_id")
    if proveedor_id:
        prov = Proveedor.query.filter_by(id=int(proveedor_id), negocio_id=negocio_id).first()
        proveedor_id = prov.id if prov else None
    else:
        proveedor_id = None

    producto = Producto(
        negocio_id=negocio_id,
        proveedor_id=proveedor_id,
        sku=sku[:40],
        nombre=nombre[:120],
        categoria=categoria[:60],
        unidad=unidad[:30],
        precio_venta=precio_venta,
        costo_compra=costo_compra,
        stock_actual=stock_actual,
        stock_minimo=stock_minimo,
    )
    db.session.add(producto)
    db.session.commit()

    return jsonify({
        "mensaje": "Producto registrado correctamente",
        "producto": producto.to_dict(),
    }), 201


@inventario_bp.route("/api/negocios/<int:negocio_id>/productos/<int:producto_id>", methods=["PUT"])
def actualizar_producto(negocio_id, producto_id):
    producto = Producto.query.filter_by(id=producto_id, negocio_id=negocio_id).first()
    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    datos = request.get_json(silent=True) or {}

    if "nombre" in datos:
        nombre = str(datos["nombre"]).strip()
        if not nombre:
            return jsonify({"error": "El nombre no puede estar vacío"}), 400
        producto.nombre = nombre[:120]

    if "sku" in datos and str(datos["sku"]).strip():
        producto.sku = str(datos["sku"]).strip()[:40]
    if "categoria" in datos and str(datos["categoria"]).strip():
        producto.categoria = str(datos["categoria"]).strip()[:60]
    if "unidad" in datos and str(datos["unidad"]).strip():
        producto.unidad = str(datos["unidad"]).strip()[:30]

    try:
        if "precio_venta" in datos:
            pv = Decimal(str(datos["precio_venta"])).quantize(Decimal("0.01"))
            if pv < 0:
                raise InvalidOperation
            producto.precio_venta = pv
        if "costo_compra" in datos:
            cc = Decimal(str(datos["costo_compra"])).quantize(Decimal("0.01"))
            if cc < 0:
                raise InvalidOperation
            producto.costo_compra = cc
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Precios inválidos"}), 400

    try:
        if "stock_actual" in datos:
            producto.stock_actual = max(0, int(datos["stock_actual"]))
        if "stock_minimo" in datos:
            producto.stock_minimo = max(0, int(datos["stock_minimo"]))
    except (TypeError, ValueError):
        return jsonify({"error": "Valores de stock inválidos"}), 400

    if "proveedor_id" in datos:
        pid = datos["proveedor_id"]
        if pid:
            prov = Proveedor.query.filter_by(id=int(pid), negocio_id=negocio_id).first()
            producto.proveedor_id = prov.id if prov else None
        else:
            producto.proveedor_id = None

    db.session.commit()
    return jsonify({
        "mensaje": "Producto actualizado correctamente",
        "producto": producto.to_dict(),
    }), 200


@inventario_bp.route("/api/negocios/<int:negocio_id>/productos/<int:producto_id>/ajustar-stock", methods=["POST"])
def ajustar_stock_endpoint(negocio_id, producto_id):
    producto = Producto.query.filter_by(id=producto_id, negocio_id=negocio_id).first()
    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    datos = request.get_json(silent=True) or {}
    try:
        delta = int(datos.get("delta", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Cantidad de ajuste inválida"}), 400

    producto.stock_actual = max(0, producto.stock_actual + delta)
    db.session.commit()

    return jsonify({
        "mensaje": "Stock ajustado correctamente",
        "producto": producto.to_dict(),
    }), 200


@inventario_bp.route("/api/negocios/<int:negocio_id>/productos/<int:producto_id>", methods=["DELETE"])
def eliminar_producto(negocio_id, producto_id):
    producto = Producto.query.filter_by(id=producto_id, negocio_id=negocio_id).first()
    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404

    producto.activo = False
    db.session.commit()
    return jsonify({"mensaje": "Producto eliminado del catálogo"}), 200
