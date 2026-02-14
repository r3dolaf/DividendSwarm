@echo off
title Dividend Swarm Matrix - Monitor de Cartera IA
echo ==========================================
echo 🚀 Iniciando Dividend Swarm Matrix (Modo PC)
echo ==========================================

:: 1. Verificar si existe el entorno virtual
if not exist venv (
    echo [!] Entorno virtual no detectado. Creandolo...
    python -m venv venv
    call venv\Scripts\activate
    echo [i] Instalando dependencias...
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate
)

:: 2. Verificar config.py
if not exist config.py (
    echo [!] ERROR: No se encuentra config.py
    echo Por favor, copia config.py y configura tu TOKEN antes de empezar.
    pause
    exit
)

:: 3. Lanzar aplicación
echo [i] Arrancando bot y dashboard...
python main.py

pause
