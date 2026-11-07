import json
from datetime import datetime, timezone
from decimal import Decimal
from secrets import token_hex

from app import db
from app.models.negocio import Negocio
from app.models.producto import Producto
from app.models.pago import Pago
from app.models.movimiento import Movimiento
from app.models.proveedor import Proveedor, OrdenCompra, MensajeProveedor
from app.services.finanzas_service import obtener_resumen
from app.services.codi_service import solicitar_cobro_codi, liquidar_pago_codi


class ContextoHerramientasAgentes:
    """
    Conjunto de herramientas conectadas a la base de datos y al adaptador CoDi (pey)
    con registro automático de trazabilidad por agente especializado.
    """

    def __init__(self, negocio_id: int):
        self.negocio_id = negocio_id
        self.trazas = []
        self.acciones_destacadas = []

    def registrar_traza(self, agente: str, icono: str, accion: str, detalle: str):
        self.trazas.append({
            "agente": agente,
            "icono": icono,
            "accion": accion,
            "detalle": detalle,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    # =========================================================
    # Herramientas del Agente de Inventario
    # =========================================================
    def consultar_inventario(self, solo_stock_bajo: bool = False, busqueda: str = "") -> dict:
        """Consulta los productos del inventario del negocio, opcionalmente filtrando por stock crítico o texto."""
        query = Producto.query.filter_by(negocio_id=self.negocio_id, activo=True)
        if busqueda:
            patron = f"%{busqueda.strip()}%"
            query = query.filter(
                (Producto.nombre.ilike(patron)) | (Producto.sku.ilike(patron)) | (Producto.categoria.ilike(patron))
            )
        productos = query.order_by(Producto.stock_actual.asc()).all()
        if solo_stock_bajo:
            productos = [p for p in productos if p.stock_bajo]

        self.registrar_traza(
            agente="Agente de Inventario",
            icono="📦",
            accion="consultar_inventario",
            detalle=f"Analizó {len(productos)} producto(s) {'en alerta de stock' if solo_stock_bajo else 'en catálogo'}.",
        )
        return {
            "total": len(productos),
            "productos": [p.to_dict() for p in productos],
        }

    def ajustar_stock(self, producto_id: int, cambio_unidades: int, motivo: str = "Ajuste operativo") -> dict:
        """Suma o resta unidades al stock actual de un producto existente."""
        producto = Producto.query.filter_by(id=int(producto_id), negocio_id=self.negocio_id).first()
        if not producto:
            return {"error": f"Producto con ID {producto_id} no encontrado."}

        anterior = producto.stock_actual
        producto.stock_actual = max(0, producto.stock_actual + int(cambio_unidades))
        db.session.commit()

        self.registrar_traza(
            agente="Agente de Inventario",
            icono="📦",
            accion="ajustar_stock",
            detalle=f"{producto.nombre}: stock {anterior} → {producto.stock_actual} ({motivo}).",
        )
        return {
            "mensaje": "Stock actualizado correctamente.",
            "producto": producto.to_dict(),
        }

    def crear_producto_catalogo(
        self,
        nombre: str,
        precio_venta: float,
        costo_compra: float,
        stock_actual: int,
        stock_minimo: int = 5,
        categoria: str = "General",
        unidad: str = "pieza",
    ) -> dict:
        """Registra un nuevo producto en el catálogo de inventario del vendedor."""
        sku = f"PRD-{token_hex(3).upper()}"
        producto = Producto(
            negocio_id=self.negocio_id,
            sku=sku,
            nombre=nombre.strip()[:120],
            categoria=(categoria or "General").strip()[:60],
            unidad=(unidad or "pieza").strip()[:30],
            precio_venta=Decimal(str(precio_venta)).quantize(Decimal("0.01")),
            costo_compra=Decimal(str(costo_compra)).quantize(Decimal("0.01")),
            stock_actual=max(0, int(stock_actual)),
            stock_minimo=max(0, int(stock_minimo)),
        )
        db.session.add(producto)
        db.session.commit()

        self.registrar_traza(
            agente="Agente de Inventario",
            icono="📦",
            accion="crear_producto_catalogo",
            detalle=f"Registró '{producto.nombre}' ({producto.sku}) con {producto.stock_actual} {producto.unidad}(s).",
        )
        return {"mensaje": "Producto creado", "producto": producto.to_dict()}

    # =========================================================
    # Herramientas del Agente CoDi y Finanzas (API pey)
    # =========================================================
    def consultar_estado_financiero(self) -> dict:
        """Obtiene ingresos, gastos, ganancias, cobros CoDi pendientes y últimos movimientos."""
        resumen = obtener_resumen(self.negocio_id)
        pagos_pendientes = Pago.query.filter_by(
            negocio_id=self.negocio_id,
            estado="pendiente"
        ).order_by(Pago.fecha_creacion.desc()).limit(5).all()

        ultimos_movimientos = Movimiento.query.filter_by(
            negocio_id=self.negocio_id
        ).order_by(Movimiento.fecha.desc()).limit(5).all()

        self.registrar_traza(
            agente="Agente CoDi y Finanzas",
            icono="💳",
            accion="consultar_estado_financiero",
            detalle=(
                f"Balance neto ${resumen['ganancias']} MXN | "
                f"{resumen['pagos_pendientes']} cobro(s) CoDi pendiente(s)."
            ),
        )
        return {
            "resumen": resumen,
            "pagos_pendientes": [p.to_dict() for p in pagos_pendientes],
            "ultimos_movimientos": [m.to_dict() for m in ultimos_movimientos],
        }

    def crear_solicitud_cobro_codi(
        self,
        monto: float,
        concepto: str,
        tipo_cobro: str = "qr",
        celular_cliente: str = "",
        producto_id: int = 0,
        cantidad: int = 0,
    ) -> dict:
        """
        Genera un cobro digital CoDi (QR o notificación Push a celular) usando el adaptador pey.
        Si se indica producto_id y cantidad, vincula la venta para descontar stock al pagarse.
        """
        negocio = db.session.get(Negocio, self.negocio_id)
        if not negocio:
            return {"error": "Negocio no encontrado."}

        tipo_limpio = "push" if str(tipo_cobro).lower().strip() == "push" else "qr"
        celular_limpio = "".join(ch for ch in str(celular_cliente or "") if ch.isdigit())
        if tipo_limpio == "push" and len(celular_limpio) < 10:
            return {"error": "Para cobro CoDi Push se requiere un número celular de 10 dígitos."}

        items = []
        monto_decimal = Decimal(str(monto)).quantize(Decimal("0.01"))
        if producto_id and int(cantidad) > 0:
            prod = Producto.query.filter_by(id=int(producto_id), negocio_id=self.negocio_id).first()
            if prod:
                items.append({
                    "producto_id": prod.id,
                    "nombre": prod.nombre,
                    "cantidad": int(cantidad),
                    "precio_unitario": float(prod.precio_venta),
                })
                if monto_decimal <= 0:
                    monto_decimal = (Decimal(str(prod.precio_venta)) * Decimal(int(cantidad))).quantize(Decimal("0.01"))

        if monto_decimal <= 0:
            return {"error": "El monto del cobro debe ser mayor a cero."}

        referencia = f"CODI-{token_hex(4).upper()}"
        respuesta_codi = solicitar_cobro_codi(
            negocio=negocio,
            monto=monto_decimal,
            concepto=concepto,
            referencia=referencia,
            tipo_cobro=tipo_limpio,
            celular_destino=celular_limpio or None,
            direccion="cobro_cliente",
        )

        pago = Pago(
            negocio_id=self.negocio_id,
            monto=monto_decimal,
            concepto=concepto.strip()[:255],
            referencia=referencia,
            estado="pendiente",
            modo=respuesta_codi["modo"],
            tipo_cobro=tipo_limpio,
            direccion="cobro_cliente",
            celular_destino=celular_limpio or None,
            external_id=respuesta_codi["external_id"],
            codi_payload=respuesta_codi["codi_payload"],
            items_json=json.dumps(items, ensure_ascii=False) if items else None,
        )
        db.session.add(pago)
        db.session.commit()

        qr_url = f"/api/negocios/{self.negocio_id}/pagos/{pago.id}/qr"
        self.acciones_destacadas.append({
            "tipo": "cobro_codi",
            "pago_id": pago.id,
            "referencia": pago.referencia,
            "monto": f"{pago.monto:.2f}",
            "tipo_cobro": pago.tipo_cobro,
            "qr_url": qr_url,
        })
        self.registrar_traza(
            agente="Agente CoDi y Finanzas",
            icono="💳",
            accion="crear_solicitud_cobro_codi",
            detalle=(
                f"Generó cobro CoDi {tipo_limpio.upper()} ({referencia}) por ${pago.monto:.2f} MXN "
                f"para '{pago.concepto}'."
            ),
        )
        return {
            "mensaje": respuesta_codi["mensaje_proveedor_api"],
            "pago": pago.to_dict(),
            "qr_url": qr_url,
        }

    def liquidar_pago_pendiente(self, pago_id: int) -> dict:
        """Simula/confirma la recepción del webhook SPEI/CoDi de un pago pendiente."""
        pago = Pago.query.filter_by(id=int(pago_id), negocio_id=self.negocio_id).first()
        if not pago:
            return {"error": f"Pago {pago_id} no encontrado."}
        resultado = liquidar_pago_codi(pago)
        self.registrar_traza(
            agente="Agente CoDi y Finanzas",
            icono="💳",
            accion="liquidar_pago_pendiente",
            detalle=f"Liquidó {pago.referencia} (${pago.monto:.2f} MXN) vía SPEI/CoDi.",
        )
        return resultado

    # =========================================================
    # Herramientas del Agente de Proveedores
    # =========================================================
    def consultar_proveedores_y_ordenes(self) -> dict:
        """Lista el directorio de proveedores con teléfono CoDi y las órdenes de compra recientes."""
        proveedores = Proveedor.query.filter_by(negocio_id=self.negocio_id).all()
        ordenes = OrdenCompra.query.filter_by(
            negocio_id=self.negocio_id
        ).order_by(OrdenCompra.fecha_creacion.desc()).limit(8).all()

        self.registrar_traza(
            agente="Agente de Proveedores",
            icono="🤝",
            accion="consultar_proveedores_y_ordenes",
            detalle=f"Consultó {len(proveedores)} proveedor(es) y {len(ordenes)} orden(es) de compra.",
        )
        return {
            "proveedores": [p.to_dict() for p in proveedores],
            "ordenes": [o.to_dict() for o in ordenes],
        }

    def crear_orden_compra_proveedor(
        self,
        proveedor_id: int,
        producto_id: int,
        cantidad: int,
        notas: str = "",
    ) -> dict:
        """
        Genera una Orden de Compra de reabastecimiento con el proveedor correspondiente
        y envía automáticamente el mensaje de solicitud por el canal B2B.
        """
        proveedor = Proveedor.query.filter_by(id=int(proveedor_id), negocio_id=self.negocio_id).first()
        if not proveedor:
            return {"error": f"Proveedor {proveedor_id} no encontrado."}

        producto = Producto.query.filter_by(id=int(producto_id), negocio_id=self.negocio_id).first()
        if not producto:
            return {"error": f"Producto {producto_id} no encontrado."}

        unidades = max(1, int(cantidad))
        costo = Decimal(str(producto.costo_compra))
        subtotal = (costo * Decimal(unidades)).quantize(Decimal("0.01"))
        folio = f"OC-{datetime.now(timezone.utc).strftime('%m%d')}-{token_hex(2).upper()}"

        items = [{
            "producto_id": producto.id,
            "nombre": producto.nombre,
            "cantidad": unidades,
            "costo_unitario": float(costo),
            "subtotal": float(subtotal),
        }]

        orden = OrdenCompra(
            negocio_id=self.negocio_id,
            proveedor_id=proveedor.id,
            folio=folio,
            estado="enviada",
            total=subtotal,
            items_json=json.dumps(items, ensure_ascii=False),
            notas=(notas or f"Reabastecimiento automático de {producto.nombre}")[:255],
            creada_por_agente=True,
        )
        db.session.add(orden)
        db.session.flush()

        texto_msg = (
            f"Hola {proveedor.contacto_nombre or proveedor.nombre}, solicitamos la orden {folio}: "
            f"{unidades} {producto.unidad}(s) de {producto.nombre} por un total de ${subtotal:.2f} MXN. "
            f"Quedamos atentos a confirmación para liquidar por CoDi al {proveedor.telefono_codi}."
        )
        mensaje = MensajeProveedor(
            negocio_id=self.negocio_id,
            proveedor_id=proveedor.id,
            orden_id=orden.id,
            remitente="agente",
            canal="portal_b2b",
            contenido=texto_msg,
        )
        db.session.add(mensaje)
        db.session.commit()

        self.acciones_destacadas.append({
            "tipo": "orden_proveedor",
            "orden_id": orden.id,
            "folio": orden.folio,
            "proveedor": proveedor.nombre,
            "total": f"{orden.total:.2f}",
        })
        self.registrar_traza(
            agente="Agente de Proveedores",
            icono="🤝",
            accion="crear_orden_compra_proveedor",
            detalle=(
                f"Creó orden {folio} con {proveedor.nombre} ({unidades}x {producto.nombre} = "
                f"${subtotal:.2f} MXN) y envió mensaje B2B."
            ),
        )
        return {
            "mensaje": "Orden de compra creada y enviada al proveedor.",
            "orden": orden.to_dict(),
            "mensaje_enviado": mensaje.to_dict(),
        }

    def enviar_mensaje_proveedor(self, proveedor_id: int, mensaje: str) -> dict:
        """Envía un mensaje directo de negociación o seguimiento a un proveedor."""
        proveedor = Proveedor.query.filter_by(id=int(proveedor_id), negocio_id=self.negocio_id).first()
        if not proveedor:
            return {"error": f"Proveedor {proveedor_id} no encontrado."}

        nuevo_msg = MensajeProveedor(
            negocio_id=self.negocio_id,
            proveedor_id=proveedor.id,
            remitente="agente",
            canal="portal_b2b",
            contenido=mensaje.strip(),
        )
        db.session.add(nuevo_msg)
        db.session.commit()

        self.registrar_traza(
            agente="Agente de Proveedores",
            icono="🤝",
            accion="enviar_mensaje_proveedor",
            detalle=f"Envió mensaje a {proveedor.nombre}: '{mensaje.strip()[:70]}...'",
        )
        return {"mensaje": "Mensaje enviado al proveedor.", "registro": nuevo_msg.to_dict()}

    def pagar_orden_proveedor_codi(self, orden_id: int, liquidar_ahora: bool = False) -> dict:
        """
        Genera la transacción de pago CoDi Push/QR hacia el proveedor para cubrir una Orden de Compra,
        y opcionalmente confirma la liquidación SPEI.
        """
        orden = OrdenCompra.query.filter_by(id=int(orden_id), negocio_id=self.negocio_id).first()
        if not orden:
            return {"error": f"Orden de compra {orden_id} no encontrada."}

        negocio = db.session.get(Negocio, self.negocio_id)
        proveedor = orden.proveedor

        if orden.pago_id and orden.pago:
            pago = orden.pago
        else:
            referencia = f"CODI-B2B-{orden.folio}"
            concepto = f"Liquidación orden {orden.folio} - {proveedor.nombre}"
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
                negocio_id=self.negocio_id,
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
        if liquidar_ahora and pago.estado == "pendiente":
            resultado_liq = liquidar_pago_codi(pago)

        self.registrar_traza(
            agente="Agente de Proveedores",
            icono="🤝",
            accion="pagar_orden_proveedor_codi",
            detalle=(
                f"Preparó pago CoDi B2B ({pago.referencia}) por ${pago.monto:.2f} MXN a "
                f"{proveedor.nombre} ({'Liquidado' if pago.estado == 'confirmado' else 'Pendiente'})."
            ),
        )
        return {
            "orden": orden.to_dict(),
            "pago": pago.to_dict(),
            "liquidacion": resultado_liq,
        }
