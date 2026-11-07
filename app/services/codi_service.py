import hashlib
import hmac
import json
import random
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
    """Devuelve el estado actual del adaptador CoDi / API oficial de pey (docs.pey.mx)."""
    api_key = current_app.config.get("PEY_API_KEY", "").strip()
    modo_cfg = current_app.config.get("PEY_MODE", "hybrid").strip().lower()
    base_url = current_app.config.get("PEY_BASE_URL", "https://api.pey.mx").rstrip("/")
    bank_account_id = current_app.config.get("PEY_BANK_ACCOUNT_ID", "").strip()

    pey_configurado = bool(api_key)
    if modo_cfg == "demo":
        modo_efectivo = "demo"
    elif modo_cfg in ("live", "hybrid") and pey_configurado:
        modo_efectivo = "pey"
    else:
        modo_efectivo = "demo"

    return {
        "modo_configurado": modo_cfg,
        "modo_efectivo": modo_efectivo,
        "pey_configurado": pey_configurado,
        "base_url": base_url,
        "bank_account_configurada": bool(bank_account_id),
        "comision": "0.00 MXN (CoDi Banxico + API gratuita pey)",
    }


def _generar_num_ref(referencia: str) -> str:
    """
    Según la especificación OpenAPI de pey.mx, `numRef` debe contener únicamente
    entre 1 y 7 dígitos (`^[0-9]{1,7}$`).
    """
    solo_digitos = "".join(ch for ch in str(referencia or "") if ch.isdigit())
    if solo_digitos:
        return solo_digitos[:7]
    return str(random.randint(100000, 9999999))


def construir_payload_codi_simulado(negocio, monto, concepto, referencia, tipo_cobro="qr", celular=None):
    """Construye una estructura de mensaje de cobro CoDi compatible para simulación y QR."""
    clabe = getattr(negocio, "clabe_codi", None) or "012180001234567895"
    datos_codi = {
        "protocolo": "CoDi-Banxico-SPEI",
        "proveedor_api": "pey.mx (sandbox-local)",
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
    Crea una solicitud CoDi real contra la API oficial de pey (`POST /codi/qr` o `POST /codi/pn`
    según https://docs.pey.mx/openapi.json), o usa el simulador local si no hay API key.
    """
    estado = estado_integracion_pey()
    api_key = current_app.config.get("PEY_API_KEY", "").strip()
    base_url = estado["base_url"]
    bank_account_id = current_app.config.get("PEY_BANK_ACCOUNT_ID", "").strip()
    modo_cfg = estado["modo_configurado"]

    if estado["modo_efectivo"] == "pey" and api_key:
        num_ref = _generar_num_ref(referencia)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if tipo_cobro == "push":
            endpoint = f"{base_url}/codi/pn"
            celular_10 = "".join(ch for ch in str(celular_destino or "") if ch.isdigit())[-10:]
            payload = {
                "amount": float(Decimal(str(monto))),
                "phoneNumber": celular_10,
                "concept": concepto[:40],
                "expiration": 1800,
                "numRef": num_ref,
            }
        else:
            endpoint = f"{base_url}/codi/qr"
            payload = {
                "amount": float(Decimal(str(monto))),
                "concept": concepto[:40],
                "expiration": 1800,
                "numRef": num_ref,
                "generateImage": False,
            }

        if bank_account_id:
            payload["bankAccountId"] = bank_account_id

        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=25)
            if resp.ok:
                data = resp.json()
                if tipo_cobro == "push":
                    tx_id = data.get("transactionId") or data.get("codiId") or f"PEY-PN-{token_hex(4).upper()}"
                    codi_folio = data.get("codiId", "")
                    return {
                        "modo": "pey",
                        "external_id": tx_id,
                        "codi_payload": json.dumps({
                            "TYP": "PN",
                            "transactionId": tx_id,
                            "codiId": codi_folio,
                            "phoneNumber": payload["phoneNumber"],
                            "amount": payload["amount"],
                        }),
                        "mensaje_proveedor_api": (
                            f"Notificación Push CoDi real enviada vía pey.mx al {payload['phoneNumber']} "
                            f"(ID: {tx_id})"
                        ),
                    }
                else:
                    idc = data.get("id") or f"PEY-QR-{token_hex(4).upper()}"
                    qr_img_b64 = data.get("qrImage")
                    qr_string = data.get("qrString")
                    payload_guardar = (
                        f"data:image/png;base64,{qr_img_b64}"
                        if qr_img_b64
                        else (qr_string or json.dumps(data))
                    )
                    return {
                        "modo": "pey",
                        "external_id": idc,
                        "codi_payload": payload_guardar,
                        "mensaje_proveedor_api": f"Código QR CoDi oficial Banxico generado vía pey.mx (IDC: {idc})",
                    }

            detalle_err = resp.text[:300]
            try:
                err_json = resp.json()
                detalle_err = err_json.get("message") or err_json.get("error") or detalle_err
            except Exception:
                pass
            raise RuntimeError(f"API pey respondió HTTP {resp.status_code}: {detalle_err}")

        except requests.RequestException as exc:
            if modo_cfg == "live":
                raise RuntimeError(f"Error de red al conectar con API pey ({base_url}): {exc}") from exc

    # Modo Simulador Híbrido / Demo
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
        f"Notificación Push CoDi simulada al celular {celular_destino}"
        if tipo_cobro == "push"
        else "Código QR CoDi en modo demostración listo"
    )
    return {
        "modo": "demo",
        "external_id": external_id,
        "codi_payload": codi_payload,
        "mensaje_proveedor_api": detalle,
    }


def consultar_estado_pago_pey(pago):
    """
    Consulta directamente en `api.pey.mx` el estatus real de una transacción CoDi:
    - Para QR (`IDC`): `GET /transaction/codi/qr/{id}`
    - Para Push (`transactionId` ULID): `GET /transaction/{id}`
    Si ya figura como `PAID`, ejecuta automáticamente `liquidar_pago_codi`!
    """
    api_key = current_app.config.get("PEY_API_KEY", "").strip()
    base_url = current_app.config.get("PEY_BASE_URL", "https://api.pey.mx").rstrip("/")

    if not api_key:
        raise RuntimeError("PEY_API_KEY no está configurada en .env")
    if pago.modo != "pey" or not pago.external_id:
        raise RuntimeError("Este pago fue generado en modo demostración local, usa el botón de simular Webhook.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }

    if pago.tipo_cobro == "qr":
        url = f"{base_url}/transaction/codi/qr/{pago.external_id}"
        resp = requests.get(url, headers=headers, timeout=10)
        if not resp.ok:
            raise RuntimeError(f"Error consultando QR en pey ({resp.status_code}): {resp.text[:200]}")
        data = resp.json()
        items = data.get("items") or []
        tx_pagada = next((it for it in items if str(it.get("status", "")).upper() == "PAID"), None)
        if tx_pagada:
            tx_id = tx_pagada.get("id") or f"PEY-{pago.external_id}"
            resultado = liquidar_pago_codi(pago, tracking_code=tx_id)
            return {
                "pagado": True,
                "status_pey": "PAID",
                "mensaje": f"¡Pago CoDi confirmado en Banxico / pey.mx! (Tx: {tx_id})",
                **resultado,
            }
        ultimo_status = items[0].get("status", "PENDING") if items else "SIN_ESCANEAR"
        return {
            "pagado": False,
            "status_pey": ultimo_status,
            "mensaje": f"El QR CoDi ({pago.external_id}) sigue en espera de pago en el banco ({ultimo_status}).",
            "pago": pago.to_dict(),
        }

    # Notificación Push (`GET /transaction/{id}`)
    url = f"{base_url}/transaction/{pago.external_id}"
    resp = requests.get(url, headers=headers, timeout=10)
    if not resp.ok:
        raise RuntimeError(f"Error consultando transacción Push en pey ({resp.status_code}): {resp.text[:200]}")
    data = resp.json()
    status_remoto = str(data.get("status", "PENDING")).upper()
    if status_remoto == "PAID":
        tx_id = data.get("id") or pago.external_id
        resultado = liquidar_pago_codi(pago, tracking_code=tx_id)
        return {
            "pagado": True,
            "status_pey": "PAID",
            "mensaje": f"¡Notificación Push CoDi pagada y conciliada! (Tx: {tx_id})",
            **resultado,
        }
    return {
        "pagado": False,
        "status_pey": status_remoto,
        "mensaje": f"La solicitud Push ({pago.external_id}) continúa en estado {status_remoto}.",
        "pago": pago.to_dict(),
    }


def verificar_firma_webhook(raw_body: bytes, signature_header: str) -> bool:
    """Verifica la firma HMAC-SHA256 del webhook si PEY_WEBHOOK_SECRET está configurado."""
    secret = current_app.config.get("PEY_WEBHOOK_SECRET", "").strip()
    if not secret:
        return True
    if not signature_header:
        return False
    firma_limpia = signature_header.replace("sha256=", "").replace("v1,", "").strip()
    esperada = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(firma_limpia, esperada)


def liquidar_pago_codi(pago, tracking_code=None):
    """
    Confirma atómicamente un pago CoDi (desde pey.mx, sincronización directa o simulador),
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
