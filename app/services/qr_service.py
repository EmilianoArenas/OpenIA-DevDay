
import io
import json
import qrcode


def generar_qr_pago(pago):
    """
    Genera un QR de demostración con los datos de un pago.
    No contiene información bancaria ni permite cobrar.
    """

    informacion = {
        "aplicacion": "CuentaClara",
        "modo": "demo",
        "pago_id": pago.id,
        "negocio_id": pago.negocio_id,
        "referencia": pago.referencia,
        "monto": str(pago.monto),
        "concepto": pago.concepto
    }
    #convertir a texto formato json
    contenido = json.dumps(
        informacion,
        ensure_ascii=False#dejar caracteres especiales 
    )

    codigo = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,#an tolerante será el código QR ante daños
        box_size=10,
        border=4
    )

    codigo.add_data(contenido)
    codigo.make(fit=True)

    imagen = codigo.make_image(
        fill_color="black",
        back_color="white"
    )

    archivo = io.BytesIO()
    imagen.save(archivo, format="PNG")
    archivo.seek(0)

    return archivo
