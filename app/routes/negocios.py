from flask import Blueprint, request, jsonify
from app import db
from app.models.negocio import Negocio

negocios_bp = Blueprint("negocios", __name__)


@negocios_bp.route("/api/negocios", methods=["POST"])
def crear_negocio():

    datos = request.get_json(silent=True) or {}

    nombre = datos.get("nombre", "").strip()
    descripcion = datos.get("descripcion", "").strip()

    if not nombre:
        return jsonify({
            "error": "El nombre del negocio es obligatorio"
        }), 400

    negocio = Negocio(
        nombre=nombre,
        descripcion=descripcion
    )

    db.session.add(negocio)
    db.session.commit()

    return jsonify({
        "mensaje": "Negocio creado correctamente",
        "negocio": {
            "id": negocio.id,
            "nombre": negocio.nombre,
            "descripcion": negocio.descripcion
        }
    }), 201


@negocios_bp.route("/api/negocios", methods=["GET"])
def listar_negocios():

    negocios = Negocio.query.all()

    return jsonify([
        {
            "id": negocio.id,
            "nombre": negocio.nombre,
            "descripcion": negocio.descripcion
        }
        for negocio in negocios
    ])
    
@negocios_bp.route("/api/negocios/<int:negocio_id>",methods=["GET"])
def obtener_negocio(negocio_id):
    negocio=db.session.get(Negocio,negocio_id)
    
    if not negocio:
        return jsonify({
            "error":"Negocio no encontrado"
        }),404
        
    return jsonify({
        "id":negocio_id,
        "nombre":negocio.nombre,
        "descripcion":negocio.descripcion
    }),200