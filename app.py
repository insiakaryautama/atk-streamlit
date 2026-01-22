import streamlit as st
import pandas as pd
from sqlalchemy import text
from datetime import datetime
import time

# Import Database functions
from database import get_db_session, init_db, seed_db, User, Company, Product, Category, UOM, Partner, Stock, Warehouse, TransactionHead, TransactionDetail

# --- Constants & Config ---
PAGE_TITLE = "Sistem Manajemen ATK & POS"
PAGE_ICON = "🛒"

st.set_page_config(page_title=PAGE_TITLE, page_icon=PAGE_ICON, layout="wide")

# --- Helper Functions ---
def get_session():
    return get_db_session()

def login_user(username, password):
    session = get_session()
    user = session.query(User).filter(User.username == username, User.password == password).first()
    session.close()
    return user

def get_companies():
    session = get_session()
    companies = session.query(Company).all()
    session.close()
    return companies

def get_user_role():
    return st.session_state.get("role", None)

def check_login():
    if "user_id" not in st.session_state:
        st.session_state.user_id = None
        st.session_state.role = None
        st.session_state.company_id = None
        st.session_state.username = None

    if st.session_state.user_id is None:
        login_page()
        return False
    return True

def logout():
    st.session_state.user_id = None
    st.session_state.role = None
    st.session_state.company_id = None
    st.session_state.username = None
    st.rerun()

# --- Pages ---

def reports_page():
    st.title("Laporan Bisnis")

    tab1, tab2 = st.tabs(["Laporan Penjualan", "Laporan Stok"])
    session = get_session()
    company_id = st.session_state.company_id

    # --- Tab 1: Sales Report ---
    with tab1:
        st.subheader("Laporan Penjualan")

        # Filter Date
        col1, col2 = st.columns(2)
        start_date = col1.date_input("Mulai Tanggal", datetime.now())
        end_date = col2.date_input("Sampai Tanggal", datetime.now())

        if start_date and end_date:
            # Convert to datetime for filtering
            start_dt = datetime.combine(start_date, datetime.min.time())
            end_dt = datetime.combine(end_date, datetime.max.time())

            # Query Transactions Head (Type OUT)
            sales = session.query(TransactionHead).filter(
                TransactionHead.type == 'OUT',
                TransactionHead.company_id == company_id,
                TransactionHead.date >= start_dt,
                TransactionHead.date <= end_dt
            ).all()

            if sales:
                data = []
                total_sales = 0
                total_profit = 0

                for s in sales:
                    # Get details for profit calc
                    details = session.query(TransactionDetail).filter(TransactionDetail.head_id == s.id).all()
                    cost_of_goods = 0
                    for d in details:
                         # For Profit, we need the Cost Price at time of sale.
                         # Ideally, we should store cost_price in transaction_detail.
                         # But our schema only stores 'price' which is sell price for OUT.
                         # We'll use current Master Price Buy as approximation or fetch product
                         prod = session.query(Product).get(d.product_id)
                         cost = prod.price_buy * d.qty
                         cost_of_goods += cost

                    profit = s.total_amount - cost_of_goods
                    total_sales += s.total_amount
                    total_profit += profit

                    data.append({
                        "Invoice": s.invoice_no,
                        "Tanggal": s.date,
                        "Total": s.total_amount,
                        "Profit (Est)": profit
                    })

                # Metrics
                m1, m2 = st.columns(2)
                m1.metric("Total Penjualan", f"Rp {total_sales:,.0f}")
                m2.metric("Total Profit (Est)", f"Rp {total_profit:,.0f}")

                st.dataframe(pd.DataFrame(data))
            else:
                st.info("Tidak ada data penjualan pada periode ini.")

    # --- Tab 2: Stock Report ---
    with tab2:
        st.subheader("Laporan Stok")

        stocks = session.query(Stock).filter(Stock.company_id == company_id).all()
        data_stock = []
        for s in stocks:
            prod = session.query(Product).get(s.product_id)
            wh = session.query(Warehouse).get(s.warehouse_id)

            status = "Aman"
            if s.qty <= prod.stock_min:
                status = "Low Stock"

            data_stock.append({
                "Gudang": wh.name,
                "SKU": prod.sku,
                "Nama Barang": prod.name,
                "Qty": s.qty,
                "Min Stok": prod.stock_min,
                "Status": status
            })

        df_stock = pd.DataFrame(data_stock)

        # Highlight low stock
        if not df_stock.empty:
            st.dataframe(df_stock.style.apply(lambda x: ['background-color: #ffcccc' if x.Status == "Low Stock" else '' for i in x], axis=1))
        else:
            st.info("Belum ada data stok.")

    session.close()

def pos_page():
    # Full Screen / Wide Layout
    st.title("Point of Sales (Kasir)")

    session = get_session()
    company_id = st.session_state.company_id
    user_id = st.session_state.user_id

    # 1. Select Warehouse (Required to know stock)
    warehouses = session.query(Warehouse).filter(Warehouse.company_id == company_id).all()
    wh_options = {w.name: w.id for w in warehouses}

    if "pos_wh_id" not in st.session_state:
        # Default to first one or force selection
        st.session_state.pos_wh_id = warehouses[0].id if warehouses else None

    selected_wh_name = st.selectbox("Lokasi Toko/Gudang", list(wh_options.keys()) if wh_options else [],
                                    index=0 if wh_options else None)

    if selected_wh_name:
        st.session_state.pos_wh_id = wh_options[selected_wh_name]

    wh_id = st.session_state.pos_wh_id

    col_left, col_right = st.columns([2, 1])

    # --- Left: Product Catalog ---
    with col_left:
        st.subheader("Cari Barang")
        search_term = st.text_input("Scan Barcode / Nama Barang", "")

        # Filter products
        query = session.query(Product).filter(Product.company_id == company_id)
        if search_term:
            query = query.filter((Product.name.ilike(f"%{search_term}%")) | (Product.sku.ilike(f"%{search_term}%")))

        products = query.limit(20).all()

        # Display as Grid or List
        for p in products:
            # Get current stock in this warehouse
            stock_entry = session.query(Stock).filter(Stock.product_id == p.id, Stock.warehouse_id == wh_id).first()
            current_stock = stock_entry.qty if stock_entry else 0

            with st.container(border=True):
                c1, c2, c3 = st.columns([3, 1, 1])
                c1.write(f"**{p.name}** ({p.sku})")
                c1.caption(f"Stok: {current_stock}")
                c2.write(f"Rp {p.price_sell:,.0f}")
                if c3.button("Tambah", key=f"add_pos_{p.id}"):
                    # Add to POS Cart
                    if "pos_cart" not in st.session_state:
                        st.session_state.pos_cart = []

                    # Check if already exists
                    found = False
                    for item in st.session_state.pos_cart:
                        if item["product_id"] == p.id:
                            item["qty"] += 1
                            item["subtotal"] = item["qty"] * item["price"]
                            found = True
                            break
                    if not found:
                        st.session_state.pos_cart.append({
                            "product_id": p.id,
                            "sku": p.sku,
                            "name": p.name,
                            "price": p.price_sell,
                            "qty": 1,
                            "subtotal": p.price_sell
                        })
                    st.rerun()

    # --- Right: Cart & Checkout ---
    with col_right:
        st.subheader("Keranjang Belanja")
        if "pos_cart" not in st.session_state:
            st.session_state.pos_cart = []

        cart_df = pd.DataFrame(st.session_state.pos_cart)

        if not cart_df.empty:
            # Editable Cart?
            # For simplicity, just show table and delete button
            for i, item in enumerate(st.session_state.pos_cart):
                cols = st.columns([3, 1, 1])
                cols[0].write(f"{item['name']} x {item['qty']}")
                cols[1].write(f"{item['subtotal']:,.0f}")
                if cols[2].button("X", key=f"del_{i}"):
                    st.session_state.pos_cart.pop(i)
                    st.rerun()

            total_bill = sum(item["subtotal"] for item in st.session_state.pos_cart)
            st.markdown("---")
            st.metric("Total Tagihan", f"Rp {total_bill:,.0f}")

            # Payment
            with st.form("pay_form"):
                cash_in = st.number_input("Uang Tunai", min_value=0.0)
                pay_btn = st.form_submit_button("BAYAR (F2)")

                if pay_btn:
                    if cash_in < total_bill:
                        st.error("Uang kurang!")
                    else:
                        # Process Transaction
                        try:
                            # 1. Head
                            trx = TransactionHead(
                                invoice_no=f"POS-{int(time.time())}",
                                type="OUT",
                                user_id=user_id,
                                warehouse_id=wh_id,
                                total_amount=total_bill,
                                payment_method="CASH",
                                company_id=company_id
                            )
                            session.add(trx)
                            session.flush()

                            # 2. Detail & Stock
                            for item in st.session_state.pos_cart:
                                session.add(TransactionDetail(
                                    head_id=trx.id,
                                    product_id=item["product_id"],
                                    qty=item["qty"],
                                    price=item["price"],
                                    subtotal=item["subtotal"]
                                ))

                                stock = session.query(Stock).filter(Stock.product_id == item["product_id"], Stock.warehouse_id == wh_id).first()
                                if stock:
                                    stock.qty -= item["qty"]
                                else:
                                    session.add(Stock(product_id=item["product_id"], warehouse_id=wh_id, qty=-item["qty"], company_id=company_id))

                            session.commit()
                            change = cash_in - total_bill
                            st.success(f"Pembayaran Berhasil! Kembalian: Rp {change:,.0f}")
                            st.balloons()
                            st.session_state.pos_cart = []
                            time.sleep(3)
                            st.rerun()

                        except Exception as e:
                            session.rollback()
                            st.error(f"Error: {e}")

        else:
            st.info("Keranjang kosong")

    session.close()

def transactions_page():
    st.title("Transaksi Back Office")

    tab1, tab2 = st.tabs(["Pembelian (IN)", "Penjualan B2B (OUT)"])
    session = get_session()
    company_id = st.session_state.company_id
    user_id = st.session_state.user_id

    # Common Data
    warehouses = session.query(Warehouse).filter(Warehouse.company_id == company_id).all()
    wh_options = {w.name: w.id for w in warehouses}

    products = session.query(Product).filter(Product.company_id == company_id).all()
    prod_options = {f"{p.sku} - {p.name}": p for p in products}

    # --- Tab 1: Pembelian (Purchase) ---
    with tab1:
        st.subheader("Pembelian Barang (Purchase)")

        # Temp Cart for Purchase
        if "trx_in_cart" not in st.session_state:
            st.session_state.trx_in_cart = []

        col1, col2 = st.columns(2)
        vendors = session.query(Partner).filter(Partner.type == 'vendor', Partner.company_id == company_id).all()
        vendor_opts = {v.name: v.id for v in vendors}

        sel_vendor_name = col1.selectbox("Vendor", list(vendor_opts.keys()) if vendor_opts else [])
        sel_wh_name = col2.selectbox("Gudang Tujuan", list(wh_options.keys()) if wh_options else [], key="wh_in")

        st.markdown("---")

        # Add Item Form
        c1, c2, c3, c4 = st.columns([3, 1, 2, 1])
        sel_prod_key = c1.selectbox("Pilih Produk", list(prod_options.keys()) if prod_options else [], key="prod_in")
        qty_in = c2.number_input("Qty", min_value=1, value=1, key="qty_in")

        # Get default buy price
        default_price = 0.0
        if sel_prod_key:
             default_price = prod_options[sel_prod_key].price_buy

        price_in = c3.number_input("Harga Beli (Satuan)", min_value=0.0, value=default_price, step=100.0, key="price_in")

        if c4.button("Tambah", key="add_in"):
            if sel_prod_key:
                prod = prod_options[sel_prod_key]
                st.session_state.trx_in_cart.append({
                    "product_id": prod.id,
                    "sku": prod.sku,
                    "name": prod.name,
                    "qty": qty_in,
                    "price": price_in,
                    "subtotal": qty_in * price_in
                })

        # Show Cart
        if st.session_state.trx_in_cart:
            df_cart = pd.DataFrame(st.session_state.trx_in_cart)
            st.table(df_cart[["sku", "name", "qty", "price", "subtotal"]])

            total_trx = df_cart["subtotal"].sum()
            st.write(f"**Total: Rp {total_trx:,.2f}**")

            if st.button("Simpan Transaksi Pembelian"):
                if not sel_vendor_name or not sel_wh_name:
                    st.error("Pilih Vendor dan Gudang.")
                else:
                    try:
                        wh_id = wh_options[sel_wh_name]
                        vend_id = vendor_opts[sel_vendor_name]

                        # Create Head
                        trx_head = TransactionHead(
                            invoice_no=f"INV-IN-{int(time.time())}",
                            type="IN",
                            partner_id=vend_id,
                            user_id=user_id,
                            warehouse_id=wh_id,
                            total_amount=total_trx,
                            company_id=company_id
                        )
                        session.add(trx_head)
                        session.flush() # Get ID

                        for item in st.session_state.trx_in_cart:
                            # 1. Detail
                            det = TransactionDetail(
                                head_id=trx_head.id,
                                product_id=item["product_id"],
                                qty=item["qty"],
                                price=item["price"],
                                subtotal=item["subtotal"]
                            )
                            session.add(det)

                            # 2. Update Stock
                            stock = session.query(Stock).filter(
                                Stock.product_id == item["product_id"],
                                Stock.warehouse_id == wh_id,
                                Stock.company_id == company_id
                            ).first()

                            current_qty = 0
                            if stock:
                                current_qty = stock.qty
                                stock.qty += item["qty"]
                            else:
                                stock = Stock(
                                    product_id=item["product_id"],
                                    warehouse_id=wh_id,
                                    qty=item["qty"],
                                    company_id=company_id
                                )
                                session.add(stock)

                            # 3. Update Weighted Average Cost
                            # Formula: ((OldQty * OldCost) + (NewQty * NewCost)) / (OldQty + NewQty)
                            # Note: We use global price_buy from master as the "Average Cost" reference
                            prod_master = session.query(Product).get(item["product_id"])
                            old_cost = prod_master.price_buy

                            # Total stock across all warehouses for this product (to be accurate for avg cost)
                            # But standard is usually per accounting logic. Let's use simple logic:
                            # We assume prod_master.price_buy is the CURRENT average cost.
                            # We need total qty across company to do it perfectly, or just use the current purchase
                            # Let's approximate: NewAvg = ((CurrentGlobalQty * OldCost) + (InQty * InPrice)) / ...

                            # Let's count total stock first
                            all_stocks = session.query(Stock).filter(Stock.product_id == prod_master.id).all()
                            total_global_qty = sum([s.qty for s in all_stocks]) # This includes the just added qty if flushed? No, not flushed yet or handled above.
                            # The 'stock' object above is attached to session.

                            # It's safer to calculate based on values before this transaction:
                            prev_global_qty = total_global_qty - (0 if stock in all_stocks else 0) # Logic bit complex with ORM session state.

                            # Simplified:
                            # New Cost = ((Old Cost * Old Qty) + (New Price * New Qty)) / (Old Qty + New Qty)
                            # Note: If Old Qty < 0, handle gracefully.

                            # Re-query simplified total qty (excluding current addition roughly)
                            # Actually, let's just take the current master price and assume it applies to all existing stock?
                            # Proper way:
                            # 1. Get current total value = sum(qty * cost) -> We only have unit cost in master.
                            # 2. Add incoming value.
                            # 3. Divide by new total qty.

                            # Implementation:
                            # We will use the 'stock.qty' (before update) as local, but we need global.
                            # Let's assume price_buy IS the weighted average.

                            # Total existing inventory value = price_buy * total_existing_qty
                            # New value = item['price'] * item['qty']
                            # New Average = (Total Inv Value + New Value) / (Total Existing Qty + New Qty)

                            total_existing_qty_query = session.query(Stock).filter(Stock.product_id == item['product_id']).all()
                            total_existing_qty = sum([s.qty for s in total_existing_qty_query])
                            # Note: The 'stock' object we just modified (stock.qty += ...) might be dirty in session.
                            # Since we haven't committed, and SQLAlchemy session identity map...
                            # stock.qty is already updated in memory? Yes.
                            # So total_existing_qty includes the new qty? Yes, because 'stock' is in the list 'all_stocks'.

                            # So: total_existing_qty is the NEW total.
                            # The added value is item['qty'] * item['price'].
                            # The old value was (total_existing_qty - item['qty']) * old_cost.

                            qty_new = item['qty']
                            qty_old = total_existing_qty - qty_new

                            if qty_old < 0: qty_old = 0 # Should not happen unless negative stock allowed

                            new_total_val = (qty_old * old_cost) + (qty_new * item['price'])
                            new_total_qty = qty_old + qty_new

                            if new_total_qty > 0:
                                new_avg_cost = new_total_val / new_total_qty
                                prod_master.price_buy = new_avg_cost

                        session.commit()
                        st.success("Transaksi Pembelian Berhasil Disimpan!")
                        st.session_state.trx_in_cart = []
                        st.rerun()
                    except Exception as e:
                        session.rollback()
                        st.error(f"Terjadi kesalahan: {e}")

    # --- Tab 2: Penjualan B2B (Sales) ---
    with tab2:
        st.subheader("Penjualan B2B (Sales)")

        if "trx_out_cart" not in st.session_state:
            st.session_state.trx_out_cart = []

        col1, col2 = st.columns(2)
        customers = session.query(Partner).filter(Partner.type == 'customer', Partner.company_id == company_id).all()
        cust_opts = {c.name: c.id for c in customers}

        sel_cust_name = col1.selectbox("Customer", list(cust_opts.keys()) if cust_opts else [])
        sel_wh_out = col2.selectbox("Dari Gudang", list(wh_options.keys()) if wh_options else [], key="wh_out")

        # Payment Terms
        pay_terms = ["Cash", "Net 7", "Net 14", "Net 30", "Net 60"]
        sel_term = st.selectbox("Term of Payment", pay_terms)

        st.markdown("---")

        # Add Item Form
        c1, c2, c3, c4 = st.columns([3, 1, 2, 1])
        sel_prod_out_key = c1.selectbox("Pilih Produk", list(prod_options.keys()) if prod_options else [], key="prod_out")
        qty_out = c2.number_input("Qty", min_value=1, value=1, key="qty_out")

        default_sell = 0.0
        if sel_prod_out_key:
            default_sell = prod_options[sel_prod_out_key].price_sell

        price_out = c3.number_input("Harga Jual", min_value=0.0, value=default_sell, step=100.0, key="price_out")

        if c4.button("Tambah", key="add_out"):
            if sel_prod_out_key:
                prod = prod_options[sel_prod_out_key]
                st.session_state.trx_out_cart.append({
                    "product_id": prod.id,
                    "sku": prod.sku,
                    "name": prod.name,
                    "qty": qty_out,
                    "price": price_out,
                    "subtotal": qty_out * price_out
                })

        # Show Cart
        if st.session_state.trx_out_cart:
            df_cart_out = pd.DataFrame(st.session_state.trx_out_cart)
            st.table(df_cart_out[["sku", "name", "qty", "price", "subtotal"]])

            total_out = df_cart_out["subtotal"].sum()
            st.write(f"**Total: Rp {total_out:,.2f}**")

            if st.button("Simpan Transaksi Penjualan"):
                if not sel_cust_name or not sel_wh_out:
                    st.error("Pilih Customer dan Gudang.")
                else:
                    try:
                        wh_id = wh_options[sel_wh_out]
                        cust_id = cust_opts[sel_cust_name]

                        trx_head = TransactionHead(
                            invoice_no=f"INV-OUT-{int(time.time())}",
                            type="OUT",
                            partner_id=cust_id,
                            user_id=user_id,
                            warehouse_id=wh_id,
                            total_amount=total_out,
                            payment_method=sel_term,
                            company_id=company_id
                        )
                        session.add(trx_head)
                        session.flush()

                        for item in st.session_state.trx_out_cart:
                            # 1. Detail
                            session.add(TransactionDetail(
                                head_id=trx_head.id,
                                product_id=item["product_id"],
                                qty=item["qty"],
                                price=item["price"],
                                subtotal=item["subtotal"]
                            ))

                            # 2. Update Stock (Decrement)
                            stock = session.query(Stock).filter(
                                Stock.product_id == item["product_id"],
                                Stock.warehouse_id == wh_id,
                                Stock.company_id == company_id
                            ).first()

                            if stock and stock.qty >= item["qty"]:
                                stock.qty -= item["qty"]
                            else:
                                # Allow negative stock? Or raise error?
                                # Warning but allow for now, or create negative stock entry
                                if not stock:
                                    stock = Stock(product_id=item["product_id"], warehouse_id=wh_id, qty=0, company_id=company_id)
                                    session.add(stock)
                                stock.qty -= item["qty"]

                        session.commit()
                        st.success("Transaksi Penjualan Berhasil!")
                        st.session_state.trx_out_cart = []
                        st.rerun()
                    except Exception as e:
                        session.rollback()
                        st.error(f"Error: {e}")

    session.close()

def master_data_page():
    st.title("Master Data")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Produk", "Gudang", "Kategori & Satuan", "Partner", "Perusahaan"])

    session = get_session()
    company_id = st.session_state.company_id

    # --- Tab 1: Products ---
    with tab1:
        st.subheader("Manajemen Produk")

        # Add Product Form
        with st.expander("Tambah / Edit Produk"):
            with st.form("product_form"):
                col1, col2 = st.columns(2)
                sku = col1.text_input("SKU / Kode Barang")
                name = col2.text_input("Nama Barang")

                categories = session.query(Category).filter(Category.company_id == company_id).all()
                uoms = session.query(UOM).filter(UOM.company_id == company_id).all()

                cat_options = {c.name: c.id for c in categories}
                uom_options = {u.name: u.id for u in uoms}

                col3, col4 = st.columns(2)
                cat_name = col3.selectbox("Kategori", list(cat_options.keys()) if cat_options else [])
                uom_name = col4.selectbox("Satuan (UOM)", list(uom_options.keys()) if uom_options else [])

                col5, col6 = st.columns(2)
                price_buy = col5.number_input("Harga Beli (Avg)", min_value=0.0, step=100.0)
                price_sell = col6.number_input("Harga Jual", min_value=0.0, step=100.0)
                stock_min = st.number_input("Stok Minimum", min_value=0)

                submitted_prod = st.form_submit_button("Simpan Produk")
                if submitted_prod:
                    if not sku or not name:
                        st.error("SKU dan Nama Barang wajib diisi.")
                    else:
                        existing = session.query(Product).filter(Product.sku == sku, Product.company_id == company_id).first()
                        cat_id = cat_options.get(cat_name)
                        uom_id = uom_options.get(uom_name)

                        if existing:
                            existing.name = name
                            existing.category_id = cat_id
                            existing.uom_id = uom_id
                            existing.price_buy = price_buy
                            existing.price_sell = price_sell
                            existing.stock_min = stock_min
                            st.success(f"Produk {sku} berhasil diupdate.")
                        else:
                            new_prod = Product(
                                sku=sku, name=name, category_id=cat_id, uom_id=uom_id,
                                price_buy=price_buy, price_sell=price_sell, stock_min=stock_min,
                                company_id=company_id
                            )
                            session.add(new_prod)
                            st.success(f"Produk {sku} berhasil ditambahkan.")
                        session.commit()
                        st.rerun()

        # List Products
        products = session.query(Product).filter(Product.company_id == company_id).all()
        data = []
        for p in products:
            c_name = next((c.name for c in categories if c.id == p.category_id), "-")
            u_name = next((u.name for u in uoms if u.id == p.uom_id), "-")
            data.append([p.sku, p.name, c_name, u_name, p.price_buy, p.price_sell, p.stock_min])

        df_prod = pd.DataFrame(data, columns=["SKU", "Nama", "Kategori", "Satuan", "Harga Beli", "Harga Jual", "Min Stok"])
        st.dataframe(df_prod, use_container_width=True)

    # --- Tab 2: Warehouses ---
    with tab2:
        st.subheader("Manajemen Gudang")
        with st.form("wh_form"):
            wh_name = st.text_input("Nama Gudang")
            wh_loc = st.text_input("Lokasi")
            sub_wh = st.form_submit_button("Tambah Gudang")
            if sub_wh and wh_name:
                session.add(Warehouse(name=wh_name, location=wh_loc, company_id=company_id))
                session.commit()
                st.success("Gudang berhasil ditambahkan")
                st.rerun()

        warehouses = session.query(Warehouse).filter(Warehouse.company_id == company_id).all()
        st.dataframe(pd.DataFrame([(w.name, w.location) for w in warehouses], columns=["Nama", "Lokasi"]), use_container_width=True)

    # --- Tab 3: Categories & UOM ---
    with tab3:
        # Split into columns for Category, Subcategory, UOM
        col_cat, col_sub, col_uom = st.columns(3)

        with col_cat:
            st.markdown("#### Kategori")
            with st.form("cat_form"):
                c_name = st.text_input("Nama Kategori")
                if st.form_submit_button("Simpan Kategori") and c_name:
                    session.add(Category(name=c_name, company_id=company_id))
                    session.commit()
                    st.rerun()
            cats = session.query(Category).filter(Category.company_id == company_id).all()
            st.table(pd.DataFrame([c.name for c in cats], columns=["Nama Kategori"]))

        with col_sub:
            st.markdown("#### Sub Kategori")
            # Need categories for dropdown
            cat_map = {c.name: c.id for c in cats}

            with st.form("subcat_form"):
                sc_cat_name = st.selectbox("Induk Kategori", list(cat_map.keys()) if cat_map else [])
                sc_name = st.text_input("Nama Sub Kategori")
                if st.form_submit_button("Simpan Sub Kategori"):
                    if sc_name and sc_cat_name:
                         from database import Subcategory # Ensure import
                         session.add(Subcategory(
                             name=sc_name,
                             category_id=cat_map[sc_cat_name],
                             company_id=company_id
                         ))
                         session.commit()
                         st.rerun()
                    else:
                        st.error("Pilih Kategori dan isi Nama Sub.")

            # List Subcategories
            # We need to join manually or query
            from database import Subcategory
            subcats = session.query(Subcategory).filter(Subcategory.company_id == company_id).all()

            # Helper to find cat name
            sub_data = []
            for sc in subcats:
                p_cat = next((c.name for c in cats if c.id == sc.category_id), "-")
                sub_data.append([p_cat, sc.name])

            st.table(pd.DataFrame(sub_data, columns=["Induk", "Sub Kategori"]))

        with col_uom:
            st.markdown("#### Satuan (UOM)")
            with st.form("uom_form"):
                u_name = st.text_input("Nama Satuan")
                if st.form_submit_button("Simpan Satuan") and u_name:
                    session.add(UOM(name=u_name, company_id=company_id))
                    session.commit()
                    st.rerun()
            uoms = session.query(UOM).filter(UOM.company_id == company_id).all()
            st.table(pd.DataFrame([u.name for u in uoms], columns=["Nama Satuan"]))

    # --- Tab 4: Partners ---
    with tab4:
        st.subheader("Partner (Vendor / Customer)")
        with st.form("partner_form"):
            col1, col2 = st.columns(2)
            p_type = col1.selectbox("Tipe", ["vendor", "customer"])
            p_name = col2.text_input("Nama Partner")
            p_phone = st.text_input("No. Telepon")
            if st.form_submit_button("Simpan Partner") and p_name:
                session.add(Partner(type=p_type, name=p_name, phone=p_phone, company_id=company_id))
                session.commit()
                st.success("Partner ditambahkan")
                st.rerun()

        partners = session.query(Partner).filter(Partner.company_id == company_id).all()
        st.dataframe(pd.DataFrame([(p.type, p.name, p.phone) for p in partners], columns=["Tipe", "Nama", "Telepon"]), use_container_width=True)

    # --- Tab 5: Company Settings ---
    with tab5:
        st.subheader("Pengaturan Perusahaan")
        comp = session.query(Company).filter(Company.id == company_id).first()
        if comp:
            with st.form("comp_form"):
                new_name = st.text_input("Nama Perusahaan", value=comp.name)
                new_addr = st.text_area("Alamat", value=comp.address)
                if st.form_submit_button("Update Profil"):
                    comp.name = new_name
                    comp.address = new_addr
                    session.commit()
                    st.success("Profil diperbarui")
                    st.rerun()

    session.close()

def login_page():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.title(f"{PAGE_ICON} {PAGE_TITLE}")
        st.subheader("Login")

        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Masuk")

            if submitted:
                user = login_user(username, password)
                if user:
                    st.session_state.user_id = user.id
                    st.session_state.username = user.username
                    st.session_state.role = user.role
                    st.session_state.company_id = user.company_id
                    st.success(f"Selamat datang, {user.username}!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Username atau Password salah.")

        st.info("Demo Account: admin / password123")

def sidebar_menu():
    from streamlit_option_menu import option_menu

    role = st.session_state.role

    with st.sidebar:
        st.write(f"Logged in as: **{st.session_state.username}** ({role.upper()})")

        options = ["Dashboard", "POS (Kasir)"]
        icons = ["house", "cart"]

        if role == "admin":
            options.extend(["Transaksi", "Master Data", "Laporan"])
            icons.extend(["arrow-left-right", "database", "file-bar-graph"])

        selected = option_menu(
            "Menu Utama",
            options,
            icons=icons,
            menu_icon="cast",
            default_index=0,
        )

        if st.button("Logout", type="primary"):
            logout()

    return selected

# --- Main App ---
def main():
    if not check_login():
        return

    selected_page = sidebar_menu()

    if selected_page == "Dashboard":
        st.title("Dashboard")
        st.write("Selamat datang di Sistem Manajemen ATK.")
    elif selected_page == "POS (Kasir)":
        pos_page()
    elif selected_page == "Transaksi":
        transactions_page()
    elif selected_page == "Master Data":
        master_data_page()
    elif selected_page == "Laporan":
        reports_page()

if __name__ == "__main__":
    main()
