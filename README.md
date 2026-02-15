# 🐝 Dividend Swarm Matrix (v2.0)

**Dividend Swarm Matrix** is a high-fidelity portfolio monitor based on the "Intelligent Swarm" concept. Specifically designed for dividend investors, the system combines a high-performance visual interface (Pygame) with an interactive Telegram Bot and an intelligence engine that evaluates the financial health of each company in real-time.

![Dashboard Preview](snapshot.png)

## 🚀 Key Features

### 🔴 Matrix Dashboard (Raspberry Pi & PC)
- **Swarm Views**:
    - 🏥 **Health Matrix**: Quality traffic light (Green=Healthy, Red=Danger).
    - 💰 **Yield Matrix**: Heatmap (Blue -> Gold) to detect high yields.
    - 💎 **Valuation Matrix**: Opportunity detector (Cyan=Cheap, Magenta=Expensive).
- **Sticky Selection**: Touch any asset to pin its detailed information.
- **Health Score (0-10)**: Unified score based on Payout, FCF, growth, and inflation.
- **Multi-Currency Normalization**: Automatic support for assets in **EUR, USD, and CAD**.
- **Visual Alerts**: Icons for negative FCF (⚠️), bearish sentiment (⚡), and lack of growth (📉).

### 🤖 Smart Telegram Bot (Bilingual EN/ES)
- **🎨 Visual Intelligence (`/charts`)**: Generates real-time graphical reports (Sectors, Health, Yield Curve).
- **📅 Dividend Calendar (`/calendar`)**: View upcoming Ex-Dates and Payments with estimated amounts.
- **📚 Interactive Glossary (`/glossary`)**: Financial dictionary and ICON guide.
- **⚖️ Strategic Consultant (`/rebalance`)**: Tactical buy/sell suggestions.
- **🕊️ Financial Freedom (`/freedom`)**: Annual freedom days counter.
- **🌍 Language Switch (`/language`)**: Toggle between English and Spanish.

---

# 🐝 Dividend Swarm Matrix (v2.0) [Castellano]

**Dividend Swarm Matrix** es un monitor de cartera de alta fidelidad basado en el concepto de "enjambre inteligente". Diseñado para inversores de dividendos, combina una interfaz visual (Pygame) con un Bot de Telegram y un motor de inteligencia en tiempo real.

## 🚀 Características Principales

### 🔴 Matrix Dashboard
- **Modos de Visión**: Health Matrix (Salud), Yield Matrix (Rentabilidad) y Valuation Matrix (Valoración).
- **Health Score (0-10)**: Puntuación basada en métricas fundamentales y flujo de caja.
- **Bilingüe**: Bot de Telegram configurable en Inglés o Español.

## 🛠️ Installation / Instalación

### Prerequisites
- Python 3.10+
- (Optional) Raspberry Pi with Touchscreen.

### Setup
1.  **Clone and install**:
    ```bash
    git clone <repo>
    cd bot212
    # Windows
    run_pc.bat
    ```
2.  **Configure Credentials**:
    - Rename `config_example.py` to `config.py`.
    - Edit with your Telegram `TOKEN` and `AUTHORIZED_USER_ID`.
3.  **Run**:
    ```bash
    python main.py
    ```

## 🕹️ Interaction / Interacción
- **Change Vision Mode**: Tap the **"DIVIDEND SWARM"** title.
- **Pin Asset**: Tap a ticker to see details on the left panel.
- **Telegram Button**: Tap "TELEGRAM" in the HUD to receive a mobile report.

---
*Developed with ❤️ to maximize compound interest and investor peace of mind.*
