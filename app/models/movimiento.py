from datetime import datetime, timezone
from app import db


class Movimiento(db.Model):
    __tablename__ = "movimiento"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    negocio_id = db.Column(
        db.Integer,
        db.ForeignKey("negocios.id"),
        nullable=False
    )

    tipo = db.Column(
        db.String(10),
        nullable=False
    )

    monto = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    descripcion = db.Column(
        db.String(255),
        nullable=False
    )

    categoria = db.Column(
        db.String(50),
        nullable=False
    )

    fecha = db.Column(
        db.DateTime(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    metodo_pago = db.Column(
        db.String(30),
        default="efectivo",
        nullable=False
    )

    referencia_externa = db.Column(
        db.String(100),
        nullable=True
    )

    negocio = db.relationship(
        "Negocio",
        back_populates="movimientos"
    )

    __table_args__ = (
        db.CheckConstraint(
            "tipo IN ('ingreso', 'gasto')",
            name="check_tipo_movimiento"
        ),
        db.CheckConstraint(
            "monto > 0",
            name="check_monto_positivo"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "negocio_id": self.negocio_id,
            "tipo": self.tipo,
            "monto": str(self.monto),
            "descripcion": self.descripcion,
            "categoria": self.categoria,
            "metodo_pago": self.metodo_pago,
            "referencia_externa": self.referencia_externa,
            "fecha": self.fecha.isoformat() if self.fecha else None,
        }
