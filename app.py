import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import random
from datetime import datetime

# --- SEITEN-KONFIGURATION ---
st.set_page_config(
    page_title="AI Market Terminal V10",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- STYLING (DARK MODE & MOBILE FIX) ---
st.markdown("""
    <style>
    .main { background-color: #0f172a; }
    div[data-testid="stMetricValue"] { font-size: 1.6rem !important; color: #10b981; }
    /* Tabs Styling für bessere Sichtbarkeit */
    .stTabs [data-baseweb="tab-list"] { 
        gap: 5px; 
        background-color: #0f172a;
    }
    .stTabs [data-baseweb="tab"] { 
        height: 50px; 
        background-color: #1e293b; 
        border-radius: 5px 5px 0px 0px; 
        color: white; 
        padding: 10px;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] { 
        background-color: #3b82f6 !important; 
    }
    </style>
    """, unsafe_allow_html=True)

# --- CORE ENGINE: DATENABRUF ---
@st.cache_data(ttl=300)
def fetch_stock_data(symbol):
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="6mo")
        if hist.empty: return None
        
        info = ticker.info
        current_price = hist['Close'].iloc[-1]
        prev_close = hist['Close'].iloc[-2]
        change = ((current_price - prev_close) / prev_close) * 100
        
        # RSI Berechnung (Stabilitäts-Fix)
        delta = hist['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / (loss + 1e-9)
        rsi = 100 - (100 / (1 + rs))
        
        return {
            "symbol": symbol,
            "name": info.get('longName', symbol),
            "price": current_price,
            "change": change,
            "rsi": rsi.iloc[-1],
            "perf_1m": ((current_price - hist['Close'].iloc[-21]) / hist['Close'].iloc[-21]) * 100,
            "hist": hist,
            "currency": info.get('currency', 'USD')
        }
    except Exception as e:
        return None

# --- PORTFOLIO INITIALISIERUNG ---
if 'portfolio' not in st.session_state:
    st.session_state.portfolio = ["NVDA", "AAPL", "TSLA", "SAP.DE", "RHM.DE", "BTC-USD"]

# --- SIDEBAR: MANAGER ---
with st.sidebar:
    st.header("⚙️ Portfolio")
    new_sym = st.text_input("Symbol hinzufügen (z.B. MSFT)").upper()
    if st.button("Hinzufügen"):
        if new_sym and new_sym not in st.session_state.portfolio:
            st.session_state.portfolio.append(new_sym)
            st.rerun()
    
    st.divider()
    remove_sym = st.selectbox("Symbol entfernen", st.session_state.portfolio)
    if st.button("Löschen"):
        st.session_state.portfolio.remove(remove_sym)
        st.rerun()

# --- HAUPTSEITE ---
st.title("💎 AI Market Terminal")
st.caption(f"Live-Update: {datetime.now().strftime('%H:%M:%S')}")

# Daten laden
all_data = []
with st.spinner('Synchronisiere mit Märkten...'):
    for s in st.session_state.portfolio:
        d = fetch_stock_data(s)
        if d: all_data.append(d)

if not all_data:
    st.warning("Keine Symbole im Portfolio. Nutze die Sidebar zum Hinzufügen.")
else:
    # NAVIGATION TABS (Alle sichtbar)
    tab_overview, tab_charts, tab_ai, tab_news = st.tabs(["📊 Kurse", "📈 Charts", "🤖 AI Prognose", "📰 News"])

    with tab_overview:
        cols = st.columns(2)
        for i, d in enumerate(all_data):
            with cols[i % 2]:
                st.metric(label=f"{d['symbol']} ({d['name'][:10]}..)", 
                          value=f"{d['price']:.2f} {d['currency']}", 
                          delta=f"{d['change']:.2f}%")

    with tab_charts:
        sel = st.selectbox("Chart auswählen", [d['symbol'] for d in all_data])
        stock = next(x for x in all_data if x['symbol'] == sel)
        
        fig = go.Figure(data=[go.Candlestick(
            x=stock['hist'].index,
            open=stock['hist']['Open'], high=stock['hist']['High'],
            low=stock['hist']['Low'], close=stock['hist']['Close']
        )])
        fig.update_layout(template="plotly_dark", xaxis_rangeslider_visible=False, height=450, margin=dict(l=0,r=0,b=0,t=0))
        st.plotly_chart(fig, use_container_width=True)
        st.write(f"**30-Tage Trend:** {stock['perf_1m']:+.2f}%")

    

    with tab_ai:
        st.info("Logik: RSI < 35 = Kaufzone | RSI > 65 = Verkaufzone")
        for d in all_data:
            c1, c2, c3 = st.columns([1, 2, 1])
            with c1: st.write(f"**{d['symbol']}**")
            with c2:
                if d['rsi'] < 35: st.success("🔥 STRONG BUY")
                elif d['rsi'] > 65: st.error("⚠️ SELL / OVERBOUGHT")
                else: st.warning("⚖️ HOLD / NEUTRAL")
            with c3: st.write(f"RSI: {d['rsi']:.1f}")
            st.divider()

    with tab_news:
        for d in all_data[:5]:
            st.subheader(f"News: {d['symbol']}")
            try:
                ticker = yf.Ticker(d['symbol'])
                news_list = ticker.news
                if news_list:
                    for n in news_list[:2]:
                        # Sicherer Zugriff auf Title und Link (Fix für KeyError)
                        title = n.get('title') or n.get('headline') or "News verfügbar"
                        link = n.get('link') or "#"
                        st.markdown(f"• [{title}]({link})")
                else:
                    st.caption("Keine aktuellen Schlagzeilen gefunden.")
            except:
                st.caption("Fehler beim Abrufen der News.")
            st.divider()
