import threading
import pygame
import time
import os
import sys
from datetime import datetime

# Agregamos el directorio actual al path por si acaso
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import telegram_bot
import portfolio_engine
from swarm import SwarmEngine
from dashboard_view import init_display, draw_dashboard
from sentiment_engine import SentimentEngine

# Motores
sentiment_engine = SentimentEngine()

# Variable compartida para los datos del dashboard
shared_data = {}
data_lock = threading.Lock()

# Callback para proyección desde Telegram
def on_projection_callback(projection_results, stress_mode=False):
    print(f"Recibida proyección: {len(projection_results)} años. Stress={stress_mode}")
    with data_lock:
        shared_data['projection'] = {
            'active': True,
            'results': projection_results,
            'start_ts': time.time(),
            'stress_mode': stress_mode,
            'current_year': 0
        }

def start_telegram_thread():
    """Inicia el bot de Telegram en un hilo separado."""
    try:
        # Registrar callback
        telegram_bot.on_projection_request = on_projection_callback
        telegram_bot.run_bot(in_thread=True)
    except Exception as e:
        print(f"Error crítico en hilo de Telegram: {e}")

def update_data_task():
    """Tarea que obtiene datos frescos de la cartera."""
    global shared_data
    while True:
        try:
            print("Actualizando datos de mercado...")
            telegram_bot.SYSTEM_SYNCING = True
            new_data = portfolio_engine.get_portfolio_summary()
            if new_data:
                # 1. Analizar Sentimiento (Diario/Cacheado)
                tickers = [p['ticker'] for p in new_data.get('positions', [])]
                sentiment_map = {}
                for t in tickers:
                    sentiment_map[t] = sentiment_engine.get_sentiment(t)

                # 2. Swarm Analysis
                try:
                    swarm = SwarmEngine(new_data, recession_mode=telegram_bot.recession_mode, sentiment_map=sentiment_map)
                    report = swarm.get_intelligence_report()
                    new_data['swarm_agents'] = report['agents']
                    new_data['verdict'] = report['verdict']
                    new_data['sector_risks'] = report['sector_risks']
                    
                    # Grabar Historial Diario (una vez al día)
                    today = datetime.now().strftime("%Y-%m-%d")
                    # Usamos un atributo en el propio bot o una global aquí para trackear
                    if not hasattr(update_data_task, 'last_record') or update_data_task.last_record != today:
                        from portfolio_engine import record_score_history
                        record_score_history(swarm.agents)
                        update_data_task.last_record = today
                        
                except Exception as e:
                    print(f"Error Swarm Main: {e}")

                with data_lock:
                    shared_data.update(new_data)
        except Exception as e:
            print(f"Error actualizando datos: {e}")
        finally:
            telegram_bot.SYSTEM_SYNCING = False
            
        # Esperar 60 segundos antes de la próxima actualización de precios
        # No queremos saturar yfinance
        time.sleep(60)

import platform

def detect_environment():
    """Detecta el sistema operativo y la arquitectura para configurar la UI."""
    system = platform.system()
    machine = platform.machine()
    is_pi = (system == "Linux" and ("arm" in machine.lower() or "aarch" in machine.lower()))
    
    print(f"🖥️ Entorno Detectado: {system} ({machine}) - {'Raspberry Pi' if is_pi else 'PC/Laptop'}")
    return is_pi

def main():
    # 1. Detectar Entorno
    is_pi = detect_environment()
    
    # 2. Asegurar DB inicializada
    portfolio_engine.init_db()

    # 3. Iniciar Hilo de Actualización de Datos (yfinance)
    data_thread = threading.Thread(target=update_data_task, daemon=True)
    data_thread.start()
    
    # 4. Iniciar Pygame (Hilo Principal)
    # init_display ya maneja la detección de /dev/fb1 internamente en su lógica anterior,
    # pero podemos forzar parámetros si es necesario.
    screen = init_display()
    
    # 5. Gestión del Bot con Autoreinicio
    bot_thread = None
    
    running = True
    clock = pygame.time.Clock()
    import asyncio

    while running:
        # --- Orquestación: Mantener Bot Vivo ---
        if bot_thread is None or not bot_thread.is_alive():
            if bot_thread is not None:
                print("⚠️ Re-iniciando Bot de Telegram tras caída...")
            bot_thread = threading.Thread(target=start_telegram_thread, daemon=True)
            bot_thread.start()

        # --- Game Loop ---
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
        
        with data_lock:
            # 1. Timeout de Proyección (120 segundos)
            proj = shared_data.get('projection')
            if proj and proj.get('active'):
                if time.time() - proj.get('start_ts', 0) > 120:
                    print("⏰ Timeout de proyección alcanzado. Volviendo a tiempo real.")
                    shared_data['projection']['active'] = False
            
            data_to_draw = shared_data.copy()
            
        # 2. Dibujar y capturar eventos
        result = draw_dashboard(screen, data_to_draw, event_list=events)
        
        # El resultado puede ser un ticker (para Telegram) o una señal de reset
        if result == "__RESET_PROJ__":
            print("🔄 Reset manual: Desactivando proyección.")
            with data_lock:
                if 'projection' in shared_data:
                    shared_data['projection']['active'] = False
        elif result:
            clicked_ticker = result
            print(f"Interact: Click en {clicked_ticker}")
            threading.Thread(target=lambda: asyncio.run(telegram_bot.send_agent_details(clicked_ticker))).start()
        
        if telegram_bot.request_screenshot_flag:
            target_chat_id = telegram_bot.request_screenshot_flag
            try:
                filename = "snapshot.png"
                pygame.image.save(screen, filename)
                telegram_bot.request_screenshot_flag = False
            except Exception as e:
                print(f"❌ Error screenshot: {e}")
                telegram_bot.request_screenshot_flag = False

        clock.tick(5)
        
    pygame.quit()
    print("Saliendo...")
    os._exit(0)

if __name__ == "__main__":
    main()
