# 🐝 Dividend Swarm Matrix

**Dividend Swarm Matrix** es un monitor de cartera de alta fidelidad basado en el concepto de "enjambre inteligente". Diseñado específicamente para inversores de dividendos, el sistema combina una interfaz visual de alto rendimiento (Pygame) con un Bot de Telegram interactivo y un motor de inteligencia que evalúa la salud financiera de cada empresa en tiempo real.

![Dashboard Preview](snapshot.png)

## 🚀 Características Principales

### 🔴 Matrix Dashboard (Raspberry Pi & PC)
- **Visualización en Cuadrícula**: Representación compacta de todos tus activos con códigos de colores dinámicos.
- **Sticky Selection**: Toca cualquier activo para fijar su información detallada en el panel de inspección.
- **Botón TELEGRAM**: Botón integrado en el HUD para enviar informes detallados bajo demanda sin saturar el bot.
- **Health Score (0-10)**: Puntuación unificada basada en Payout, FCF, crecimiento e **inflación (3%)**.
- **Normalización de Divisa**: Soporte automático para activos en **EUR, USD y CAD** con conversión en tiempo real.
- **Valuación Dinámica**: Indicadores dinámicos de **Fair Value** (basados en 5y Yield histórico).
- **Alertas Tempranas**: Iconos para FCF negativo (⚠️), sentimiento bajista (⚡) y activos bajo inflación (📉).

### 🤖 Smart Telegram Bot
- **Asistente de Rebalanceo (`/rebalanceo`)**: Genera sugerencias de compra (Buy the Dip) y venta (Profit Taking) basadas en calidad y valoración.
- **🕊️ Contador de Libertad (`/libertad`)**: Calcula cuántos días al año cubren tus dividendos tus gastos totales (incluyendo hipoteca).
- **Comandos Avanzados**:
    - `/status`: Resumen rápido con YoC Real y veredicto de concentración.
    - `/audit <ticker>`: Telemetría completa incluyendo **Yield on Cost (YoC)** individual.
    - `/news <ticker>`: Análisis de sentimiento NLP y titulares actuales.
    - `/hipoteca`: Análisis de arbitraje financiero vs coste de deuda.
- **Informe Semanal Estratégico**: Resumen proactivo enviado los domingos con estrategia de rebalanceo y tendencias.

### 🧠 Motor de Inteligencia (SwarmEngine)
- **Regla del 10%**: Alerta automática si un solo activo aporta más del 10% del flujo de caja.
- **Auditoría de Liquidez**: Verificación real de cobertura de dividendos mediante Free Cash Flow.
- **Fair Value Algorithm**: Calcula el valor intrínseco comparando el yield actual con su media de 5 años.

## 🛠️ Instalación y Despliegue

### Requisitos Previos
- Python 3.10+
- (Opcional) Raspberry Pi con pantalla táctil/LCD para modo monitor.

### Configuración del Bot de Telegram

Para que el bot funcione, necesitas un Token de API y tu ID de usuario:

1.  **Crear el Bot**:
    *   Busca a **@BotFather** en Telegram.
    *   Envía el comando `/newbot`.
    *   Sigue las instrucciones (nombre y @usuario del bot).
    *   BotFather te entregará un **API Token**. Copia este valor en `config.py` dentro de la variable `TOKEN`.

2.  **Obtener tu ID de Usuario**:
    *   Busca a **@userinfobot** o **@IDBot** en Telegram.
    *   Envía cualquier mensaje y te responderá con tu **User ID** (un número largo).
    *   Copia este número en `config.py` dentro de la variable `AUTHORIZED_USER_ID`.

### Configuración Rápida (Windows)
1. Edita `config.py` con tu `TOKEN`, `AUTHORIZED_USER_ID` y datos de hipoteca.
2. Haz doble clic en `run_pc.bat`. El script instalará las dependencias automáticamente.

### Despliegue en Raspberry Pi
El sistema está 100% optimizado para Pi, gestionando eficientemente el uso de CPU y memoria.
1. Sube la carpeta del proyecto a tu Pi.
2. Ejecuta el despegue automatizado:
   ```bash
   bash deploy_to_pi.sh
   ```
3. Configura el servicio para arranque automático:
   ```bash
   sudo cp dividendos.service /etc/systemd/system/
   sudo systemctl enable --now dividendos.service
   ```

## 📂 Estructura del Proyecto
- `main.py`: Orquestador principal (Bot, Market Data y UI).
- `swarm.py`: El "cerebro" que calcula scores e inteligencia de rebalanceo.
- `dashboard_view.py`: Motor gráfico de alto rendimiento en Pygame.
- `telegram_bot.py`: Interfaz de mando, asesoría y notificaciones.
- `portfolio_engine.py`: Gestión de DB SQLite, multidivisa y procesos CSV.
- `sanitize.py`: Script de anonimización para seguridad y privacidad.

## 🔒 Privacidad y Exportación
Si deseas compartir tu código o subirlo a un repositorio público, ejecuta primero el script de sanitización:
```bash
python sanitize.py
```
Este script:
1. Eliminará tu `TOKEN` y `USER_ID` de `config.py`.
2. Borrará la base de datos local `portfolio.db` (tus tickers y precios).
3. Eliminará capturas de pantalla (`snapshot.png`) y logs.

---
*Desarrollado con ❤️ para maximizar el interés compuesto y la tranquilidad del inversor.*
