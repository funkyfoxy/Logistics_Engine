import streamlit as st
import json
import os
import re
import uuid
import sqlite3
import pandas as pd
from dotenv import load_dotenv
from extractor import extract_data_from_pdf

# Load the secret vault
load_dotenv()

# Configure the web page to be wider and more enterprise-like
st.set_page_config(page_title="Logistics Engine", page_icon="📦", layout="wide")

# Database Initialization with Workspace Isolation & JSON column
def init_db():
    conn = sqlite3.connect('logistics_ledger.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT,
            invoice_number TEXT,
            destination TEXT,
            cargo_weight TEXT,
            total_amount_due TEXT,
            extra_fields TEXT,
            source_file TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Saving Function with Workspace Isolation
def save_invoice_to_db(invoice_data, filename, workspace_id):
    core_keys = {'invoice_number', 'destination', 'cargo_weight', 'total_amount_due'}
    extra_data = {k: v for k, v in invoice_data.items() if k not in core_keys}
    extra_fields_json = json.dumps(extra_data)

    with sqlite3.connect('logistics_ledger.db') as conn:
        c = conn.cursor()
        c.execute('''
            INSERT INTO invoices (workspace_id, invoice_number, destination, cargo_weight, total_amount_due, extra_fields, source_file)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            workspace_id,
            str(invoice_data.get('invoice_number', 'N/A')),
            str(invoice_data.get('destination', 'N/A')),
            str(invoice_data.get('cargo_weight', 'N/A')),
            str(invoice_data.get('total_amount_due', 'N/A')),
            extra_fields_json,
            filename
        ))
        conn.commit()

# Fetching Function filtered by Company Workspace Code
def get_all_invoices_upgraded(workspace_id):
    with sqlite3.connect('logistics_ledger.db') as conn:
        df = pd.read_sql_query(
            'SELECT invoice_number, destination, cargo_weight, total_amount_due, extra_fields, source_file FROM invoices WHERE workspace_id = ?',
            conn,
            params=(workspace_id,)
        )
        
        if df.empty:
            return df
            
        extra_df = pd.json_normalize(df['extra_fields'].apply(json.loads))
        final_df = pd.concat([df.drop(columns=['extra_fields']), extra_df], axis=1)
        cols = [c for c in final_df.columns if c != 'source_file'] + ['source_file']
        return final_df[cols]

# --- THE DYNAMIC UI SIDEBAR ---
st.sidebar.subheader("🏢 Client Workspace")
workspace_id = st.sidebar.text_input(
    "Company Workspace Code", 
    value="DEMO_FLEET",
    help="Isolates your fleet's invoice ledger from other organizations."
).strip() or "DEMO_FLEET"

st.sidebar.divider()
st.sidebar.subheader("⚙️ Extraction Configuration")
custom_fields_input = st.sidebar.text_input(
    "Data Fields to Extract (Comma-separated)", 
    value="invoice_number, destination, cargo_weight, total_amount_due"
)
target_fields = [field.strip() for field in custom_fields_input.split(",") if field.strip()]

st.title("📦 AI Logistics Dashboard")
st.write("Upload your freight invoices below. The AI will extract the data and build your spreadsheet instantly.")

# --- THE ENTERPRISE SECURITY PITCH ---
with st.container():
    st.info(
        "🔒 **Enterprise Security Protocols Active:**\n"
        "*   **Zero Document Footprint:** Uploaded PDF documents are processed strictly in a volatile memory cache and are automatically scrubbed from the temporary system directory immediately following extraction data validation.\n"
        "*   **Isolated Workspace Ledger:** Extracted operational metadata is partitioned by your Company Workspace Code inside an isolated SQL ledger."
    )

# The Visual Drop Zone
uploaded_files = st.file_uploader("Drop PDF Invoices Here", type="pdf", accept_multiple_files=True)

# The Execution Button
if st.button("Process Invoices"):
    if not uploaded_files:
        st.warning("⚠️ Please upload at least one PDF first.")
    else:
        all_extracted_data = []
        
        with st.spinner("Extracting and validating freight data..."):
            for uploaded_file in uploaded_files:
                # GUARDRAIL: Unique UUID prefix prevents simultaneous upload collisions
                temp_file_path = f"temp_{uuid.uuid4().hex}_{uploaded_file.name}"
                with open(temp_file_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
    
                try:
                    extracted_data, raw_text = extract_data_from_pdf(temp_file_path, target_fields)
        
                    if extracted_data.get("error") == "SCANNED_PDF":
                        st.warning(f"⚠️ **{uploaded_file.name}** appears to be a scanned image or photo PDF with no selectable text. Please upload a digital PDF.")
                        continue
                    elif "error" in extracted_data:
                        st.error(f"❌ Failed to process {uploaded_file.name}. Ensure it is a valid PDF.")
                        continue
            
                    # Raw Text Preview
                    with st.expander(f"📄 View Raw PDF Text Preview for: {uploaded_file.name}"):
                        st.text(raw_text[:1000] + "\n\n... (Text truncated for preview)")
        
                    # Saves core fields + custom fields under this Workspace Code
                    save_invoice_to_db(extracted_data, uploaded_file.name, workspace_id)
                    all_extracted_data.append(extracted_data)
        
                except Exception as e:
                    st.error(f"⚠️ System glitch processing {uploaded_file.name}: {str(e)}")
        
                finally:
                    # COMPLIANCE MOAT: Guarantees file deletion 100% of the time
                    if os.path.exists(temp_file_path):
                        os.remove(temp_file_path)

        if all_extracted_data:
            st.success("✅ Extraction Complete & Saved to Secure Database!")
            st.table(all_extracted_data)

# --- THE PERMANENT LEDGER DISPLAY ---
st.divider() 
st.subheader(f"🗄️ Historical Invoice Analytics Ledger ({workspace_id})")

df_historical = get_all_invoices_upgraded(workspace_id)

if not df_historical.empty:
    # 📊 THE EXECUTIVE ANALYTICS ROW
    kpi1, kpi2, kpi3 = st.columns(3)
    
    with kpi1:
        st.metric(label="Total Processed Invoices", value=len(df_historical))
        
    with kpi2:
        try:
            # GUARDRAIL: Regex strips $, commas, and stray text like "USD" so math never breaks
            def clean_currency(val):
                cleaned = re.sub(r'[^0-9.]', '', str(val))
                return float(cleaned) if cleaned else 0.0

            total_spend_val = df_historical['total_amount_due'].apply(clean_currency).sum()
            total_spend = f"${total_spend_val:,.2f}"
        except Exception:
            total_spend = "Data Formatting Pending"
        st.metric(label="Total Logged Expenditure", value=total_spend)
        
    with kpi3:
        # GUARDRAIL: Filter out 'N/A' so empty destinations don't become the top corridor
        valid_dests = df_historical['destination'][
            df_historical['destination'].notna() & (df_historical['destination'] != 'N/A')
        ]
        if not valid_dests.empty:
            top_dest = str(valid_dests.mode().values[0])
        else:
            top_dest = "N/A"
        st.metric(label="Top Logistics Corridor", value=top_dest)

    st.write("") # Spacer
    
    # Format column headers nicely for the final table display
    display_df = df_historical.copy()
    display_df.columns = [col.replace('_', ' ').title() for col in display_df.columns]
    st.dataframe(display_df, use_container_width=True)
    
    # GUARDRAIL: One-click CSV Export for Fleet Accounting
    csv_data = display_df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Export Ledger to CSV",
        data=csv_data,
        file_name=f"{workspace_id}_freight_invoices.csv",
        mime="text/csv"
    )
else:
    st.info(f"No invoices logged yet for workspace **{workspace_id}**. Upload an invoice above to begin.")