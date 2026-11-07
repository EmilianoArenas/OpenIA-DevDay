from flask import Flask
from flask_sqlalchemy import SQLAlchemy

# Inicializar SQLAlchemy
db = SQLAlchemy()


def create_app():

    # Crear aplicación Flask
    app = Flask(__name__, instance_relative_config=True)

    # Cargar configuración
    app.config.from_object("config.Config")

    # Conectar SQLAlchemy con Flask
    db.init_app(app)

    # Importar modelos 
    from app.models import Negocio, Movimiento,Pago

    # Importar rutas
    from app.routes.dashboard import dashboard_bp
    from app.routes.negocios import negocios_bp
    from app.routes.movimientos import movimientos_bp
    from app.routes.pagos import pagos_bp

    # Registrar rutas
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(negocios_bp)
    app.register_blueprint(movimientos_bp)
    app.register_blueprint(pagos_bp)

    return app