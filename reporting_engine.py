import matplotlib.pyplot as plt
import seaborn as sns
import io
import pandas as pd

def set_style():
    """Configura el estilo visual de los gráficos."""
    sns.set_theme(style="darkgrid")
    plt.rcParams['figure.facecolor'] = '#1e1e1e'
    plt.rcParams['axes.facecolor'] = '#1e1e1e'
    plt.rcParams['text.color'] = 'white'
    plt.rcParams['axes.labelcolor'] = 'white'
    plt.rcParams['xtick.color'] = 'white'
    plt.rcParams['ytick.color'] = 'white'
    plt.rcParams['font.family'] = 'sans-serif'

def save_plot_to_buffer():
    """Guarda el plot actual en un buffer de bytes."""
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', facecolor='#1e1e1e')
    buf.seek(0)
    plt.close()
    return buf

def generate_sector_pie_chart(agents):
    """Genera un gráfico de tarta con la distribución por sectores."""
    set_style()
    
    # Agrupar por sector
    sector_data = {}
    for a in agents:
        s = a.sector
        sector_data[s] = sector_data.get(s, 0) + a.weight
        
    labels = list(sector_data.keys())
    sizes = list(sector_data.values())
    
    # Ordenar
    sorted_data = sorted(zip(labels, sizes), key=lambda x: x[1], reverse=True)
    labels, sizes = zip(*sorted_data)
    
    # Limitar a top 8 + Otros
    if len(labels) > 8:
        others_val = sum(sizes[8:])
        labels = labels[:8] + ('Others',)
        sizes = sizes[:8] + (others_val,)

    # Colores personalizados (Neon palette)
    colors = sns.color_palette("husl", len(labels))
    
    plt.figure(figsize=(10, 6))
    wedges, texts, autotexts = plt.pie(
        sizes, 
        labels=labels, 
        autopct='%1.1f%%', 
        startangle=140, 
        colors=colors,
        textprops={'color': "white"},
        pctdistance=0.85
    )
    
    # Donut style
    centre_circle = plt.Circle((0,0),0.70,fc='#1e1e1e')
    fig = plt.gcf()
    fig.gca().add_artist(centre_circle)
    
    plt.title('Diversificación Sectorial', fontsize=16, color='white', pad=20)
    plt.tight_layout()
    
    return save_plot_to_buffer()

def generate_health_bar_chart(agents):
    """Genera un gráfico de barras con el estado de salud."""
    set_style()
    
    health_counts = {"ROBUST": 0, "WEAK": 0, "ALERT": 0}
    for a in agents:
        health_counts[a.health] = health_counts.get(a.health, 0) + 1
        
    categories = list(health_counts.keys())
    values = list(health_counts.values())
    
    plt.figure(figsize=(8, 6))
    colors = ['#2ecc71', '#f1c40f', '#e74c3c'] # Green, Yellow, Red
    
    ax = sns.barplot(x=categories, y=values, palette=colors)
    
    plt.title('Salud del Enjambre', fontsize=16, color='white', pad=20)
    plt.ylabel('Número de Agentes', fontsize=12)
    
    # Etiquetas de valor
    for i, v in enumerate(values):
        ax.text(i, v + 0.1, str(v), color='white', ha='center', fontweight='bold')
        
    plt.tight_layout()
    return save_plot_to_buffer()

def generate_dividend_dist_chart(agents):
    """Genera un histograma de la rentabilidad por dividendo."""
    set_style()
    
    yields = [a.info.get('dividendYield', 0) * 100 for a in agents]
    
    plt.figure(figsize=(10, 6))
    sns.histplot(yields, bins=15, kde=True, color='#3498db', edgecolor='white')
    
    plt.title('Distribución de Rentabilidad (Yield)', fontsize=16, color='white', pad=20)
    plt.xlabel('Yield (%)', fontsize=12)
    plt.ylabel('Frecuencia', fontsize=12)
    
    # Línea media
    mean_yield = sum(yields) / len(yields) if yields else 0
    plt.axvline(mean_yield, color='#e74c3c', linestyle='--', label=f'Media: {mean_yield:.1f}%')
    plt.legend(facecolor='#1e1e1e', labelcolor='white')
    
    plt.tight_layout()
    return save_plot_to_buffer()
