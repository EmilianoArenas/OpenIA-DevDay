from flask import Flask
from flask_sqlalchemy import SQLAlchemy

# Inicializar SQLAlchemy
db = SQLAlchemy()


def create_app(test_config=None):
    # Crear aplicación Flask
    app = Flask(__name__, instance_relative_config=True)

    # Cargar configuración base
    app.config.from_object("config.Config")
    if test_config:
        app.config.update(test_config)

    # Conectar SQLAlchemy con Flask
    db.init_app(app)

    # Importar todos los modelos
    from app.models import (  # noqa: F401
        Negocio,
        Movimiento,
        Pago,
        Producto,
        Proveedor,
        OrdenCompra,
        MensajeProveedor,
    )

    # Importar y registrar blueprints
    from app.routes.dashboard import dashboard_bp
    from app.routes.negocios import negocios_bp
    from app.routes.movimientos import movimientos_bp
    from app.routes.pagos import pagos_bp
    from app.routes.inventario import inventario_bp
    from app.routes.proveedores import proveedores_bp
    from app.routes.asistente import asistente_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(negocios_bp)
    app.register_blueprint(movimientos_bp)
    app.register_blueprint(pagos_bp)
    app.register_blueprint(inventario_bp)
    app.register_blueprint(proveedores_bp)
    app.register_blueprint(asistente_bp)

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            from app.services.seed_service import asegurar_datos_demo
            asegurar_datos_demo()

    return app
