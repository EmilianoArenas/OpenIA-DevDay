# CuentaClara — Hackathon Edition

Plataforma web para vendedores y PyMEs en México que unifica:
1. **Gestión de Inventario y Punto de Venta** (control de existencias, alertas de stock crítico y márgenes).
2. **Cobros y Pagos CoDi sin comisiones** mediante adaptador híbrido para la **API gratuita de `pey.mx`** (códigos QR dinámicos, notificaciones Push a celular y conciliación en tiempo real vía Webhook `POST /api/webhooks/pey`).
3. **Portal y Comunicación B2B con Proveedores** (directorio con CoDi, chat directo, órdenes de compra, liquidación CoDi y recepción de mercancía sumando stock automáticamente).
4. **Red Multi-Agente con Google Gemini API (`google-genai`)** compuesta por **Orquestador Central**, **Agente de Inventario**, **Agente CoDi & Finanzas** y **Agente de Proveedores**, con trazabilidad en vivo y motor local de respaldo.

---

## Instalación rápida

```powershell
# 1. Crear y activar entorno virtual
python -m venv .venv
.\.venv\Scripts\activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. (Opcional) Configurar llaves de Gemini y pey.mx
copy .env.example .env

# 4. Iniciar la aplicación
python run.py
```

Abre en tu navegador: **http://127.0.0.1:5000**

## Ejecutar pruebas automatizadas

```powershell
pytest -v
```
