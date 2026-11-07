from datetime import datetime, timezone
from decimal import Decimal
from app import db


class Producto(db.Model):
    __tablename__ = "productos"

    id = db.Column(db.Integer, primary_key=True)

    negocio_id = db.Column(
        db.Integer,
        db.ForeignKey("negocios.id"),
        nullable=False
    )

    proveedor_id = db.Column(
        db.Integer,
        db.ForeignKey("proveedores.id"),
        nullable=True
    )

    sku = db.Column(db.String(40), nullable=False)
    nombre = db.Column(db.String(120), nullable=False)
    categoria = db.Column(db.String(60), default="General", nullable=False)
    unidad = db.Column(db.String(30), default="pieza", nullable=False)

    precio_venta = db.Column(db.Numeric(12, 2), nullable=False)
    costo_compra = db.Column(db.Numeric(12, 2), nullable=False)

    stock_actual = db.Column(db.Integer, default=0, nullable=False)
    stock_minimo = db.Column(db.Integer, default=5, nullable=False)

    activo = db.Column(db.Boolean, default=True, nullable=False)

    fecha_actualizacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    negocio = db.relationship("Negocio", back_populates="productos")
    proveedor = db.relationship("Proveedor", back_populates="productos")

    __table_args__ = (
        db.CheckConstraint(
            "precio_venta >= 0",
            name="check_producto_precio_venta"
        ),
        db.CheckConstraint(
            "costo_compra >= 0",
            name="check_producto_costo_compra"
        ),
        db.CheckConstraint(
            "stock_actual >= 0",
            name="check_producto_stock_no_negativo"
        ),
    )

    @property
    def stock_bajo(self) -> bool:
        return self.stock_actual <= self.stock_minimo

    def to_dict(self):
        precio = Decimal(str(self.precio_venta or 0))
        costo = Decimal(str(self.costo_compra or 0))
        margen = precio - costo
        return {
            "id": self.id,
            "negocio_id": self.negocio_id,
            "proveedor_id": self.proveedor_id,
            "proveedor_nombre": self.proveedor.nombre if self.proveedor else None,
            "sku": self.sku,
            "nombre": self.nombre,
            "categoria": self.categoria,
            "unidad": self.unidad,
            "precio_venta": f"{precio:.2f}",
            "costo_compra": f"{costo:.2f}",
            "margen_unitario": f"{margen:.2f}",
            "stock_actual": self.stock_actual,
            "stock_minimo": self.stock_minimo,
            "stock_bajo": self.stock_bajo,
            "activo": self.activo,
            "fecha_actualizacion": (
                self.fecha_actualizacion.isoformat()
                if self.fecha_actualizacion else None
            ),
        }
