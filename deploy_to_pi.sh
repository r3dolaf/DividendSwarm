#!/bin/bash

echo "🚀 Iniciando Despliegue de Dividend Swarm en Raspberry Pi..."

# 1. Actualizar Sistema
echo "🔄 Actualizando paquetes del sistema..."
sudo apt update && sudo apt upgrade -y

# 2. Instalar Dependencias de Sistema (Pygame y Python)
echo "📦 Instalando dependencias de SDL y Python..."
sudo apt install -y python3-venv python3-pip libsdl2-2.0-0 libsdl2-ttf-2.0-0 \
     libsdl2-image-2.0-0 libsdl2-mixer-2.0-0 libportmidi-dev \
     libfreetype6-dev libjpeg-dev libpng-dev

# 3. Crear Entorno Virtual
if [ ! -d "venv" ]; then
    echo "🐍 Creando entrono virtual..."
    python3 -m venv venv
fi

# 4. Instalar Requirements
echo "📥 Instalando librerías de Python..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 5. Configuración de Permisos (Framebuffer)
echo "🔐 Configurando permisos de Video..."
sudo usermod -a -G video $USER

# 6. Preparar Configuración
if [ ! -f "config.py" ]; then
    echo "📄 Creando plantilla de config.py..."
    cat <<EOF > config.py
import os
TOKEN = os.getenv("TELEGRAM_TOKEN", "TU_TOKEN_AQUI")
AUTHORIZED_USER_ID = int(os.getenv("AUTHORIZED_USER_ID", "12345678"))
DB_PATH = "portfolio.db"

# Parámetros Financieros (Hipoteca)
MORTGAGE_CAPITAL = 121000
MORTGAGE_INTEREST = 1.00 # 1.00%
EOF
fi

echo "✅ Despliegue completado."
echo "💡 Para arrancar usa: source venv/bin/activate && python main.py"
