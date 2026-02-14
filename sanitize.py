
import os
import re

def sanitize():
    print("🧹 Iniciando proceso de sanitización de Dividend Swarm...")
    
    confirm = input("⚠️ Esto ELIMINARÁ tus credenciales y tu base de datos local. ¿Continuar? (s/n): ")
    if confirm.lower() != 's':
        print("Cancelado.")
        return

    # 1. Limpiar config.py
    config_path = "config.py"
    if os.path.exists(config_path):
        print("Cleaning config.py...")
        with open(config_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Reemplazar TOKEN
        content = re.sub(r'TOKEN\s*=\s*os\.getenv\("TELEGRAM_TOKEN",\s*".*?"\)', 'TOKEN = os.getenv("TELEGRAM_TOKEN", "TU_TOKEN_AQUI")', content)
        # Reemplazar USER ID
        content = re.sub(r'AUTHORIZED_USER_ID\s*=\s*int\(os\.getenv\("AUTHORIZED_USER_ID",\s*\d+\)\)', 'AUTHORIZED_USER_ID = int(os.getenv("AUTHORIZED_USER_ID", 12345678))', content)
        # Reemplazar Hipoteca
        content = re.sub(r'MORTGAGE_CAPITAL\s*=\s*\d+', 'MORTGAGE_CAPITAL = 100000', content)
        content = re.sub(r'MORTGAGE_INTEREST\s*=\s*[\d.]+', 'MORTGAGE_INTEREST = 1.00', content)

        with open(config_path, 'w', encoding='utf-8') as f:
            f.write(content)

    # 2. Eliminar Base de Datos
    db_path = "portfolio.db"
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            print(f"✅ {db_path} eliminado.")
        except Exception as e:
            print(f"❌ No se pudo eliminar la DB: {e}")

    # 3. Eliminar Imágenes y Snapshots
    files_to_delete = ["snapshot.png", "error.log", "dividendos.log"]
    for f in files_to_delete:
        if os.path.exists(f):
            os.remove(f)
            print(f"✅ {f} eliminado.")

    print("\n✨ Sistema sanitizado. El código ya es seguro para compartir o subir a GitHub.")

if __name__ == "__main__":
    sanitize()
