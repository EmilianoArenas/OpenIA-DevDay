import json
from datetime import datetime, timezone

from app import db


class Pago(db.Model):
    __tablename__ = "pagos"

    id = db.Column(db.Integer, primary_key=True)

    # Negocio al que pertenece el pago
    negocio_id = db.Column(
        db.Integer,
        db.ForeignKey("negocios.id"),
        nullable=False
    )

    # Proveedor opcional (cuando es un pago B2B a proveedor vía CoDi)
    proveedor_id = db.Column(
        db.Integer,
        db.ForeignKey("proveedores.id"),
        nullable=True
    )

    # Información del pago
    monto = db.Column(db.Numeric(12, 2), nullable=False)
    concepto = db.Column(db.String(255), nullable=False)

    # Identificador de la solicitud de pago
    referencia = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    # Estado del pago
    estado = db.Column(
        db.String(20),
        default="pendiente",
        nullable=False
    )

    # Modo de operación: 'demo' (simulador CoDi) o 'pey' (API pey.mx en vivo)
    modo = db.Column(
        db.String(20),
        default="demo",
        nullable=False
    )

    # Modalidad CoDi: 'qr' o 'push' (notificación a app bancaria por celular)
    tipo_cobro = db.Column(
        db.String(20),
        default="qr",
        nullable=False
    )

    # Flujo: 'cobro_cliente' (ingreso) o 'pago_proveedor' (egreso B2B)
    direccion = db.Column(
        db.String(25),
        default="cobro_cliente",
        nullable=False
    )

    celular_destino = db.Column(db.String(20), nullable=True)
    external_id = db.Column(db.String(120), nullable=True)
    codi_payload = db.Column(db.Text, nullable=True)
    tracking_code = db.Column(db.String(80), nullable=True)
    items_json = db.Column(db.Text, nullable=True)

    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    fecha_confirmacion = db.Column(
        db.DateTime,
        nullable=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "monto > 0",
            name="check_pago_monto_positivo"
        ),
        db.CheckConstraint(
            "estado IN ('pendiente', 'confirmado', 'cancelado', 'expirado')",
            name="check_pago_estado"
        ),
        db.CheckConstraint(
            "modo IN ('demo', 'pey')",
            name="check_pago_modo"
        ),
        db.CheckConstraint(
            "tipo_cobro IN ('qr', 'push')",
            name="check_pago_tipo_cobro"
        ),
        db.CheckConstraint(
            "direccion IN ('cobro_cliente', 'pago_proveedor')",
            name="check_pago_direccion"
        ),
    )

    def obtener_items(self):
        if not self.items_json:
            return []
        try:
            return json.loads(self.items_json)
        except (ValueError, TypeError):
            return []

    def to_dict(self):
        return {
            "id": self.id,
            "negocio_id": self.negocio_id,
            "proveedor_id": self.proveedor_id,
            "monto": f"{self.monto:.2f}",
            "concepto": self.concepto,
            "referencia": self.referencia,
            "estado": self.estado,
            "modo": self.modo,
            "tipo_cobro": self.tipo_cobro,
            "direccion": self.direccion,
            "celular_destino": self.celular_destino,
            "external_id": self.external_id,
            "tracking_code": self.tracking_code,
            "items": self.obtener_items(),
            "fecha_creacion": (
                self.fecha_creacion.isoformat()
                if self.fecha_creacion else None
            ),
            "fecha_confirmacion": (
                self.fecha_confirmacion.isoformat()
                if self.fecha_confirmacion else None
            ),
        }
