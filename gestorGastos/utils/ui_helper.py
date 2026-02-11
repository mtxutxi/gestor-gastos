import streamlit as st

def load_css():
    """Injects custom CSS into the Streamlit app."""
    css = """
    <style>
        /* Modern Corporate Font */
        @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@300;400;500;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Roboto', sans-serif;
        }

        /* App Background & Main Text Color - DARK MODE */
        .stApp, [data-testid="stAppViewContainer"] {
            background-color: #0e1117 !important;
            color: #e0e0e0 !important;
        }
        
        /* Ensure normal text elements in main area are light */
        .main p, .main label, .main div, .main span, .main li, .main small, [data-testid="stMarkdownContainer"] p {
            color: #e0e0e0 !important;
        }
        
        /* Headers - White for high contrast on dark */
        .main h1, .main h2, .main h3, h1, h2, h3, [data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2, [data-testid="stMarkdownContainer"] h3 {
            color: #ffffff !important;
        }

        /* --- SIDEBAR CUSTOMIZATION --- */
        [data-testid="stSidebar"], section[data-testid="stSidebar"] {
            background-color: #0e1117 !important;
            color: white !important;
            border-right: 1px solid #333;
        }
        [data-testid="stSidebar"] div,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] h1, 
        [data-testid="stSidebar"] h2, 
        [data-testid="stSidebar"] h3, 
        [data-testid="stSidebar"] p, 
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] .stMarkdown p {
            color: white !important;
        }
        /* Separator in sidebar */
        [data-testid="stSidebar"] hr {
            border-color: rgba(255, 255, 255, 0.2);
        }

        /* --- MINIMALIST HEADER --- */
        h1.main-title {
            color: #ffffff !important;
            font-weight: 700;
            font-size: 2.2rem;
            margin-bottom: 0px;
            text-align: center;
        }
        p.subtitle {
            color: #b0bec5 !important; /* Blue Grey Light */
            font-size: 1.1rem;
            margin-top: 0px;
            margin-bottom: 2rem;
            font-weight: 300;
            text-align: center;
        }

        /* Metric Cards - GLASSMORPHISM */
        .metric-card {
            background: rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(10px);
            padding: 1.5rem;
            border-radius: 12px;
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37); 
            text-align: center;
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-top: 4px solid #82b1ff;
            transition: transform 0.3s, box-shadow 0.3s;
        }
        .metric-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.5);
            border-color: rgba(130, 177, 255, 0.5);
        }
        .metric-value {
            font-size: 1.75rem;
            font-weight: 700;
            color: #82b1ff; /* Light Blue for values */
        }
        .metric-label {
            color: #b0bec5; /* Light Gray */
            font-size: 0.85rem;
            font-weight: 500;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 0.25rem;
        }

        /* Primary Button (Save) */
        div.stButton > button[kind="primary"] {
            background-color: #2e7d32; 
            color: white;
            border: none;
            padding: 0.6rem 1.5rem;
            font-size: 1rem;
            font-weight: 500;
            border-radius: 4px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            width: 100%;
            transition: background 0.2s;
        }
        div.stButton > button[kind="primary"]:hover {
            background-color: #1b5e20;
            box-shadow: 0 2px 5px rgba(0,0,0,0.5);
        }

        /* File Uploader Customization - Modern Dark */
        [data-testid="stFileUploader"] {
            background-color: #1a1c23;
            padding: 2.5rem;
            border-radius: 16px;
            border: 2px dashed #3a3f50;
            text-align: center;
            max-width: 850px;
            margin: 0 auto;
            transition: border-color 0.3s;
        }
        [data-testid="stFileUploader"]:hover {
            border-color: #82b1ff;
        }
        [data-testid="stFileUploader"] section {
            justify-content: center;
            align-items: center;
        }
        
        /* Chat Input Tweaks */
        .stChatInputContainer {
            padding-bottom: 1rem !important;
            padding-top: 0.5rem !important;
        }

        /* Unstick Chat Input (Scroll to bottom to see) */
        [data-testid="stBottom"] {
            position: relative !important;
            bottom: auto !important;
            background: transparent !important;
            margin-top: 2rem;
            z-index: 0 !important;
        }
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

def render_styled_header(title, subtitle):
    """Renders a consistent minimalist header."""
    st.markdown(f"""
        <div>
            <h1 class="main-title">{title}</h1>
            <p class="subtitle">{subtitle}</p>
        </div>
    """, unsafe_allow_html=True)

def render_header():
    """Legacy wrapper for main page header."""
    render_styled_header(
        "Gestión de Gastos",
        "Procesamiento automatizado de facturas mediante Inteligencia Artificial"
    )

def render_metric_card(label, value, prefix="", suffix="", help_text=None):
    """Renders a custom metric card."""
    st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{prefix}{value}{suffix}</div>
        </div>
    """, unsafe_allow_html=True)
