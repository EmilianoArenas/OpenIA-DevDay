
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

    # Indica que es una simulación
    modo = db.Column(
        db.String(20),
        default="demo",
        nullable=False
    )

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
            "estado IN ('pendiente', 'confirmado', 'cancelado')",
            name="check_pago_estado"
        ),
        db.CheckConstraint(
            "modo = 'demo'",
            name="check_pago_modo_demo"
        ),
    )


