import os
import logging
import asyncio
import threading
import pytz
import psutil
import datetime as dt
from datetime import datetime
from telegram import Update, Bot
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters, CallbackQueryHandler
import csv
import i18n
from portfolio_engine import (
    get_portfolio_summary, process_csv, add_expense, get_all_expenses, 
    remove_expense, get_fx_rates, get_setting, update_setting
)
from swarm import SwarmEngine
import config

# Configuración de Logging
log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
logging.basicConfig(
    level=logging.INFO,
    format=log_format,
    handlers=[
        logging.FileHandler("bot_debug.log"),
        logging.StreamHandler()
    ]
)

# TOKEN DE PRUEBA (Debe ser reemplazado por el usuario o usar var de entorno)
# TOKEN Y SEGURIDAD (Desde config.py)
TOKEN = config.TOKEN
AUTHORIZED_USER_ID = config.AUTHORIZED_USER_ID
DB_PATH = config.DB_PATH
LAST_CHAT_ID = None
request_screenshot_flag = False
on_projection_request = None
SYSTEM_SYNCING = False  # Para indicador visual en Dashboard
recession_mode = False # <-- Nueva Capa de Robustez
csv_lock = threading.Lock()

# Decorador de Autenticación
def auth_required(func):
    """Decorador para verificar si el usuario está autorizado."""
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        if user_id != AUTHORIZED_USER_ID:
            await update.effective_message.reply_text("⛔ Acceso denegado. Este bot es privado.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapper

def get_user_lang(update: Update):
    """Obtiene el idioma preferido del usuario."""
    return get_setting('language', 'en')

@auth_required
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra el menú principal."""
    lang = get_user_lang(update)
    msg = (
        f"{i18n.get_text('start_welcome', lang)}\n\n"
        f"{i18n.get_text('cmd_status', lang)}\n"
        f"{i18n.get_text('cmd_hunger', lang)}\n"
        f"{i18n.get_text('cmd_alerts', lang)}\n"
        f"{i18n.get_text('cmd_snowball', lang)}\n"
        f"{i18n.get_text('cmd_project', lang)}\n"
        f"{i18n.get_text('cmd_recession', lang)}\n"
        f"{i18n.get_text('cmd_charts', lang)}\n"
        f"{i18n.get_text('cmd_calendar', lang)}\n"
        f"{i18n.get_text('cmd_glossary', lang)}\n"
        f"{i18n.get_text('cmd_rebalance', lang)}\n"
        f"{i18n.get_text('cmd_freedom', lang)}\n"
        f"{i18n.get_text('cmd_language', lang)}\n\n"
        "📸 `/foto` - REAL Dashboard Snapshot.\n"
        "💾 `/backup` - Database backup.\n"
    )
    await update.message.reply_text(msg, parse_mode='Markdown')

@auth_required
async def set_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra botones para elegir idioma."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard = [
        [
            InlineKeyboardButton("English 🇺🇸", callback_data='lang_en'),
            InlineKeyboardButton("Español 🇪🇸", callback_data='lang_es'),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Please choose your language / Por favor elige tu idioma:", reply_markup=reply_markup)

async def language_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Procesa la elección de idioma."""
    query = update.callback_query
    await query.answer()
    
    lang = 'en' if query.data == 'lang_en' else 'es'
    update_setting('language', lang)
    
    msg = i18n.get_text('msg_lang_selected', lang)
    await query.edit_message_text(text=msg)

@auth_required
async def recesion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Simula una caída del 30% en los beneficios (Earnings Drop)."""
    global SYSTEM_SYNCING, recession_mode
    msg_obj = update.effective_message
    
    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("🔥 **Preparando simulación de crisis profunda...**", parse_mode='Markdown')
    
    try:
        if context.args and context.args[0].lower() == "off":
            recession_mode = False
            await status_msg.edit_text("🛡️ **Modo Recesión Desactivado.** Volviendo a la normalidad.", parse_mode='Markdown')
            return

        recession_mode = True
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("❌ Error: No hay datos de cartera.", parse_mode='Markdown')
            return
        
        swarm = SwarmEngine(summary, recession_mode=True)
        # report = swarm.get_intelligence_report() # No se usa directamente aquí pero se puede
        
        total_inc = summary['annual_dividend']
        stressed_inc = 0
        red_count = 0
        
        for agent in swarm.agents:
            payout_stressed = (agent.info.get('payoutRatio',0) or 0) * 1.43
            qty = agent.qty
            div_rate = (agent.info.get('dividendYield', 0) or 0) * (agent.current_price or 0)
            
            if agent.health == "ALERT":
                red_count += 1
                if payout_stressed > 1.0:
                    stressed_inc += (qty * div_rate * 0.5)
                else:
                    stressed_inc += (qty * div_rate)
            else:
                stressed_inc += (qty * div_rate)

        drop_pct = (1 - (stressed_inc / total_inc)) * 100 if total_inc > 0 else 0
        
        msg = (
            f"🔥 **ESTRÉS EXTREMO: RECESIÓN (-30% Earnings)**\n\n"
            f"🚨 **Agentes en Rojo:** {red_count}\n"
            f"📉 **Impacto en Renta:** €{(total_inc/12):,.0f} ➔ €{(stressed_inc/12):,.0f}/mes\n"
            f"⚠️ **Caída Estimada:** -{drop_pct:.1f}%\n\n"
            f"🖥️ *El Dashboard marcará en ROJO las celdas críticas.* Usa `/recesion off` para volver."
        )
        await status_msg.edit_text(msg, parse_mode='Markdown')
    finally:
        SYSTEM_SYNCING = False


def escape_md(text):
    """Escapa caracteres especiales para Markdown V1 de Telegram."""
    if not text: return ""
    # En Markdown V1 de Telegram, los caracteres problemáticos son principalmente _ * ` [
    return str(text).replace("_", "\\_").replace("*", "\\*").replace("`", "\\`").replace("[", "\\[")

async def send_agent_details(ticker, status_msg=None):
    """Envía un reporte detallado de un agente específico (accionado por click)."""
    global LAST_CHAT_ID, SYSTEM_SYNCING
    
    # Fallback: Usar el ID autorizado si no hay chat_id reciente
    chat_id = LAST_CHAT_ID or AUTHORIZED_USER_ID

    SYSTEM_SYNCING = True
    try:
        bot = Bot(token=TOKEN)
        # Feedback Inmediato si no se provee un msg previo
        if not status_msg:
            status_msg = await bot.send_message(
                chat_id=chat_id, 
                text=f"🕵️‍♂️ **Consultando telemetría de {escape_md(ticker)}...**", 
                parse_mode='Markdown'
            )

        summary = get_portfolio_summary()
        if not summary:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=status_msg.message_id,
                text="❌ Error: No se pudo obtener la telemetría del enjambre."
            )
            return

        swarm = SwarmEngine(summary)
        report = swarm.get_intelligence_report()
        agent_data = next((a for a in report['agents'] if a.ticker == ticker), None)
        
        if agent_data:
            icon_health = "💚" if agent_data.health == "ROBUST" else "💛" if agent_data.health == "NEUTRAL" else "🤒"
            icon_val = "💎" if agent_data.valuation == "UNDERVALUED" else "⚖️" if agent_data.valuation == "FAIR" else "🛑"
            
            safe_ticker = escape_md(ticker)
            safe_sector = escape_md(agent_data.sector)
            safe_health = escape_md(agent_data.health)
            safe_val = escape_md(agent_data.valuation)
            safe_opp = escape_md(agent_data.opportunity)
            
            msg = (
                f"🕵️‍♂️ **Reporte de Agente: {safe_ticker}**\n\n"
                f"**Estado Vital**\n"
                f"Salud: {safe_health} {icon_health}\n"
                f"Valuación: {safe_val} {icon_val}\n"
                f"🎯 Oportunidad: {safe_opp}\n\n"
                
                f"**Métricas Clave**\n"
                f"💰 Peso: {agent_data.weight:.1f}%\n"
                f"📈 YoC Real: {agent_data.yoc:.2f}% 📈\n"
                f"📊 Yield: {(agent_data.info.get('dividendYield',0)*100):.2f}%\n"
                f"📅 Yield 5y: {(agent_data.info.get('fiveYearAvgDividendYield',0)*100):.2f}%\n"
                f"💸 Payout: {(agent_data.info.get('payoutRatio',0)*100):.0f}%\n"
                f"🏭 Sector: {safe_sector}\n"
            )
            
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=status_msg.message_id,
                text=msg,
                parse_mode='Markdown'
            )
        else:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=status_msg.message_id,
                text=f"❓ El agente **{ticker}** no se encuentra en el enjambre actual.",
                parse_mode='Markdown'
            )

    except Exception as e:
        print(f"Error en send_agent_details: {e}")
        try:
            if status_msg:
                await status_msg.edit_text(f"❌ Error consultando {ticker}: {e}")
        except: pass
    finally:
        SYSTEM_SYNCING = False

# Global hack para acceso desde hilos
application_instance = None

# Handlers de Comandos

@auth_required
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Resumen rápido de la cartera."""
    global SYSTEM_SYNCING
    msg_obj = update.effective_message
    
    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("📊 **Consultando telemetría...**", parse_mode='Markdown')
    
    try:
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("📭 Cartera vacía o error de datos.")
            return
            
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        
        swarm = SwarmEngine(summary, recession_mode=recession_mode)
        report = swarm.get_intelligence_report()
        
        recession_str = "🔥 **MODO RECESIÓN ACTIVO**" if recession_mode else "🛡️ Modo Normal"
        
        msg = (
            f"📊 **Resumen de Cartera**\n"
            f"Estado: {recession_str}\n"
            f"Veredicto: **{report['verdict']}**\n\n"
            f"💰 Valor: €{summary['current_value']:,.0f}\n"
            f"📈 Principal: €{summary['total_invested']:,.0f}\n"
            f"❄️ Renta Anual: €{summary['annual_dividend']:,.0f}\n"
            f"🚀 YoC: {summary['yoc']:.1f}%\n"
            f"🖥️ **Sistema:** CPU {cpu}% | RAM {ram}%\n"
        )
        
        if report['sector_risks']:
            msg += f"\n⚠️ **Concentración:** {', '.join(report['sector_risks'])}"
            
        await status_msg.edit_text(msg, parse_mode='Markdown')
    finally:
        SYSTEM_SYNCING = False

@auth_required
async def hambre(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra oportunidades de compra (Precio < Costo)."""
    global SYSTEM_SYNCING
    msg_obj = update.effective_message
    
    # Feedback Inmediato
    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("🍖 **Consultando oportunidades...**", parse_mode='Markdown')
    
    try:
        summary = get_portfolio_summary()
        if not summary or not summary['positions']:
            await status_msg.edit_text(" Cartera vacía.", parse_mode='Markdown')
            return

        opportunities = []
        for pos in summary['positions']:
            ticker = pos['ticker']
            avg = pos['avg_price']
            curr = pos['current_price']
            
            if curr and curr < avg:
                margin = (1 - (curr / avg)) * 100
                opportunities.append((ticker, margin, avg, curr))
        
        # Ordenar por mayor descuento
        opportunities.sort(key=lambda x: x[1], reverse=True)
        
        if not opportunities:
            await status_msg.edit_text("✅ No hay oportunidades claras (Precio > Costo en todo).", parse_mode='Markdown')
            return
            
        msg = "🍖 **Oportunidades (Precio < Costo)**\n\n"
        for t, m, c, a in opportunities[:10]:
            msg += f"• **{t}**: -{m:.1f}% desc. (Costo: €{c:.2f} | Act: €{a:.2f})\n"
            
        await status_msg.edit_text(msg, parse_mode='Markdown')
    finally:
        SYSTEM_SYNCING = False

@auth_required
async def alertas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Detecta riesgos usando Lógica de Enjambre (Swarm)."""
    global SYSTEM_SYNCING
    msg_obj = update.effective_message
    
    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("🚨 **Auditoría de enjambre en marcha...**", parse_mode='Markdown')
    
    try:
        summary = get_portfolio_summary()
        if not summary: 
            await status_msg.edit_text("❌ Error de datos.", parse_mode='Markdown')
            return
        
        # Usar SwarmEngine para consistencia con Dashboard
        swarm = SwarmEngine(summary, recession_mode=recession_mode)
        
        # Filtrar agentes con problemas (Score < 7)
        alert_agents = [a for a in swarm.agents if a.health_score < 7.0]
        
        # Ordenar por Score (de Peor a Mejor)
        alert_agents.sort(key=lambda x: x.health_score)
        
        alerts = []
        
        for agent in alert_agents:
            icon = "🔴" if agent.health == "ALERT" else "🟠"
            reason = getattr(agent, 'score_reason', "Riesgo detectado")
            score = getattr(agent, 'health_score', 0.0)
            yoc = getattr(agent, 'yoc', 0.0)
            
            # Añadir a la lista con Score, YoC y motívo
            alerts.append(f"{icon} **{agent.ticker}** (Score: {score:.1f} | YoC: {yoc:.1f}%) - _{reason}_")
            
            # FCF Warning Extra
            if getattr(agent, 'fcf_warning', False):
                alerts.append(f"   └─ ⚠️ FCF no cubre el dividendo.")

        if not alerts:
            await status_msg.edit_text("✅ Cartera saludable. Todos los agentes con Score >= 7.", parse_mode='Markdown')
        else:
            header = "🚨 **Auditoría de Riesgos (Peor a Mejor Score)**\n\n"
            messages = []
            current_msg = header
            
            for alert in alerts:
                if len(current_msg) + len(alert) + 5 > 4000:
                    messages.append(current_msg)
                    current_msg = alert + "\n"
                else:
                    current_msg += alert + "\n"
            
            if current_msg:
                messages.append(current_msg)
                
            for i, msg_text in enumerate(messages):
                try:
                    if i == 0:
                        await status_msg.edit_text(msg_text, parse_mode='Markdown')
                    else:
                        await update.effective_message.reply_text(msg_text, parse_mode='Markdown')
                except Exception as e:
                    print(f"Error sending alert chunk {i}: {e}")
    finally:
        SYSTEM_SYNCING = False

@auth_required
async def bolanieve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gamificación de metas financieras."""
    global SYSTEM_SYNCING
    msg_obj = update.effective_message
    
    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("❄️ **Calculando progreso de la bola de nieve...**", parse_mode='Markdown')
    
    try:
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("📭 Cartera vacía.", parse_mode='Markdown')
            return
        
        monthly_inc = summary['annual_dividend'] / 12
        goals = get_all_expenses()
        
        if not goals:
            # Fallback si no hay gastos configurados
            goals = [("Metas", 1000)]
        
        msg = f"❄️ **Estado de la Bola de Nieve**\nIngreso Actual: €{monthly_inc:,.0f}/mes\n\n"
        for goal, cost in goals:
            if monthly_inc >= cost:
                msg += f"✅ **{goal}** (€{cost:,.0f}): CUBIERTO 🎉\n"
            else:
                pct = (monthly_inc / cost) * 100
                diff = cost - monthly_inc
                msg += f"⏳ **{goal}** (€{cost:,.0f}): {pct:.1f}% (Faltan €{diff:,.0f}/mes)\n"
        
        await status_msg.edit_text(msg, parse_mode='Markdown')
    finally:
        SYSTEM_SYNCING = False

@auth_required
async def proyectar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Proyecta crecimiento de dividendos (Bola de Nieve)."""
    global SYSTEM_SYNCING
    msg_obj = update.effective_message
    if not msg_obj: return
    
    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("🔮 **Consultando oráculo de interés compuesto...**", parse_mode='Markdown')

    try:
        years = 10
        if context.args:
            years = int(context.args[0])
            years = max(1, min(years, 30))
            
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("📭 Cartera vacía.")
            return

        from portfolio_engine import calculate_projection
        projection = calculate_projection(summary, years=years, stress_mode=False)
        
        if projection:
            final_state = projection[-1]
            start_income = summary['annual_dividend']
            end_income = final_state['income']
            cagr = ((end_income / start_income) ** (1/years) - 1) * 100
            
            msg = (
                f"❄️ **Efecto Bola de Nieve ({years} años)**\n\n"
                f"📅 **Año 20{datetime.now().year % 100 + years} (Final)**\n" 
                f"💰 Renta Mensual: €{(end_income/12):,.0f}\n"
                f"📈 YoC Proyectado: {final_state['yoc_projected']:.1f}%\n"
                f"🚀 Crecimiento (CAGR): {cagr:.1f}%\n\n"
                f"💡 *Simulación asumiendo reinversión total (DRIP).* Ver dashboard."
            )
            await status_msg.edit_text(msg, parse_mode='Markdown')
            
            if on_projection_request:
                try:
                    on_projection_request(projection, stress_mode=False)
                except Exception as ui_e:
                    print(f"Error UI Callback: {ui_e}")
                    
    except ValueError:
        await status_msg.edit_text("❌ Uso: `/proyectar [número de años]`", parse_mode='Markdown')
    except Exception as e:
        await status_msg.edit_text(f"❌ Error en proyección: {e}")
    finally:
        SYSTEM_SYNCING = False

@auth_required
async def estres(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Simula escenario de crisis."""
    global SYSTEM_SYNCING
    msg_obj = update.effective_message
    if not msg_obj: return

    SYSTEM_SYNCING = True
    status_msg = await msg_obj.reply_text("🌪️ **Iniciando test de resistencia extrema...**", parse_mode='Markdown')

    try:
        years = 10
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("📭 Cartera vacía.")
            return

        from portfolio_engine import calculate_projection
        projection = calculate_projection(summary, years=years, stress_mode=True)
        
        if projection:
            final_state = projection[-1]
            end_income = final_state['income']
            
            msg = (
                f"🌪️ **Resultado del Test de Estrés (10 años)**\n"
                f"📉 Renta tras Crisis: €{(end_income/12):,.0f}/mes\n"
                f"⚠️ YoC Resistente: {final_state['yoc_projected']:.1f}%\n\n"
                f"🔴 *Mire el Dashboard: Las burbujas rojas han sufrido recortes de dividendo.*"
            )
            await status_msg.edit_text(msg, parse_mode='Markdown')
            
            if on_projection_request:
                try:
                    on_projection_request(projection, stress_mode=True)
                except Exception as ui_e:
                    print(f"Error UI Callback: {ui_e}")
    except Exception as e:
        await status_msg.edit_text(f"❌ Error en test de estrés: {e}")
    finally:
        SYSTEM_SYNCING = False

@auth_required
async def request_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Solicita captura de pantalla."""
    global request_screenshot_flag
    msg_obj = update.effective_message
    
    await msg_obj.reply_text("📸 Tomando foto del dashboard... espera.")
    request_screenshot_flag = msg_obj.chat_id
    
    for _ in range(30):
        await asyncio.sleep(0.1)
        if not request_screenshot_flag:
            break
            
    if os.path.exists("snapshot.png"):
        await msg_obj.reply_photo(photo=open("snapshot.png", "rb"), caption="📡 Vista Remota en Vivo")
    else:
        await msg_obj.reply_text("❌ Error: No se pudo capturar la imagen a tiempo.")

@auth_required
async def backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Envía copia de seguridad."""
    msg_obj = update.effective_message
    if os.path.exists(DB_PATH):
        await msg_obj.reply_document(document=open(DB_PATH, 'rb'), filename="portfolio_backup.db")
    else:
        await msg_obj.reply_text("❌ No se encontró base de datos.")

@auth_required
async def audit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Telemetría completa de un Ticker."""
    if not context.args:
        await update.effective_message.reply_text("❌ Uso: `/audit <ticker>`")
        return
    
    ticker = context.args[0].upper()
    status_msg = await update.effective_message.reply_text(f"🕵️‍♂️ **Consultando telemetría de {ticker}...**", parse_mode='Markdown')
    
    try:
        await send_agent_details(ticker, status_msg=status_msg)
    except Exception as e:
        await status_msg.edit_text(f"❌ Error en auditoría: {e}")

@auth_required
async def metas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Barra de progreso visual de gastos vs ingresos."""
    msg_obj = update.effective_message
    status_msg = await msg_obj.reply_text("🎯 **Calculando progreso de metas...**", parse_mode='Markdown')
    
    try:
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("📭 Cartera vacía.")
            return
        
        monthly_inc = summary['annual_dividend'] / 12
        expenses = get_all_expenses()
        
        if not expenses:
            await status_msg.edit_text("ℹ️ No tienes gastos configurados. Usa `/gasto add <nombre> <monto>`.")
            return
        
        msg = "🎯 **Progreso de Metas Mensuales**\n\n"
        
        for name, cost in expenses:
            pct = min(1.0, monthly_inc / cost)
            bars = int(pct * 10)
            progress = "█" * bars + "░" * (10 - bars)
            icon = "✅" if pct >= 1.0 else "⏳"
            msg += f"{icon} **{name}** (€{cost:,.0f})\n`{progress}` {pct*100:.1f}%\n\n"
            
        await status_msg.edit_text(msg, parse_mode='Markdown')
    except Exception as e:
        await status_msg.edit_text(f"❌ Error calculando metas: {e}")

@auth_required
async def gasto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gestión dinámica de gastos."""
    if not context.args:
        msg = (
            "📌 **Comando /gasto**\n\n"
            "• `/gasto add <nombre> <€>` - Añadir/Editar gasto\n"
            "• `/gasto del <nombre>` - Eliminar gasto\n"
            "• `/gasto list` - Ver todos los gastos"
        )
        await update.effective_message.reply_text(msg, parse_mode='Markdown')
        return

    # Feedback inmediato
    status_msg = await update.effective_message.reply_text("⏳ **Procesando comando de gastos...**", parse_mode='Markdown')

    cmd = context.args[0].lower()
    
    if cmd == "add" and len(context.args) >= 3:
        name = " ".join(context.args[1:-1])
        try:
            amount = float(context.args[-1].replace(',', '.'))
            success, message = add_expense(name, amount)
            await status_msg.edit_text(message)
        except:
            await status_msg.edit_text("❌ El monto debe ser un número.")
            
    elif cmd == "del" and len(context.args) >= 2:
        name = " ".join(context.args[1:])
        success, message = remove_expense(name)
        await status_msg.edit_text(message)
        
    elif cmd == "list":
        expenses = get_all_expenses()
        if not expenses:
            await status_msg.edit_text("📭 No hay gastos configurados.")
        else:
            msg = "📋 **Lista de Gastos**\n\n"
            for name, amount in expenses:
                msg += f"• **{name}**: €{amount:,.2f}\n"
            await status_msg.edit_text(msg, parse_mode='Markdown')
    else:
        await status_msg.edit_text("❌ Comando no reconocido.")

@auth_required
async def rebalanceo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Analiza la cartera y sugiere ajustes estratégicos."""
    lang = get_user_lang(update)
    status_msg = await update.effective_message.reply_text(i18n.get_text('msg_rebalance_calc', lang), parse_mode='Markdown')
    
    from portfolio_engine import get_portfolio_summary
    from swarm import SwarmEngine
    
    summary = get_portfolio_summary()
    if not summary:
        await status_msg.edit_text("❌ No se pudo obtener el resumen de la cartera.")
        return

    # Usar SwarmEngine para lógica de rebalanceo
    swarm = SwarmEngine(summary)
    report = swarm.get_intelligence_report()
    
    # 1. Análisis de Diversificación (Sectores > 25%)
    risks = report['sector_risks']
    if risks:
        advice = "⚠️ **Riesgo de Concentración Detectado**\n"
        advice += f"Sectores > 25%: {', '.join(risks)}\n"
        advice += "💡 **Sugerencia:** Evita comprar más en estos sectores. Busca diversificar en sectores infraponderados."
    else:
        advice = "✅ **Diversificación Saludable**\nNingún sector supera el 25% de peso."

    # 2. Análisis de Dependencia de Ingresos (Top 1 > 15%)
    # Calcular % de ingresos por ticker
    income_weights = []
    total_income = summary['annual_dividend']
    for agent in swarm.agents:
        agent_income = agent.qty * (agent.info.get('dividendYield', 0) * agent.current_price)
        weight = (agent_income / total_income) * 100
        income_weights.append((agent.ticker, weight))
    
    income_weights.sort(key=lambda x: x[1], reverse=True)
    top_payer = income_weights[0]
    
    advice += "\n\n💰 **Estructura de Ingresos**\n"
    if top_payer[1] > 15.0:
        advice += f"⚠️ Alta dependencia de **{top_payer[0]}** ({top_payer[1]:.1f}% de tus rentas).\n"
        advice += "💡 **Sugerencia:** Si esta empresa recorta dividendo, tu renta sufrirá. Refuerza otras posiciones."
    else:
        advice += f"✅ Ingresos equilibrados. Mayor pagador: {top_payer[0]} ({top_payer[1]:.1f}%)."

    # 3. Oportunidades de Rebalanceo (Vender Sobrevaloradas -> Comprar Infravaloradas)
    overvalued = [a.ticker for a in swarm.agents if a.valuation == "OVERVALUED"]
    undervalued = [a.ticker for a in swarm.agents if a.valuation == "UNDERVALUED" and a.health == "ROBUST"]
    
    advice += "\n\n🔄 **Ideas de Rotación Táctica (Simple)**\n"
    if overvalued and undervalued:
        advice += f"📉 Considerar venta: {', '.join(overvalued[:3])}\n"
        advice += f"📈 Posible entrada: {', '.join(undervalued[:3])}"
    else:
        advice += "No hay oportunidades de arbitraje obvias."

    # --- SWARM STRATEGY (Advanced) ---
    strategy = swarm.get_rebalancing_strategy()
    
    msg = advice + "\n\n" + "⚖️ **ASISTENTE DE REBALANCEO ESTRATÉGICO**\n\n"
    
    # 1. Alertas de Pie
    if strategy['pie_alerts']:
        msg += "🚨 **ALERTAS DE PIE (Trading 212)**\n"
        msg += "_Atención: Estos activos tienen salud crítica y podrían estar siendo comprados automáticamente._\n"
        for alert in strategy['pie_alerts']:
            msg += f"• **{alert['ticker']}**: Score {alert['score']:.1f} ({alert['reason']})\n"
        msg += "\n"
    
    # 2. Oportunidades Prioritarias (Fair Value)
    priority_assets = [a for a in swarm.agents if a.valuation == "PRIORITY_BUY"]
    if priority_assets:
        msg += "💎 **OPORTUNIDADES PRIORITARIAS (Fair Value)**\n"
        for a in priority_assets:
            discount = ((a.fair_value - a.current_price) / a.fair_value * 100) if a.fair_value else 0
            msg += f"• **{a.ticker}**: {a.current_price:.2f}€ (FV: {a.fair_value:.2f}€ | -{discount:.0f}%)\n"
        msg += "\n"

    # 3. Sugerencias de Compra (Alta Calidad)
    if strategy['priority_buys'] or strategy['buys']:
        msg += "🛒 **SUGERENCIAS DE COMPRA (Fortalecimiento)**\n"
        for ticker in strategy['priority_buys']:
            msg += f"• **{ticker}**: ¡CALIDAD EXTREMA EN OFERTA! 🚀\n"
        for ticker in strategy['buys']:
            if ticker not in strategy['priority_buys']:
                msg += f"• **{ticker}**: Buen momento para aumentar peso.\n"
        msg += "\n"
        
    # 4. Sugerencias de Venta (Recogida de beneficios / Riesgo)
    if strategy['sells']:
        msg += "✂️ **SUGERENCIAS DE VENTA / PODA**\n"
        for ticker in strategy['sells']:
            agent = next(a for a in swarm.agents if a.ticker == ticker)
            if agent.valuation == "OVERVALUED":
                msg += f"• **{ticker}**: Recogida de beneficios (Sobrevalorada).\n"
            else:
                msg += f"• **{ticker}**: Reducir peso (Salud/Concentración).\n"
    
    if not strategy['pie_alerts'] and not strategy['priority_buys'] and not strategy['buys'] and not strategy['sells']:
        msg += "🛡️ **EQUILIBRIO PERFECTO:** Tu cartera está bien balanceada según los criterios actuales.\n"

    await status_msg.edit_text(msg, parse_mode='Markdown')

@auth_required
async def glosario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Explica los términos financieros usados."""
    msg = (
        "📚 **Glosario del Inversor de Dividendos**\n\n"
        "1. **Yield (Rentabilidad por Dividendo):**\n"
        "   _Pago Anual / Precio Actual_. Es el interés que te paga la acción a precios de hoy.\n"
        "   🔵 Bajo (<3%) | 🟢 Medio (3-6%) | 🟡 Alto (>6%)\n\n"

        "2. **YoC (Yield on Cost):**\n"
        "   _Pago Anual / Tu Precio de Compra_. Es tu rentabilidad **personal**. Si compraste barato y subieron el dividendo, tu YoC será altísimo.\n\n"

        "3. **Payout Ratio:**\n"
        "   _% de Beneficios usados para pagar dividendos_. \n"
        "   - **<60%**: Seguro y sostenible.\n"
        "   - **>90%**: Peligroso (riesgo de recorte).\n"
        "   - **REITs**: Normal tener >90% por ley.\n\n"

        "4. **Health Score (0-10):**\n"
        "   Nota de calidad del enjambre. Penaliza deuda alta, payout excesivo o falta de crecimiento.\n"
        "   💚 **Robusto (>8.5)** | 🤒 **Alerta (<4.5)**\n\n"

        "5. **Free Cash Flow (FCF):**\n"
        "   El dinero real que le queda a la empresa tras pagar todo. **Los dividendos se pagan con FCF, no con Beneficio Contable.**\n\n"

        "6. **CAGR:**\n"
        "   Ritmo anual de crecimiento. Un dividendo que crece al 10% anual duplica tu renta cada ~7 años.\n\n"

        "7. **Valoración:**\n"
        "   - 💎 **Infravalorada:** El Yield actual es mayor que su media histórica de 5 años. (Está barata).\n"
        "   - 🛑 **Sobrevalorada:** El Yield actual es menor que su media. (Está cara).\n\n"

        "🐝 **Métricas del Enjambre (Dashboard)**\n\n"
        
        "1. **Health Matrix (🏥):**\n"
        "   Semáforo de Calidad. Prioriza seguridad del dividendo.\n"
        "   - 💚 **Robusto:** Sin deudas peligrosas, cash flow sano y crecimiento.\n"
        "   - 🤒 **Alerta:** Peligro de recorte o deterioro grave.\n\n"

        "2. **Yield Matrix (💰):**\n"
        "   Mapa de Calor de Rentas.\n"
        "   - 🟦 **Azul:** Crecimiento (<3%). Típico de Visa, Apple.\n"
        "   - 🟩 **Verde/Cian:** Core (3-6%). Típico de Coca-Cola, JNJ.\n"
        "   - 🟨 **Dorado:** Alto Yield (>6%). Típico de REITs, BDCs.\n\n"

        "3. **Valuation Matrix (💎):**\n"
        "   Detector de Oportunidades.\n"
        "   - 🟦 **Cian:** ¡Ganga! (Infravalorada).\n"
        "   - ⬛ **Gris:** Precio Justo (Fair Value).\n"
        "   - 🟪 **Magenta:** Cara (Sobrevalorada).\n\n"

        "👀 **Iconografía**\n"
        "   🏭 **Sector:** Industria (Diversificación).\n"
        "   🎯 **Oportunidad:** Veredicto táctico (Buy/Hold/Sell).\n"
        "   ⚡ **Rayo:** Sentimiento de mercado bajista.\n"
        "   👑/A **Aristócrata:** +25 años subiendo dividendo."
    )
    await update.effective_message.reply_text(msg, parse_mode='Markdown')

@auth_required
async def graficos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Genera y envía informes visuales de la cartera."""
    try:
        from reporting_engine import generate_sector_pie_chart, generate_health_bar_chart, generate_dividend_dist_chart
    except ImportError:
        await update.effective_message.reply_text("❌ Error: Librerías gráficas (matplotlib/seaborn) no instaladas.")
        return

    status_msg = await update.effective_message.reply_text("🎨 **Generando Inteligencia Visual...**\n_Esto puede tardar unos segundos._", parse_mode='Markdown')

    summary = get_portfolio_summary()
    if not summary:
        await status_msg.edit_text("❌ Error obteniendo datos de cartera.")
        return

    swarm = SwarmEngine(summary)
    
    try:
        # 1. Gráfico de Sectores
        buf_sector = generate_sector_pie_chart(swarm.agents)
        await context.bot.send_photo(chat_id=update.effective_chat.id, photo=buf_sector, caption="📊 **Diversificación por Sector**")
        buf_sector.close()

        # 2. Gráfico de Salud
        buf_health = generate_health_bar_chart(swarm.agents)
        await context.bot.send_photo(chat_id=update.effective_chat.id, photo=buf_health, caption="🏥 **Estado de Salud del Enjambre**")
        buf_health.close()

        # 3. Gráfico de Dividendos
        buf_yield = generate_dividend_dist_chart(swarm.agents)
        await context.bot.send_photo(chat_id=update.effective_chat.id, photo=buf_yield, caption="💰 **Distribución de Rentabilidad (Yield)**")
        buf_yield.close()

        await status_msg.delete()

    except Exception as e:
        await status_msg.edit_text(f"❌ Error generando gráficos: {str(e)}")

@auth_required
async def calendario(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra los próximos eventos de dividendos (Ex-Date y Pay-Date)."""
    lang = get_user_lang(update)
    status_msg = await update.effective_message.reply_text(i18n.get_text('msg_calendar_agenda', lang), parse_mode='Markdown')
    
    summary = get_portfolio_summary()
    if not summary:
        await status_msg.edit_text(i18n.get_text('msg_error_data', lang))
        return

    import time
    from datetime import datetime
    now_ts = time.time()
    events = []

    for pos in summary.get('positions', []):
        ticker = pos.get('ticker')
        info = pos.get('info', {})
        qty = pos.get('quantity', 0)
        last_div_eur = info.get('lastDividendValueEUR', 0)
        est_payment = qty * last_div_eur
        
        # 1. Ex-Date (Fecha límite compra)
        ex_ts = info.get('exDividendDate')
        if ex_ts and ex_ts > now_ts:
            events.append({
                'ts': ex_ts,
                'ticker': ticker,
                'type': 'EX',
                'desc': 'Ex-Date (Deadline)',
                'amount': est_payment
            })
            
        # 2. Pay-Date (Día de cobro)
        pay_ts = info.get('dividendDate')
        if pay_ts and pay_ts > now_ts:
            events.append({
                'ts': pay_ts,
                'ticker': ticker,
                'type': 'PAY',
                'desc': 'Pay-Date (Arrival)',
                'amount': est_payment
            })
            
    events.sort(key=lambda x: x['ts'])
    
    if not events:
        await status_msg.edit_text(i18n.get_text('msg_calendar_no_events', lang), parse_mode='Markdown')
        return

    msg = i18n.get_text('msg_calendar_title', lang)
    for e in events[:10]: # Top 10 próximos
        date_str = datetime.fromtimestamp(e['ts']).strftime('%d/%m/%Y')
        icon = "🗓️" if e['type'] == 'EX' else "💰"
        # Negrita para el ticker
        safe_ticker = escape_md(e['ticker']) 
        
        # Calcular importe estimado
        est_amount_str = ""
        if e['amount'] > 0:
            est_amount_str = f" (~€{e['amount']:.2f})"
            
        msg += f"{icon} **{date_str}** - {safe_ticker}{est_amount_str}\n_{e['desc']}_\n\n"
        
    msg += i18n.get_text('msg_calendar_footer', lang)
    await status_msg.edit_text(msg, parse_mode='Markdown')

@auth_required
async def libertad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Calcula el Contador de Libertad Financiera."""
    status_msg = await update.effective_message.reply_text("🕊️ **Consultando el Contador de Libertad...**", parse_mode='Markdown')
    
    from portfolio_engine import get_portfolio_summary, get_all_expenses
    import config
    
    summary = get_portfolio_summary()
    if not summary:
        await status_msg.edit_text("📭 Cartera vacía.")
        return
        
    # 1. Ingresos Anuales
    annual_income = summary['annual_dividend']
    
    # 2. Gastos Anuales
    monthly_expenses = get_all_expenses()
    total_monthly_expenses = sum(amt for name, amt in monthly_expenses)
    
    # Coste anual de la hipoteca (intereses) como gasto corriente
    m_int_cost = config.MORTGAGE_CAPITAL * (config.MORTGAGE_INTEREST / 100)
    annual_expenses = (total_monthly_expenses * 12) + m_int_cost
    
    if annual_expenses <= 0:
        await status_msg.edit_text("ℹ️ No tienes gastos configurados. Usa `/gasto add` para empezar.")
        return
        
    coverage_pct = (annual_income / annual_expenses) * 100
    freedom_days = (annual_income / annual_expenses) * 365
    
    msg = (
        f"🕊️ **CONTADOR DE LIBERTAD FINANCIERA**\n\n"
        f"💰 **Ingresos Pasivos:** `€{annual_income:,.2f}/año`\n"
        f"💸 **Gastos Estimados:** `€{annual_expenses:,.2f}/año` (inc. Hipoteca)\n"
        f"📊 **Cobertura Total:** `{coverage_pct:.1f}%` de tus gastos\n\n"
        f"✨ **Veredicto:**\n"
        f"\"Tus agentes ya trabajan para ti **{freedom_days:.1f}** días al año gratis.\"\n\n"
        f"_Nota: Incluye capital hipotecario de €{config.MORTGAGE_CAPITAL:,.0f}_"
    )
    
    await status_msg.edit_text(msg, parse_mode='Markdown')

@auth_required
async def paga(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Calcula cuántas acciones se necesitan para pagar un gasto."""
    if not context.args:
        await update.effective_message.reply_text("❌ Uso: `/paga <nombre_gasto> [ticker_objetivo]`")
        return
        
    # Feedback inmediato
    status_msg = await update.effective_message.reply_text("🛡️ **Calculando plan de cobertura...**", parse_mode='Markdown')

    expense_name = context.args[0]
    expenses = get_all_expenses()
    expense_amount = next((amt for name, amt in expenses if name.lower() == expense_name.lower()), None)
    
    if not expense_amount:
        # Intentar buscar por coincidencia parcial
        expense_match = next(((name, amt) for name, amt in expenses if expense_name.lower() in name.lower()), None)
        if expense_match:
            expense_name, expense_amount = expense_match
        else:
            await status_msg.edit_text(f"❓ Gasto '{expense_name}' no encontrado.", parse_mode='Markdown')
            return

    summary = get_portfolio_summary()
    if not summary: 
        await status_msg.edit_text("📭 Cartera vacía.", parse_mode='Markdown')
        return

    # Ticker objetivo: si no se provee, usamos el mejor del enjambre (Swarm logic)
    target_ticker = context.args[1].upper() if len(context.args) > 1 else None
    
    from swarm import SwarmEngine
    swarm = SwarmEngine(summary)
    
    if not target_ticker:
        # Buscar el mejor agente actual (Robust + Buen Yield)
        best_agent = max(swarm.agents, key=lambda a: (a.health == "ROBUST", a.info.get('dividendYield', 0)))
        target_ticker = best_agent.ticker
    else:
        best_agent = next((a for a in swarm.agents if a.ticker == target_ticker), None)
        if not best_agent:
            await status_msg.edit_text(f"❌ El ticker {target_ticker} no está en tu cartera.", parse_mode='Markdown')
            return

    # Cálculos Globales (El Enjambre)
    total_monthly_dividend = summary['annual_dividend'] / 12
    global_coverage_pct = (total_monthly_dividend / expense_amount) * 100
    
    # Cálculos Tácticos (El Activo Objetivo)
    div_per_share_yearly = best_agent.current_price * best_agent.info.get('dividendYield', 0)
    div_per_share_monthly = div_per_share_yearly / 12
    
    if div_per_share_monthly <= 0:
        await status_msg.edit_text(f"❌ {target_ticker} no paga dividendos actualmente.", parse_mode='Markdown')
        return
        
    total_shares_needed = expense_amount / div_per_share_monthly
    shares_missing = max(0, total_shares_needed - best_agent.qty)
    cost_to_complete = shares_missing * best_agent.current_price
    
    # Barra de progreso global
    global_pct_clamped = min(1.0, total_monthly_dividend / expense_amount)
    bars = int(global_pct_clamped * 10)
    progress_bar = "█" * bars + "░" * (10 - bars)
    
    msg = (
        f"🛡️ **Vigilante de Pasivos: {expense_name}**\n"
        f"💰 Costo: `€{expense_amount:,.2f}/mes`\n\n"
        
        f"� **Cobertura del Enjambre (Global):**\n"
        f"`{progress_bar}` {global_coverage_pct:.1f}%\n"
        f"💸 Dividendos actuales: `€{total_monthly_dividend:,.2f}/mes`\n\n"
        
        f"🎯 **Misión de Refuerzo ({target_ticker}):**\n"
        f"• Renta/Acción: `€{div_per_share_monthly:,.2f}/mes`\n"
        f"• Necesitas: `{total_shares_needed:.1f}` acciones\n"
        f"• Tienes: `{best_agent.qty:.1f}` acciones\n"
    )
    
    if shares_missing > 0:
        msg += f"🚀 Faltan: `{shares_missing:.1f}` acciones\n"
        msg += f"💶 Inversión requerida: `€{cost_to_complete:,.0f}`\n\n"
        msg += f"💡 *Aún falta un {(expense_amount - total_monthly_dividend):,.2f}€ para cubrir este gasto con dividendos.*"
    else:
        msg += "\n✅ **¡GASTO TOTALMENTE CUBIERTO POR EL ENJAMBRE!** Tu libertad financiera ya paga esta factura."

    await status_msg.edit_text(msg, parse_mode='Markdown')

@auth_required
async def get_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Envía las últimas líneas del log."""
    try:
        if os.path.exists("bot_debug.log"):
            with open("bot_debug.log", "r") as f:
                lines = f.readlines()
                last_lines = "".join(lines[-20:])
                await update.effective_message.reply_text(f"📝 **Últimos Logs:**\n```\n{last_lines}\n```", parse_mode='Markdown')
        else:
            await update.effective_message.reply_text("❌ Archivo de log no encontrado.")
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Error leyendo logs: {e}")

@auth_required
async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Test de latencia."""
    import time
    start = time.time()
    msg = await update.effective_message.reply_text("🏓 Ping...")
    end = time.time()
    latency = (end - start) * 1000
    await msg.edit_text(f"🏓 **Pong!**\nLatencia: `{latency:.0f}ms`", parse_mode='Markdown')

@auth_required
async def hipoteca(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Compara YoC vs Interés de la Hipoteca."""
    status_msg = await update.effective_message.reply_text("🏠 **Calculando análisis de arbitraje...**", parse_mode='Markdown')
    
    try:
        summary = get_portfolio_summary()
        if not summary:
            await status_msg.edit_text("📭 Cartera vacía.")
            return
        
        yoc = summary['yoc']
        m_int = config.MORTGAGE_INTEREST
        capital = config.MORTGAGE_CAPITAL
        
        diff = yoc - m_int
        
        msg = (
            f"🏠 **Análisis de Arbitraje: Hipoteca**\n\n"
            f"📉 Interés Hipoteca: `{m_int:.2f}%` (€{capital:,.0f})\n"
            f"🚀 **Rendimiento Cartera (YoC): `{yoc:.2f}%`**\n"
            f"📊 Diferencial: `+{diff:.2f}%` a tu favor\n\n"
        )
        
        if yoc > m_int:
            msg += "✅ **Sistema Eficiente:** El enjambre produce más de lo que cuesta el capital. **Sigue alimentando al enjambre.**"
        else:
            msg += "⚠️ **Alerta de Arbitraje:** El coste de la deuda supera el rendimiento. Considera amortizar capital."
            
        await status_msg.edit_text(msg, parse_mode='Markdown')
    except Exception as e:
        await status_msg.edit_text(f"❌ Error en análisis de hipoteca: {e}")

@auth_required
async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra reporte de sentimiento y noticias negativas."""
    if not context.args:
        await update.effective_message.reply_text("❌ Uso: `/news <ticker>`")
        return
    
    ticker = context.args[0].upper()
    status_msg = await update.effective_message.reply_text(f"🔍 **Analizando sentimiento de {ticker}...**", parse_mode='Markdown')
    
    try:
        from sentiment_engine import SentimentEngine
        se = SentimentEngine()
        data = se.get_sentiment(ticker)
        
        score = data.get('score', 0.5)
        bad_news = data.get('bad_news', [])
        
        msg = f"📰 **Sensor de Sentimiento: {ticker}**\n"
        tag = "🟢 Optimista" if score > 0.6 else "🟡 Neutral" if score > 0.4 else "🔴 Bajista"
        msg += f"Puntuación: `{score:.2f}` ({tag})\n\n"
        
        if bad_news:
            msg += "⚠️ **Titulares que afectan el Health Score:**\n"
            for i, n in enumerate(bad_news, 1):
                msg += f"{i}. {n}\n"
        else:
            msg += "✅ No se detectan noticias críticas recientes."
            
        await status_msg.edit_text(msg, parse_mode='Markdown')
    except Exception as e:
        await status_msg.edit_text(f"❌ Error analizando sentimiento: {e}")

@auth_required
async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Procesa la subida de un nuevo archivo CSV."""
    msg_obj = update.effective_message
    document = msg_obj.document
    
    if not document.file_name.endswith('.csv'):
        await msg_obj.reply_text("❌ Por favor sube un archivo CSV válido.")
        return

    file = await document.get_file()
    file_path = "temp_portfolio.csv"
    await file.download_to_drive(file_path)
    
    await msg_obj.reply_text("📥 Procesando archivo...")
    
    with csv_lock:
        success, message = process_csv(file_path)
    
    if success:
        await msg_obj.reply_text(f"✅ Éxito: {message}")
    else:
        await msg_obj.reply_text(f"⚠️ Error: {message}")
        
    if os.path.exists(file_path):
        os.remove(file_path)




async def send_weekly_summary(context: ContextTypes.DEFAULT_TYPE):
    """Callback proactivo para el informe semanal (Domingos)."""
    from portfolio_engine import get_weekly_analysis, get_portfolio_summary
    
    summary = get_portfolio_summary()
    if not summary: return
    
    analysis = get_weekly_analysis()
    from swarm import SwarmEngine
    swarm = SwarmEngine(summary)
    strategy = swarm.get_rebalancing_strategy()
    
    # 1. Título y Salud General
    mean_score = analysis['mean_score'] if analysis else 7.5 # Fallback si no hay historial
    msg = (
        f"📊 **INFORME SEMANAL DEL ENJAMBRE**\n\n"
        f"🌡️ **Salud del Sistema:** {mean_score:.1f} / 10\n"
        f"💰 **Valor Total:** €{summary['current_value']:,.0f}\n"
        f"❄️ **Renta Anual:** €{summary['annual_dividend']:,.0f}\n\n"
    )

    # 2. SECCIÓN ESTRATÉGICA (NUEVA)
    msg += "⚖️ **ESTRATEGIA DE REBALANCEO**\n"
    if strategy['priority_buys']:
        msg += f"🛒 **Refuerzos de Calidad:** Momento ideal para aumentar peso en {', '.join(strategy['priority_buys'])}.\n"
    if strategy['sells']:
        msg += f"✂️ **Recogida de Beneficios:** Considera podar {', '.join(strategy['sells'][:3])} para asegurar ganancias.\n"
    if strategy['pie_alerts']:
        msg += f"⚠️ **Alerta de Pie:** Tienes {len(strategy['pie_alerts'])} activos con salud degradada. Revisa tu configuración de T212.\n"
    msg += "\n"
    
    # 3. Droppers (Empresas deterioradas)
    if analysis and analysis['droppers']:
        msg += "📉 **Alertas de Tendencia (Baja de Score):**\n"
        for d in analysis['droppers'][:5]: # Máximo 5
            msg += f"• **{d['ticker']}**: {d['diff']:.1f} pts menos\n"
        msg += "\n"
    else:
        msg += "✅ **Tendencia Estable:** Ningún agente ha bajado su calidad esta semana.\n\n"
        
    red_count = len([a for a in swarm.agents if a.health == "ALERT"])
    msg += f"🚨 **Estado de Alertas:** {red_count} Críticos.\n\n"
    
    # 4. Próxima Meta (Bola de nieve)
    monthly_inc = summary['annual_dividend'] / 12
    goals = get_all_expenses()
    next_goal = None
    for goal, cost in goals:
        if monthly_inc < cost:
            next_goal = (goal, cost)
            break
            
    if next_goal:
        pct = (monthly_inc / next_goal[1]) * 100
        msg += f"🎯 **Próxima Meta:** Te falta un {(100-pct):.1f}% para cubrir **{next_goal[0]}**."
    else:
        msg += "🚀 **¡Libertad Financiera Alcanzada!** Todos los gastos cubiertos."

    # Enviar al usuario autorizado
    await context.bot.send_message(chat_id=AUTHORIZED_USER_ID, text=msg, parse_mode='Markdown')

def run_bot(in_thread=False):
    app = ApplicationBuilder().token(TOKEN).build()
    
    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("language", set_language))
    app.add_handler(CallbackQueryHandler(language_button, pattern="^lang_"))

    # Portfolio & Data
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("hunger", hambre))
    app.add_handler(CommandHandler("alerts", alertas))
    app.add_handler(CommandHandler("snowball", bolanieve))
    app.add_handler(CommandHandler("project", proyectar))
    app.add_handler(CommandHandler("recession", recesion))
    app.add_handler(CommandHandler("stress", estres))
    app.add_handler(CommandHandler("glossary", glosario))
    app.add_handler(CommandHandler("charts", graficos))
    app.add_handler(CommandHandler("calendar", calendario))
    app.add_handler(CommandHandler("photo", request_photo))
    app.add_handler(CommandHandler("backup", backup))
    app.add_handler(CommandHandler("audit", audit))
    app.add_handler(CommandHandler("goals", metas))
    app.add_handler(CommandHandler("costs", gasto))
    app.add_handler(CommandHandler("payout", paga))
    app.add_handler(CommandHandler("rebalance", rebalanceo))
    app.add_handler(CommandHandler("freedom", libertad))
    app.add_handler(CommandHandler("mortgage", hipoteca))
    app.add_handler(CommandHandler("news", news))
    
    # Backward compatibility aliases (Optional, but keeping for now as requested 'renombrar')
    # If the user wants ONLY English, I should remove these. 
    # But usually, it's safer to add them as well.
    app.add_handler(CommandHandler("hambre", hambre))
    app.add_handler(CommandHandler("alertas", alertas))
    app.add_handler(CommandHandler("calendario", calendario))
    app.add_handler(CommandHandler("rebalanceo", rebalanceo))
    app.add_handler(CommandHandler("logs", get_logs))
    app.add_handler(CommandHandler("ping", ping))
    
    # Automatización: Informe Semanal (Domingos 10:00 AM)
    target_time = dt.time(hour=10, minute=0, second=0, tzinfo=pytz.timezone('Europe/Madrid'))
    app.job_queue.run_daily(send_weekly_summary, time=target_time, days=(6,))

    app.add_handler(MessageHandler(filters.Document.MimeType("text/csv") | filters.Document.FileExtension("csv"), handle_document))
    
    print("🤖 Bot de Telegram iniciado...")
    if in_thread:
        app.run_polling(stop_signals=None, close_loop=False) # Safe for thread
    else:
        app.run_polling()

if __name__ == '__main__':
    run_bot()
