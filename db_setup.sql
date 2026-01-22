-- Database Creation Script for Office Stationery Management & POS System
-- Database: MySQL

CREATE DATABASE IF NOT EXISTS office_stationery_db;
USE office_stationery_db;

-- 1. Companies Table (Root table for multi-tenancy)
CREATE TABLE IF NOT EXISTS companies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    address TEXT,
    logo_url VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL,
    password VARCHAR(255) NOT NULL, -- In production, use hashed passwords
    role ENUM('admin', 'cashier') NOT NULL,
    company_id INT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    UNIQUE KEY unique_user_company (username, company_id)
);

-- 3. Warehouses Table (New: Support for multiple warehouses)
CREATE TABLE IF NOT EXISTS warehouses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    location TEXT,
    company_id INT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- 4. Categories Table
CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    company_id INT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- 5. Subcategories Table
CREATE TABLE IF NOT EXISTS subcategories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    company_id INT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- 6. UOM (Unit of Measure) Table
CREATE TABLE IF NOT EXISTS uom (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    company_id INT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- 7. Partners Table (Vendors and Customers)
CREATE TABLE IF NOT EXISTS partners (
    id INT AUTO_INCREMENT PRIMARY KEY,
    type ENUM('vendor', 'customer') NOT NULL,
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(50),
    company_id INT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- 8. Products Table
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    category_id INT,
    uom_id INT,
    price_buy DECIMAL(15, 2) DEFAULT 0.00, -- Weighted Average Cost
    price_sell DECIMAL(15, 2) DEFAULT 0.00,
    stock_min INT DEFAULT 0,
    company_id INT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    FOREIGN KEY (uom_id) REFERENCES uom(id) ON DELETE SET NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    UNIQUE KEY unique_sku_company (sku, company_id)
);

-- 9. Stock Table (Updated for Multi-Warehouse)
CREATE TABLE IF NOT EXISTS stock (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    warehouse_id INT NOT NULL,
    qty INT DEFAULT 0,
    company_id INT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    UNIQUE KEY unique_stock_loc (product_id, warehouse_id)
);

-- 10. Transactions Head Table
CREATE TABLE IF NOT EXISTS transactions_head (
    id INT AUTO_INCREMENT PRIMARY KEY,
    invoice_no VARCHAR(100) NOT NULL,
    type ENUM('IN', 'OUT') NOT NULL, -- IN = Purchase, OUT = Sale
    date DATETIME DEFAULT CURRENT_TIMESTAMP,
    partner_id INT,
    user_id INT,
    warehouse_id INT, -- Source/Dest Warehouse
    total_amount DECIMAL(15, 2) DEFAULT 0.00,
    payment_method VARCHAR(50), -- Cash, Transfer, Credit (Term)
    company_id INT NOT NULL,
    FOREIGN KEY (partner_id) REFERENCES partners(id) ON DELETE SET NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE SET NULL,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
);

-- 11. Transactions Detail Table
CREATE TABLE IF NOT EXISTS transactions_detail (
    id INT AUTO_INCREMENT PRIMARY KEY,
    head_id INT NOT NULL,
    product_id INT NOT NULL,
    qty INT NOT NULL,
    price DECIMAL(15, 2) NOT NULL, -- Buy Price (for IN) or Sell Price (for OUT)
    subtotal DECIMAL(15, 2) NOT NULL,
    FOREIGN KEY (head_id) REFERENCES transactions_head(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);
