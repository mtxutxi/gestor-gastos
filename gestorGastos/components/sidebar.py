import streamlit as st
from utils.excel_manager import load_existing_data
from utils.excel_manager import load_existing_data
import pandas as pd
from utils.email_sender import send_email_with_excel
from config.settings import TARGET_EMAIL
import os

def render_sidebar():
    # Logo / Title Area
    st.sidebar.markdown("""
        <div style="text-align: center; padding-bottom: 5px;">
            <h2 style="color: white; margin-bottom: 0;">📊 Control de Gastos</h2>
            <hr style="margin-top: 5px; margin-bottom: 10px; opacity: 0.3;">
        </div>
    """, unsafe_allow_html=True)

    # CSS to force the primary button (Delete All) to be red
    st.sidebar.markdown("""
        <style>
        [data-testid="stSidebar"] button[kind="primary"],
        [data-testid="stSidebar"] button[data-testid="baseButton-primary"] {
            background-color: #FF4B4B !important;
            border-color: #FF4B4B !important;
            color: white !important;
        }
        [data-testid="stSidebar"] button[kind="primary"]:hover,
        [data-testid="stSidebar"] button[data-testid="baseButton-primary"]:hover {
            background-color: #FF0000 !important;
            border-color: #FF0000 !important;
        }
        </style>
    """, unsafe_allow_html=True)
    
    # Navigation
    # Removed AI Assistant navigation as requested. Always defaulting to Ticket Processor.
    page = "📂 Procesador de Tickets"
    
    df = load_existing_data()
    
    if not df.empty:
        total_acumulado = df["total"].sum()
        count = len(df)
        
        # Custom Metrics for Dark Sidebar
        st.sidebar.markdown(f"""
            <div style="background: rgba(255,255,255,0.1); padding: 15px; border-radius: 8px; margin-bottom: 10px; text-align: center;">
                <small style="color: #ccc; text-transform: uppercase;">Total Gastado</small>
                <h3 style="color: white; margin: 0;">{total_acumulado:,.2f}€</h3>
            </div>
            <div style="background: rgba(255,255,255,0.1); padding: 15px; border-radius: 8px; margin-bottom: 20px; text-align: center;">
                <small style="color: #ccc; text-transform: uppercase;">Tickets</small>
                <h3 style="color: white; margin: 0;">{count}</h3>
            </div>
        """, unsafe_allow_html=True)
        
        st.sidebar.subheader("📊 Todos los registros")
        
        # Copia para visualización
        df_view = df.copy()
        
        # SEGURIDAD: Filtrar cualquier fila de resumen que pudiera haber escapado a load_existing_data
        summary_keywords = ["TOTAL", "RESUMEN", "CATEGORÍA", "GRAN TOTAL"]
        if "comercio" in df_view.columns:
            for kw in summary_keywords:
                df_view = df_view[~df_view["comercio"].astype(str).str.contains(kw, case=False, na=False)]
        
        # User request: comercio, total, fecha, categoria
        # Format Date to DD/MM/YY
        if "fecha" in df_view.columns:
             # Convert to datetime reducing errors (Sin Fecha -> NaT)
             df_view["fecha"] = pd.to_datetime(df_view["fecha"], errors='coerce')
             # Format to string DD/MM/YY and fill NaT with "Sin Fecha"
             df_view["fecha"] = df_view["fecha"].dt.strftime('%d/%m/%y').fillna("Sin Fecha")
            
        # Custom Config for Sidebar Table
        st.sidebar.dataframe(
            df_view,
            column_order=["comercio", "total", "fecha", "categoria"],
            hide_index=True,
            column_config={
                "comercio": st.column_config.TextColumn("Comercio"),
                "total": st.column_config.NumberColumn("Total", format="%.2f €"),
                "fecha": st.column_config.TextColumn("Fecha"), # Now it's a string column
                "categoria": st.column_config.TextColumn("Categoría")
            },
            use_container_width=True
        )

        file_path = "documents/gastos.xlsx"
        if os.path.exists(file_path):
            with open(file_path, "rb") as f:
                st.sidebar.download_button(
                    label="📥 Descargar Registros",
                    data=f,
                    file_name="gastos.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="btn_download_records",
                    use_container_width=True
                )
        
        if st.sidebar.button("📧 Enviar Registros por Correo", key="btn_email_records", use_container_width=True):
             with st.spinner("Enviando..."):
                 result = send_email_with_excel("documents/gastos.xlsx")
                 if result is True:
                     st.sidebar.success(f"Enviado a {TARGET_EMAIL}")
                 else:
                     st.sidebar.error("Error al enviar")

        st.sidebar.markdown("---")
        
        st.sidebar.markdown("### 📈 Gastos por Categoría")
        
        # Calculate totals per category
        category_data = df.groupby("categoria")["total"].sum().sort_values(ascending=True)
        
        # Display as a horizontal bar chart
        st.sidebar.bar_chart(category_data, horizontal=True)
     
    # Show Monthly Summary if available
    from utils.excel_manager import get_monthly_summary
    monthly_summary = get_monthly_summary()
    if not monthly_summary.empty:
        st.sidebar.markdown("---")
        st.sidebar.subheader("📅 Resumen Mensual")
        # Format for display: Year, Month, Total
        # Use simple table or dataframe
        st.sidebar.dataframe(
            monthly_summary[["Año", "Mes_Nombre", "total"]], 
            hide_index=True,
            column_config={
                "Año": st.column_config.TextColumn("Año"),
                "Mes_Nombre": "Mes",
                "total": st.column_config.NumberColumn("Total", format="%.2f €")
            }
        )
        
        path_report = "documents/gastos_mensuales.xlsx"
        if os.path.exists(path_report):
            with open(path_report, "rb") as f:
                st.sidebar.download_button(
                    label="📥 Descargar Resumen Mensual",
                    data=f,
                    file_name="gastos_mensuales.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="btn_download_summary",
                    use_container_width=True
                )

        if st.sidebar.button("📧 Enviar Resumen por Correo", key="btn_email_sidebar", use_container_width=True):
             with st.spinner("Enviando..."):
                 # Ensure file exists

                 path_report = "documents/gastos_mensuales.xlsx"
                 if not os.path.exists(path_report):
                     from utils.excel_manager import update_monthly_report
                     update_monthly_report()

                 result = send_email_with_excel(path_report)
                 if result is True:
                     st.sidebar.success(f"Enviado a {TARGET_EMAIL}")
                 else:
                     st.sidebar.error("Error al enviar")

        # Botón de Borrado de Datos (Solo si existen datos)
        documents_exist = any(os.path.exists(os.path.join("documents", f)) for f in ["gastos.xlsx", "gastos_mensuales.xlsx", "ticket_details.json"])

        st.sidebar.markdown("---")

        if documents_exist and st.sidebar.button("⚠️ Borrar Datos ⚠️", type="primary", use_container_width=True):
            st.session_state.show_delete_confirm = True

        if st.session_state.get("show_delete_confirm"):
            st.sidebar.warning("¿Estás seguro? Esto borrará TODOS los datos.")
            col_del_yes, col_del_no = st.sidebar.columns(2)
            if col_del_yes.button("Sí, borrar", key="btn_confirm_delete", use_container_width=True):
                from utils.excel_manager import clear_all_data
                success, msg = clear_all_data()
                if success:
                    st.sidebar.success(msg)
                    # Limpiar memoria
                    st.session_state.processed_data = [] 
                    st.session_state.processed_file_ids = []
                    st.session_state.show_delete_confirm = False
                    import time
                    time.sleep(1)
                    st.rerun()
                else:
                    st.sidebar.error(msg)
            
            if col_del_no.button("Cancelar", key="btn_cancel_delete", use_container_width=True):
                st.session_state.show_delete_confirm = False
                st.rerun()
    else:
        st.sidebar.info("Aún no hay gastos registrados.")
        
    st.sidebar.markdown("---")
    
    # AI Provider Selector
    st.sidebar.subheader("🗣️ Motor de IA")
    provider = st.sidebar.radio(
        "Selecciona el proveedor:",
        ["Gemini", "Ollama"],
        # Default to Ollama (1) instead of Gemini (0)
        index=1 if st.session_state.get("ai_provider", "Ollama") == "Ollama" else 0,
        key="ai_provider",
        help="Gemini: Nube (Más rápido/preciso) | Ollama: Local (Privado)"
    )
    
    if provider == "Ollama":
        st.sidebar.caption("Modelo: Ollama 3.2-vision")
    else:
       st.sidebar.caption("Modelo: Gemini 1.5 Flash")

    return page