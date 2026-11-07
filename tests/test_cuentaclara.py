import pytest
from app import create_app, db
from app.services.seed_service import asegurar_datos_demo


@pytest.fixture()
def client():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "PEY_MODE": "demo",
        "GEMINI_API_KEY": "",
    })
    with app.app_context():
        db.create_all()
        asegurar_datos_demo()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def test_dashboard_y_seed_inicial(client):
    resp_html = client.get("/")
    assert resp_html.status_code == 200
    assert b"CuentaClara" in resp_html.data

    negocios = client.get("/api/negocios").get_json()
    assert len(negocios) == 1
    nid = negocios[0]["id"]

    resumen = client.get(f"/api/negocios/{nid}/resumen").get_json()
    assert float(resumen["ingresos"]) > 0
    assert resumen["total_productos"] == 8
    assert resumen["productos_stock_bajo"] == 3


def test_inventario_venta_codi_y_webhook_pey(client):
    nid = client.get("/api/negocios").get_json()[0]["id"]

    # Crear nuevo producto con stock 4 y mínimo 3
    resp_prod = client.post(f"/api/negocios/{nid}/productos", json={
        "nombre": "Matcha Orgánico Ceremonial",
        "sku": "MAT-CER-100",
        "categoria": "Tés",
        "unidad": "lata",
        "costo_compra": "180.00",
        "precio_venta": "290.00",
        "stock_actual": 4,
        "stock_minimo": 3,
    })
    assert resp_prod.status_code == 201
    prod = resp_prod.get_json()["producto"]
    assert prod["stock_bajo"] is False

    # Generar cobro CoDi Push vinculado a 2 latas de Matcha (stock pasará de 4 -> 2 al liquidar)
    resp_pago = client.post(f"/api/negocios/{nid}/pagos", json={
        "tipo_cobro": "push",
        "celular_destino": "5512345678",
        "items": [{"producto_id": prod["id"], "cantidad": 2}],
    })
    assert resp_pago.status_code == 201
    pago = resp_pago.get_json()["pago"]
    assert pago["monto"] == "580.00"
    assert pago["tipo_cobro"] == "push"
    assert pago["estado"] == "pendiente"

    # Verificar imagen QR PNG
    resp_qr = client.get(f"/api/negocios/{nid}/pagos/{pago['id']}/qr")
    assert resp_qr.status_code == 200
    assert resp_qr.mimetype == "image/png"

    # Disparar Webhook de pey.mx (SPEI aprobado)
    resp_wh = client.post("/api/webhooks/pey", json={
        "eventType": "codi.payment.completed",
        "data": {
            "reference": pago["referencia"],
            "trackingCode": "SPEI-TEST-998877",
            "status": "APPROVED",
        },
    })
    assert resp_wh.status_code == 200
    wh_data = resp_wh.get_json()
    assert wh_data["pago"]["estado"] == "confirmado"
    assert wh_data["tracking_code"] == "SPEI-TEST-998877"
    assert len(wh_data["alertas_stock"]) == 1
    assert wh_data["alertas_stock"][0]["stock_actual"] == 2
    assert wh_data["alertas_stock"][0]["stock_bajo"] is True


def test_flujo_completo_proveedores_b2b_codi_y_recepcion_stock(client):
    nid = client.get("/api/negocios").get_json()[0]["id"]
    proveedores = client.get(f"/api/negocios/{nid}/proveedores").get_json()
    assert len(proveedores) >= 3
    prov = proveedores[0]

    productos = client.get(f"/api/negocios/{nid}/productos").get_json()
    prod = productos[0]
    stock_inicial = prod["stock_actual"]

    # Crear orden de compra por 6 unidades
    resp_oc = client.post(f"/api/negocios/{nid}/ordenes", json={
        "proveedor_id": prov["id"],
        "items": [{"producto_id": prod["id"], "cantidad": 6}],
        "notas": "Entrega urgente para hackathon",
    })
    assert resp_oc.status_code == 201
    orden = resp_oc.get_json()["orden"]
    assert orden["estado"] == "enviada"

    # Simular respuesta comercial del proveedor en el chat B2B
    resp_sim = client.post(f"/api/negocios/{nid}/proveedores/{prov['id']}/simular-respuesta")
    assert resp_sim.status_code == 200
    assert resp_sim.get_json()["mensaje"]["remitente"] == "proveedor"

    # Pagar orden vía CoDi B2B
    resp_pagar = client.post(f"/api/negocios/{nid}/ordenes/{orden['id']}/pagar-codi", json={
        "liquidar_ahora": True,
    })
    assert resp_pagar.status_code == 200
    assert resp_pagar.get_json()["orden"]["estado"] == "pagada"

    # Recibir mercancía y verificar incremento automático de inventario
    resp_recibir = client.post(f"/api/negocios/{nid}/ordenes/{orden['id']}/recibir")
    assert resp_recibir.status_code == 200
    assert resp_recibir.get_json()["orden"]["estado"] == "recibida"

    productos_post = client.get(f"/api/negocios/{nid}/productos").get_json()
    prod_actualizado = next(p for p in productos_post if p["id"] == prod["id"])
    assert prod_actualizado["stock_actual"] == stock_inicial + 6


def test_red_multiagente_chat_y_piloto_autonomo(client):
    nid = client.get("/api/negocios").get_json()[0]["id"]

    est = client.get("/api/asistente/estado").get_json()
    assert len(est["agentes"]) == 4

    # 1. Pedir un cobro CoDi desde lenguaje natural
    resp_chat = client.post(f"/api/negocios/{nid}/asistente/chat", json={
        "mensaje": "Genera un cobro CoDi Push de 275 pesos al 5599887766 por pedido especial",
    })
    assert resp_chat.status_code == 200
    chat_data = resp_chat.get_json()
    assert len(chat_data["trazas"]) >= 2
    assert any(a["tipo"] == "cobro_codi" for a in chat_data["acciones"])

    # 2. Ejecutar piloto autónomo (detecta stock bajo -> crea órdenes de compra -> prepara pagos CoDi)
    resp_auto = client.post(f"/api/negocios/{nid}/asistente/autonomo")
    assert resp_auto.status_code == 200
    auto_data = resp_auto.get_json()
    agentes_intervinientes = {t["agente"] for t in auto_data["trazas"]}
    assert "Orquestador Central" in agentes_intervinientes
    assert "Agente de Inventario" in agentes_intervinientes
    assert "Agente de Proveedores" in agentes_intervinientes
