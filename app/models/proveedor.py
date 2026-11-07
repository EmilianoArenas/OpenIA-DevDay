import json
from datetime import datetime, timezone
from app import db


class Proveedor(db.Model):
    __tablename__ = "proveedores"

    id = db.Column(db.Integer, primary_key=True)

    negocio_id = db.Column(
        db.Integer,
        db.ForeignKey("negocios.id"),
        nullable=False
    )

    nombre = db.Column(db.String(120), nullable=False)
    contacto_nombre = db.Column(db.String(100), nullable=True)
    categoria = db.Column(db.String(60), default="Insumos", nullable=False)
    telefono_codi = db.Column(db.String(20), nullable=False)
    clabe = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    tiempo_entrega_horas = db.Column(db.Integer, default=24, nullable=False)
    calificacion = db.Column(db.Numeric(3, 1), default=4.8, nullable=False)
    notas = db.Column(db.String(255), nullable=True)

    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    negocio = db.relationship("Negocio", back_populates="proveedores")
    productos = db.relationship("Producto", back_populates="proveedor")
    ordenes = db.relationship(
        "OrdenCompra",
        back_populates="proveedor",
        cascade="all, delete-orphan"
    )
    mensajes = db.relationship(
        "MensajeProveedor",
        back_populates="proveedor",
        cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "negocio_id": self.negocio_id,
            "nombre": self.nombre,
            "contacto_nombre": self.contacto_nombre,
            "categoria": self.categoria,
            "telefono_codi": self.telefono_codi,
            "clabe": self.clabe,
            "email": self.email,
            "tiempo_entrega_horas": self.tiempo_entrega_horas,
            "calificacion": str(self.calificacion),
            "notas": self.notas,
            "total_productos": len(self.productos),
            "fecha_creacion": (
                self.fecha_creacion.isoformat()
                if self.fecha_creacion else None
            ),
        }


class OrdenCompra(db.Model):
    __tablename__ = "ordenes_compra"

    id = db.Column(db.Integer, primary_key=True)

    negocio_id = db.Column(
        db.Integer,
        db.ForeignKey("negocios.id"),
        nullable=False
    )

    proveedor_id = db.Column(
        db.Integer,
        db.ForeignKey("proveedores.id"),
        nullable=False
    )

    pago_id = db.Column(
        db.Integer,
        db.ForeignKey("pagos.id"),
        nullable=True
    )

    folio = db.Column(db.String(40), unique=True, nullable=False)
    estado = db.Column(db.String(25), default="enviada", nullable=False)
    total = db.Column(db.Numeric(12, 2), nullable=False)
    items_json = db.Column(db.Text, default="[]", nullable=False)
    notas = db.Column(db.String(255), nullable=True)
    creada_por_agente = db.Column(db.Boolean, default=False, nullable=False)

    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    fecha_recepcion = db.Column(
        db.DateTime,
        nullable=True
    )

    proveedor = db.relationship("Proveedor", back_populates="ordenes")
    pago = db.relationship("Pago", foreign_keys=[pago_id])

    __table_args__ = (
        db.CheckConstraint(
            "estado IN ('borrador', 'enviada', 'confirmada', 'pagada', 'recibida', 'cancelada')",
            name="check_orden_estado"
        ),
    )

    def obtener_items(self):
        try:
            return json.loads(self.items_json or "[]")
        except (ValueError, TypeError):
            return []

    def to_dict(self):
        return {
            "id": self.id,
            "negocio_id": self.negocio_id,
            "proveedor_id": self.proveedor_id,
            "proveedor_nombre": self.proveedor.nombre if self.proveedor else None,
            "telefono_codi": self.proveedor.telefono_codi if self.proveedor else None,
            "pago_id": self.pago_id,
            "pago_referencia": self.pago.referencia if self.pago else None,
            "pago_estado": self.pago.estado if self.pago else None,
            "folio": self.folio,
            "estado": self.estado,
            "total": f"{self.total:.2f}",
            "items": self.obtener_items(),
            "notas": self.notas,
            "creada_por_agente": self.creada_por_agente,
            "fecha_creacion": (
                self.fecha_creacion.isoformat()
                if self.fecha_creacion else None
            ),
            "fecha_recepcion": (
                self.fecha_recepcion.isoformat()
                if self.fecha_recepcion else None
            ),
        }


class MensajeProveedor(db.Model):
    __tablename__ = "mensajes_proveedor"

    id = db.Column(db.Integer, primary_key=True)

    negocio_id = db.Column(
        db.Integer,
        db.ForeignKey("negocios.id"),
        nullable=False
    )

    proveedor_id = db.Column(
        db.Integer,
        db.ForeignKey("proveedores.id"),
        nullable=False
    )

    orden_id = db.Column(
        db.Integer,
        db.ForeignKey("ordenes_compra.id"),
        nullable=True
    )

    remitente = db.Column(db.String(20), nullable=False)
    canal = db.Column(db.String(30), default="portal_b2b", nullable=False)
    contenido = db.Column(db.Text, nullable=False)

    fecha = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    proveedor = db.relationship("Proveedor", back_populates="mensajes")

    __table_args__ = (
        db.CheckConstraint(
            "remitente IN ('vendedor', 'agente', 'proveedor')",
            name="check_mensaje_remitente"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "negocio_id": self.negocio_id,
            "proveedor_id": self.proveedor_id,
            "orden_id": self.orden_id,
            "remitente": self.remitente,
            "canal": self.canal,
            "contenido": self.contenido,
            "fecha": self.fecha.isoformat() if self.fecha else None,
        }
