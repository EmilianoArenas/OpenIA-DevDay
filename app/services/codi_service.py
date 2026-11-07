import hashlib
import hmac
import json
from datetime import datetime, timezone
from decimal import Decimal
from secrets import token_hex

import requests
from flask import current_app

from app import db
from app.models.movimiento import Movimiento
from app.models.producto import Producto
from app.models.proveedor import OrdenCompra, MensajeProveedor


def estado_integracion_pey():
    """Devuelve el estado actual del adaptador CoDi / API gratuita de pey."""
    api_key = current_app.config.get("PEY_API_KEY", "").strip()
    modo_cfg = current_app.config.get("PEY_MODE", "hybrid").strip().lower()
    base_url = current_app.config.get("PEY_BASE_URL", "https://api.pey.mx/v1")

    pey_configurado = bool(api_key)
    if modo_cfg == "demo":
        modo_efectivo = "demo"
    elif modo_cfg == "live" and pey_configurado:
        modo_efectivo = "pey"
    elif modo_cfg == "hybrid" and pey_configurado:
        modo_efectivo = "pey"
    else:
        modo_efectivo = "demo"

    return {
        "modo_configurado": modo_cfg,
        "modo_efectivo": modo_efectivo,
        "pey_configurado": pey_configurado,
        "base_url": base_url,
        "comision": "0.00 MXN (CoDi Banxico + API gratuita pey)",
    }


def construir_payload_codi_simulado(negocio, monto, concepto, referencia, tipo_cobro="qr", celular=None):
    """Construye una estructura de mensaje de cobro CoDi compatible para simulación y QR."""
    clabe = getattr(negocio, "clabe_codi", None) or "012180001234567895"
    datos_codi = {
        "protocolo": "CoDi-Banxico-SPEI",
        "proveedor_api": "pey.mx (sandbox-hibrido)",
        "tipo": tipo_cobro.upper(),
        "vendedor": negocio.nombre,
        "clabe_destino": clabe,
        "monto": f"{Decimal(str(monto)):.2f}",
        "moneda": "MXN",
        "concepto": concepto[:40],
        "referencia": referencia,
    }
    if celular:
        datos_codi["celular_pagador"] = celular
    return json.dumps(datos_codi, ensure_ascii=False)


def solicitar_cobro_codi(
    negocio,
    monto,
    concepto,
    referencia,
    tipo_cobro="qr",
    celular_destino=None,
    direccion="cobro_cliente"
):
    """
    Crea una solicitud de cobro/pago CoDi a través de la API gratuita de pey (si hay API Key)
    o mediante el simulador local CoDi en modo híbrido/demo.
    """
    estado = estado_integracion_pey()
    api_key = current_app.config.get("PEY_API_KEY", "").strip()
    base_url = current_app.config.get("PEY_BASE_URL", "https://api.pey.mx/v1").rstrip("/")
    modo_cfg = estado["modo_configurado"]

    if estado["modo_efectivo"] == "pey" and api_key:
        endpoint = f"{base_url}/codi/push" if tipo_cobro == "push" else f"{base_url}/codi/qr"
        payload = {
            "amount": float(Decimal(str(monto))),
            "currency": "MXN",
            "description": concepto[:120],
            "reference": referencia,
            "expirationMinutes": 30,
        }
        if tipo_cobro == "push" and celular_destino:
            payload["phoneNumber"] = celular_destino

        try:
            resp = requests.post(
                endpoint,
                json=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                timeout=8,
            )
            if resp.ok:
                data = resp.json()
                return {
                    "modo": "pey",
                    "external_id": data.get("transactionId") or data.get("id") or f"PEY-{token_hex(6).upper()}",
                    "codi_payload": data.get("qrCode") or data.get("coDiPayload") or json.dumps(data),
                    "mensaje_proveedor_api": data.get("message", "Solicitud CoDi emitida vía API pey.mx"),
                }
            if modo_cfg == "live":
                raise RuntimeError(f"Error en API pey ({resp.status_code}): {resp.text[:200]}")
        except requests.RequestException as exc:
            if modo_cfg == "live":
                raise RuntimeError(f"No se pudo conectar con API pey: {exc}") from exc

    # Modo Simulador Híbrido / Demo para garantizar pitch fluido
    external_id = f"PEY-SIM-{token_hex(6).upper()}"
    codi_payload = construir_payload_codi_simulado(
        negocio=negocio,
        monto=monto,
        concepto=concepto,
        referencia=referencia,
        tipo_cobro=tipo_cobro,
        celular=celular_destino,
    )
    detalle = (
        f"Notificación Push CoDi enviada al celular {celular_destino}"
        if tipo_cobro == "push"
        else "Código QR CoDi dinámico listo para escanear"
    )
    return {
        "modo": "demo",
        "external_id": external_id,
        "codi_payload": codi_payload,
        "mensaje_proveedor_api": detalle,
    }


def verificar_firma_webhook(raw_body: bytes, signature_header: str) -> bool:
    """Verifica la firma HMAC-SHA256 del webhook de pey si PEY_WEBHOOK_SECRET está configurado."""
    secret = current_app.config.get("PEY_WEBHOOK_SECRET", "").strip()
    if not secret:
        return True
    if not signature_header:
        return False
    firma_limpia = signature_header.replace("sha256=", "").strip()
    esperada = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(firma_limpia, esperada)


def liquidar_pago_codi(pago, tracking_code=None):
    """
    Confirma atómicamente un pago CoDi (desde Webhook de pey o simulador),
    registra el movimiento financiero y actualiza inventario u órdenes de proveedor.
    """
    if pago.estado != "pendiente":
        return {
            "ya_procesado": True,
            "pago": pago.to_dict(),
            "alertas_stock": [],
        }

    ahora = datetime.now(timezone.utc)
    clave_rastreo = tracking_code or f"SPEI-{ahora.strftime('%Y%m%d')}-{token_hex(5).upper()}"

    pago.estado = "confirmado"
    pago.fecha_confirmacion = ahora
    pago.tracking_code = clave_rastreo

    alertas_stock = []

    if pago.direccion == "pago_proveedor":
        movimiento = Movimiento(
            negocio_id=pago.negocio_id,
            tipo="gasto",
            monto=pago.monto,
            descripcion=f"Pago CoDi proveedor: {pago.concepto}"[:255],
            categoria="Inventario",
            metodo_pago="codi",
            referencia_externa=clave_rastreo,
            fecha=ahora,
        )
        db.session.add(movimiento)

        ordenes = OrdenCompra.query.filter_by(
            negocio_id=pago.negocio_id,
            pago_id=pago.id
        ).all()
        for orden in ordenes:
            if orden.estado in ("borrador", "enviada", "confirmada"):
                orden.estado = "pagada"
            mensaje = MensajeProveedor(
                negocio_id=pago.negocio_id,
                proveedor_id=orden.proveedor_id,
                orden_id=orden.id,
                remitente="vendedor",
                canal="codi_notificacion",
                contenido=(
                    f"✅ Pago CoDi liquidado por ${pago.monto:.2f} MXN para la orden {orden.folio}. "
                    f"Clave de rastreo SPEI: {clave_rastreo}."
                ),
            )
            db.session.add(mensaje)
    else:
        movimiento = Movimiento(
            negocio_id=pago.negocio_id,
            tipo="ingreso",
            monto=pago.monto,
            descripcion=f"Cobro CoDi ({pago.tipo_cobro.upper()}): {pago.concepto}"[:255],
            categoria="Ventas",
            metodo_pago="codi",
            referencia_externa=clave_rastreo,
            fecha=ahora,
        )
        db.session.add(movimiento)

        # Descontar stock automáticamente si el cobro incluye productos del inventario
        for item in pago.obtener_items():
            prod_id = item.get("producto_id")
            cantidad = int(item.get("cantidad", 0))
            if prod_id and cantidad > 0:
                producto = Producto.query.filter_by(
                    id=prod_id,
                    negocio_id=pago.negocio_id
                ).first()
                if producto:
                    producto.stock_actual = max(0, producto.stock_actual - cantidad)
                    if producto.stock_bajo:
                        alertas_stock.append(producto.to_dict())

    db.session.commit()

    return {
        "ya_procesado": False,
        "pago": pago.to_dict(),
        "tracking_code": clave_rastreo,
        "alertas_stock": alertas_stock,
    }
