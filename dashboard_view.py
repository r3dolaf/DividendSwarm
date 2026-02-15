
import pygame
import os
import sys
import math
import time
from datetime import datetime

# --- CONFIGURACIÓN DE PANTALLA & COLORES (HIGH CONTRAST) ---
SCREEN_WIDTH = 480
SCREEN_HEIGHT = 320
PANEL_WIDTH = 140  # Panel izquierdo fijo

# Paleta Dark Mode (OLED Friendly)
C_BG = (0, 0, 0)          # Negro Puro
C_PANEL = (10, 10, 12)    # Gris muy oscuro
C_GRID_LINE = (30, 30, 30)

# Estados
C_OK = (0, 255, 127)      # Spring Green (High Vis)
C_WEAK = (255, 165, 0)    # Orange
C_ALERT = (255, 40, 40)   # Red Bright
C_NEUTRAL = (100, 100, 100) # Grey

# Valuación
C_UNDERVALUED = (0, 255, 255) # Cyan
C_OVERVALUED = (255, 0, 255)  # Magenta

# Textos
C_TEXT_MAIN = (255, 255, 255)
C_TEXT_DIM = (160, 160, 160)

# Fuentes Globales (Pre-cargadas para performance)
FONTS = {}

def init_fonts():
    global FONTS
    pygame.font.init()
    # Intentar cargar fuente monoespaciada o legible
    try:
        FONTS['h1'] = pygame.font.SysFont("Arial", 26, bold=True)
        FONTS['h2'] = pygame.font.SysFont("Arial", 20, bold=True)
        FONTS['body'] = pygame.font.SysFont("Arial", 16, bold=True)
        FONTS['small'] = pygame.font.SysFont("Arial", 12)
        FONTS['tiny'] = pygame.font.SysFont("Arial", 10)
        FONTS['mono'] = pygame.font.SysFont("Courier New", 12, bold=True)
    except:
        FONTS['h1'] = pygame.font.Font(None, 30)
        FONTS['h2'] = pygame.font.Font(None, 24)
        FONTS['body'] = pygame.font.Font(None, 20)
        FONTS['small'] = pygame.font.Font(None, 16)
        FONTS['tiny'] = pygame.font.Font(None, 12)
        FONTS['mono'] = pygame.font.Font(None, 14)

def draw_logo(screen, x, y, size=22):
    """Dibuja un logo vectorial de colmena (Hexágono) con efecto de enjambre."""
    def get_hex_points(cx, cy, radius):
        pts = []
        for i in range(6):
            angle_deg = 60 * i - 30
            angle_rad = math.pi / 180 * angle_deg
            pts.append((cx + radius * math.cos(angle_rad), cy + radius * math.sin(angle_rad)))
        return pts

    # 1. Enjambre Decorativo
    swarm_offsets = [(-size*1.2, -size*0.4), (size*1.0, -size*0.6), (size*0.3, size*1.2)]
    for ox, oy in swarm_offsets:
        s_pts = get_hex_points(x + ox, y + oy, size * 0.3)
        pygame.draw.polygon(screen, (30, 25, 10), s_pts, 0)
        pygame.draw.polygon(screen, (100, 80, 0), s_pts, 1)

    # 2. Hexágono Principal
    main_pts = get_hex_points(x, y, size)
    for i in range(2, 0, -1):
        pygame.draw.polygon(screen, (50//i, 40//i, 0), get_hex_points(x, y, size + i), 1)
    
    pygame.draw.polygon(screen, (20, 15, 5), main_pts, 0)
    pygame.draw.polygon(screen, (255, 215, 0), main_pts, 2)
    
    # 3. Símbolo del Euro
    euro_surf = FONTS['body'].render("€", True, (255, 255, 255))
    e_rect = euro_surf.get_rect(center=(x, y))
    screen.blit(euro_surf, e_rect)
    
    return y + size + 5

# --- CLASES ---

class GridCell:
    def __init__(self, agent, rect):
        self.ticker = agent.ticker
        self.rect = rect
        self.agent = agent
        self.info = agent.info # Full info for tooltip
        self.weight = agent.weight
        self.health = agent.health
        self.is_aristocrat = getattr(agent, 'is_aristocrat', False)
        self.fcf_warning = getattr(agent, 'fcf_warning', False) or not getattr(agent.info, 'fcf_covers_div', True)
        self.health_score = getattr(agent, 'health_score', 0.0)
        self.valuation = agent.valuation
        self.sentiment_score = getattr(agent, 'sentiment_score', 0.5) # New
        self.born_time = time.time()
        
        # Pre-calculate colors
        self.base_color = C_NEUTRAL
        self.text_color = C_TEXT_MAIN
        
        # Granular Color Assignment based on Health Score
        s = self.health_score
        if s >= 8.5:
            self.base_color = (30, 130, 70)   # Strong Robust Green
        elif s >= 6.5:
            self.base_color = (60, 110, 60)   # Soft Stable Green
        elif s >= 5.5:
            self.base_color = (130, 120, 30)  # Yellow/Gold (Stable but low growth)
        elif s >= 4.5:
            self.base_color = (130, 80, 20)   # Balanced Orange
        else:
            self.base_color = (100, 30, 20)   # Alert Maroon/Brown (Score < 4.5)
        
        # Border color based on Valuation
        self.border_color = (40, 40, 40)
        if self.valuation == "UNDERVALUED": self.border_color = C_UNDERVALUED
        elif self.valuation == "OVERVALUED": self.border_color = C_OVERVALUED
        
        # Pre-render Text
        self.surf_ticker = FONTS['body'].render(self.ticker[:5], True, C_TEXT_MAIN)
        self.text_pos = self.surf_ticker.get_rect(center=rect.center)

    def update_data(self, agent_data):
        # Update dynamic data if needed (e.g. durante proyección o refresco)
        pass

    def draw(self, screen, highlight=False, projection_mode=False, stress_mode=False):
        # Background Logic based on VIEW_MODE
        color = self.base_color
        
        if projection_mode:
            # Logic for Projection Mode (Overrides View Mode)
            if stress_mode:
                if self.health in ["WEAK", "ALERT"]: color = C_ALERT 
                else: color = (50, 20, 20) 
            else:
                color = (0, 50, 50) 
        else:
            # Logic for Swarm View Modes
            if VIEW_MODE == 1: # YIELD MATRIX (Heatmap)
                # Yield 0% -> Blue (0, 0, 50)
                # Yield 3% -> Cyan (0, 100, 100)
                # Yield 6% -> Yellow (200, 200, 0)
                # Yield 10%+ -> Gold/White (255, 215, 0)
                dy = self.agent.info.get('dividendYield', 0)
                if dy <= 0.03:
                    factor = dy / 0.03
                    color = (0, int(100*factor), int(50 + 50*factor))
                elif dy <= 0.06:
                    factor = (dy - 0.03) / 0.03
                    color = (int(200*factor), int(100 + 100*factor), int(100 - 100*factor))
                else:
                    color = (255, 215, 0) # Rich Gold
                    
            elif VIEW_MODE == 2: # VALUATION MATRIX
                if self.valuation == "UNDERVALUED":
                    color = (0, 100, 100) # Cyan
                elif self.valuation == "PRIORITY_BUY":
                    color = (0, 180, 180) # Bright Cyan
                elif self.valuation == "OVERVALUED":
                    color = (180, 0, 180) # Magenta
                else:
                    color = (50, 50, 50) # Grey (Fair)
            
            # Mode 0 is default (Health), uses self.base_color calculated in __init__
        
        # Highlight effect
        if highlight:
            color = tuple(min(255, c + 50) for c in color) # Brighten color
        
        pygame.draw.rect(screen, color, self.rect.inflate(-2, -2))
        
        # Border
        b_col = self.border_color
        if projection_mode and not stress_mode: b_col = C_UNDERVALUED # Cyan border for growth
        elif projection_mode and stress_mode: b_col = C_ALERT # Red border for stress
        
        pygame.draw.rect(screen, b_col, self.rect.inflate(-2, -2), 1)

        # Flash effect on Update (Birth)
        if time.time() - self.born_time < 0.3: # 300ms Flash
             pygame.draw.rect(screen, (255, 255, 255), self.rect.inflate(-1,-1), 2)

        # 1. Ticker Center
        screen.blit(self.surf_ticker, self.text_pos)
        
        # 2. Score (Top Right)
        score_surf = FONTS['tiny'].render(f"{self.health_score:.1f}", True, (200, 200, 200))
        screen.blit(score_surf, (self.rect.right - 22, self.rect.top + 2))

        # 3. Aristocrat Icon (Bottom Right)
        if self.is_aristocrat:
            crown_surf = FONTS['tiny'].render("A", True, (255, 215, 0)) # Gold A
            screen.blit(crown_surf, (self.rect.right - 10, self.rect.bottom - 12))

        # 4. FCF Warning Icon (Top Left - Overrides + if both active)
        if self.fcf_warning:
            alert_surf = FONTS['tiny'].render("!", True, (255, 255, 0)) # Yellow Warning
            pygame.draw.circle(screen, (150, 0, 0), (self.rect.left + 8, self.rect.top + 8), 6) # Red Circular Alert
            screen.blit(alert_surf, (self.rect.left + 6, self.rect.top + 2))
        elif self.health == "ROBUST" and getattr(self.agent, 'opportunity', "") == "BUY" and not projection_mode:
             # Símbolo '+' parpadeante (Top Left)
             if (int(time.time() * 2) % 2) == 0: 
                 plus_surf = FONTS['tiny'].render("+", True, (255, 255, 255))
                 screen.blit(plus_surf, (self.rect.left + 2, self.rect.top + 2))

        # 5. Opportunity / Valuation dots (Bottom Right)
        if self.valuation == "UNDERVALUED":
            pygame.draw.circle(screen, C_UNDERVALUED, (self.rect.right - 6, self.rect.bottom - 6), 3)

        # 6. Sentiment Lightning (System Alert - Bottom Left)
        if self.sentiment_score < 0.3:
            lightning_surf = FONTS['tiny'].render("⚡", True, (0, 255, 255)) # Cyan Zap
            screen.blit(lightning_surf, (self.rect.left + 2, self.rect.bottom - 12))
            
        # 5. Opportunity Icon (Undervalued Circle)
        if self.valuation == "UNDERVALUED" and not projection_mode:
            pygame.draw.circle(screen, C_UNDERVALUED, (self.rect.right - 6, self.rect.bottom - 6), 3)

class GridSystem:
    def __init__(self, rect):
        self.rect = rect
        self.cells = []
        self.cols = 4 # Default layout
        self.rows = 4

    def sync_data(self, agents):
        self.cells = []
        if not agents: return
        
        # Sort by weight (largest first)
        agents_sorted = sorted(agents, key=lambda x: x.weight, reverse=True)
        count = len(agents_sorted)
        
        # Calculate Grid dimensions
        # Try to keep square-ish cells
        # Calculate optimal number of columns based on aspect ratio and number of items
        target_aspect_ratio = self.rect.width / self.rect.height
        
        best_cols = 1
        best_rows = count
        min_diff = float('inf')

        for c in range(1, count + 1):
            r = math.ceil(count / c)
            if r == 0: continue # Avoid division by zero
            
            cell_w = self.rect.width / c
            cell_h = self.rect.height / r
            
            if cell_h == 0: continue # Avoid division by zero
            current_cell_aspect = cell_w / cell_h
            
            diff = abs(current_cell_aspect - 1.0) # Aim for square cells
            
            if diff < min_diff:
                min_diff = diff
                best_cols = c
                best_rows = r
        
        self.cols = best_cols
        self.rows = best_rows
        
        cell_w = self.rect.width / self.cols
        cell_h = self.rect.height / self.rows
        
        for i, agent in enumerate(agents_sorted):
            c = i % self.cols
            r = i // self.cols
            
            x = self.rect.x + (c * cell_w)
            y = self.rect.y + (r * cell_h)
            
            rect = pygame.Rect(x, y, cell_w, cell_h)
            self.cells.append(GridCell(agent, rect))

    def get_cell_at(self, pos):
        for cell in self.cells:
            if cell.rect.collidepoint(pos):
                return cell
        return None

    def draw(self, screen, highlight_cell=None, proj=False, stress=False):
        for cell in self.cells:
            is_hl = (cell == highlight_cell)
            cell.draw(screen, highlight=is_hl, projection_mode=proj, stress_mode=stress)

# --- PANEL HELPERS ---

def draw_left_panel(screen, data, proj_data):
    # Fondo
    pygame.draw.rect(screen, C_PANEL, (0, 0, PANEL_WIDTH, SCREEN_HEIGHT))
    pygame.draw.line(screen, C_GRID_LINE, (PANEL_WIDTH, 0), (PANEL_WIDTH, SCREEN_HEIGHT), 1)
    
    pad_x = 10
    curr_y = 10
    
    # --- 1. LOGO & TÍTULO (COMPACTED) ---
    curr_y = draw_logo(screen, PANEL_WIDTH // 2, 32, size=22)
    
    title_surf = FONTS['small'].render("DIVIDEND SWARM", True, C_UNDERVALUED)
    t_rect = title_surf.get_rect(center=(PANEL_WIDTH // 2, curr_y + 5))
    screen.blit(title_surf, t_rect)
    
    # Dynamic Mode Label
    mode_name = "MATRIX SYSTEM"
    mode_color = C_TEXT_DIM
    
    if VIEW_MODE == 0:
        mode_name = "HEALTH MATRIX"
    elif VIEW_MODE == 1:
        mode_name = "YIELD MATRIX"
        mode_color = (255, 215, 0) # Gold
    elif VIEW_MODE == 2:
        mode_name = "VALUATION MATRIX"
        mode_color = (0, 200, 200) # Cyan

    matrix_surf = FONTS['tiny'].render(mode_name, True, mode_color)
    m_rect = matrix_surf.get_rect(center=(PANEL_WIDTH // 2, curr_y + 16))
    screen.blit(matrix_surf, m_rect)
    curr_y += 30

    # --- 2. STATUS DINÁMICO ---
    import telegram_bot
    status_text = "ONLINE"
    status_color = C_OK
    is_syncing = getattr(telegram_bot, 'SYSTEM_SYNCING', False)
    
    if is_syncing:
        status_text = "SYNCING..."
        # Parpadeo rápido (blink)
        if (int(time.time() * 4) % 2) == 0:
            status_color = (255, 255, 0)
        else:
            status_color = (100, 100, 0)
    
    status_surf = FONTS['tiny'].render(status_text, True, status_color)
    screen.blit(status_surf, (PANEL_WIDTH - 60, 5))

    pygame.draw.line(screen, C_GRID_LINE, (pad_x, curr_y), (PANEL_WIDTH-pad_x, curr_y), 1)
    curr_y += 8
    
    title = "PORTFOLIO"
    color_title = C_TEXT_DIM
    
    val = data.get('current_value', 0)
    dy = data.get('annual_dividend', 0)
    yoc = data.get('yoc', 0)
    
    # Projection Override
    if proj_data and proj_data.get('active'):
        res = proj_data['results']
        # Calculate current index based on elapsed time
        elapsed_time = time.time() - proj_data['start_ts']
        year_duration = 0.8 # Seconds per year
        idx = min(len(res)-1, int(elapsed_time / year_duration))
        
        curr_res = res[idx]
        
        val = curr_res['portfolio_value']
        dy = curr_res['income']
        yoc = curr_res['yoc_projected']
        year = 2024 + curr_res['year']
        
        title = f"FUTURE {year}"
        color_title = C_UNDERVALUED if not proj_data['stress_mode'] else C_ALERT

    # 1. Header & Value (Compact)
    t = FONTS['tiny'].render(title, True, color_title)
    screen.blit(t, (pad_x, curr_y))
    v_s = FONTS['h2'].render(f"€{int(val):,}", True, C_TEXT_MAIN)
    screen.blit(v_s, (pad_x + 55, curr_y - 2))
    curr_y += 20
    
    pygame.draw.line(screen, C_GRID_LINE, (pad_x, curr_y), (PANEL_WIDTH-pad_x, curr_y), 1)
    curr_y += 5
    
    # 2. Income & YoC (Combined Row)
    lbl = FONTS['tiny'].render("RENTA / YoC", True, C_TEXT_DIM)
    screen.blit(lbl, (pad_x, curr_y))
    curr_y += 12
    d_s = FONTS['body'].render(f"€{int(dy):,}", True, C_OK)
    screen.blit(d_s, (pad_x, curr_y))
    y_s = FONTS['body'].render(f"{yoc:.1f}%", True, C_UNDERVALUED)
    screen.blit(y_s, (pad_x + 55, curr_y))
    curr_y += 20
    
    # 3. Aristocrats & Verdict (Compact)
    agents = data.get('swarm_agents', [])
    a_count = len([a for a in agents if getattr(a, 'is_aristocrat', False)])
    verdict = data.get('verdict', "")
    
    if a_count > 0:
        a_lbl = FONTS['tiny'].render(f"ARISTÓCRATAS: {a_count}", True, (255, 215, 0))
        screen.blit(a_lbl, (pad_x, curr_y))
        curr_y += 12
        
    if "CONCENTRACIÓN" in verdict or "RECESIÓN" in verdict:
        msg_v = FONTS['tiny'].render(verdict[:22], True, C_ALERT)
        screen.blit(msg_v, (pad_x, curr_y))
        curr_y += 12
        
    # Concentration / Recession Alerts
    verdict = data.get('verdict', "")
    if "CONCENTRACIÓN" in verdict or "RECESIÓN" in verdict:
        alert_col = C_ALERT
        msg_v = FONTS['tiny'].render(verdict, True, alert_col)
        screen.blit(msg_v, (pad_x, curr_y))
        curr_y += 15
        
    # 6. Inspector HUD (Bottom Left)
    return curr_y

def draw_inspection_overlay(screen, cell, x_offset, y_start):
    # Dibuja info detallada en el panel izquierdo (abajo)
    if not cell: return
    
    # Separator
    pygame.draw.line(screen, C_GRID_LINE, (x_offset, y_start), (PANEL_WIDTH-x_offset, y_start), 1)
    y = y_start + 5
    
    # Ticker
    t = FONTS['h2'].render(cell.ticker, True, C_TEXT_MAIN)
    screen.blit(t, (x_offset, y))
    
    # Bot Action Button (Modern Inline Style)
    btn_rect = pygame.Rect(PANEL_WIDTH - 65, y - 2, 55, 20)
    mouse_pos = pygame.mouse.get_pos()
    is_hover_btn = btn_rect.collidepoint(mouse_pos)
    btn_col = (0, 100, 200) if is_hover_btn else (0, 60, 120)
    pygame.draw.rect(screen, btn_col, btn_rect, 0, 4)
    btn_txt = FONTS['tiny'].render("TELEGRAM", True, (255, 255, 255))
    screen.blit(btn_txt, (btn_rect.x + 4, btn_rect.y + 4))

    # Sector
    s_name = cell.agent.sector[:12]
    s = FONTS['tiny'].render(s_name, True, C_TEXT_DIM)
    screen.blit(s, (x_offset, y + 18))
    y += 35
    
    # Metrics (Two per line)
    yield_val = cell.info.get('dividendYield', 0) * 100
    payout = (cell.info.get('payoutRatio', 0) or 0) * 100
    
    l1 = FONTS['tiny'].render(f"YLD: {yield_val:.1f}%", True, C_OK)
    l2 = FONTS['tiny'].render(f"PAY: {payout:.0f}%", True, C_TEXT_MAIN)
    screen.blit(l1, (x_offset, y))
    screen.blit(l2, (x_offset + 60, y))
    y += 15
    
    # Status
    status_color = C_NEUTRAL
    if cell.health == "ROBUST": status_color = C_OK
    elif cell.health == "WEAK": status_color = C_WEAK
    elif cell.health == "ALERT": status_color = C_ALERT

    st = FONTS['tiny'].render(f"STATUS: {cell.health}", True, status_color)
    screen.blit(st, (x_offset, y))
    
    if cell.fcf_warning:
        y += 12
        warn = FONTS['tiny'].render("⚠️ FCF Riesgo", True, C_ALERT)
        screen.blit(warn, (x_offset, y))
    
    return btn_rect

def draw_legend_panel(screen, x_start: int, y_start: int):
    """Muestra la leyenda de colores en el panel izquierdo (vertical)."""
    # Separator
    pygame.draw.line(screen, C_GRID_LINE, (x_start, y_start), (PANEL_WIDTH-x_start, y_start), 1)
    
    y = y_start + 5
    
    # Configuración de Leyenda según VIEW_MODE
    title_text = "LEYENDA"
    sub_text = ""
    items = []
    
    if VIEW_MODE == 1: # YIELD
        title_text = "TASA DE DIVIDENDO"
        sub_text = "(Heatmap: Azul -> Dorado)"
        items = [
            ("ALTO YIELD", "> 6.0%", (255, 215, 0)),
            ("MEDIO", "3% - 6%", (100, 150, 50)),
            ("BAJO", "< 3.0%", (0, 50, 100))
        ]
    elif VIEW_MODE == 2: # VALUATION
        title_text = "VALORACIÓN"
        sub_text = "(Según Media 5 Años)"
        items = [
            ("GANGA", "Infravalorada", (0, 180, 180)),
            ("JUSTO", "Precio Razonable", (50, 50, 50)),
            ("CARO", "Sobrevalorada", (180, 0, 180))
        ]
    else: # HEALTH (Default)
        title_text = "SALUD FINANCIERA"
        sub_text = "(REITs: Umbrales Flexibles)"
        items = [
            ("ROBUSTO", "> 8.5", (30, 130, 70)),
            ("ESTABLE", "> 6.5", (60, 110, 60)),
            ("VIGILAR", "4.5-6.5", (130, 120, 30)),
            ("ALERTA", "< 4.5", (100, 30, 20))
        ]

    # Render Title
    title = FONTS['tiny'].render(title_text, True, C_TEXT_DIM)
    screen.blit(title, (x_start, y))
    y += 12
    
    if sub_text:
        sub = FONTS['tiny'].render(sub_text, True, C_TEXT_DIM)
        screen.blit(sub, (x_start, y))
        y += 14
    
    box_size = 9
    
    for label, desc, color in items:
        # Box
        r = pygame.Rect(x_start, y, box_size, box_size)
        pygame.draw.rect(screen, color, r)
        
        # Text
        txt = f"{label}: {desc}"
        t = FONTS['tiny'].render(txt, True, C_TEXT_DIM)
        screen.blit(t, (x_start + box_size + 6, y - 1))
        y += 12

# --- VARIABLES GLOBALES ---
GRID_SYSTEM = None
LAST_DATA_UPDATE = None
SELECTED_TICKER = None # Persistencia de selección para touch
VIEW_MODE = 0 # 0=Health, 1=Yield, 2=Valuation

def init_display():
    pygame.init()
    init_fonts()
    
    # Configurar Framebuffer si estamos en Raspberry Pi
    if os.path.exists('/dev/fb1'):
        os.putenv('SDL_FBDEV', '/dev/fb1')
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.FULLSCREEN)
        pygame.mouse.set_visible(True) 
    else:
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Dividend Swarm Matrix")
        
    return screen

def draw_dashboard(screen, data, event_list=None):
    global GRID_SYSTEM, LAST_DATA_UPDATE, SELECTED_TICKER, VIEW_MODE

    action_ticker = None
    mouse_pos = pygame.mouse.get_pos()
    
    # --- GRID SETUP ---
    grid_rect = pygame.Rect(PANEL_WIDTH, 0, SCREEN_WIDTH - PANEL_WIDTH, SCREEN_HEIGHT)
    if GRID_SYSTEM is None:
        GRID_SYSTEM = GridSystem(grid_rect)
        
    if data:
        current_ts = data.get('last_update')
        proj_data = data.get('projection') if data else None
        is_proj = proj_data and proj_data.get('active')

        if current_ts != LAST_DATA_UPDATE and not is_proj:
            agents = data.get('swarm_agents', [])
            GRID_SYSTEM.sync_data(agents)
            LAST_DATA_UPDATE = current_ts

    # --- DRAWING ---
    screen.fill(C_BG)
    proj_data = data.get('projection') if data else None
    is_proj = proj_data and proj_data.get('active')
    stress = proj_data.get('stress_mode') if is_proj else False

    # 1. Left Panel
    cursor_y = draw_left_panel(screen, data or {}, proj_data)
    
    # 2. Grid (Right)
    hover_cell = None
    if GRID_SYSTEM:
        hover_cell = GRID_SYSTEM.get_cell_at(mouse_pos)
        GRID_SYSTEM.draw(screen, highlight_cell=hover_cell, proj=is_proj, stress=stress)
    
    # 3. Determine Display Cell (Sticky logic)
    display_cell = None
    if hover_cell: 
        display_cell = hover_cell
    elif SELECTED_TICKER:
        display_cell = next((c for c in GRID_SYSTEM.cells if c.ticker == SELECTED_TICKER), None)

    # 4. Inspector (Bottom Left)
    btn_rect = None
    if display_cell and not is_proj:
        btn_rect = draw_inspection_overlay(screen, display_cell, 10, cursor_y)
    elif not is_proj:
        draw_legend_panel(screen, 10, cursor_y)

    # --- EVENTS (Reacting to UI elements) ---
    if event_list:
        for event in event_list:
            if event.type == pygame.MOUSEBUTTONDOWN:
                # Prioridad 1: Botón de Telegram
                if btn_rect and btn_rect.collidepoint(mouse_pos) and display_cell:
                    action_ticker = display_cell.ticker
                # Prioridad 2: Selección de nueva celda (Toggle)
                elif hover_cell:
                    if SELECTED_TICKER == hover_cell.ticker:
                        SELECTED_TICKER = None # Deseleccionar para volver a la leyenda
                    else:
                        SELECTED_TICKER = hover_cell.ticker
                # Prioridad 3: Deseleccionar si clicas en el panel (fara de botones)
                elif not grid_rect.collidepoint(mouse_pos):
                    # Clic en el área del logo/título
                    if mouse_pos[1] < 120:
                        SELECTED_TICKER = None
                        # Si hay proyección, la cancelamos
                        if is_proj:
                             action_ticker = "__RESET_PROJ__"
                        else:
                             # Si NO hay proyección, cambiamos el modo de vista (Cyclic)
                             VIEW_MODE = (VIEW_MODE + 1) % 3
                             

    pygame.display.flip()
    return action_ticker

# Debug Test
def test_screen():
    pass
