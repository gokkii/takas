import streamlit as st
import pandas as pd
from scraper import login_and_scrape
from database import get_db_engine
from datetime import datetime
import os

# Sayfa Ayarları
st.set_page_config(page_title="Fintables Takas Analizi", layout="wide")

st.title("📊 Fintables Takas Analizi Dashboard")

# Yan Menü - Ayarlar
with st.sidebar:
    st.header("Ayarlar")
    # Güvenlik notu: Gerçek uygulamada st.secrets kullanılmalı
    email = st.text_input("E-posta", value="gokhangerezlioglu@hotmail.com")
    password = st.text_input("Şifre", type="password", value="GFHtct12f!")
    symbol = st.text_input("Hisse Kodu", value="ESCAR")
    
    if st.button("Verileri Çek ve Kaydet"):
        with st.spinner('Fintables\'a bağlanılıyor ve veri çekiliyor...'):
            df, error_msg = login_and_scrape(email, password, symbol)
            
            if df is not None:
                st.success("Veri başarıyla çekildi!")
                # Debug bilgisini kaldırıyoruz, kafa karıştırıyor.
                # st.write("Ham Veri Sütunları:", df.columns.tolist())
                
                try:
                    # Sütun İsimlerini Kullanıcının İstediği Gibi Sabitliyoruz
                    # Fintables'tan gelen verinin sırası:
                    # Kurum, (Boş), Yüzde, Son, Günlük, Haftalık, Aylık, 3 Aylık, 6 Aylık
                    
                    if len(df.columns) >= 9:
                        # İlk 9 sütunu al
                        df = df.iloc[:, :9]
                        
                        df.columns = [
                            "Kurum", "Bos", "Yuzde", "Son", 
                            "Gunluk", "Haftalik", "Aylik", 
                            "Uc_Aylik", "Alti_Aylik"
                        ]
                        
                        # "Bos" sütununu at
                        df = df.drop(columns=["Bos"])
                        
                        # Tipleri düzelt
                        cols_to_clean = ["Yuzde", "Son", "Gunluk", "Haftalik", "Aylik", "Uc_Aylik", "Alti_Aylik"]
                        for col in cols_to_clean:
                            # String temizliği
                            df[col] = df[col].astype(str).str.replace('%', '').str.replace('.', '').str.replace(',', '.')
                            df[col] = pd.to_numeric(df[col], errors='coerce')
                    else:
                        st.error(f"Eksik sütun verisi: {len(df.columns)} sütun bulundu, 9 bekleniyordu.")
                
                except Exception as ex:
                    st.warning(f"Veri işleme uyarısı: {ex}")
                
                # Tarih ve Hisse bilgisini ekle
                df['FetchDate'] = datetime.now()
                df['Symbol'] = symbol
                
                # Veritabanına kaydet
                engine = get_db_engine()
                try:
                    df.to_sql('takas_analizi', engine, if_exists='append', index=False)
                    st.success("Veritabanına kaydedildi.")
                except Exception as e:
                    # Sütun uyuşmazlığı varsa (Eski tablo yapısı kalmışsa)
                    if "no column named" in str(e):
                        st.warning("Veritabanı şeması eski kalmış, tablo güncelleniyor...")
                        try:
                            from sqlalchemy import text
                            with engine.connect() as conn:
                                conn.execute(text("DROP TABLE IF EXISTS takas_analizi"))
                                conn.commit() # Bazı sürümlerde gerekebilir
                            
                            # Tekrar kaydetmeyi dene
                            df.to_sql('takas_analizi', engine, if_exists='append', index=False)
                            st.success("Veritabanı şeması onarıldı ve veri kaydedildi.")
                        except Exception as retry_e:
                            st.error(f"Onarım başarısız oldu: {retry_e}")
                    else:
                        st.error(f"Veritabanı hatası: {e}")
            else:
                st.error(f"Veri çekilemedi. Hata detayı: {error_msg}")
                if error_msg and "Giriş başarısız" in str(error_msg):
                    st.warning("Giriş bilgilerinizi kontrol ediniz.")

    st.markdown("---")
    if st.button("Veritabanını Sıfırla (Eski veriler silinir!)"):
        try:
            if os.path.exists("fintables.db"):
                os.remove("fintables.db")
                st.success("Veritabanı başarıyla silindi. Şimdi verileri çekebilirsiniz.")
            else:
                st.info("Veritabanı dosyası zaten yok.")
        except Exception as e:
            st.error(f"Silme hatası: {e}")

from sqlalchemy import inspect

import google.generativeai as genai
import plotly.express as px

# Sekkmeler oluştur
tab1, tab2, tab3 = st.tabs(["📋 Veri Tablosu", "📊 Grafikler", "🤖 AI Analiz"])

try:
    engine = get_db_engine()
    
    # Tablonun varlığını kontrol et
    inspector = inspect(engine)
    if 'takas_analizi' in inspector.get_table_names():
        # Tüm veriyi oku
        # Tüm veriyi oku
        saved_df = pd.read_sql("SELECT * FROM takas_analizi ORDER BY FetchDate DESC", engine)
        
        if not saved_df.empty:
            # Veritabanındaki benzersiz hisseleri bul
            if 'Symbol' in saved_df.columns:
                available_symbols = saved_df['Symbol'].unique().tolist()
                
                # Kullanıcının yan menüde girdiği hisse varsa onu varsayılan yap
                default_ix = 0
                if symbol in available_symbols:
                    default_ix = available_symbols.index(symbol)
                
                selected_symbol_view = st.selectbox("İncelenecek Hisse (Veritabanından)", available_symbols, index=default_ix)
                
                # Seçilen hisseye göre filtrele
                filtered_df = saved_df[saved_df['Symbol'] == selected_symbol_view]
                
                # En son çekilen tarih
                latest_date = filtered_df['FetchDate'].max()
                current_df = filtered_df[filtered_df['FetchDate'] == latest_date].copy()
            else:
                st.warning("Veritabanında hisse kodu (Symbol) sütunu bulunamadı. Tüm veriler gösteriliyor.")
                current_df = saved_df
                selected_symbol_view = symbol # Fallback
            
            # --- TAB 1: Veri Tablosu ---
            with tab1:
                st.info(f"Son Güncelleme: {latest_date}")
                st.dataframe(current_df)
                
                csv = current_df.to_csv(index=False).encode('utf-8')
                st.download_button(
                    "CSV Olarak İndir",
                    csv,
                    "takas_verisi.csv",
                    "text/csv",
                    key='download-csv'
                )
            
            # --- TAB 2: Grafikler ---
            with tab2:
                st.subheader("Hisse Dağılım Grafikleri")
                
                # Sütun isimlerini tahmin etmeye çalışalım veya kullanıcıya seçtirelim.
                # Genelde: Kurum, Lot (Adet), Oran (%) vb. olur.
                # Örnek sütun kontrolü:
                numeric_cols = current_df.select_dtypes(include=['number']).columns.tolist()
                string_cols = current_df.select_dtypes(include=['object']).columns.tolist()
                
                if len(numeric_cols) > 0 and len(string_cols) > 0:
                    # Varsayılan seçimler
                    x_axis = st.selectbox("X Ekseni (Kurum vb.)", string_cols, index=0)
                    y_axis = st.selectbox("Y Ekseni (Değer)", numeric_cols, index=0)
                    
                    # İlk 10 kayıt için bar chart
                    top_df = current_df.head(15)
                    
                    fig = px.bar(top_df, x=x_axis, y=y_axis, title=f"İlk 15 Kurum - {y_axis} Dağılımı")
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Pasta grafiği
                    fig_pie = px.pie(top_df, values=y_axis, names=x_axis, title=f"İlk 15 Kurum - {y_axis} Pasta Grafiği")
                    st.plotly_chart(fig_pie, use_container_width=True)
                else:
                    st.warning("Grafik çizmek için uygun sayısal ve metin sütunları bulunamadı.")
            
            # --- TAB 3: AI Analiz ---
            with tab3:
                st.subheader("Gemini ile Takas Analizi")
                
                api_key = st.text_input("Google Gemini API Key", type="password", help="https://aistudio.google.com/app/apikey adresinden alabilirsiniz.")
                
                if api_key:
                    try:
                        genai.configure(api_key=api_key)
                        
                        # Modelleri listele
                        models = []
                        for m in genai.list_models():
                            if 'generateContent' in m.supported_generation_methods:
                                models.append(m.name)
                        
                        if not models:
                            st.error("Bu API anahtarı ile erişilebilen uygun bir model bulunamadı.")
                        else:
                            selected_model = st.selectbox("Model Seçin", models, index=0)
                            
                            if st.button("Analiz Et"):
                                try:
                                    model = genai.GenerativeModel(selected_model)
                                    
                                    # Veriyi özetleyelim
                                    data_summary = current_df.head(20).to_string()
                                    
                                    prompt = f"""
                                    Aşağıda bir şirketin takas analizi verileri (ilk 20 kurum) bulunmaktadır. 
                                    Bu verileri analiz et, önemli değişimleri, kurumların dağılımını ve dikkat çeken noktaları finansal bir bakış açısıyla yorumla.
                                    Yatırım tavsiyesi vermeden, verinin ne anlama geldiğini açıkla.
                                    Hisse Kodu: {symbol}
                                    
                                    Veri:
                                    {data_summary}
                                    """
                                    
                                    with st.spinner(f"{selected_model} düşünüyor..."):
                                        response = model.generate_content(prompt)
                                        st.markdown(response.text)
                                        
                                except Exception as e:
                                    st.error(f"Analiz Hatası: {e}")
                                    
                    except Exception as e:
                        st.error(f"API Bağlantı Hatası: {e}") 
                else:
                    st.info("Analiz yapmak için lütfen API anahtarınızı giriniz.")
                    
        else:
            st.info("Veritabanında henüz kayıtlı veri yok.")
    else:
        st.info("Henüz hiç veri çekilmediği için tablo oluşturulmadı. Lütfen yan menüden veri çekin.")
        
except Exception as e:
    st.error(f"Bir hata oluştu: {e}")
