from decimal import Decimal
from sqlalchemy import func

from app import db
from app.models.movimiento import Movimiento


def obtener_resumen(negocio_id):
    #INGRESO
    ingresos = db.session.query(
        func.coalesce(func.sum(Movimiento.monto), 0)
    ).filter(# where
        Movimiento.negocio_id == negocio_id,
        Movimiento.tipo == "ingreso"
    ).scalar()
    #Gasto
    gastos = db.session.query(
        func.coalesce(func.sum(Movimiento.monto), 0)
    ).filter(
        Movimiento.negocio_id == negocio_id,
        Movimiento.tipo == "gasto"
    ).scalar()
    
    ingresos = Decimal(str(ingresos))
    gastos = Decimal(str(gastos))

    ganancias = ingresos - gastos

    return {
        "ingresos": f"{ingresos:.2f}",
        "gastos": f"{gastos:.2f}",
        "ganancias": f"{ganancias:.2f}"
    }