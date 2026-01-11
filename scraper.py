import pandas as pd
from playwright.sync_api import sync_playwright
import time
import os

def login_and_scrape(email, password, symbol="ESCAR"):
    """
    Fintables'a giriş yapar ve belirtilen şirketin takas analizi sayfasındaki tabloyu çeker.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport={"width": 1280, "height": 720})
        page = context.new_page()
        
        try:
            # 1. Giriş Sayfasına git
            print("Giriş sayfasına gidiliyor...")
            page.goto("https://fintables.com/auth/login", timeout=60000, wait_until="domcontentloaded")
            
            # Yüklenmeyi bekle
            page.wait_for_timeout(2000)
            
            # 2. Giriş bilgilerini doldur
            print("Form dolduruluyor...")

            try:
                # Cookie banner/popup varsa kapatmayı dene
                if page.get_by_text("Kabul Et").is_visible():
                    page.get_by_text("Kabul Et").click()
            except:
                pass

            # E-mail alanı - Label üzerinden bul
            # HTML'de: <label>E-mail adresi</label>
            try:
                # Önce görünür olmasını bekle
                page.wait_for_selector("input[name='email']", state="visible", timeout=5000)
                
                # Label ile dene
                page.get_by_label("E-mail adresi").fill(email)
                print(f"Email yazıldı (by label)")
            except Exception as e:
                print(f"Label ile email bulunamadı, selector deneniyor... ({e})")
                # Fallback: CSS Selector
                page.fill("input[name='email']", email)
                print("Email yazıldı (by selector)")

            page.wait_for_timeout(500)

            # Şifre alanı
            # HTML'de: <label>Şifre</label>
            try:
                page.get_by_label("Şifre").fill(password)
                print("Şifre yazıldı (by label)")
            except:
                page.fill("input[name='password']", password)
                print("Şifre yazıldı (by selector)")

            # Giriş butonu
            print("Giriş yapılıyor...")
            page.keyboard.press("Enter")
            
            # Alternatif click
            try:
                page.get_by_role("button", name="Giriş yap").click(timeout=2000)
            except:
                pass
            
            # Giriş sonucunu bekle
            print("Yönlendirme bekleniyor...")
            page.wait_for_timeout(5000)

            # Hata kontrolü
            if page.is_visible("text=Hatalı") or page.is_visible(".alert-danger"):
                error_msg = "Giriş başarısız: Ekranda hata mesajı görüldü."
                print(error_msg)
                return None, error_msg

            # 3. Takas Analizi sayfasına git
            target_url = f"https://fintables.com/sirketler/{symbol}/takas-analizi"
            print(f"{target_url} adresine gidiliyor...")
            
            # Timeout'u kaldırıyoruz (veya çok yüksek veriyoruz), çünkü sayfa yüklemesi uzun sürebiliyor
            # 'commit' demek, sunucudan ilk yanıt geldiği an devam et demek.
            page.goto(target_url, timeout=90000, wait_until="commit")
            
            # Şimdi yüklenmeyi bekleyelim, ama esnek olalım
            try:
                page.wait_for_load_state("domcontentloaded", timeout=60000)
            except:
                print("Sayfa tam yüklenemedi ama devam ediliyor...")

            # Tabloyu bekle - Bazen tablo bir div içinde dinamik yüklenir
            print("Tablo aranıyor...")
            # Sabit bekleme ekleyelim, her ihtimale karşı
            page.wait_for_timeout(5000) 
            
            try:
                # Tablo elementini bekleyelim
                page.wait_for_selector("table", state="attached", timeout=15000)
                print("Tablo elementi bulundu, veri parse ediliyor...")
                
                content = page.content()
                # Debug için kaydedelim
                with open("debug_takas_page.html", "w", encoding="utf-8") as f:
                    f.write(content)
                    
                dfs = pd.read_html(content)
                
                if dfs:
                    df = dfs[0]
                    print(f"{len(df)} satır veri çekildi.")
                    return df, None
                else:
                    return None, "Tablo bulundu ama pandas ile okunamadı."
            except Exception as e:
                print(f"Tablo bulunamadı hatası: {e}")
                pass
            
            # Tablo bulunamadıysa
            error_msg = "Tablo bulunamadı. Lütfen 'debug_takas_page.html' dosyasını kontrol edin."
            print(error_msg)
            page.screenshot(path="table_not_found.png")
            with open("debug_final_state.html", "w", encoding="utf-8") as f:
                f.write(page.content())
            return None, error_msg
                
        except Exception as e:
            error_msg = f"Beklenmeyen hata: {str(e)}"
            print(error_msg)
            page.screenshot(path="exception_error.png")
            try:
                with open("debug_exception.html", "w", encoding="utf-8") as f:
                    f.write(page.content())
            except:
                pass
            return None, error_msg
        finally:
            # Tarayıcıyı hemen kapatmayalım, kullanıcı görsün diye biraz bekleyebiliriz ama
            # Streamlit tekrar çalıştırdığında sorun olmasın diye kapatmak iyidir.
            # Debug modunda olduğumuz için belki açık bırakmak isteyebiliriz ama
            # şimdilik kapatalım.
            try:
                browser.close()
            except:
                pass
