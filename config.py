import os

# Telegram Configuration
# Se recomienda usar variables de entorno en producción: export TELEGRAM_TOKEN='...'
TOKEN = os.getenv("TELEGRAM_TOKEN", "TU_TOKEN_AQUI")
AUTHORIZED_USER_ID = int(os.getenv("AUTHORIZED_USER_ID", 12345678))

# Portfolio Configuration
DB_PATH = "portfolio.db"

# Mortgage Details
MORTGAGE_INTEREST = 1.00  # 1.00%
MORTGAGE_CAPITAL = 100000.0  # Capital pendiente

# Scheduler Configuration
WEEKLY_REPORT_DAY = 6 # Domingo
WEEKLY_REPORT_HOUR = 10
