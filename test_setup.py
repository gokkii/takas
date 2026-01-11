from database import init_db
from scraper import login_and_scrape
import sys

try:
    print("Veritabanı başlatılıyor...")
    init_db()
    print("Veritabanı başarıyla başlatıldı.")
    
    print("Modüller başarıyla import edildi.")
except Exception as e:
    print(f"Hata oluştu: {e}")
    sys.exit(1)
