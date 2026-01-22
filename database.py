import os
import sqlalchemy
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, DateTime, Enum, Text, UniqueConstraint
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from datetime import datetime

# --- Configuration ---
# Use SQLite for Sandbox, can be switched to MySQL Connection String
# MySQL Format: "mysql+mysqlconnector://user:password@host/dbname"
DATABASE_URL = "sqlite:///./stationery_pos.db"

Base = declarative_base()

# --- Models ---

class Company(Base):
    __tablename__ = 'companies'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    address = Column(Text)
    logo_url = Column(String(500))
    created_at = Column(DateTime, default=datetime.now)

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(Enum('admin', 'cashier', name='role_enum'), nullable=False)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

    __table_args__ = (UniqueConstraint('username', 'company_id', name='unique_user_company'),)

class Warehouse(Base):
    __tablename__ = 'warehouses'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    location = Column(Text)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

class Category(Base):
    __tablename__ = 'categories'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

class Subcategory(Base):
    __tablename__ = 'subcategories'
    id = Column(Integer, primary_key=True, autoincrement=True)
    category_id = Column(Integer, ForeignKey('categories.id'), nullable=False)
    name = Column(String(100), nullable=False)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

class UOM(Base):
    __tablename__ = 'uom'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

class Partner(Base):
    __tablename__ = 'partners'
    id = Column(Integer, primary_key=True, autoincrement=True)
    type = Column(Enum('vendor', 'customer', name='partner_type_enum'), nullable=False)
    name = Column(String(255), nullable=False)
    phone = Column(String(50))
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

class Product(Base):
    __tablename__ = 'products'
    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(100), nullable=False)
    name = Column(String(255), nullable=False)
    category_id = Column(Integer, ForeignKey('categories.id'))
    uom_id = Column(Integer, ForeignKey('uom.id'))
    price_buy = Column(Float, default=0.00)
    price_sell = Column(Float, default=0.00)
    stock_min = Column(Integer, default=0)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

    category = relationship("Category")
    uom = relationship("UOM")

    __table_args__ = (UniqueConstraint('sku', 'company_id', name='unique_sku_company'),)

class Stock(Base):
    __tablename__ = 'stock'
    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id'), nullable=False)
    qty = Column(Integer, default=0)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

    __table_args__ = (UniqueConstraint('product_id', 'warehouse_id', name='unique_stock_loc'),)

class TransactionHead(Base):
    __tablename__ = 'transactions_head'
    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_no = Column(String(100), nullable=False)
    type = Column(Enum('IN', 'OUT', name='trx_type_enum'), nullable=False)
    date = Column(DateTime, default=datetime.now)
    partner_id = Column(Integer, ForeignKey('partners.id'))
    user_id = Column(Integer, ForeignKey('users.id'))
    warehouse_id = Column(Integer, ForeignKey('warehouses.id'))
    total_amount = Column(Float, default=0.00)
    payment_method = Column(String(50))
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)

class TransactionDetail(Base):
    __tablename__ = 'transactions_detail'
    id = Column(Integer, primary_key=True, autoincrement=True)
    head_id = Column(Integer, ForeignKey('transactions_head.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    qty = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    subtotal = Column(Float, nullable=False)


# --- Database Operations ---

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def init_db():
    """Initializes the database schema."""
    Base.metadata.create_all(bind=engine)

def get_db_session():
    """Returns a new session."""
    return SessionLocal()

def seed_db():
    """Seeds the database with initial data if it's empty."""
    session = SessionLocal()
    try:
        # Check if company exists
        if session.query(Company).count() == 0:
            print("Seeding database...")

            # 1. Company
            company = Company(name="PT. Alat Tulis Makmur", address="Jl. Jendral Sudirman No. 1, Jakarta", logo_url="")
            session.add(company)
            session.flush() # Get ID

            # 2. Users (Admin & Cashier)
            admin = User(username="admin", password="password123", role="admin", company_id=company.id)
            cashier = User(username="kasir", password="password123", role="cashier", company_id=company.id)
            session.add_all([admin, cashier])

            # 3. Warehouse
            wh_main = Warehouse(name="Gudang Utama", location="Lantai 1", company_id=company.id)
            wh_store = Warehouse(name="Toko Depan", location="Lantai Dasar", company_id=company.id)
            session.add_all([wh_main, wh_store])
            session.flush()

            # 4. Categories & UOM
            cat1 = Category(name="Kertas", company_id=company.id)
            cat2 = Category(name="Alat Tulis", company_id=company.id)
            session.add_all([cat1, cat2])

            uom1 = UOM(name="Rim", company_id=company.id)
            uom2 = UOM(name="Pcs", company_id=company.id)
            uom3 = UOM(name="Box", company_id=company.id)
            session.add_all([uom1, uom2, uom3])
            session.flush()

            # 5. Partners
            vendor = Partner(type="vendor", name="CV. Supplier Kertas", phone="08123456789", company_id=company.id)
            customer = Partner(type="customer", name="Budi Santoso", phone="08987654321", company_id=company.id)
            session.add_all([vendor, customer])
            session.flush()

            # 6. Products
            prod1 = Product(sku="A4-70", name="Kertas A4 70gsm", category_id=cat1.id, uom_id=uom1.id,
                            price_buy=45000, price_sell=55000, stock_min=10, company_id=company.id)
            prod2 = Product(sku="PEN-BP", name="Pulpen Standard", category_id=cat2.id, uom_id=uom3.id,
                            price_buy=25000, price_sell=35000, stock_min=5, company_id=company.id)
            session.add_all([prod1, prod2])
            session.flush()

            # 7. Initial Stock
            stock1 = Stock(product_id=prod1.id, warehouse_id=wh_main.id, qty=100, company_id=company.id)
            stock2 = Stock(product_id=prod2.id, warehouse_id=wh_store.id, qty=50, company_id=company.id)
            session.add_all([stock1, stock2])

            session.commit()
            print("Database seeded successfully.")
        else:
            print("Database already contains data.")
    except Exception as e:
        session.rollback()
        print(f"Error seeding database: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    init_db()
    seed_db()
