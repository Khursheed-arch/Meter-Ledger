import streamlit as st
import sqlite3
import calendar
from datetime import datetime
import io
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

# Page Configuration for Mobile
st.set_page_config(page_title="Meter Ledger", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

# Custom CSS for Mobile Styling
st.markdown("""
    <style>
    .block-container { padding-top: 1rem; padding-bottom: 2rem; }
    div[data-testid="stMetricValue"] { font-size: 1.2rem; }
    .stNumberInput input { text-align: center; font-weight: bold; }
    .badge { background-color: #ff4b4b; color: white; padding: 2px 6px; border-radius: 4px; font-size: 11px; }
    </style>
""", unsafe_allow_html=True)

# --- Database Setup ---
def get_db():
    conn = sqlite3.connect("meter_ledger.db", check_same_thread=False)
    c = conn.cursor()
    # Rates Table
    c.execute("""
        CREATE TABLE IF NOT EXISTS rates (
            month_year TEXT PRIMARY KEY,
            r1 REAL, r2 REAL, r3 REAL, r4 REAL, r5 REAL, r6 REAL
        )
    """)
    # Entries Table
    c.execute("""
        CREATE TABLE IF NOT EXISTS daily_entries (
            date_str TEXT PRIMARY KEY,
            m1 REAL, m2 REAL, m3 REAL, m4 REAL, m5 REAL, m6 REAL
        )
    """)
    conn.commit()
    return conn

conn = get_db()

# --- Helper Functions ---
def get_rates(month_year):
    c = conn.cursor()
    c.execute("SELECT r1, r2, r3, r4, r5, r6 FROM rates WHERE month_year = ?", (month_year,))
    row = c.fetchone()
    if row:
        return list(row)
    return [5.5, 5.5, 5.5, 5.5, 5.5, 5.5]

def save_rates(month_year, rates):
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO rates (month_year, r1, r2, r3, r4, r5, r6)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (month_year, *rates))
    conn.commit()

def get_month_entries(year, month, total_days):
    c = conn.cursor()
    entries = {}
    for day in range(1, total_days + 1):
        d_str = f"{year}-{month:02d}-{day:02d}"
        c.execute("SELECT m1, m2, m3, m4, m5, m6 FROM daily_entries WHERE date_str = ?", (d_str,))
        row = c.fetchone()
        entries[day] = list(row) if row else [0.0]*6
    return entries

def save_entry(d_str, vals):
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO daily_entries (date_str, m1, m2, m3, m4, m5, m6)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (d_str, *vals))
    conn.commit()

# --- PDF Generator ---
def generate_pdf(year, month, rates, entries, totals_1_15, totals_16_end, grand_total):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)
    elements = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'MainTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        alignment=1,
        textColor=colors.HexColor("#1e293b")
    )
    
    month_name = calendar.month_name[month]
    elements.append(Paragraph(f"<b>Meter Ledger (मशीन हिसाब) - {month_name} {year}</b>", title_style))
    elements.append(Spacer(1, 10))
    
    headers = ["Date", "M-1", "M-2", "M-3", "M-4", "M-5", "M-6", "Total Mtr", "Total Amt (₹)"]
    table_data = [headers]
    
    total_days = calendar.monthrange(year, month)[1]
    
    for d in range(1, total_days + 1):
        dt = datetime(year, month, d)
        d_lbl = f"{d:02d} {dt.strftime('%a')}"
        m_vals = entries[d]
        tot_m = sum(m_vals)
        tot_a = sum(m * r for m, r in zip(m_vals, rates))
        
        row = [d_lbl] + [f"{v:.1f}" if v > 0 else "-" for v in m_vals] + [f"{tot_m:.1f}", f"₹{tot_a:.2f}"]
        table_data.append(row)
        
        if d == 15:
            table_data.append(["TOTAL 1-15"] + [f"{v:.1f}" for v in totals_1_15['machines']] + [f"{totals_1_15['meters']:.1f}", f"₹{totals_1_15['amount']:.2f}"])
        if d == total_days:
            table_data.append([f"TOTAL 16-{total_days}"] + [f"{v:.1f}" for v in totals_16_end['machines']] + [f"{totals_16_end['meters']:.1f}", f"₹{totals_16_end['amount']:.2f}"])
    
    table_data.append(["GRAND TOTAL"] + [f"{v:.1f}" for v in grand_total['machines']] + [f"{grand_total['meters']:.1f}", f"₹{grand_total['amount']:.2f}"])
    
    t = Table(table_data, colWidths=[70, 75, 75, 75, 75, 75, 75, 85, 95])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0f172a")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
        ('BACKGROUND', (0, 16), (-1, 16), colors.HexColor("#e2e8f0")),
        ('FONTNAME', (0, 16), (-1, 16), 'Helvetica-Bold'),
        ('BACKGROUND', (0, total_days + 2), (-1, total_days + 2), colors.HexColor("#e2e8f0")),
        ('FONTNAME', (0, total_days + 2), (-1, total_days + 2), 'Helvetica-Bold'),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#fef08a")),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
    ]))
    
    elements.append(t)
    doc.build(elements)
    buffer.seek(0)
    return buffer

# --- UI Header ---
st.title("📊 Meter Ledger")
st.caption("Daily Machine Loom Production & Fortnightly Wage Register")

now = datetime.now()
c_year, c_month = st.columns([1, 1])
with c_year:
    selected_year = st.selectbox("Year", [2025, 2026, 2027], index=1)
with c_month:
    selected_month = st.selectbox("Month", list(range(1, 13)), index=now.month - 1, format_func=lambda m: calendar.month_name[m])

month_key = f"{selected_year}-{selected_month:02d}"
total_days = calendar.monthrange(selected_year, selected_month)[1]

# --- Step 1: Machine Rates ---
st.subheader("⚙️ Step 1: Machine Rates (₹/Meter)")
current_rates = get_rates(month_key)
r_cols = st.columns(6)
new_rates = []
rates_changed = False

for i, col in enumerate(r_cols):
    with col:
        rate_val = st.number_input(f"M-{i+1} Rate", min_value=0.0, max_value=100.0, value=float(current_rates[i]), step=0.05, format="%.2f", key=f"r_{i}")
        new_rates.append(rate_val)
        if rate_val != current_rates[i]:
            rates_changed = True

if rates_changed:
    save_rates(month_key, new_rates)
    st.toast("Rates Auto-Saved!", icon="✅")

# --- Step 2: Daily Meter Entry ---
st.subheader("📝 Step 2: Daily Meter Entry")
entries = get_month_entries(selected_year, selected_month, total_days)

# Fast Single-Day Quick Entry for Mobile
with st.expander("➕ Rozana Entry Karein (Click to Open)", expanded=True):
    sel_day = st.selectbox("Tarikh Chunein", list(range(1, total_days + 1)), index=min(now.day - 1, total_days - 1))
    day_date = datetime(selected_year, selected_month, sel_day)
    st.markdown(f"**Selected:** `{day_date.strftime('%d %B %Y (%A)')}`")
    
    cols = st.columns(3)
    curr_m = entries[sel_day]
    new_m = []
    
    for idx in range(6):
        with cols[idx % 3]:
            val = st.number_input(f"Machine {idx+1}", min_value=0.0, max_value=500.0, value=float(curr_m[idx]), step=1.0, key=f"d_{sel_day}_m_{idx}")
            new_m.append(val)
            
    if st.button("💾 Save Entry", use_container_width=True, type="primary"):
        d_str = f"{selected_year}-{selected_month:02d}-{sel_day:02d}"
        save_entry(d_str, new_m)
        entries[sel_day] = new_m
        st.success(f"Tarikh {sel_day} ka hisaab save ho gaya!")

# --- Calculations for Fortnightly Subtotals ---
m_sums_15 = [sum(entries[d][i] for d in range(1, 16)) for i in range(6)]
tot_mtr_15 = sum(m_sums_15)
tot_amt_15 = sum(m_sums_15[i] * new_rates[i] for i in range(6))
totals_1_15 = {'machines': m_sums_15, 'meters': tot_mtr_15, 'amount': tot_amt_15}

m_sums_end = [sum(entries[d][i] for d in range(16, total_days + 1)) for i in range(6)]
tot_mtr_end = sum(m_sums_end)
tot_amt_end = sum(m_sums_end[i] * new_rates[i] for i in range(6))
totals_16_end = {'machines': m_sums_end, 'meters': tot_mtr_end, 'amount': tot_amt_end}

grand_machines = [m_sums_15[i] + m_sums_end[i] for i in range(6)]
grand_total = {
    'machines': grand_machines,
    'meters': tot_mtr_15 + tot_mtr_end,
    'amount': tot_amt_15 + tot_amt_end
}

# --- PDF Export Button ---
pdf_data = generate_pdf(selected_year, selected_month, new_rates, entries, totals_1_15, totals_16_end, grand_total)
st.download_button(
    label="📄 Download Ledger PDF",
    data=pdf_data,
    file_name=f"Meter_Ledger_{month_key}.pdf",
    mime="application/pdf",
    use_container_width=True
)

# --- Step 3: Month Summary Analytics ---
st.subheader("📈 Step 3: Month Summary")
tab1, tab2, tab3 = st.tabs(["1 – 15 Hissa", f"16 – {total_days} Hissa", "Poora Mahina"])

with tab1:
    c1, c2 = st.columns(2)
    c1.metric("Kul Kamai (₹)", f"₹{tot_amt_15:,.2f}")
    c2.metric("Kul Meter", f"{tot_mtr_15:,.1f} m")
    best_m = grand_machines.index(max(grand_machines)) + 1 if max(grand_machines) > 0 else "-"
    st.info(f"🏆 Top Loom (1-15): **Machine {best_m}**")

with tab2:
    c1, c2 = st.columns(2)
    c1.metric("Kul Kamai (₹)", f"₹{tot_amt_end:,.2f}")
    c2.metric("Kul Meter", f"{tot_mtr_end:,.1f} m")

with tab3:
    c1, c2 = st.columns(2)
    c1.metric("Grand Total (₹)", f"₹{grand_total['amount']:,.2f}")
    c2.metric("Grand Total Meter", f"{grand_total['meters']:,.1f} m")
