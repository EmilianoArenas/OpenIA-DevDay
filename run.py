from app import create_app

app = create_app()
application = app  # Alias WSGI estándar para dominios de prueba (cPanel/Passenger/Gunicorn)

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
