from decimal import Decimal
from sqlalchemy import func

from app import db
from app.models.movimiento import Movimiento
from app.models.producto import Producto
from app.models.pago import Pago
from app.models.proveedor import OrdenCompra


def obtener_resumen(negocio_id):
    # INGRESOS
    ingresos = db.session.query(
        func.coalesce(func.sum(Movimiento.monto), 0)
    ).filter(
        Movimiento.negocio_id == negocio_id,
        Movimiento.tipo == "ingreso"
    ).scalar()

    # GASTOS
    gastos = db.session.query(
        func.coalesce(func.sum(Movimiento.monto), 0)
    ).filter(
        Movimiento.negocio_id == negocio_id,
        Movimiento.tipo == "gasto"
    ).scalar()

    ingresos_codi = db.session.query(
        func.coalesce(func.sum(Movimiento.monto), 0)
    ).filter(
        Movimiento.negocio_id == negocio_id,
        Movimiento.tipo == "ingreso",
        Movimiento.metodo_pago == "codi"
    ).scalar()

    ingresos = Decimal(str(ingresos))
    gastos = Decimal(str(gastos))
    ingresos_codi = Decimal(str(ingresos_codi))
    ganancias = ingresos - gastos

    productos = Producto.query.filter_by(
        negocio_id=negocio_id,
        activo=True
    ).all()

    productos_stock_bajo = sum(1 for p in productos if p.stock_bajo)
    valor_inventario = sum(
        Decimal(str(p.costo_compra)) * Decimal(p.stock_actual)
        for p in productos
    )

    pagos_pendientes = Pago.query.filter_by(
        negocio_id=negocio_id,
        estado="pendiente"
    ).count()

    ordenes_activas = OrdenCompra.query.filter(
        OrdenCompra.negocio_id == negocio_id,
        OrdenCompra.estado.in_(["borrador", "enviada", "confirmada", "pagada"])
    ).count()

    return {
        "ingresos": f"{ingresos:.2f}",
        "gastos": f"{gastos:.2f}",
        "ganancias": f"{ganancias:.2f}",
        "ingresos_codi": f"{ingresos_codi:.2f}",
        "total_productos": len(productos),
        "productos_stock_bajo": productos_stock_bajo,
        "valor_inventario": f"{valor_inventario:.2f}",
        "pagos_pendientes": pagos_pendientes,
        "ordenes_activas": ordenes_activas,
    }
