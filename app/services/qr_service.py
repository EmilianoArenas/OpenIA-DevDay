import base64
import io
import json
import qrcode


def generar_qr_pago(pago):
    """
    Genera una imagen PNG con el código QR del cobro CoDi.
    Si pey devolvió un QR base64 directo, lo decodifica; en otro caso codifica el payload CoDi.
    """
    if pago.codi_payload and pago.codi_payload.startswith("data:image/png;base64,"):
        b64_data = pago.codi_payload.split(",", 1)[1]
        archivo = io.BytesIO(base64.b64decode(b64_data))
        archivo.seek(0)
        return archivo

    if pago.codi_payload:
        contenido = pago.codi_payload
    else:
        informacion = {
            "aplicacion": "CuentaClara",
            "protocolo": "CoDi",
            "modo": pago.modo,
            "pago_id": pago.id,
            "negocio_id": pago.negocio_id,
            "referencia": pago.referencia,
            "monto": str(pago.monto),
            "concepto": pago.concepto,
        }
        contenido = json.dumps(informacion, ensure_ascii=False)

    codigo = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4
    )

    codigo.add_data(contenido)
    codigo.make(fit=True)

    imagen = codigo.make_image(
        fill_color="#0f2936",
        back_color="white"
    )

    archivo = io.BytesIO()
    imagen.save(archivo, format="PNG")
    archivo.seek(0)

    return archivo
