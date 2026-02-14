import yfinance as yf
try:
    from textblob import TextBlob
    import nltk
    # Descargar corpus necesario silenciosamente si no existe
    try:
        nltk.data.find('corpora/movie_reviews')
    except LookupError:
        nltk.download('movie_reviews', quiet=True)
    try:
        nltk.data.find('tokenizers/punkt')
    except LookupError:
        nltk.download('punkt', quiet=True)
except ImportError:
    TextBlob = None

import datetime as dt
import json
import os
import logging

# Configuración de Logging
logger = logging.getLogger('sentiment_engine')

CACHE_FILE = "sentiment_cache.json"

class SentimentEngine:
    def __init__(self):
        self.cache = self._load_cache()

    def _load_cache(self):
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error cargando caché de sentimiento: {e}")
        return {}

    def _save_cache(self):
        try:
            with open(CACHE_FILE, 'w') as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error guardando caché de sentimiento: {e}")

    def get_sentiment(self, ticker):
        """Obtiene el score de sentimiento (0 a 1) y noticias negativas."""
        today = dt.date.today().isoformat()
        
        # 1. Verificar Caché (Optimización para Raspberry Pi)
        if ticker in self.cache:
            entry = self.cache[ticker]
            if entry.get('date') == today:
                return entry

        # 2. Extracción de Noticias (yfinance)
        try:
            t = yf.Ticker(ticker)
            news = getattr(t, 'news', [])
            if not news:
                return {"score": 0.5, "headlines": [], "bad_news": [], "date": today}

            # Extraer titulares de forma defensiva
            headlines = []
            for n in news[:5]:
                title = n.get('title') or n.get('headline') or n.get('summary')
                if title:
                    headlines.append(title)
            
            if not headlines:
                return {"score": 0.5, "headlines": [], "bad_news": [], "date": today}
            score, bad_news = self._analyze_headlines(headlines)
            
            result = {
                "score": score,
                "headlines": headlines,
                "bad_news": bad_news,
                "date": today
            }
            
            # Actualizar caché
            self.cache[ticker] = result
            self._save_cache()
            return result
        except Exception as e:
            logger.error(f"Error en sentimiento para {ticker}: {e}")
            return {"score": 0.5, "headlines": [], "bad_news": [], "date": today}

    def _analyze_headlines(self, headlines):
        """Análisis NLP híbrido (Keywords + TextBlob)."""
        total_score = 0
        all_bad_news = []
        
        # Diccionario de impacto financiero drástico
        keywords = {
            "dividend cut": -0.9,
            "bankrupt": -1.0,
            "lawsuit": -0.6,
            "downgrade": -0.5,
            "missed estimates": -0.4,
            "lower guidance": -0.4,
            "dividend raise": 0.5,
            "dividend increase": 0.5,
            "beat estimates": 0.4,
            "expansion": 0.3,
            "upgrade": 0.4
        }

        for h in headlines:
            h_low = h.lower()
            sent = 0
            
            # Sentimiento base (TextBlob) solo si está instalado
            if TextBlob:
                try:
                    blob = TextBlob(h)
                    sent = blob.sentiment.polarity # -1 a 1
                except:
                    sent = 0

            # Sobrescribir/Ajustar con palabras clave
            for kw, weight in keywords.items():
                if kw in h_low:
                    sent += weight
            
            if sent < -0.1:
                all_bad_news.append((h, sent))
            
            total_score += sent

        avg_polarity = (total_score / len(headlines)) if headlines else 0
        # Normalizar a 0 (Pánico) - 1 (Euforia). Centro en 0.5.
        normalized = 0.5 + (avg_polarity / 2)
        normalized = max(0, min(1, normalized))
        
        # Obtener los 3 peores titulares
        all_bad_news.sort(key=lambda x: x[1])
        top_bad = [bn[0] for bn in all_bad_news[:3]]
        
        return round(normalized, 2), top_bad
