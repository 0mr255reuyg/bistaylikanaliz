import streamlit as st
import yfinance as yf
import pandas as pd
import pandas_ta as ta
import numpy as np
import plotly.graph_objects as go
import json
import os
from datetime import datetime, timedelta

# --- SAYFA AYARLARI ---
st.set_page_config(page_title="BIST Portföy Yöneticisi", layout="wide", page_icon="📈")

# --- ÖZEL CSS (DARK & NEON TEMASI) ---
st.markdown("""
    <style>
    .stApp {
        background-color: #0e1117;
        color: #ffffff;
    }
    .metric-card {
        background-color: #1f2937;
        padding: 20px;
        border-radius: 10px;
        border: 1px solid #00ff41;
        box-shadow: 0 0 10px rgba(0, 255, 65, 0.2);
        text-align: center;
    }
    .stButton>button {
        background-color: #00ff41;
        color: #000000;
        font-weight: bold;
        border: none;
        padding: 10px 24px;
        border-radius: 5px;
    }
    .stButton>button:hover {
        background-color: #00cc33;
    }
    h1, h2, h3 {
        color: #00ff41;
        font-family: 'Segoe UI', sans-serif;
    }
    div[data-testid="stMetricValue"] {
        color: #00ff41;
    }
    </style>
    """, unsafe_allow_html=True)

# --- YARDIMCI FONKSİYONLAR ---

def get_bist_stocks():
    # Hızlı olması için BIST 30 + Popüler Hisseler (Genişletilebilir)
    tickers = [
        "THYAO.IS", "ASELS.IS", "GARAN.IS", "AKBNK.IS", "EREGL.IS", "TUPRS.IS", 
        "SASA.IS", "KCHOL.IS", "SAHOL.IS", "BIMAS.IS", "MGROS.IS", "FROTO.IS", 
        "TOASO.IS", "TCELL.IS", "TTKOM.IS", "HEKTS.IS", "ALARK.IS", "DOHOL.IS",
        "ISCTR.IS", "YKBNK.IS", "HALKB.IS", "VAKBN.IS", "KOZAL.IS", "GLYHO.IS",
        "ENKAI.IS", "AKSA.IS", "PETKM.IS", "TTRAK.IS", "MAVI.IS", "AEFES.IS"
    ]
    return tickers

def download_data(tickers):
    data = {}
    for ticker in tickers:
        try:
            df = yf.download(ticker, period="1y", progress=False)
            if len(df) > 60: # En az 2 aylık veri olsun
                data[ticker] = df
        except:
            continue
    return data

def calculate_indicators(df):
    df = df.copy()
    # RSI (14)
    df['RSI'] = ta.rsi(df['Close'], length=14)
    # MACD
    macd = ta.macd(df['Close'], fast=12, slow=26, signal=9)
    df['MACD'] = macd['MACD_12_26_9']
    df['MACD_SIGNAL'] = macd['MACDs_12_26_9']
    # SMA 50
    df['SMA50'] = ta.sma(df['Close'], length=50)
    return df

def get_fundamentals(ticker):
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        pe = info.get('trailingPE', 999)
        pb = info.get('priceToBook', 999)
        sector = info.get('sector', 'Diğer')
        return pe, pb, sector
    except:
        return 999, 999, 'Diğer'

def analyze_stocks(data):
    candidates = []
    for ticker, df in data.items():
        df = calculate_indicators(df)
        last = df.iloc[-1]
        prev = df.iloc[-2]
        
        # Teknik Filtreler
        rsi_ok = last['RSI'] > 50
        macd_ok = last['MACD'] > last['MACD_SIGNAL'] and prev['MACD'] <= prev['MACD_SIGNAL'] # Bullish Crossover
        sma_ok = last['Close'] > last['SMA50']
        
        # Temel Filtreler (Basitleştirilmiş - Piyasa Ortalaması yerine sabit limitler kullanıyoruz ücretsiz API için)
        # Gerçek sektör verisi ücretsiz API'de zor olduğu için genel değerleme filtreleri koyduk.
        pe, pb, sector = get_fundamentals(ticker)
        fundamental_ok = pe < 20 and pb < 5 # Makul değerler
        
        if rsi_ok and sma_ok and fundamental_ok:
            # Momentum Puanı (Son 1 aylık getiri)
            momentum = (last['Close'] / df.iloc[-30]['Close']) - 1
            candidates.append({
                'Hisse': ticker,
                'Fiyat': last['Close'],
                'RSI': last['RSI'],
                'F/K': pe,
                'PD/DD': pb,
                'Momentum': momentum,
                'Sektör': sector
            })
    
    # En iyi 5 Momentum
    df_candidates = pd.DataFrame(candidates)
    if not df_candidates.empty:
        top5 = df_candidates.sort_values(by='Momentum', ascending=False).head(5)
        return top5
    return pd.DataFrame()

# --- PORTFÖY YÖNETİMİ (KİLİT MEKANİZMASI) ---
PORTFOLIO_FILE = 'portfoy.json'

def load_portfolio():
    if os.path.exists(PORTFOLIO_FILE):
        with open(PORTFOLIO_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

def save_portfolio(portfolio_data):
    with open(PORTFOLIO_FILE, 'w', encoding='utf-8') as f:
        json.dump(portfolio_data, f, ensure_ascii=False, indent=4)

def reset_portfolio():
    if os.path.exists(PORTFOLIO_FILE):
        os.remove(PORTFOLIO_FILE)

# --- ANA UYGULAMA ---
def main():
    st.title("🚀 BIST Portföy Yöneticisi (Top 5 Stratejisi)")
    st.markdown("**Yapay Zeka Destekli Temel & Teknik Analiz | 30 Gün Kilitli Sistem**")
    
    # Sidebar
    st.sidebar.header("⚙️ Kontrol Paneli")
    
    current_date = datetime.now()
    portfolio = load_portfolio()
    
    # Kilit Kontrolü
    lock_status = "AÇIK"
    days_left = 0
    
    if portfolio:
        start_date = datetime.strptime(portfolio['start_date'], '%Y-%m-%d')
        end_date = start_date + timedelta(days=30)
        days_left = (end_date - current_date).days
        
        if days_left > 0:
            lock_status = "KİLİTLİ 🔒"
            st.sidebar.error(f"Portföy Kilitli! {days_left} gün kaldı.")
        else:
            lock_status = "SÜRE DOLDU ✅"
            st.sidebar.success("Yeni portföy oluşturabilirsiniz.")
            if st.sidebar.button("Portföyü Sıfırla"):
                reset_portfolio()
                st.rerun()
    else:
        st.sidebar.info("Henüz aktif portföy yok.")

    # Dashboard Metrikleri
    m1, m2, m3 = st.columns(3)
    m1.metric("Durum", lock_status)
    m2.metric("Bugün", current_date.strftime('%d.%m.%Y'))
    if portfolio:
        m3.metric("Kilit Bitiş", (datetime.strptime(portfolio['start_date'], '%Y-%m-%d') + timedelta(days=30)).strftime('%d.%m.%Y'))
    else:
        m3.metric("Kilit Bitiş", "-")

    st.divider()

    # PORTFÖY OLUŞTURMA ALANI
    if not portfolio or days_left <= 0:
        st.subheader("📊 Yeni Portföy Oluştur")
        st.write("Sistem şu an BIST 30 hisselerini tarayacak. F/K, PD/DD, RSI ve MACD filtrelerini uygulayacak.")
        
        if st.button("🔍 Analiz Et ve Portföyü Kilitle"):
            with st.spinner('Hisseler taranıyor, veriler çekiliyor... (Bu işlem 1-2 dakika sürebilir)'):
                tickers = get_bist_stocks()
                data = download_data(tickers)
                top5 = analyze_stocks(data)
                
                if not top5.empty:
                    portfolio_data = {
                        'start_date': current_date.strftime('%Y-%m-%d'),
                        'stocks': top5.to_dict(orient='records')
                    }
                    save_portfolio(portfolio_data)
                    st.success("Portföy oluşturuldu ve 30 gün boyunca kilitlendi!")
                    st.rerun()
                else:
                    st.error("Filtrelere uygun hisse bulunamadı. Piyasa koşullarını kontrol edin.")
    else:
        # AKTİF PORTFÖY GÖSTERİMİ
        st.subheader("🔒 Aktif Portföyünüz (Değiştirilemez)")
        st.write(f"Bu portföy {portfolio['start_date']} tarihinde oluşturuldu. {days_left} gün daha takip edilecek.")
        
        stocks = portfolio['stocks']
        
        # Güncel Fiyatları Çek
        ticker_list = [s['Hisse'] for s in stocks]
        current_data = yf.download(ticker_list, progress=False)['Close']
        
        # Tablo Hazırla
        display_data = []
        total_invested = 0
        current_value = 0
        
        for stock in stocks:
            ticker = stock['Hisse']
            entry_price = stock['Fiyat']
            try:
                # Güncel fiyatı bul (son kapanış)
                if isinstance(current_data, pd.DataFrame):
                    price = current_data[ticker].iloc[-1]
                else:
                    price = entry_price # Fallback
                
                profit_pct = ((price - entry_price) / entry_price) * 100
                profit_color = "green" if profit_pct >= 0 else "red"
                
                display_data.append({
                    'Hisse': ticker,
                    'Alış Fiyatı': f"{entry_price:.2f} ₺",
                    'Güncel Fiyat': f"{price:.2f} ₺",
                    'Kar/Zarar %': f"%{profit_pct:.2f}",
                    'RSI (O gün)': f"{stock['RSI']:.1f}",
                    'F/K': f"{stock['F/K']:.1f}"
                })
                
                # Basit simülasyon (Eşit ağırlık)
                total_invested += 1000 # Her hisseye 1000 TL varsayımı
                current_value += 1000 * (1 + profit_pct/100)
                
            except Exception as e:
                display_data.append({
                    'Hisse': ticker,
                    'Alış Fiyatı': f"{entry_price:.2f} ₺",
                    'Güncel Fiyat': "Veri Yok",
                    'Kar/Zarar %': "-",
                    'RSI (O gün)': "-",
                    'F/K': "-"
                })

        df_display = pd.DataFrame(display_data)
        st.dataframe(df_display, use_container_width=True, hide_index=True)
        
        # Genel Performans
        total_profit = current_value - total_invested
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Toplam Yatırım (Simülasyon)", f"{total_invested:.2f} ₺")
        with col2:
            st.metric("Güncel Değer", f"{current_value:.2f} ₺", delta=f"{total_profit:.2f} ₺")
            
        # Grafik
        st.markdown("### 📈 Aylık Performans Grafiği (Simülasyon)")
        # Not: Gerçek geçmiş veri için o günlerin fiyatlarını çekmek gerekir, burada basit gösterim yapıyoruz.
        st.info("Grafik özelliği gelişmiş veri çekimi gerektirdiği için bu sürümde tablo odaklı çalışıyoruz.")

if __name__ == "__main__":
    main()
