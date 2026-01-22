# Sistem Manajemen ATK & POS (Office Stationery Management)

Aplikasi SaaS-style untuk manajemen inventaris alat tulis kantor (ATK) dan Point of Sales (Kasir). Aplikasi ini mendukung **Multi-Company** (Multi-Tenant) dan **Multi-Warehouse** (Gudang Cabang), dirancang menggunakan Python Streamlit dan MySQL.

## 🚀 Fitur Utama

*   **Multi-Company Architecture**: Data terisolasi sepenuhnya berdasarkan ID Perusahaan.
*   **Role-Based Access Control**:
    *   **Admin**: Akses penuh ke Master Data, Transaksi Back Office, dan Laporan.
    *   **Cashier**: Akses khusus ke modul POS (Point of Sales).
*   **Manajemen Inventaris (Master Data)**:
    *   Produk, Kategori, Sub-Kategori, Satuan (UOM).
    *   Manajemen Partner (Vendor & Customer).
    *   **Multi-Gudang**: Melacak stok di berbagai lokasi (Gudang Utama, Toko Depan, dll).
*   **Transaksi Back Office**:
    *   **Pembelian (Purchase)**: Input stok masuk dari vendor. Otomatis menghitung **Weighted Average Cost** (Harga Rata-rata Tertimbang).
    *   **Penjualan B2B**: Penjualan grosir ke customer dengan dukungan *Term of Payment* (Jatuh Tempo).
*   **Point of Sales (POS)**:
    *   Antarmuka Kasir yang user-friendly.
    *   Pencarian barang via Nama atau SKU (Barcode).
    *   Kalkulasi total dan kembalian.
    *   Update stok real-time.
*   **Laporan**:
    *   Laporan Penjualan & Profit Estimasi.
    *   Laporan Stok & Peringatan Stok Minimum.

## 🛠️ Teknologi

*   **Frontend**: Streamlit
*   **Database**: MySQL (Production) / SQLite (Demo/Dev)
*   **ORM**: SQLAlchemy
*   **Bahasa**: Python 3.8+
*   **Libraries**: Pandas, Streamlit-Option-Menu

## 📂 Struktur Database

Aplikasi menggunakan skema relasional dengan tabel utama:
*   `companies`: Tabel induk untuk multi-tenancy.
*   `warehouses`, `users`, `products`, `stock`: Semua memiliki Foreign Key ke `companies`.
*   `transactions_head` & `transactions_detail`: Mencatat riwayat transaksi.

## ⚙️ Panduan Instalasi & Setup (Simulasi)

Ikuti langkah-langkah berikut untuk menjalankan aplikasi di lingkungan lokal Anda.

### 1. Prasyarat
Pastikan Anda telah menginstal:
*   Python 3.8 atau lebih baru.
*   MySQL Server (opsional, jika ingin menggunakan mode Production).

### 2. Clone Repository
```bash
git clone https://github.com/username/stationery-pos-system.git
cd stationery-pos-system
```

### 3. Buat Virtual Environment
Disarankan menggunakan virtual environment agar dependencies tidak tercampur.

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Mac/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Konfigurasi Database

Secara default, aplikasi dikonfigurasi untuk menggunakan **SQLite** agar bisa langsung dijalankan tanpa setup MySQL yang rumit.

**Opsi A: Menggunakan SQLite (Default - Demo)**
Tidak perlu konfigurasi tambahan. Lanjut ke langkah 6.

**Opsi B: Menggunakan MySQL (Production)**
1.  Buka `db_setup.sql` dan jalankan script tersebut di MySQL Client Anda untuk membuat database dan tabel.
2.  Buka file `database.py`.
3.  Ubah baris konfigurasi `DATABASE_URL`:
    ```python
    # Ganti ini:
    DATABASE_URL = "sqlite:///./stationery_pos.db"

    # Menjadi format MySQL:
    # DATABASE_URL = "mysql+mysqlconnector://user:password@localhost/office_stationery_db"
    ```

### 6. Inisialisasi & Seeding Data
Jalankan script `database.py` untuk membuat tabel (jika menggunakan SQLite) dan mengisi data awal (Seeding) berupa Perusahaan demo, User Admin, Gudang, dan Produk contoh.

```bash
python database.py
```
*Output:*
```text
Seeding database...
Database seeded successfully.
```

### 7. Menjalankan Aplikasi
Jalankan aplikasi menggunakan Streamlit:

```bash
streamlit run app.py
```

Aplikasi akan otomatis terbuka di browser pada alamat `http://localhost:8501`.

## 👤 Akun Demo

Setelah melakukan seeding data (Langkah 6), gunakan akun berikut untuk login:

| Role | Username | Password |
| :--- | :--- | :--- |
| **Admin** | `admin` | `password123` |
| **Kasir** | `kasir` | `password123` |

## 📝 Catatan Penting
*   **Keamanan**: Password saat ini disimpan dalam teks biasa (plain text) untuk kemudahan demo. Untuk production, **wajib** menerapkan hashing password (misalnya menggunakan `bcrypt`).
*   **Session**: Data session disimpan di memori Streamlit. Refresh halaman akan mereset state sementara (seperti keranjang belanja yang belum disimpan).

---
Developed by Jules (AI Assistant).
