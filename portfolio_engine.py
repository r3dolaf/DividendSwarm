import sqlite3
import pandas as pd
import yfinance as yf
from datetime import datetime

# Definimos DB_PATH aquí también por si se importa
DB_PATH = 'portfolio.db'

def get_fx_rates(currencies):
    """Obtiene tipos de cambio hacia EUR usando yfinance."""
    rates = {'EUR': 1.0}
    if not currencies: return rates
    
    # Filtrar solo monedas distintas a EUR
    to_fetch = [f"{c}EUR=X" for c in currencies if c != 'EUR']
    if not to_fetch: return rates
    
    try:
        # Download multiple FX rates at once
        data = yf.download(to_fetch, period='1d', interval='1m', progress=False)
        if not data.empty:
            for symbol in to_fetch:
                curr = symbol[:3]
                try:
                    if isinstance(data.columns, pd.MultiIndex):
                        rates[curr] = data['Close'][symbol].dropna().iloc[-1]
                    else:
                        rates[curr] = data['Close'].dropna().iloc[-1]
                except:
                    print(f"⚠️ No hay datos recientes para {symbol}, usando fallback.")
    except Exception as e:
        print(f"⚠️ Error obteniendo FX rates: {e}")
        
    # Fallbacks estáticos (aproximados) si falla la red
    fallbacks = {'USD': 0.93, 'CAD': 0.68, 'GBP': 1.17}
    for c in currencies:
        if c not in rates:
            rates[c] = fallbacks.get(c, 1.0)
            
    return rates

def get_portfolio_summary():
    """
    Obtiene los datos de la base de datos, consulta precios actuales con yfinance
    y calcula las métricas clave:
    - Valor Total Portfolio
    - Costo Total Invertido
    - Yield on Cost (YoC)
    - Dividendo Anual Estimado
    - P/L Total
    """
    total_invested = 0.0
    current_value = 0.0
    annual_dividend = 0.0
    
    try:
        conn = sqlite3.connect(DB_PATH)
        df = pd.read_sql_query("SELECT * FROM portfolio", conn)
        conn.close()
        
        if df.empty:
            return None
            
        tickers = df['ticker'].tolist()
        
        # 0. Descarga de datos en batch
        data = yf.Tickers(" ".join(tickers))
        
        # 1. Identificar todas las monedas necesarias
        currencies_needed = set()
        ticker_to_currency = {}
        for ticker in tickers:
            try:
                info = data.tickers[ticker].info
                curr = info.get('currency', 'USD')
                currencies_needed.add(curr)
                ticker_to_currency[ticker] = curr
            except:
                ticker_to_currency[ticker] = 'USD'
        
        # 2. Obtener tipos de cambio a EUR
        fx_rates = get_fx_rates(list(currencies_needed))
        
        portfolio_details = []
        
        for index, row in df.iterrows():
            ticker = row['ticker']
            qty = row['quantity']
            avg_price = row['avg_price'] # Ya está en EUR desde el CSV
            
            invested_eur = qty * avg_price
            total_invested += invested_eur
            
            try:
                t_obj = data.tickers[ticker]
                info = t_obj.info
                curr = ticker_to_currency.get(ticker, 'USD')
                fx = fx_rates.get(curr, 1.0)
                
                # Precio actual en moneda original
                raw_price = info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose')
                
                if raw_price:
                    # NORMALIZACIÓN A EUR
                    price_eur = raw_price * fx
                    market_val_eur = qty * price_eur
                    current_value += market_val_eur
                    current_price_for_display = price_eur
                else:
                    print(f"⚠️ No se pudo obtener precio para {ticker}")
                    market_val_eur = invested_eur
                    current_value += market_val_eur
                    current_price_for_display = avg_price
                
                # Dividendo
                div_yield = info.get('dividendYield', 0)
                # Normalización: yfinance a veces devuelve 1.46 para 1.46%, otras veces 0.0146.
                # Umbral 0.15 (15%) es seguro: nadie rinde > 15% legítimamente sin ser una trampa.
                # Si viene > 0.15 (ej: 0.41 de Apple), asumimos que es porcentaje y dividimos.
                if div_yield and div_yield > 0.15: 
                    div_yield /= 100.0

                div_rate_orig = info.get('dividendRate', 0)
                if div_rate_orig == 0 and div_yield and raw_price:
                    div_rate_orig = raw_price * div_yield
                
                # Normalizar dividendo a EUR
                if div_rate_orig:
                    div_rate_eur = div_rate_orig * fx
                    annual_income_eur = qty * div_rate_eur
                    annual_dividend += annual_income_eur
                else:
                    div_rate_eur = 0
                
                # Normalización 5y Avg Yield
                avg_5y = info.get('fiveYearAvgDividendYield')
                if avg_5y and avg_5y > 0.15:
                    avg_5y /= 100.0

                # Auditoría de Liquidez
                fcf_consecutive_neg = False
                fcf_covers_div = True
                fcf_value_orig = info.get('freeCashFlow', 0)
                shares = info.get('sharesOutstanding', 1)
                
                try:
                    q_cf = t_obj.quarterly_cashflow
                    if not q_cf.empty and 'Free Cash Flow' in q_cf.index:
                        fcf_series = q_cf.loc['Free Cash Flow']
                        if len(fcf_series) >= 2:
                            last_two_fcf = fcf_series.iloc[:2]
                            if all(val < 0 for val in last_two_fcf):
                                fcf_consecutive_neg = True
                        fcf_value_orig = fcf_series.iloc[0]
                    total_div_needed_orig = shares * div_rate_orig
                    if fcf_value_orig is not None and total_div_needed_orig > 0:
                        if fcf_value_orig < total_div_needed_orig:
                                fcf_covers_div = False
                except: pass

                portfolio_details.append({
                    'ticker': ticker,
                    'quantity': qty,
                    'avg_price': avg_price,
                    'current_price': current_price_for_display,
                    'currency': curr,
                    'fx_rate': fx,
                    'info': {
                        'sector': info.get('sector', 'Unknown'),
                        'payoutRatio': info.get('payoutRatio', 0),
                        'dividendYield': div_yield,
                        'fiveYearAvgDividendYield': avg_5y,
                        'dividendGrowth': info.get('dividendGrowth', 0.01),
                        'epsTrailing': info.get('trailingEps', 1.0),
                        'ttmDividend': (info.get('trailingAnnualDividendRate') or 0) * fx,
                        'longName': info.get('longName', ticker),
                        'fcf_value': fcf_value_orig,
                        'fcf_warning': fcf_consecutive_neg,
                        'fcf_covers_div': fcf_covers_div,
                        'dividendRate': div_rate_eur,
                        'exDividendDate': info.get('exDividendDate'),
                        'dividendDate': info.get('dividendDate'),
                        'lastDividendValueEUR': (info.get('lastDividendValue') or 0) * fx
                    }
                })
            except Exception as e:
                print(f"Error procesando {ticker}: {e}")
                current_value += invested_eur
        
        # Métricas finales
        pl_value = current_value - total_invested
        pl_pct = (pl_value / total_invested * 100) if total_invested > 0 else 0
        yoc = (annual_dividend / total_invested * 100) if total_invested > 0 else 0
        
        return {
            'total_invested': total_invested,
            'current_value': current_value,
            'pl_value': pl_value,
            'pl_pct': pl_pct,
            'annual_dividend': annual_dividend,
            'yoc': yoc,
            'last_update': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'fx_used': fx_rates,
            'positions': portfolio_details
        }

    except Exception as e:
        print(f"Error calculando resumen de cartera: {e}")
        return None

# Mantenemos las funciones anteriores
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS portfolio (
            ticker TEXT PRIMARY KEY,
            quantity REAL,
            avg_price REAL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS score_history (
            date TEXT,
            ticker TEXT,
            score REAL,
            PRIMARY KEY (date, ticker)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            name TEXT PRIMARY KEY,
            amount REAL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    conn.commit()
    conn.close()
    # print("Base de datos portfolio.db inicializada.")

def process_csv(file_path):
    try:
        df = pd.read_csv(file_path)
        
        # Mapeo de columnas flexible
        # 1. Intentamos detectar si es un "Portfolio Snapshot" (tiene Average Price)
        is_snapshot = False
        snapshot_cols = {
            'Ticker': ['Ticker', 'Instrument', 'Simbolo'],
            'Quantity': ['Quantity', 'No. of shares', 'Cantidad', 'Unidades'],
            'Average Price': ['Average Price', 'Avg. Price', 'Precio promedio', 'Precio medio']
        }
        
        # 2. Intentamos detectar si es un "Transaction History" (tiene Action y Time)
        is_history = False
        if 'Action' in df.columns and 'Time' in df.columns:
            is_history = True

        if is_history:
            return process_transaction_history(df)

        # Si no es historia, asumimos snapshot
        mapped_cols = {}
        found_cols = df.columns.tolist()
        
        for key, alternatives in snapshot_cols.items():
            found = False
            for alt in alternatives:
                if alt in found_cols:
                    mapped_cols[key] = alt
                    found = True
                    break
            if not found:
                 return False, f"Formato no reconocido. Si es historial, falta 'Action'/'Time'. Si es portafolio, falta '{key}'. Columnas: {found_cols}"

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM portfolio')
        
        count = 0
        for _, row in df.iterrows():
            ticker = row[mapped_cols['Ticker']]
            qty = row[mapped_cols['Quantity']]
            avg_price = row[mapped_cols['Average Price']]
            
            if pd.isna(ticker) or pd.isna(qty):
                continue
            
            ticker = str(ticker).strip().upper()
            
            cursor.execute('''
                INSERT OR REPLACE INTO portfolio (ticker, quantity, avg_price)
                VALUES (?, ?, ?)
            ''', (ticker, qty, avg_price))
            count += 1
            
        conn.commit()
        conn.close()
        return True, f"Cartera actualizada (Snapshot). {count} posiciones importadas."
        
    except Exception as e:
        return False, f"Error procesando CSV: {str(e)}"

def process_transaction_history(df):
    """
    Reconstruye el portafolio procesando el historial de transacciones.
    """
    try:
        # Asegurar orden cronológico
        if 'Time' in df.columns:
            df['Time'] = pd.to_datetime(df['Time'])
            df = df.sort_values('Time')
        
        portfolio = {} # {ticker: {'qty': 0.0, 'total_cost': 0.0}}
        
        # Columnas necesarias en historial
        col_ticker = 'Ticker'
        col_action = 'Action'
        col_qty = 'No. of shares'
        col_price = 'Price / share'
        col_total = 'Total' # Usualmente en moneda local con fees
        col_fx = 'Exchange rate' # Opcional

        for _, row in df.iterrows():
            action = str(row.get(col_action, '')).lower()
            ticker = str(row.get(col_ticker, '')).strip().upper()
            
            if not ticker or pd.isna(ticker):
                continue
                
            if ticker not in portfolio:
                portfolio[ticker] = {'qty': 0.0, 'total_cost': 0.0}
            
            try:
                qty = float(row.get(col_qty, 0))
                # Total suele ser negativo para compras en T212, positivo ventas
                # Pero a veces varía. Usaremos abs() y lógica de acción.
                # Si Total tiene moneda (ej: "100 EUR"), hay que limpiar?
                # Pandas suele leerlo como float si está limpio, si no, fallará.
                # Asumimos que viene limpio o float.
                total_amount = abs(float(row.get(col_total, 0)))
            except:
                continue

            if 'buy' in action:
                # Compra
                portfolio[ticker]['qty'] += qty
                portfolio[ticker]['total_cost'] += total_amount
            elif 'sell' in action:
                # Venta - Reducimos costo proporcionalmente (FIFO/Weighted Avg logic simplified)
                # Costo a remover = (Qty Vendida / Qty Total) * Costo Total Actual
                current_qty = portfolio[ticker]['qty']
                if current_qty > 0:
                    cost_per_share = portfolio[ticker]['total_cost'] / current_qty
                    cost_to_remove = qty * cost_per_share
                    
                    portfolio[ticker]['qty'] -= qty
                    portfolio[ticker]['total_cost'] -= cost_to_remove
                else:
                    # Venta sin posición (error o short?), ignoramos por seguridad o asumimos 0
                    pass
            elif 'split' in action:
                # Manejo básico de split si T212 lo reporta así (a veces es 'Deposit' de nuevas acciones)
                # Si es complejo, mejor ignorar o pedir snapshot.
                pass

        # Guardar en DB
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM portfolio')
        
        count = 0
        for ticker, data in portfolio.items():
            qty = data['qty']
            cost = data['total_cost']
            
            if qty > 0.000001: # Filtrar posiciones cerradas
                avg_price = cost / qty
                cursor.execute('''
                    INSERT OR REPLACE INTO portfolio (ticker, quantity, avg_price)
                    VALUES (?, ?, ?)
                ''', (ticker, qty, avg_price))
                count += 1
        
        conn.commit()
        conn.close()
        return True, f"Historial procesado. Cargadas {count} posiciones activas."

    except Exception as e:
        import traceback
        traceback.print_exc()
        return False, f"Error procesando Historial: {str(e)}"


if __name__ == "__main__":
    init_db()
    # Test rápido si hay datos
    print(get_portfolio_summary())

def calculate_projection(current_summary, years=10, stress_mode=False):
    """
    Simula el crecimiento de la cartera 'Bola de Nieve' con DRIP.
    stress_mode: Reduce DGR a la mitad y aumenta Payout (simula crisis).
    """
    if not current_summary or 'positions' not in current_summary:
        return None

    import copy
    
    # Copia profunda para no mutar el estado actual
    sim_positions = copy.deepcopy(current_summary['positions'])
    
    yearly_results = []
    
    # Estado inicial
    current_year_income = current_summary['annual_dividend']
    total_value = current_summary['current_value']
    invested_base = current_summary['total_invested']
    
    for year in range(1, years + 1):
        year_income = 0
        year_value = 0
        
        # 1. Crecimiento Orgánico (DGR) y Valoración
        high_yield_candidates = []
        
        for p in sim_positions:
            # Datos actuales
            ticker = p['ticker']
            qty = p['quantity']
            info = p['info']
            
            # Heurística DGR (Si no hay dato, estimamos)
            div_yield = info.get('dividendYield', 0) or 0
            payout = info.get('payoutRatio', 0) or 0
            sector = info.get('sector', '')
            
            # Base DGR: Menor Yield -> Mayor Crecimiento potencial
            # Ej: Yield 1% -> DGR 10%, Yield 5% -> DGR 3%
            # Aseguramos que div_yield sea decimal para el cálculo
            d_y_sim = div_yield
            if d_y_sim > 0.15: d_y_sim /= 100.0
            
            estimated_dgr = max(0.02, 0.12 - (d_y_sim * 1.5))
            
            # Ajustes Sectoriales
            if 'Technology' in sector: estimated_dgr += 0.02
            if 'Utilities' in sector: estimated_dgr -= 0.01
            
            # ESTRÉS
            if stress_mode:
                estimated_dgr *= 0.5
                payout *= 1.2
                # Si payout explota, recorte de dividendo
                if payout > 1.0:
                    # Cut!
                    estimated_dgr = -0.3 # -30% growth (cut)
            
            # Cap lógico
            estimated_dgr = max(-0.5, min(estimated_dgr, 0.20))
            
            # Aplicar crecimiento al dividendo por acción (implícito en yield rate)
            # Asumimos precio crece con DGR para mantener yield constante (Gordon Growth Model simplificado)
            # O precio plano? Mejor asumimos precio crece = DGR.
            
            # Precio
            p['current_price'] *= (1 + estimated_dgr)
            
            # Actualizar info simulada
            # Yield se mantiene (Price sube, Div sube)
            # Payout se mantiene o empeora en estrés
            info['payoutRatio'] = payout
            
            # Calcular nuevo income
            # Div Rate = Price * Yield (Aseguramos yield decimal)
            d_y_calc = div_yield
            if d_y_calc > 0.5: d_y_calc /= 100.0
            
            new_div_rate = p['current_price'] * d_y_calc
            
            income = qty * new_div_rate
            year_income += income
            year_value += (qty * p['current_price'])
            
            # Candidato para DRIP (Yield alto y seguro)
            score = div_yield * (1 - payout) # Yield ajustado por seguridad
            high_yield_candidates.append((score, p))
            
        # 2. REINVERSIÓN (DRIP)
        # Invertimos todo el income del año en el mejor candidato (Bola de Nieve)
        if high_yield_candidates:
            best_candidate = max(high_yield_candidates, key=lambda x: x[0])[1]
            if best_candidate['current_price'] > 0:
                shares_to_buy = year_income / best_candidate['current_price']
                best_candidate['quantity'] += shares_to_buy
                # Sumamos valor de nuevas acciones (cash converted to equity)
                # year_value ya incluye el precio, pero falta sumar las nuevas qty?
                # No, el income se vuelve equity.
                # year_value += year_income (aprox)

        # Métricas del año
        yoc_proj = (year_income / invested_base) * 100
        
        yearly_results.append({
            'year': year,
            'income': year_income,
            'portfolio_value': year_value,
            'yoc_projected': yoc_proj,
            'stress_mode': stress_mode
        })
        
    return yearly_results

def record_score_history(agents):
    """Guarda el health score actual de todos los agentes."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        today = datetime.now().strftime("%Y-%m-%d")
        
        for agent in agents:
            # Reemplazar si ya existe para hoy
            cursor.execute('''
                INSERT OR REPLACE INTO score_history (date, ticker, score)
                VALUES (?, ?, ?)
            ''', (today, agent.ticker, getattr(agent, 'health_score', 0.0)))
            
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error grabando historial: {e}")

def get_weekly_analysis():
    """Compara el estado hoy vs hace 7 días (aprox)."""
    try:
        conn = sqlite3.connect(DB_PATH)
        
        # 1. Buscar fecha más cercana a hace 7 días
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT date FROM score_history ORDER BY date DESC")
        dates = [r[0] for r in cursor.fetchall()]
        
        if len(dates) < 2:
            conn.close()
            return None # No hay suficientes datos para comparar
            
        today_date = dates[0]
        last_week_date = dates[min(len(dates)-1, 7)] # Intentamos ir 7 registros atrás o al más viejo
        
        # 2. Cargar scores
        df_today = pd.read_sql_query(f"SELECT ticker, score FROM score_history WHERE date = '{today_date}'", conn)
        df_old = pd.read_sql_query(f"SELECT ticker, score FROM score_history WHERE date = '{last_week_date}'", conn)
        conn.close()
        
        # 3. Comparar
        analysis = {
            'mean_score': df_today['score'].mean(),
            'droppers': []
        }
        
        merged = pd.merge(df_today, df_old, on='ticker', suffixes=('_now', '_old'))
        for _, row in merged.iterrows():
            if row['score_now'] < row['score_old']:
                analysis['droppers'].append({
                    'ticker': row['ticker'],
                    'diff': row['score_now'] - row['score_old']
                })
                
        return analysis
    except Exception as e:
        print(f"Error en análisis semanal: {e}")
        return None

# --- GESTIÓN DE GASTOS DINÁMICOS ---

def add_expense(name, amount):
    """Agrega o actualiza un gasto en la base de datos."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO expenses (name, amount) VALUES (?, ?)", (name, amount))
        conn.commit()
        conn.close()
        return True, f"✅ Gasto '{name}' guardado (€{amount:.2f})"
    except Exception as e:
        return False, f"❌ Error guardando gasto: {e}"

def remove_expense(name):
    """Elimina un gasto por su nombre."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE name = ?", (name,))
        conn.commit()
        conn.close()
        return True, f"✅ Gasto '{name}' eliminado."
    except Exception as e:
        return False, f"❌ Error eliminando gasto: {e}"

def get_all_expenses():
    """Retorna una lista de tuplas (nombre, monto) ordenada por monto."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT name, amount FROM expenses ORDER BY amount ASC")
        rows = cursor.fetchall()
        conn.close()
        return rows
    except Exception as e:
        print(f"Error recuperando gastos: {e}")
        return []

# --- GESTIÓN DE CONFIGURACIÓN ---

def get_setting(key, default=None):
    """Obtiene un valor de la tabla settings."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else default
    except Exception as e:
        print(f"Error leyendo setting {key}: {e}")
        return default

def update_setting(key, value):
    """Actualiza o inserta un valor en la tabla settings."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error actualizando setting {key}: {e}")
        return False
