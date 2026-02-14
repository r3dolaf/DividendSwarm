class DividendAgent:
    def __init__(self, ticker, qty, avg_price, current_price, portfolio_total_value, info=None, earnings_drop_factor=1.0, sentiment_data=None):
        self.ticker = ticker
        self.qty = qty
        self.avg_price = avg_price
        self.current_price = current_price
        self.info = info or {}
        self.earnings_drop_factor = earnings_drop_factor
        self.sentiment_data = sentiment_data or {"score": 0.5, "bad_news": []}
        self.sentiment_score = self.sentiment_data.get('score', 0.5)
        self.bad_news = self.sentiment_data.get('bad_news', [])
        
        # Datos derivados
        self.market_value = self.qty * self.current_price
        self.weight = (self.market_value / portfolio_total_value * 100) if portfolio_total_value > 0 else 0
        
        # Aristócrata? (Heurística: 5y Yield estable o Tickers conocidos)
        aristocrats = ["KO", "PEP", "PG", "JNJ", "MMM", "ABBV", "CVX", "XOM", "MO", "T", "V", "MA", "AAPL", "MSFT"]
        self.is_aristocrat = ticker in aristocrats or (self.info.get('dividendGrowth', 0) > 0.05 and self.info.get('payoutRatio', 0.5) < 0.6)
        
        # Estados internos
        self.health = "NEUTRAL"      # ROBUST, WEAK, NEUTRAL
        self.opportunity = "HOLD"    # BUY, HOLD
        self.weight_status = "NORMAL"# ALERT, NORMAL
        self.valuation = "FAIR"      # UNDERVALUED, OVERVALUED, FAIR
        
        self.sector = self.info.get('sector', 'Unknown')
        self.fcf_warning = self.info.get('fcf_warning', False)
        
        self.analyze()

    def analyze(self):
        self._analyze_health()
        self._analyze_opportunity()
        self._analyze_weight()
        self._analyze_valuation()

    def _analyze_health(self):
        # 1. Recuperar Datos
        payout_raw = self.info.get('payoutRatio', 0)
        ttm_div = self.info.get('ttmDividend', 0)
        eps = self.info.get('epsTrailing', 1.0)
        
        # Payout TTM
        if ttm_div and eps and eps > 0:
            payout = ttm_div / eps
        else:
            payout = payout_raw
            
        if payout is None: payout = 0
        payout = payout * self.earnings_drop_factor
        
        dgr = self.info.get('dividendGrowth', 0.01)
        if dgr is None: dgr = 0.01

        # 2. Algoritmo Health Score (0-10)
        score = 0.0
        reasons = []
        
        # A. Payout (Máx 4)
        is_reit = 'Real Estate' in self.sector or 'REIT' in self.sector.upper()
        limit_green = 0.85 if is_reit else 0.70
        limit_red = 0.98 if is_reit else 0.90
        if self.is_aristocrat: 
            limit_green += 0.05
            limit_red += 0.05

        if payout < 0.50: 
            score += 4
        elif payout < limit_green:
            score += 3
        elif payout < limit_red:
            score += 2
            reasons.append("Payout Elevado")
        else:
            score += 0
            reasons.append("Payout Crítico")

        # B. FCF (Máx 3)
        fcf_covers = self.info.get('fcf_covers_div', True)
        fcf_val = self.info.get('fcf_value', 0)
        if fcf_val > 0 and fcf_covers:
            score += 3
        else:
            score += 0
            reasons.append("FCF Insuficiente")

        # C. Crecimiento (Máx 2)
        inflation = 0.03 # 3% Estimado
        if dgr > 0.05:
            score += 2
        elif dgr >= inflation:
            score += 1
        elif dgr > 0:
            score += 0.5
            reasons.append("Perdiendo valor real (crece menos que inflación)")
        else:
            score += 0
            reasons.append("Sin Crecimiento")

        # D. Aristócrata (Máx 1)
        if self.is_aristocrat:
            score += 1

        # E. Sentimiento de Mercado (Sistema de Alerta Temprana)
        # Si sentimiento < 0.4, penalizar drásticamente
        if self.sentiment_score < 0.4:
            score -= 1.5
            reasons.append("Sentimiento Bajista ⚡")

        self.health_score = max(0, score)
        self.score_reason = ", ".join(reasons) if reasons else "Saludable"

        # 3. Categorizacion por Score
        if self.health_score >= 6.5:
            self.health = "ROBUST" # Green
        elif self.health_score >= 4.0:
            self.health = "WEAK" # Orange
        else:
            self.health = "ALERT" # Red

    def _analyze_opportunity(self):
        # Si precio actual < precio medio = Oportunidad de rebajar media (Buy the dip)
        if self.current_price < self.avg_price:
            self.opportunity = "BUY"
        else:
            self.opportunity = "HOLD"

    def _analyze_weight(self):
        # Si pesa más del 10% es alerta
        if self.weight > 10.0:
            self.weight_status = "ALERT"
        else:
            self.weight_status = "NORMAL"

    @property
    def yoc(self):
        """Calcula el Yield on Cost basado en el precio medio de compra."""
        div_rate = self.info.get('dividendRate', 0)
        if div_rate > 0 and self.avg_price > 0:
            return (div_rate / self.avg_price) * 100
        return 0.0

    @property
    def fair_value(self):
        """Calcula el Fair Value basado en el Dividend Yield histórico de 5 años."""
        avg_5y_yield = self.info.get('fiveYearAvgDividendYield')
        div_rate = self.info.get('dividendRate', 0)
        
        if avg_5y_yield and avg_5y_yield > 0 and div_rate > 0:
            # Fair Value = Dividend Rate / Average Yield
            # Ejemplo: paga $2, yield medio es 4% -> FV = 2 / 0.04 = $50
            return div_rate / (avg_5y_yield / 100)
        return None

    def _analyze_valuation(self):
        # Comparar Yield Actual vs Media 5 Años
        current_yield = self.info.get('dividendYield', 0)
        avg_5y_yield = self.info.get('fiveYearAvgDividendYield', None)
        
        if avg_5y_yield and current_yield:
            # Si Yield actual > Media * 1.20 (20% más alto) -> Oportunidad Prioritaria
            if current_yield > (avg_5y_yield * 1.20):
                self.valuation = "PRIORITY_BUY"
            elif current_yield > (avg_5y_yield * 1.05):
                self.valuation = "UNDERVALUED"
            # Si Yield actual < Media * 0.85 (15% más bajo) -> Caro (Overvalued)
            elif current_yield < (avg_5y_yield * 0.85):
                self.valuation = "OVERVALUED"
            else:
                self.valuation = "FAIR"
        else:
            self.valuation = "FAIR"

class SwarmEngine:
    def __init__(self, portfolio_data, recession_mode=False, sentiment_map=None):
        self.agents = []
        self.total_value = portfolio_data.get('current_value', 1.0)
        self.raw_data = portfolio_data
        self.recession_mode = recession_mode
        self.earnings_drop_factor = 1.43 if recession_mode else 1.0
        self.sentiment_map = sentiment_map or {}
        
        self._intialize_agents()

    def _intialize_agents(self):
        positions = self.raw_data.get('positions', [])
        
        for pos in positions:
            agent = DividendAgent(
                ticker=pos['ticker'],
                qty=pos['quantity'],
                avg_price=pos['avg_price'],
                current_price=pos.get('current_price', 0),
                portfolio_total_value=self.total_value,
                info=pos.get('info', {}),
                earnings_drop_factor=self.earnings_drop_factor,
                sentiment_data=self.sentiment_map.get(pos['ticker'])
            )
            self.agents.append(agent)

    def get_rebalancing_strategy(self):
        """Genera sugerencias de compra/venta basadas en Salud, Valoración y Plusvalías."""
        buys = []
        sells = []
        priority_buys = []
        pie_alerts = []

        for a in self.agents:
            # 1. Alertas de Pie (Salud Crítica)
            if a.health_score < 4.0:
                pie_alerts.append({
                    'ticker': a.ticker,
                    'score': a.health_score,
                    'reason': a.score_reason
                })

            # 2. Compras de Alta Calidad (Buy the Dip)
            # Empresa excelente (Score > 8) que está en negativo o minusvalía
            pl_pct = ((a.current_price - a.avg_price) / a.avg_price * 100) if a.avg_price > 0 else 0
            if a.health_score >= 8.0 and pl_pct < -5.0:
                priority_buys.append(a.ticker)
            elif a.health_score >= 7.0 and a.valuation in ["UNDERVALUED", "PRIORITY_BUY"]:
                buys.append(a.ticker)

            # 3. Recogida de Beneficios (Sells)
            # Ha subido mucho (> 30%) y el Yield es históricamente bajo (Overvalued)
            if pl_pct > 30.0 and a.valuation == "OVERVALUED":
                sells.append(a.ticker)
            # O empresa con salud degradada que está sobreponderada
            elif a.health_score < 5.0 and a.weight > 5.0:
                sells.append(a.ticker)

        return {
            'priority_buys': priority_buys,
            'buys': buys,
            'sells': sells,
            'pie_alerts': pie_alerts
        }

    def get_intelligence_report(self):
        opportunities = [a.ticker for a in self.agents if (a.opportunity == "BUY" and a.health != "WEAK") or a.valuation == "UNDERVALUED"]
        alerts = [a.ticker for a in self.agents if a.weight_status == "ALERT" or a.health == "WEAK"]
        
        # 1. Análisis de Concentración de Ingresos (Regla del 10%)
        total_income = sum(a.qty * a.info.get('dividendRate', 0) for a in self.agents)
        income_alerts = []
        if total_income > 0:
            for a in self.agents:
                income = a.qty * a.info.get('dividendRate', 0)
                if (income / total_income) > 0.10:
                    income_alerts.append(f"{a.ticker} ({(income/total_income*100):.1f}%)")

        # 2. Análisis de Sectores for cohesión y concentración
        sectors = {}
        sector_risks = []
        for a in self.agents:
            s = a.sector
            sectors[s] = sectors.get(s, 0) + a.weight
            
        # Check Sector Risk > 25% (ADVERTENCIA DE CONCENTRACIÓN)
        for s, w in sectors.items():
            if w > 25.0:
                sector_risks.append(f"{s} ({w:.1f}%)")
            
        # Veredicto dinámico
        if self.recession_mode:
            verdict = "⚠️ SIMULACIÓN DE RECESIÓN ACTIVA"
        elif income_alerts:
            verdict = "⚠️ RIESGO DE CONCENTRACIÓN DE INGRESOS"
        elif sector_risks:
            verdict = "⚠️ ADVERTENCIA DE CONCENTRACIÓN SECTORIAL"
        elif len([a for a in self.agents if a.health == "ALERT"]) > 0:
            verdict = "🚨 REVISIÓN DE SEGURIDAD REQUERIDA"
        else:
            verdict = "🛡️ ESTRUCTURA ROBUSTA"
            
        return {
            'opportunities': list(set(opportunities)),
            'alerts': list(set(alerts)),
            'income_alerts': income_alerts,
            'verdict': verdict,
            'sector_risks': sector_risks,
            'agents': self.agents
        }
