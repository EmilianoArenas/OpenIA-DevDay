from flask import Blueprint, render_template

# Crear Blueprint del dashboard
dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def inicio():

    return render_template("index.html")