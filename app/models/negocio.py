from datetime import datetime,timezone
from app import db

class Negocio(db.Model):
    __tablename__="negocios"
    
    id=db.Column(db.Integer,primary_key=True)
    
    nombre = db.Column(
        db.String(100),
        nullable=False
    )
    
    descripcion=db.Column(
        db.String(255),
        nullable=True
    )
    
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    movimientos=db.relationship(
        "Movimiento",
        back_populates="negocio",
        cascade="all, delete-orphan"
    )