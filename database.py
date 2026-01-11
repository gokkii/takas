from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime

Base = declarative_base()

class TakasData(Base):
    __tablename__ = 'takas_data'
    
    id = Column(Integer, primary_key=True)
    kurum = Column(String)
    tarih = Column(DateTime, default=datetime.utcnow)
    # Fintables takas tablosundaki sütunlara göre dinamik olarak genişletilebilir
    # Ancak basitlik için ham veriyi olduğu gibi veya temel sütunları saklayacağız
    # Örnek sütunlar (sayfadaki yapıya göre değişebilir, şimdilik genel tutalım)
    # Genelde: Kurum, Lot, Yüzde, Değişim vb. olur.
    # Sayfadan çekilen dataframe'i doğrudan kaydetmek için pandas to_sql kullanacağız,
    # bu yüzden bu model sınıfını manuel insert gerekirse diye tutuyoruz.
    
def get_db_engine():
    # Veritabanı dosyasını proje dizininde oluşturur
    return create_engine('sqlite:///fintables.db')

def init_db():
    engine = get_db_engine()
    Base.metadata.create_all(engine)
