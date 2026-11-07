import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app import db
from app.models.negocio import Negocio
from app.models.movimiento import Movimiento
from app.models.producto import Producto
from app.models.proveedor import Proveedor, OrdenCompra, MensajeProveedor
from app.models.pago import Pago


def asegurar_datos_demo():
    """
    Crea datos iniciales realistas si la base de datos está vacía,
    permitiendo probar de inmediato Inventario, CoDi (pey), Proveedores y Red de Agentes.
    """
    if Negocio.query.count() > 0:
        return

    ahora = datetime.now(timezone.utc)

    negocio = Negocio(
        nombre="La Esquina de Mateo · Café & Abarrotes",
        descripcion="Tienda de barrio y barra de café con cobros digitales CoDi sin comisiones.",
        giro="Cafetería y Abarrotes",
        clabe_codi="012180001234567895",
        telefono_vendedor="5544332211",
    )
    db.session.add(negocio)
    db.session.flush()

    # 1. Proveedores con CoDi habilitado
    prov_cafe = Proveedor(
        negocio_id=negocio.id,
        nombre="Tostadores Sierra Madre (Oaxaca)",
        contacto_nombre=" Sofía Ramírez",
        categoria="Café e Insumos",
        telefono_codi="9512345678",
        clabe="014610009876543210",
        email="pedidos@sierramadrecafe.mx",
        tiempo_entrega_horas=24,
        calificacion=Decimal("4.9"),
        notas="Acepta liquidación inmediata vía CoDi Push y QR sin mínimo de envío.",
    )
    prov_lacteos = Proveedor(
        negocio_id=negocio.id,
        nombre="Lácteos y Frescos del Valle",
        contacto_nombre="Carlos Méndez",
        categoria="Lácteos y Refrigerados",
        telefono_codi="5587654321",
        clabe="072180005544332219",
        email="ventas@lacteosdelvalle.mx",
        tiempo_entrega_horas=12,
        calificacion=Decimal("4.8"),
        notas="Reparto matutino antes de las 9:00 AM. Descuento 5% pagando con CoDi.",
    )
    prov_empaques = Proveedor(
        negocio_id=negocio.id,
        nombre="Empaques BioMex Sustentables",
        contacto_nombre="Laura Torres",
        categoria="Desechables Biodegradables",
        telefono_codi="3319283746",
        clabe="002320001122334458",
        email="contacto@biomex.mx",
        tiempo_entrega_horas=36,
        calificacion=Decimal("4.7"),
        notas="Vasos térmicos y tapas compostables certificadas.",
    )
    db.session.add_all([prov_cafe, prov_lacteos, prov_empaques])
    db.session.flush()

    # 2. Catálogo de Productos (con 3 productos en stock crítico para brillar en la demo)
    productos = [
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_cafe.id,
            sku="CAF-OAX-1K",
            nombre="Café Altura Oaxaca Grano 1kg",
            categoria="Café e Insumos",
            unidad="bolsa",
            precio_venta=Decimal("340.00"),
            costo_compra=Decimal("210.00"),
            stock_actual=2,
            stock_minimo=5,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_lacteos.id,
            sku="LEC-BAR-1L",
            nombre="Leche de Avena Barista 1L",
            categoria="Lácteos",
            unidad="litro",
            precio_venta=Decimal("62.00"),
            costo_compra=Decimal("38.00"),
            stock_actual=3,
            stock_minimo=8,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_empaques.id,
            sku="VAS-BIO-12",
            nombre="Vasos Térmicos Bio 12oz (50 pzas)",
            categoria="Empaques",
            unidad="paquete",
            precio_venta=Decimal("145.00"),
            costo_compra=Decimal("88.00"),
            stock_actual=1,
            stock_minimo=4,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_lacteos.id,
            sku="LEC-ENT-1L",
            nombre="Leche Entera Pasteurizada 1L",
            categoria="Lácteos",
            unidad="litro",
            precio_venta=Decimal("32.00"),
            costo_compra=Decimal("21.50"),
            stock_actual=18,
            stock_minimo=6,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_cafe.id,
            sku="JAR-VAI-750",
            nombre="Jarabe Natural de Vainilla 750ml",
            categoria="Café e Insumos",
            unidad="botella",
            precio_venta=Decimal("185.00"),
            costo_compra=Decimal("115.00"),
            stock_actual=7,
            stock_minimo=3,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_cafe.id,
            sku="GAL-CAC-06",
            nombre="Galletas Artesanales Cacao (6 pzas)",
            categoria="Panadería",
            unidad="paquete",
            precio_venta=Decimal("58.00"),
            costo_compra=Decimal("32.00"),
            stock_actual=14,
            stock_minimo=5,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_empaques.id,
            sku="TAP-BIO-12",
            nombre="Tapas Compostables 12oz (50 pzas)",
            categoria="Empaques",
            unidad="paquete",
            precio_venta=Decimal("75.00"),
            costo_compra=Decimal("42.00"),
            stock_actual=9,
            stock_minimo=4,
        ),
        Producto(
            negocio_id=negocio.id,
            proveedor_id=prov_cafe.id,
            sku="CAF-MOL-500",
            nombre="Café Molido Casa 500g",
            categoria="Café e Insumos",
            unidad="bolsa",
            precio_venta=Decimal("185.00"),
            costo_compra=Decimal("112.00"),
            stock_actual=11,
            stock_minimo=4,
        ),
    ]
    db.session.add_all(productos)
    db.session.flush()

    # 3. Movimientos financieros base
    movimientos = [
        Movimiento(
            negocio_id=negocio.id,
            tipo="ingreso",
            monto=Decimal("1480.00"),
            descripcion="Ventas matutinas en mostrador",
            categoria="Ventas",
            metodo_pago="efectivo",
            fecha=ahora - timedelta(days=2),
        ),
        Movimiento(
            negocio_id=negocio.id,
            tipo="gasto",
            monto=Decimal("640.00"),
            descripcion=" Compra inicial de lácteos frescos",
            categoria="Inventario",
            metodo_pago="codi",
            referencia_externa="SPEI-20261105-A91F20",
            fecha=ahora - timedelta(days=1, hours=4),
        ),
        Movimiento(
            negocio_id=negocio.id,
            tipo="ingreso",
            monto=Decimal("428.00"),
            descripcion="Cobro CoDi (QR): 1x Café Altura Oaxaca + Galletas",
            categoria="Ventas",
            metodo_pago="codi",
            referencia_externa="SPEI-20261106-C0D188",
            fecha=ahora - timedelta(hours=6),
        ),
    ]
    db.session.add_all(movimientos)

    # 4. Pagos CoDi de muestra
    pago_confirmado = Pago(
        negocio_id=negocio.id,
        monto=Decimal("428.00"),
        concepto="1x Café Altura Oaxaca 1kg + Galletas Cacao",
        referencia="CODI-9A8B7C6D",
        estado="confirmado",
        modo="demo",
        tipo_cobro="qr",
        direccion="cobro_cliente",
        external_id="PEY-SIM-8801AA",
        tracking_code="SPEI-20261106-C0D188",
        fecha_creacion=ahora - timedelta(hours=6, minutes=10),
        fecha_confirmacion=ahora - timedelta(hours=6),
    )
    pago_pendiente = Pago(
        negocio_id=negocio.id,
        monto=Decimal("185.00"),
        concepto="Pedido a domicilio: Café Molido Casa 500g",
        referencia="CODI-PUSH-4412",
        estado="pendiente",
        modo="demo",
        tipo_cobro="push",
        direccion="cobro_cliente",
        celular_destino="5512345678",
        external_id="PEY-SIM-9921BB",
        codi_payload=json.dumps({
            "protocolo": "CoDi-Banxico-SPEI",
            "proveedor_api": "pey.mx",
            "tipo": "PUSH",
            "celular_pagador": "5512345678",
            "monto": "185.00",
            "referencia": "CODI-PUSH-4412",
        }),
        items_json=json.dumps([
            {"producto_id": productos[7].id, "nombre": productos[7].nombre, "cantidad": 1, "precio_unitario": 185.0}
        ]),
        fecha_creacion=ahora - timedelta(minutes=25),
    )
    db.session.add_all([pago_confirmado, pago_pendiente])
    db.session.flush()

    # 5. Conversación inicial y orden histórica con proveedor
    orden_ejemplo = OrdenCompra(
        negocio_id=negocio.id,
        proveedor_id=prov_cafe.id,
        folio="OC-2026-001",
        estado="confirmada",
        total=Decimal("1050.00"),
        items_json=json.dumps([
            {
                "producto_id": productos[0].id,
                "nombre": productos[0].nombre,
                "cantidad": 5,
                "costo_unitario": 210.0,
                "subtotal": 1050.0,
            }
        ], ensure_ascii=False),
        notas="Reabastecimiento urgente de grano de especialidad Oaxaca.",
        creada_por_agente=True,
        fecha_creacion=ahora - timedelta(hours=2),
    )
    db.session.add(orden_ejemplo)
    db.session.flush()

    mensajes = [
        MensajeProveedor(
            negocio_id=negocio.id,
            proveedor_id=prov_cafe.id,
            orden_id=orden_ejemplo.id,
            remitente="agente",
            canal="portal_b2b",
            contenido=(
                "Hola Sofía (Tostadores Sierra Madre). Nuestro Agente de Inventario detectó stock crítico "
                "en Café Altura Oaxaca Grano 1kg (quedan 2 bolsas). Generamos la orden OC-2026-001 por 5 bolsas ($1,050.00 MXN). "
                "¿Tienen disponibilidad para entrega mañana?"
            ),
            fecha=ahora - timedelta(hours=2),
        ),
        MensajeProveedor(
            negocio_id=negocio.id,
            proveedor_id=prov_cafe.id,
            orden_id=orden_ejemplo.id,
            remitente="proveedor",
            canal="portal_b2b",
            contenido=(
                "¡Hola equipo de La Esquina de Mateo! Confirmada la orden OC-2026-001 con tueste recién salido hoy. "
                "Puedes enviarnos el pago sin comisión vía CoDi Push al 9512345678 para programar tu ruta."
            ),
            fecha=ahora - timedelta(hours=1, minutes=45),
        ),
    ]
    db.session.add_all(mensajes)
    db.session.commit()
