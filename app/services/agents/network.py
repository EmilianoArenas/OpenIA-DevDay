import re
from decimal import Decimal
from flask import current_app

from app import db
from app.models.negocio import Negocio
from app.models.producto import Producto
from app.models.proveedor import Proveedor, OrdenCompra, MensajeProveedor
from app.services.agents.tools import ContextoHerramientasAgentes


def _crear_cliente_gemini(api_key: str):
    """Crea el cliente oficial google-genai con timeout acotado para baja latencia."""
    from google import genai
    from google.genai import types
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=20000,
            retry_options=types.HttpRetryOptions(attempts=2),
        ),
    )


def _ejecutar_subagente_gemini(client, model_name: str, nombre_agente: str, system_prompt: str, herramientas: list, instruccion: str) -> str:
    """Ejecuta un sub-agente especializado con su propio system prompt y herramientas aisladas."""
    from google.genai import types

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=herramientas,
        temperature=0.2,
    )
    respuesta = client.models.generate_content(
        model=model_name,
        contents=instruccion,
        config=config,
    )
    return (respuesta.text or "").strip()


def _orquestar_con_gemini(api_key: str, model_name: str, negocio: Negocio, mensaje: str, historial: list, ctx: ContextoHerramientasAgentes) -> str:
    """
    Red Multi-Agente real impulsada por Google Gemini API (`google-genai`).
    El Agente Orquestador delega tareas a 3 sub-agentes especializados con herramientas propias:
      1. Agente de Inventario
      2. Agente CoDi y Finanzas (pey.mx)
      3. Agente de Proveedores B2B
    """
    from google.genai import types

    client = _crear_cliente_gemini(api_key)

    ctx.registrar_traza(
        agente="Orquestador Central",
        icono="🧠",
        accion="analizar_intencion",
        detalle=f"Evaluando solicitud del vendedor con {model_name} y coordinando red de agentes.",
    )

    # Definición de funciones de delegación hacia cada sub-agente especializado
    def delegar_agente_inventario(instruccion_especifica: str) -> str:
        """Delega consultas de catálogo, detección de stock crítico, creación de productos o ajustes de existencias al Agente de Inventario."""
        ctx.registrar_traza(
            agente="Orquestador Central",
            icono="🧠",
            accion="delegar → Agente de Inventario",
            detalle=instruccion_especifica[:120],
        )
        prompt_inv = (
            f"Eres el Agente de Inventario de '{negocio.nombre}'. "
            "Usa tus herramientas para consultar stock, identificar productos críticos (stock_actual <= stock_minimo), "
            "crear productos o ajustar existencias. Devuelve datos exactos con IDs, SKUs, costos y proveedores."
        )
        return _ejecutar_subagente_gemini(
            client=client,
            model_name=model_name,
            nombre_agente="Agente de Inventario",
            system_prompt=prompt_inv,
            herramientas=[
                ctx.consultar_inventario,
                ctx.ajustar_stock,
                ctx.crear_producto_catalogo,
            ],
            instruccion=instruccion_especifica,
        )

    def delegar_agente_codi_finanzas(instruccion_especifica: str) -> str:
        """Delega resúmenes de ingresos/gastos, generación de cobros CoDi (QR o Push vía API gratuita de pey) y liquidación de pagos al Agente CoDi y Finanzas."""
        ctx.registrar_traza(
            agente="Orquestador Central",
            icono="🧠",
            accion="delegar → Agente CoDi y Finanzas",
            detalle=instruccion_especifica[:120],
        )
        prompt_codi = (
            f"Eres el Agente CoDi y Finanzas de '{negocio.nombre}'. "
            "Gestionas cobros digitales sin comisión mediante CoDi y la API gratuita de pey (QR y Push a celular), "
            "además del flujo de caja del negocio. Ejecuta las herramientas necesarias y reporta referencias, montos y resultados."
        )
        return _ejecutar_subagente_gemini(
            client=client,
            model_name=model_name,
            nombre_agente="Agente CoDi y Finanzas",
            system_prompt=prompt_codi,
            herramientas=[
                ctx.consultar_estado_financiero,
                ctx.crear_solicitud_cobro_codi,
                ctx.liquidar_pago_pendiente,
            ],
            instruccion=instruccion_especifica,
        )

    def delegar_agente_proveedores(instruccion_especifica: str) -> str:
        """Delega comunicación con proveedores, creación de órdenes de reabastecimiento y pagos B2B por CoDi al Agente de Proveedores."""
        ctx.registrar_traza(
            agente="Orquestador Central",
            icono="🧠",
            accion="delegar → Agente de Proveedores",
            detalle=instruccion_especifica[:120],
        )
        prompt_prov = (
            f"Eres el Agente de Proveedores B2B de '{negocio.nombre}'. "
            "Te encargas de consultar proveedores, redactar mensajes comerciales, levantar órdenes de compra "
            "para reabastecer stock y preparar o liquidar pagos CoDi hacia proveedores. Devuelve folios, montos y estatus."
        )
        return _ejecutar_subagente_gemini(
            client=client,
            model_name=model_name,
            nombre_agente="Agente de Proveedores",
            system_prompt=prompt_prov,
            herramientas=[
                ctx.consultar_proveedores_y_ordenes,
                ctx.crear_orden_compra_proveedor,
                ctx.enviar_mensaje_proveedor,
                ctx.pagar_orden_proveedor_codi,
            ],
            instruccion=instruccion_especifica,
        )

    contexto_historial = ""
    if historial:
        ultimos = historial[-6:]
        lineas = [f"{m.get('rol', 'usuario').upper()}: {m.get('contenido', '')}" for m in ultimos]
        contexto_historial = "\nHistorial reciente:\n" + "\n".join(lineas) + "\n"

    system_orquestador = (
        f"Eres el Orquestador Central de la Red de Agentes de CuentaClara para el negocio '{negocio.nombre}' ({negocio.giro}). "
        "Coordinas tres agentes especializados mediante herramientas:\n"
        "- `delegar_agente_inventario`: catálogo, stock bajo, alta/ajuste de productos.\n"
        "- `delegar_agente_codi_finanzas`: cobros CoDi (QR o Push vía API gratuita de pey), conciliación SPEI y resumen financiero.\n"
        "- `delegar_agente_proveedores`: contacto B2B con proveedores, órdenes de compra y pagos CoDi a proveedores.\n\n"
        "Reglas:\n"
        "1. Si una petición involucra varias áreas (ej. revisar faltantes y pedirlos al proveedor, o vender un producto con CoDi), "
        "invoca secuencialmente a los agentes correspondientes.\n"
        "2. Responde siempre en español claro, conciso y accionable con formato Markdown ligero (listas y negritas), "
        "indicando folios, referencias CoDi y montos en MXN."
    )

    respuesta = client.models.generate_content(
        model=model_name,
        contents=f"{contexto_historial}\nSolicitud actual del vendedor: {mensaje}",
        config=types.GenerateContentConfig(
            system_instruction=system_orquestador,
            tools=[
                delegar_agente_inventario,
                delegar_agente_codi_finanzas,
                delegar_agente_proveedores,
            ],
            temperature=0.25,
        ),
    )
    return (respuesta.text or "Operación completada por la red de agentes.").strip()


def _orquestar_local_respaldo(negocio: Negocio, mensaje: str, ctx: ContextoHerramientasAgentes) -> str:
    """
    Motor multi-agente determinista local (sin requerir conexión externa) que ejecuta
    las mismas herramientas reales sobre inventario, CoDi (pey) y proveedores.
    """
    texto = mensaje.lower().strip()
    ctx.registrar_traza(
        agente="Orquestador Central",
        icono="🧠",
        accion="enrutamiento_multiagente",
        detalle="Coordinando agentes especializados sobre inventario, CoDi (pey) y proveedores.",
    )

    partes_respuesta = []

    # 1. Intención: generar cobro CoDi desde lenguaje natural (ej. "cobra 250 por café" o "cobro push al 5512345678 de 180")
    match_cobro = re.search(r"(?:cobra|cobrar|cobro|genera.*qr|solicitud.*pago).*?\$?\s*(\d+(?:\.\d{1,2})?)", texto)
    if match_cobro:
        monto = float(match_cobro.group(1))
        match_cel = re.search(r"\b(\d{10})\b", texto)
        tipo_cobro = "push" if ("push" in texto or match_cel) else "qr"
        celular = match_cel.group(1) if match_cel else ""
        concepto = mensaje.strip()[:120]
        res_cobro = ctx.crear_solicitud_cobro_codi(
            monto=monto,
            concepto=concepto,
            tipo_cobro=tipo_cobro,
            celular_cliente=celular,
        )
        if "pago" in res_cobro:
            p = res_cobro["pago"]
            partes_respuesta.append(
                f"### 💳 Cobro CoDi generado (`{p['referencia']}`)\n"
                f"- **Modalidad:** CoDi {p['tipo_cobro'].upper()} (vía adaptador `pey`)\n"
                f"- **Monto:** ${p['monto']} MXN (0% comisión)\n"
                f"- **Concepto:** {p['concepto']}\n"
                + (f"- **Celular destino:** `{p['celular_destino']}`\n" if p.get("celular_destino") else "")
                + "- Puedes ver el código QR o simular el Webhook SPEI directamente aquí abajo o en la pestaña **Pagos CoDi**."
            )
        else:
            partes_respuesta.append(f"⚠️ No se pudo generar el cobro CoDi: {res_cobro.get('error')}")

    # 2. Intención: auditar stock / reabastecer con proveedores
    pide_reabastecer = any(k in texto for k in ["reabastece", "pedir", "pide", "orden", "faltante", "autonom", "solicita a proveedor"])
    pide_inventario = any(k in texto for k in ["inventario", "stock", "producto", "agotad", "bajo", "falta"]) or pide_reabastecer

    if pide_inventario:
        inv = ctx.consultar_inventario(solo_stock_bajo=False)
        bajos = [p for p in inv["productos"] if p["stock_bajo"]]
        partes_respuesta.append(
            f"### 📦 Diagnóstico del Agente de Inventario\n"
            f"- **Productos activos:** {inv['total']}\n"
            f"- **Productos en alerta de stock:** {len(bajos)}"
        )
        if bajos:
            lineas_bajos = [
                f"  - **{p['nombre']}** (`{p['sku']}`): quedan **{p['stock_actual']}** {p['unidad']}(s) (mínimo {p['stock_minimo']}) · Proveedor: *{p['proveedor_nombre'] or 'Sin asignar'}*"
                for p in bajos
            ]
            partes_respuesta.append("\n".join(lineas_bajos))

        if pide_reabastecer and bajos:
            ordenes_creadas = []
            for p in bajos:
                if p["proveedor_id"]:
                    faltante = max(p["stock_minimo"] * 2 - p["stock_actual"], p["stock_minimo"])
                    res_oc = ctx.crear_orden_compra_proveedor(
                        proveedor_id=p["proveedor_id"],
                        producto_id=p["id"],
                        cantidad=faltante,
                        notas="Orden automática generada por Red de Agentes CuentaClara",
                    )
                    if "orden" in res_oc:
                        ordenes_creadas.append(res_oc["orden"])
            if ordenes_creadas:
                resumen_oc = "\n".join(
                    f"  - **{o['folio']}** → *{o['proveedor_nombre']}* por **${o['total']} MXN** (mensaje B2B enviado)"
                    for o in ordenes_creadas
                )
                partes_respuesta.append(
                    f"### 🤝 Acción del Agente de Proveedores\n"
                    f"Se generaron y enviaron **{len(ordenes_creadas)} órdenes de compra** listas para liquidarse con CoDi:\n{resumen_oc}"
                )

    # 3. Intención: proveedores / mensajes / pagos B2B
    elif any(k in texto for k in ["proveedor", "compra", "pedido", "b2b"]):
        datos_prov = ctx.consultar_proveedores_y_ordenes()
        provs = datos_prov["proveedores"]
        ordenes = datos_prov["ordenes"]
        lista_p = "\n".join(
            f"  - **{p['nombre']}** ({p['categoria']}) · CoDi Push: `{p['telefono_codi']}` · Entrega: {p['tiempo_entrega_horas']}h"
            for p in provs
        )
        partes_respuesta.append(
            f"### 🤝 Estado de Proveedores y Órdenes B2B\n"
            f"Tienes **{len(provs)} proveedores** vinculados a CoDi y **{len(ordenes)} órdenes** registradas:\n{lista_p}"
        )

    # 4. Intención: finanzas / resumen general (o fallback ejecutivo completo)
    if any(k in texto for k in ["finanza", "resumen", "caja", "ganancia", "ingreso", "gasto", "estado", "hola", "ayuda"]) or not partes_respuesta:
        fin = ctx.consultar_estado_financiero()
        r = fin["resumen"]
        partes_respuesta.append(
            f"### 📊 Resumen Ejecutivo (`{negocio.nombre}`)\n"
            f"- **Ingresos totales:** ${r['ingresos']} MXN *(de los cuales ${r['ingresos_codi']} MXN entraron por CoDi sin comisión)*\n"
            f"- **Gastos operativos / proveedores:** ${r['gastos']} MXN\n"
            f"- **Ganancia neta:** **${r['ganancias']} MXN**\n"
            f"- **Alertas activas:** {r['productos_stock_bajo']} producto(s) con stock bajo · "
            f"{r['pagos_pendientes']} cobro(s) CoDi pendiente(s) · {r['ordenes_activas']} orden(es) a proveedores en curso.\n\n"
            f"💡 *Puedes pedirme por ejemplo:*\n"
            f"- `Revisa el inventario bajo y genera las órdenes con los proveedores`\n"
            f"- `Genera un cobro CoDi QR de 185 pesos por Café Molido`\n"
            f"- `Envía un cobro CoDi Push de 340 al 5512345678 por Café Oaxaca`"
        )

    return "\n\n".join(partes_respuesta)


def ejecutar_red_agentes(negocio_id: int, mensaje: str, historial: list = None) -> dict:
    """Punto de entrada principal para conversar con la Red de Agentes CuentaClara."""
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return {"error": "Negocio no encontrado."}

    ctx = ContextoHerramientasAgentes(negocio_id=negocio_id)
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    motor_usado = "local_multiagent"
    if api_key:
        try:
            respuesta_texto = _orquestar_con_gemini(
                api_key=api_key,
                model_name=model_name,
                negocio=negocio,
                mensaje=mensaje,
                historial=historial or [],
                ctx=ctx,
            )
            motor_usado = f"gemini ({model_name})"
        except Exception as exc:
            ctx.registrar_traza(
                agente="Orquestador Central",
                icono="⚡",
                accion="respaldo_activo",
                detalle=f"Fallback determinista activado ({type(exc).__name__}).",
            )
            respuesta_texto = _orquestar_local_respaldo(negocio, mensaje, ctx)
    else:
        respuesta_texto = _orquestar_local_respaldo(negocio, mensaje, ctx)

    return {
        "respuesta": respuesta_texto,
        "motor": motor_usado,
        "gemini_activo": bool(api_key),
        "trazas": ctx.trazas,
        "acciones": ctx.acciones_destacadas,
    }


def ejecutar_rutina_autonoma(negocio_id: int) -> dict:
    """
    Flujo autónomo de 1 clic para demostración en Hackathon:
    1) Agente de Inventario detecta todos los insumos en stock crítico.
    2) Agente de Proveedores levanta órdenes de compra agrupadas o por producto y contacta al proveedor.
    3) Agente CoDi y Finanzas evalúa liquidez en caja y prepara las solicitudes CoDi B2B sin comisión.
    """
    negocio = db.session.get(Negocio, negocio_id)
    if not negocio:
        return {"error": "Negocio no encontrado."}

    ctx = ContextoHerramientasAgentes(negocio_id=negocio_id)
    ctx.registrar_traza(
        agente="Orquestador Central",
        icono="🧠",
        accion="iniciar_piloto_automatico",
        detalle="Ejecutando auditoría integral Inventario → Proveedores → CoDi (pey).",
    )

    inv = ctx.consultar_inventario(solo_stock_bajo=True)
    fin = ctx.consultar_estado_financiero()
    criticos = inv["productos"]

    if not criticos:
        return {
            "respuesta": (
                "### ✅ Auditoría completada por la Red de Agentes\n"
                "Todo tu inventario se encuentra por encima del stock mínimo y tu balance neto es de "
                f"**${fin['resumen']['ganancias']} MXN**. No fue necesario emitir nuevas órdenes de compra."
            ),
            "motor": "piloto_autonomo",
            "trazas": ctx.trazas,
            "acciones": ctx.acciones_destacadas,
        }

    ordenes_nuevas = []
    pagos_preparados = []

    # Evitar duplicar órdenes abiertas para el mismo producto en estado enviada/confirmada
    ordenes_abiertas = OrdenCompra.query.filter(
        OrdenCompra.negocio_id == negocio_id,
        OrdenCompra.estado.in_(["borrador", "enviada", "confirmada"])
    ).all()
    productos_ya_pedidos = set()
    for oc in ordenes_abiertas:
        for it in oc.obtener_items():
            if it.get("producto_id"):
                productos_ya_pedidos.add(int(it["producto_id"]))

    for prod in criticos:
        if prod["id"] in productos_ya_pedidos or not prod["proveedor_id"]:
            continue
        cantidad_sugerida = max(prod["stock_minimo"] * 2 - prod["stock_actual"], prod["stock_minimo"])
        res_oc = ctx.crear_orden_compra_proveedor(
            proveedor_id=prod["proveedor_id"],
            producto_id=prod["id"],
            cantidad=cantidad_sugerida,
            notas="Piloto automático CuentaClara: reposición preventiva de stock crítico",
        )
        if "orden" in res_oc:
            orden_creada = res_oc["orden"]
            ordenes_nuevas.append(orden_creada)
            res_pago = ctx.pagar_orden_proveedor_codi(orden_id=orden_creada["id"], liquidar_ahora=False)
            if "pago" in res_pago:
                pagos_preparados.append(res_pago["pago"])

    if not ordenes_nuevas:
        resumen_txt = (
            f"### 📦 Revisión Autónoma Completada\n"
            f"Se detectaron **{len(criticos)} producto(s)** con stock bajo, pero ya cuentan con órdenes de compra activas "
            f"en espera de liquidación o entrega en la pestaña **Proveedores**."
        )
    else:
        total_ordenes = sum(Decimal(o["total"]) for o in ordenes_nuevas)
        detalle_lineas = "\n".join(
            f"- **{o['folio']}** con *{o['proveedor_nombre']}* → **${o['total']} MXN** (CoDi Push listo al `{o['telefono_codi']}`)"
            for o in ordenes_nuevas
        )
        resumen_txt = (
            f"### 🚀 Piloto Automático Ejecutado con Éxito\n"
            f"1. **📦 Agente de Inventario:** detectó **{len(criticos)} producto(s)** en nivel crítico.\n"
            f"2. **🤝 Agente de Proveedores:** redactó mensajes B2B y emitió **{len(ordenes_nuevas)} orden(es) de compra** por **${total_ordenes:.2f} MXN**.\n"
            f"3. **💳 Agente CoDi (`pey`):** dejó listas **{len(pagos_preparados)} transferencia(s) CoDi B2B** sin comisión (caja actual: **${fin['resumen']['ganancias']} MXN**).\n\n"
            f"{detalle_lineas}"
        )

    return {
        "respuesta": resumen_txt,
        "motor": "piloto_autonomo",
        "trazas": ctx.trazas,
        "acciones": ctx.acciones_destacadas,
    }


def simular_respuesta_proveedor(negocio_id: int, proveedor_id: int) -> dict:
    """
    Simula la respuesta comercial de un proveedor en el chat B2B (usando Gemini si hay API Key
    o una respuesta contextual inteligente), confirmando órdenes enviadas.
    """
    proveedor = Proveedor.query.filter_by(id=proveedor_id, negocio_id=negocio_id).first()
    if not proveedor:
        return {"error": "Proveedor no encontrado."}

    ultima_orden = OrdenCompra.query.filter_by(
        negocio_id=negocio_id,
        proveedor_id=proveedor_id,
    ).order_by(OrdenCompra.fecha_creacion.desc()).first()

    ultimos_mensajes = MensajeProveedor.query.filter_by(
        negocio_id=negocio_id,
        proveedor_id=proveedor_id,
    ).order_by(MensajeProveedor.fecha.desc()).limit(5).all()
    ultimos_mensajes.reverse()

    orden_actualizada = False
    if ultima_orden and ultima_orden.estado == "enviada":
        ultima_orden.estado = "confirmada"
        orden_actualizada = True

    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    texto_respuesta = ""
    if api_key:
        try:
            client = _crear_cliente_gemini(api_key)
            historial_txt = "\n".join(f"{m.remitente}: {m.contenido}" for m in ultimos_mensajes)
            info_orden = (
                f"Orden reciente: {ultima_orden.folio} por ${ultima_orden.total:.2f} MXN ({ultima_orden.estado})."
                if ultima_orden else "Sin orden activa."
            )
            prompt = (
                f"Actúa como {proveedor.contacto_nombre or proveedor.nombre}, representante del proveedor '{proveedor.nombre}' "
                f"(categoría {proveedor.categoria}, entrega en {proveedor.tiempo_entrega_horas}h, celular CoDi {proveedor.telefono_codi}). "
                f"{info_orden}\nConversación reciente:\n{historial_txt}\n\n"
                "Responde en máximo 3 oraciones de forma cordial y realista en México, confirmando existencia, tiempo de entrega "
                "y recordando que pueden liquidar sin comisión vía CoDi."
            )
            resp = client.models.generate_content(model=model_name, contents=prompt)
            texto_respuesta = (resp.text or "").strip()
        except Exception:
            texto_respuesta = ""

    if not texto_respuesta:
        if ultima_orden and ultima_orden.estado in ("confirmada", "enviada"):
            texto_respuesta = (
                f"¡Hola! Habla {proveedor.contacto_nombre or proveedor.nombre} de {proveedor.nombre}. "
                f"Confirmamos existencia completa para tu orden {ultima_orden.folio} (${ultima_orden.total:.2f} MXN) "
                f"con entrega estimada en {proveedor.tiempo_entrega_horas}h. En cuanto confirmes el pago CoDi al {proveedor.telefono_codi} "
                f"despachamos tu pedido."
            )
        elif ultima_orden and ultima_orden.estado == "pagada":
            texto_respuesta = (
                f"¡Pago CoDi recibido y conciliado para la orden {ultima_orden.folio}! "
                f"Tu mercancía ya salió a ruta; márcala como recibida cuando llegue a tu mostrador."
            )
        else:
            texto_respuesta = (
                f"¡Qué gusto saludarte! Aquí {proveedor.contacto_nombre or proveedor.nombre} de {proveedor.nombre}. "
                f"Tenemos inventario fresco disponible y entrega en {proveedor.tiempo_entrega_horas}h pagando directo con CoDi al {proveedor.telefono_codi}."
            )

    nuevo_msg = MensajeProveedor(
        negocio_id=negocio_id,
        proveedor_id=proveedor_id,
        orden_id=ultima_orden.id if ultima_orden else None,
        remitente="proveedor",
        canal="portal_b2b",
        contenido=texto_respuesta,
    )
    db.session.add(nuevo_msg)
    db.session.commit()

    return {
        "mensaje": nuevo_msg.to_dict(),
        "orden_actualizada": ultima_orden.to_dict() if orden_actualizada and ultima_orden else None,
    }
