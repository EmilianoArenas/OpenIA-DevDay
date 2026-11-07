from datetime import datetime, timezone
from app import db


class Negocio(db.Model):
    __tablename__ = "negocios"

    id = db.Column(db.Integer, primary_key=True)

    nombre = db.Column(
        db.String(100),
        nullable=False
    )

    descripcion = db.Column(
        db.String(255),
        nullable=True
    )

    giro = db.Column(
        db.String(80),
        default="Comercio Minorista",
        nullable=True
    )

    clabe_codi = db.Column(
        db.String(20),
        nullable=True
    )

    telefono_vendedor = db.Column(
        db.String(20),
        nullable=True
    )

    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    movimientos = db.relationship(
        "Movimiento",
        back_populates="negocio",
        cascade="all, delete-orphan"
    )

    productos = db.relationship(
        "Producto",
        back_populates="negocio",
        cascade="all, delete-orphan"
    )

    proveedores = db.relationship(
        "Proveedor",
        back_populates="negocio",
        cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "giro": self.giro,
            "clabe_codi": self.clabe_codi,
            "telefono_vendedor": self.telefono_vendedor,
        }
