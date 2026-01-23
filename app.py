import streamlit as st
import pandas as pd
from sqlalchemy import text, func
from datetime import datetime, timedelta
import time
import plotly.express as px
import plotly.graph_objects as go
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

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

# --- Export Functions ---
def export_to_excel(df, sheet_name="Data", company_name="", report_title=""):
    """Export DataFrame to Excel with formatting"""
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # Write company info and title
        start_row = 0
        if company_name:
            pd.DataFrame([["Perusahaan:", company_name]]).to_excel(
                writer, sheet_name=sheet_name, index=False, header=False, startrow=start_row
            )
            start_row += 1
        
        if report_title:
            pd.DataFrame([[report_title]]).to_excel(
                writer, sheet_name=sheet_name, index=False, header=False, startrow=start_row
            )
            start_row += 1
        
        pd.DataFrame([["Tanggal Export:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")]]).to_excel(
            writer, sheet_name=sheet_name, index=False, header=False, startrow=start_row
        )
        start_row += 2
        
        # Write data
        df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=start_row)
        
        # Format worksheet
        worksheet = writer.sheets[sheet_name]
        
        # Auto-adjust column widths
        for idx, col in enumerate(df.columns, 1):
            max_length = max(
                df[col].astype(str).apply(len).max(),
                len(str(col))
            ) + 2
            worksheet.column_dimensions[chr(64 + idx)].width = min(max_length, 50)
    
    output.seek(0)
    return output

def export_sales_to_pdf(data_list, total_sales, total_profit, company_name, start_date, end_date):
    """Export sales report to PDF"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=18)
    
    elements = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.grey,
        spaceAfter=20,
        alignment=TA_CENTER
    )
    
    # Header
    elements.append(Paragraph(company_name, title_style))
    elements.append(Paragraph("LAPORAN PENJUALAN", styles['Heading2']))
    elements.append(Paragraph(f"Periode: {start_date.strftime('%d/%m/%Y')} - {end_date.strftime('%d/%m/%Y')}", subtitle_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Summary table
    summary_data = [
        ['Ringkasan Laporan'],
        ['Total Penjualan:', f"Rp {total_sales:,.0f}"],
        ['Total Profit (Est):', f"Rp {total_profit:,.0f}"],
        ['Margin Profit:', f"{(total_profit/total_sales*100 if total_sales > 0 else 0):.2f}%"]
    ]
    
    summary_table = Table(summary_data, colWidths=[3*inch, 2.5*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f77b4')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
    ]))
    
    elements.append(summary_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Detail table
    elements.append(Paragraph("Detail Transaksi", styles['Heading3']))
    elements.append(Spacer(1, 0.1*inch))
    
    # Prepare data
    table_data = [['No', 'Invoice', 'Tanggal', 'Total', 'Profit (Est)']]
    
    for idx, item in enumerate(data_list, 1):
        table_data.append([
            str(idx),
            item['Invoice'],
            item['Tanggal'].strftime('%d/%m/%Y %H:%M'),
            f"Rp {item['Total']:,.0f}",
            f"Rp {item['Profit (Est)']:,.0f}"
        ])
    
    detail_table = Table(table_data, colWidths=[0.5*inch, 1.5*inch, 1.8*inch, 1.5*inch, 1.5*inch])
    detail_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))
    
    elements.append(detail_table)
    
    # Footer
    elements.append(Spacer(1, 0.3*inch))
    footer_text = f"Dicetak pada: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
    elements.append(Paragraph(footer_text, subtitle_style))
    
    doc.build(elements)
    buffer.seek(0)
    return buffer

def export_stock_to_pdf(data_list, company_name):
    """Export stock report to PDF"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=18)
    
    elements = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.grey,
        spaceAfter=20,
        alignment=TA_CENTER
    )
    
    # Header
    elements.append(Paragraph(company_name, title_style))
    elements.append(Paragraph("LAPORAN STOK BARANG", styles['Heading2']))
    elements.append(Paragraph(f"Per Tanggal: {datetime.now().strftime('%d/%m/%Y %H:%M')}", subtitle_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Summary
    total_items = len(data_list)
    low_stock = len([d for d in data_list if d['Status'] == 'Low Stock'])
    
    summary_data = [
        ['Ringkasan Stok'],
        ['Total Item:', str(total_items)],
        ['Low Stock:', str(low_stock)],
        ['Stok Aman:', str(total_items - low_stock)]
    ]
    
    summary_table = Table(summary_data, colWidths=[3*inch, 2.5*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f77b4')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
    ]))
    
    elements.append(summary_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Detail table
    elements.append(Paragraph("Detail Stok", styles['Heading3']))
    elements.append(Spacer(1, 0.1*inch))
    
    table_data = [['No', 'Gudang', 'SKU', 'Nama Barang', 'Qty', 'Min', 'Status']]
    
    for idx, item in enumerate(data_list, 1):
        table_data.append([
            str(idx),
            item['Gudang'],
            item['SKU'],
            item['Nama Barang'][:30],  # Limit length
            str(item['Qty']),
            str(item['Min Stok']),
            item['Status']
        ])
    
    detail_table = Table(table_data, colWidths=[0.4*inch, 1*inch, 1*inch, 2.2*inch, 0.6*inch, 0.6*inch, 1*inch])
    detail_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 7),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))
    
    elements.append(detail_table)
    
    # Footer
    elements.append(Spacer(1, 0.3*inch))
    footer_text = f"Dicetak pada: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
    elements.append(Paragraph(footer_text, subtitle_style))
    
    doc.build(elements)
    buffer.seek(0)
    return buffer

# --- Dashboard Page ---
def dashboard_page():
    st.title("📊 Dashboard - Sistem Manajemen ATK & POS")
    
    session = get_session()
    company_id = st.session_state.company_id
    
    # Get company info
    company = session.query(Company).get(company_id)
    st.markdown(f"### {company.name}")
    
    # Date range selector
    col_d1, col_d2 = st.columns(2)
    with col_d1:
        date_range = st.selectbox("Periode", ["Hari Ini", "7 Hari Terakhir", "30 Hari Terakhir", "Bulan Ini", "Tahun Ini"])
    
    # Calculate date range
    today = datetime.now()
    if date_range == "Hari Ini":
        start_date = datetime.combine(today.date(), datetime.min.time())
        end_date = datetime.combine(today.date(), datetime.max.time())
    elif date_range == "7 Hari Terakhir":
        start_date = today - timedelta(days=7)
        end_date = today
    elif date_range == "30 Hari Terakhir":
        start_date = today - timedelta(days=30)
        end_date = today
    elif date_range == "Bulan Ini":
        start_date = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end_date = today
    else:  # Tahun Ini
        start_date = today.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end_date = today
    
    # --- Key Metrics ---
    st.markdown("---")
    
    # Calculate metrics
    # Total Pemasukan (Sales/OUT transactions)
    sales_transactions = session.query(TransactionHead).filter(
        TransactionHead.type == 'OUT',
        TransactionHead.company_id == company_id,
        TransactionHead.date >= start_date,
        TransactionHead.date <= end_date
    ).all()
    
    total_pemasukan = sum([t.total_amount for t in sales_transactions])
    total_transaksi_jual = len(sales_transactions)
    
    # Total Pengeluaran (Purchase/IN transactions)
    purchase_transactions = session.query(TransactionHead).filter(
        TransactionHead.type == 'IN',
        TransactionHead.company_id == company_id,
        TransactionHead.date >= start_date,
        TransactionHead.date <= end_date
    ).all()
    
    total_pengeluaran = sum([t.total_amount for t in purchase_transactions])
    total_transaksi_beli = len(purchase_transactions)
    
    # Profit estimation (Revenue - Cost of Goods)
    total_profit = 0
    for sale in sales_transactions:
        details = session.query(TransactionDetail).filter(TransactionDetail.head_id == sale.id).all()
        cost_of_goods = 0
        for d in details:
            prod = session.query(Product).get(d.product_id)
            if prod:
                cost_of_goods += prod.price_buy * d.qty
        total_profit += (sale.total_amount - cost_of_goods)
    
    # Total Products
    total_products = session.query(Product).filter(Product.company_id == company_id).count()
    
    # Low Stock Items
    low_stock_count = 0
    stocks = session.query(Stock).filter(Stock.company_id == company_id).all()
    for s in stocks:
        prod = session.query(Product).get(s.product_id)
        if prod and s.qty <= prod.stock_min:
            low_stock_count += 1
    
    # Display Metrics in Columns
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="💰 Total Pemasukan",
            value=f"Rp {total_pemasukan:,.0f}",
            delta=f"{total_transaksi_jual} transaksi"
        )
    
    with col2:
        st.metric(
            label="💸 Total Pengeluaran",
            value=f"Rp {total_pengeluaran:,.0f}",
            delta=f"{total_transaksi_beli} transaksi"
        )
    
    with col3:
        st.metric(
            label="📈 Profit (Estimasi)",
            value=f"Rp {total_profit:,.0f}",
            delta=f"{((total_profit/total_pemasukan*100) if total_pemasukan > 0 else 0):.1f}% margin" if total_pemasukan > 0 else "0%"
        )
    
    with col4:
        st.metric(
            label="📦 Total Produk",
            value=total_products,
            delta=f"{low_stock_count} low stock" if low_stock_count > 0 else "Stok Aman",
            delta_color="inverse" if low_stock_count > 0 else "normal"
        )
    
    st.markdown("---")
    
    # --- Charts Section ---
    col_chart1, col_chart2 = st.columns(2)
    
    with col_chart1:
        st.subheader("📊 Penjualan Harian")
        
        # Group sales by date
        sales_by_date = {}
        for sale in sales_transactions:
            date_key = sale.date.strftime("%Y-%m-%d")
            if date_key not in sales_by_date:
                sales_by_date[date_key] = 0
            sales_by_date[date_key] += sale.total_amount
        
        if sales_by_date:
            df_sales = pd.DataFrame(list(sales_by_date.items()), columns=['Tanggal', 'Total'])
            df_sales['Tanggal'] = pd.to_datetime(df_sales['Tanggal'])
            df_sales = df_sales.sort_values('Tanggal')
            
            fig_sales = px.line(df_sales, x='Tanggal', y='Total', 
                               markers=True,
                               title="Trend Penjualan",
                               labels={'Total': 'Total (Rp)', 'Tanggal': 'Tanggal'})
            fig_sales.update_traces(line_color='#1f77b4', line_width=3)
            st.plotly_chart(fig_sales, use_container_width=True)
        else:
            st.info("Belum ada data penjualan pada periode ini")
    
    with col_chart2:
        st.subheader("🏆 Top 5 Produk Terlaris")
        
        # Get best selling products
        product_sales = {}
        for sale in sales_transactions:
            details = session.query(TransactionDetail).filter(TransactionDetail.head_id == sale.id).all()
            for d in details:
                if d.product_id not in product_sales:
                    product_sales[d.product_id] = {'qty': 0, 'revenue': 0}
                product_sales[d.product_id]['qty'] += d.qty
                product_sales[d.product_id]['revenue'] += d.subtotal
        
        if product_sales:
            top_products = []
            for pid, data in sorted(product_sales.items(), key=lambda x: x[1]['qty'], reverse=True)[:5]:
                prod = session.query(Product).get(pid)
                if prod:
                    top_products.append({
                        'Produk': prod.name,
                        'Terjual': data['qty'],
                        'Revenue': data['revenue']
                    })
            
            if top_products:
                df_top = pd.DataFrame(top_products)
                fig_top = px.bar(df_top, x='Terjual', y='Produk', 
                                orientation='h',
                                title="Produk Terlaris (Qty)",
                                labels={'Terjual': 'Jumlah Terjual', 'Produk': 'Nama Produk'},
                                color='Terjual',
                                color_continuous_scale='Blues')
                st.plotly_chart(fig_top, use_container_width=True)
            else:
                st.info("Belum ada data produk terlaris")
        else:
            st.info("Belum ada data produk terlaris")
    
    # --- Additional Row of Charts ---
    col_chart3, col_chart4 = st.columns(2)
    
    with col_chart3:
        st.subheader("🔄 Perbandingan Pemasukan vs Pengeluaran")
        
        df_comparison = pd.DataFrame({
            'Kategori': ['Pemasukan', 'Pengeluaran', 'Profit'],
            'Jumlah': [total_pemasukan, total_pengeluaran, total_profit]
        })
        
        fig_comp = go.Figure(data=[
            go.Bar(name='Jumlah', x=df_comparison['Kategori'], y=df_comparison['Jumlah'],
                  marker_color=['#2ecc71', '#e74c3c', '#3498db'])
        ])
        fig_comp.update_layout(title="Ringkasan Keuangan", yaxis_title="Jumlah (Rp)")
        st.plotly_chart(fig_comp, use_container_width=True)
    
    with col_chart4:
        st.subheader("📋 Status Stok Produk")
        
        stock_status = {'Stok Aman': 0, 'Low Stock': 0, 'Out of Stock': 0}
        for s in stocks:
            prod = session.query(Product).get(s.product_id)
            if prod:
                if s.qty == 0:
                    stock_status['Out of Stock'] += 1
                elif s.qty <= prod.stock_min:
                    stock_status['Low Stock'] += 1
                else:
                    stock_status['Stok Aman'] += 1
        
        df_stock_status = pd.DataFrame(list(stock_status.items()), columns=['Status', 'Jumlah'])
        
        fig_stock = px.pie(df_stock_status, values='Jumlah', names='Status',
                          title="Distribusi Status Stok",
                          color='Status',
                          color_discrete_map={'Stok Aman': '#2ecc71', 
                                             'Low Stock': '#f39c12', 
                                             'Out of Stock': '#e74c3c'})
        st.plotly_chart(fig_stock, use_container_width=True)
    
    # --- Recent Transactions Table ---
    st.markdown("---")
    st.subheader("📝 Transaksi Terakhir")
    
    recent_transactions = session.query(TransactionHead).filter(
        TransactionHead.company_id == company_id
    ).order_by(TransactionHead.date.desc()).limit(10).all()
    
    if recent_transactions:
        trx_data = []
        for trx in recent_transactions:
            partner = session.query(Partner).get(trx.partner_id) if trx.partner_id else None
            trx_data.append({
                'Invoice': trx.invoice_no,
                'Tanggal': trx.date.strftime("%Y-%m-%d %H:%M"),
                'Tipe': '🛒 Penjualan' if trx.type == 'OUT' else '📥 Pembelian',
                'Partner': partner.name if partner else '-',
                'Total': f"Rp {trx.total_amount:,.0f}"
            })
        
        st.dataframe(pd.DataFrame(trx_data), use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada transaksi")
    
    session.close()

# --- Pages ---

def reports_page():
    st.title("Laporan Bisnis")

    tab1, tab2 = st.tabs(["Laporan Penjualan", "Laporan Stok"])
    session = get_session()
    company_id = st.session_state.company_id
    
    # Get company info for export
    company = session.query(Company).get(company_id)
    company_name = company.name if company else "Perusahaan"

    # --- Tab 1: Sales Report ---
    with tab1:
        st.subheader("Laporan Penjualan")

        # Filter Date
        col1, col2 = st.columns(2)
        start_date = col1.date_input("Mulai Tanggal", datetime.now(), key="sales_start")
        end_date = col2.date_input("Sampai Tanggal", datetime.now(), key="sales_end")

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

                # Display data
                df_sales = pd.DataFrame(data)
                st.dataframe(df_sales)
                
                # Export Buttons
                st.markdown("---")
                st.subheader("📥 Export Laporan")
                
                col_exp1, col_exp2 = st.columns(2)
                
                with col_exp1:
                    # Export to Excel
                    df_export = df_sales.copy()
                    df_export['Tanggal'] = df_export['Tanggal'].dt.strftime('%Y-%m-%d %H:%M:%S')
                    df_export['Total'] = df_export['Total'].apply(lambda x: f"Rp {x:,.0f}")
                    df_export['Profit (Est)'] = df_export['Profit (Est)'].apply(lambda x: f"Rp {x:,.0f}")
                    
                    excel_buffer = export_to_excel(
                        df_export,
                        sheet_name="Laporan Penjualan",
                        company_name=company_name,
                        report_title=f"Laporan Penjualan ({start_date.strftime('%d/%m/%Y')} - {end_date.strftime('%d/%m/%Y')})"
                    )
                    
                    st.download_button(
                        label="📊 Download Excel",
                        data=excel_buffer,
                        file_name=f"Laporan_Penjualan_{start_date.strftime('%Y%m%d')}-{end_date.strftime('%Y%m%d')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                
                with col_exp2:
                    # Export to PDF
                    pdf_buffer = export_sales_to_pdf(data, total_sales, total_profit, company_name, start_date, end_date)
                    
                    st.download_button(
                        label="📄 Download PDF",
                        data=pdf_buffer,
                        file_name=f"Laporan_Penjualan_{start_date.strftime('%Y%m%d')}-{end_date.strftime('%Y%m%d')}.pdf",
                        mime="application/pdf",
                        use_container_width=True
                    )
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
            
            # Export Buttons
            st.markdown("---")
            st.subheader("📥 Export Laporan")
            
            col_exp1, col_exp2 = st.columns(2)
            
            with col_exp1:
                # Export to Excel
                excel_buffer = export_to_excel(
                    df_stock,
                    sheet_name="Laporan Stok",
                    company_name=company_name,
                    report_title=f"Laporan Stok Barang (Per {datetime.now().strftime('%d/%m/%Y')})"
                )
                
                st.download_button(
                    label="📊 Download Excel",
                    data=excel_buffer,
                    file_name=f"Laporan_Stok_{datetime.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
            
            with col_exp2:
                # Export to PDF
                pdf_buffer = export_stock_to_pdf(data_stock, company_name)
                
                st.download_button(
                    label="📄 Download PDF",
                    data=pdf_buffer,
                    file_name=f"Laporan_Stok_{datetime.now().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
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

    tab1, tab2, tab3 = st.tabs(["Pembelian (IN)", "Penjualan B2B (OUT)", "Riwayat Transaksi"])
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

    # --- Tab 3: Riwayat Transaksi ---
    with tab3:
        st.subheader("📜 Riwayat Transaksi")
        
        # Filter Section
        col_f1, col_f2, col_f3 = st.columns(3)
        
        with col_f1:
            filter_type = st.selectbox(
                "Tipe Transaksi",
                ["Semua", "Pembelian (IN)", "Penjualan (OUT)"],
                key="filter_type"
            )
        
        with col_f2:
            date_from = st.date_input("Dari Tanggal", value=datetime.now() - timedelta(days=30))
        
        with col_f3:
            date_to = st.date_input("Sampai Tanggal", value=datetime.now())
        
        # Search
        search_invoice = st.text_input("🔍 Cari Invoice No", key="search_invoice")
        
        st.markdown("---")
        
        # Build query
        query = session.query(TransactionHead).filter(
            TransactionHead.company_id == company_id
        )
        
        # Apply filters
        if filter_type == "Pembelian (IN)":
            query = query.filter(TransactionHead.type == 'IN')
        elif filter_type == "Penjualan (OUT)":
            query = query.filter(TransactionHead.type == 'OUT')
        
        # Date filter
        if date_from:
            start_dt = datetime.combine(date_from, datetime.min.time())
            query = query.filter(TransactionHead.date >= start_dt)
        
        if date_to:
            end_dt = datetime.combine(date_to, datetime.max.time())
            query = query.filter(TransactionHead.date <= end_dt)
        
        # Search filter
        if search_invoice:
            query = query.filter(TransactionHead.invoice_no.ilike(f"%{search_invoice}%"))
        
        # Order by newest first
        transactions = query.order_by(TransactionHead.date.desc()).all()
        
        # Display summary
        st.info(f"Ditemukan **{len(transactions)}** transaksi")
        
        if transactions:
            # Prepare data for table
            trx_list = []
            for trx in transactions:
                partner = session.query(Partner).get(trx.partner_id) if trx.partner_id else None
                warehouse = session.query(Warehouse).get(trx.warehouse_id) if trx.warehouse_id else None
                user = session.query(User).get(trx.user_id) if trx.user_id else None
                
                trx_list.append({
                    "ID": trx.id,
                    "Invoice": trx.invoice_no,
                    "Tanggal": trx.date.strftime("%Y-%m-%d %H:%M:%S"),
                    "Tipe": "🛒 Penjualan" if trx.type == 'OUT' else "📥 Pembelian",
                    "Partner": partner.name if partner else "-",
                    "Gudang": warehouse.name if warehouse else "-",
                    "Total": f"Rp {trx.total_amount:,.0f}",
                    "User": user.username if user else "-"
                })
            
            df_trx = pd.DataFrame(trx_list)
            
            # Display table with selection
            st.dataframe(
                df_trx[["Invoice", "Tanggal", "Tipe", "Partner", "Gudang", "Total", "User"]],
                use_container_width=True,
                hide_index=True
            )
            
            st.markdown("---")
            st.subheader("📋 Detail Transaksi")
            
            # Select transaction to view detail
            invoice_options = {t["Invoice"]: t["ID"] for t in trx_list}
            selected_invoice = st.selectbox(
                "Pilih Invoice untuk melihat detail",
                options=list(invoice_options.keys()),
                key="selected_invoice"
            )
            
            if selected_invoice:
                trx_id = invoice_options[selected_invoice]
                trx_detail = session.query(TransactionHead).get(trx_id)
                
                if trx_detail:
                    # Display transaction header info
                    col_d1, col_d2, col_d3 = st.columns(3)
                    
                    with col_d1:
                        st.markdown(f"**Invoice:** {trx_detail.invoice_no}")
                        st.markdown(f"**Tanggal:** {trx_detail.date.strftime('%Y-%m-%d %H:%M:%S')}")
                    
                    with col_d2:
                        trx_type = "🛒 Penjualan (OUT)" if trx_detail.type == 'OUT' else "📥 Pembelian (IN)"
                        st.markdown(f"**Tipe:** {trx_type}")
                        
                        partner = session.query(Partner).get(trx_detail.partner_id) if trx_detail.partner_id else None
                        partner_type = "Customer" if trx_detail.type == 'OUT' else "Vendor"
                        st.markdown(f"**{partner_type}:** {partner.name if partner else '-'}")
                    
                    with col_d3:
                        warehouse = session.query(Warehouse).get(trx_detail.warehouse_id) if trx_detail.warehouse_id else None
                        st.markdown(f"**Gudang:** {warehouse.name if warehouse else '-'}")
                        
                        if trx_detail.payment_method:
                            st.markdown(f"**Payment:** {trx_detail.payment_method}")
                    
                    st.markdown("---")
                    
                    # Get transaction details (items)
                    details = session.query(TransactionDetail).filter(
                        TransactionDetail.head_id == trx_detail.id
                    ).all()
                    
                    if details:
                        st.markdown("**Item Transaksi:**")
                        
                        detail_data = []
                        total_items = 0
                        total_qty = 0
                        
                        for idx, d in enumerate(details, 1):
                            product = session.query(Product).get(d.product_id)
                            
                            detail_data.append({
                                "No": idx,
                                "SKU": product.sku if product else "-",
                                "Nama Produk": product.name if product else "-",
                                "Qty": d.qty,
                                "Harga Satuan": f"Rp {d.price:,.0f}",
                                "Subtotal": f"Rp {d.subtotal:,.0f}"
                            })
                            
                            total_items += 1
                            total_qty += d.qty
                        
                        df_detail = pd.DataFrame(detail_data)
                        st.dataframe(df_detail, use_container_width=True, hide_index=True)
                        
                        # Summary
                        st.markdown("---")
                        col_s1, col_s2, col_s3 = st.columns(3)
                        
                        with col_s1:
                            st.metric("Total Item", total_items)
                        
                        with col_s2:
                            st.metric("Total Qty", total_qty)
                        
                        with col_s3:
                            st.metric("Total Transaksi", f"Rp {trx_detail.total_amount:,.0f}")
                        
                        # Calculate profit if sales
                        if trx_detail.type == 'OUT':
                            cost_total = 0
                            for d in details:
                                product = session.query(Product).get(d.product_id)
                                if product:
                                    cost_total += product.price_buy * d.qty
                            
                            profit = trx_detail.total_amount - cost_total
                            margin = (profit / trx_detail.total_amount * 100) if trx_detail.total_amount > 0 else 0
                            
                            st.markdown("---")
                            st.markdown("**Analisis Profit (Estimasi):**")
                            col_p1, col_p2, col_p3 = st.columns(3)
                            
                            with col_p1:
                                st.metric("HPP (Cost)", f"Rp {cost_total:,.0f}")
                            
                            with col_p2:
                                st.metric("Profit", f"Rp {profit:,.0f}")
                            
                            with col_p3:
                                st.metric("Margin", f"{margin:.1f}%")
                    else:
                        st.warning("Tidak ada detail item untuk transaksi ini")
        else:
            st.info("Tidak ada transaksi ditemukan dengan filter yang dipilih")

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
        st.markdown("---")
        st.markdown("#### Daftar Produk")
        
        products = session.query(Product).filter(Product.company_id == company_id).all()
        
        if products:
            for p in products:
                c_name = next((c.name for c in categories if c.id == p.category_id), "-")
                u_name = next((u.name for u in uoms if u.id == p.uom_id), "-")
                
                col_info, col_action = st.columns([5, 1])
                
                with col_info:
                    st.markdown(f"**{p.sku}** - {p.name} | Kategori: {c_name} | Satuan: {u_name} | Beli: Rp {p.price_buy:,.0f} | Jual: Rp {p.price_sell:,.0f} | Min: {p.stock_min}")
                
                with col_action:
                    if st.button("🗑️ Hapus", key=f"del_prod_{p.id}"):
                        try:
                            # Check if product has transactions
                            has_transactions = session.query(TransactionDetail).filter(
                                TransactionDetail.product_id == p.id
                            ).first()
                            
                            if has_transactions:
                                st.error(f"Produk {p.sku} tidak dapat dihapus karena sudah ada transaksi.")
                            else:
                                # Delete stock entries first
                                session.query(Stock).filter(Stock.product_id == p.id).delete()
                                session.delete(p)
                                session.commit()
                                st.success(f"Produk {p.sku} berhasil dihapus!")
                                time.sleep(0.5)
                                st.rerun()
                        except Exception as e:
                            session.rollback()
                            st.error(f"Error: {e}")
                
                st.divider()
        else:
            st.info("Belum ada produk.")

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

        st.markdown("---")
        st.markdown("#### Daftar Gudang")
        
        warehouses = session.query(Warehouse).filter(Warehouse.company_id == company_id).all()
        
        if warehouses:
            for w in warehouses:
                col_info, col_action = st.columns([5, 1])
                
                with col_info:
                    st.markdown(f"**{w.name}** - {w.location if w.location else 'Lokasi tidak diisi'}")
                
                with col_action:
                    if st.button("🗑️ Hapus", key=f"del_wh_{w.id}"):
                        try:
                            # Check if warehouse has stock or transactions
                            has_stock = session.query(Stock).filter(Stock.warehouse_id == w.id).first()
                            has_trx = session.query(TransactionHead).filter(TransactionHead.warehouse_id == w.id).first()
                            
                            if has_stock or has_trx:
                                st.error(f"Gudang {w.name} tidak dapat dihapus karena masih ada stok atau transaksi.")
                            else:
                                session.delete(w)
                                session.commit()
                                st.success(f"Gudang {w.name} berhasil dihapus!")
                                time.sleep(0.5)
                                st.rerun()
                        except Exception as e:
                            session.rollback()
                            st.error(f"Error: {e}")
                
                st.divider()
        else:
            st.info("Belum ada gudang.")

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
            
            if cats:
                for cat in cats:
                    col_c1, col_c2 = st.columns([4, 1])
                    with col_c1:
                        st.write(cat.name)
                    with col_c2:
                        if st.button("🗑️", key=f"del_cat_{cat.id}"):
                            try:
                                has_products = session.query(Product).filter(Product.category_id == cat.id).first()
                                if has_products:
                                    st.error(f"Kategori {cat.name} masih digunakan produk.")
                                else:
                                    session.delete(cat)
                                    session.commit()
                                    st.success(f"Kategori {cat.name} dihapus!")
                                    time.sleep(0.3)
                                    st.rerun()
                            except Exception as e:
                                session.rollback()
                                st.error(f"Error: {e}")
            else:
                st.info("Belum ada kategori.")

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
            from database import Subcategory
            subcats = session.query(Subcategory).filter(Subcategory.company_id == company_id).all()

            if subcats:
                for sc in subcats:
                    p_cat = next((c.name for c in cats if c.id == sc.category_id), "-")
                    col_s1, col_s2 = st.columns([4, 1])
                    with col_s1:
                        st.write(f"{p_cat} → {sc.name}")
                    with col_s2:
                        if st.button("🗑️", key=f"del_subcat_{sc.id}"):
                            try:
                                session.delete(sc)
                                session.commit()
                                st.success(f"Sub kategori {sc.name} dihapus!")
                                time.sleep(0.3)
                                st.rerun()
                            except Exception as e:
                                session.rollback()
                                st.error(f"Error: {e}")
            else:
                st.info("Belum ada sub kategori.")

        with col_uom:
            st.markdown("#### Satuan (UOM)")
            with st.form("uom_form"):
                u_name = st.text_input("Nama Satuan")
                if st.form_submit_button("Simpan Satuan") and u_name:
                    session.add(UOM(name=u_name, company_id=company_id))
                    session.commit()
                    st.rerun()
            
            uoms = session.query(UOM).filter(UOM.company_id == company_id).all()
            
            if uoms:
                for uom in uoms:
                    col_u1, col_u2 = st.columns([4, 1])
                    with col_u1:
                        st.write(uom.name)
                    with col_u2:
                        if st.button("🗑️", key=f"del_uom_{uom.id}"):
                            try:
                                has_products = session.query(Product).filter(Product.uom_id == uom.id).first()
                                if has_products:
                                    st.error(f"Satuan {uom.name} masih digunakan produk.")
                                else:
                                    session.delete(uom)
                                    session.commit()
                                    st.success(f"Satuan {uom.name} dihapus!")
                                    time.sleep(0.3)
                                    st.rerun()
                            except Exception as e:
                                session.rollback()
                                st.error(f"Error: {e}")
            else:
                st.info("Belum ada satuan.")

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

        st.markdown("---")
        st.markdown("#### Daftar Partner")
        
        partners = session.query(Partner).filter(Partner.company_id == company_id).all()
        
        if partners:
            for p in partners:
                col_info, col_action = st.columns([5, 1])
                
                with col_info:
                    icon = "🏭" if p.type == "vendor" else "👤"
                    st.markdown(f"{icon} **{p.name}** ({p.type.upper()}) - {p.phone if p.phone else 'No telepon tidak diisi'}")
                
                with col_action:
                    if st.button("🗑️ Hapus", key=f"del_partner_{p.id}"):
                        try:
                            # Check if partner has transactions
                            has_trx = session.query(TransactionHead).filter(
                                TransactionHead.partner_id == p.id
                            ).first()
                            
                            if has_trx:
                                st.error(f"Partner {p.name} tidak dapat dihapus karena sudah ada transaksi.")
                            else:
                                session.delete(p)
                                session.commit()
                                st.success(f"Partner {p.name} berhasil dihapus!")
                                time.sleep(0.5)
                                st.rerun()
                        except Exception as e:
                            session.rollback()
                            st.error(f"Error: {e}")
                
                st.divider()
        else:
            st.info("Belum ada partner.")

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
        dashboard_page()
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
