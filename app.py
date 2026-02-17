import streamlit as st
import pandas as pd
from config import __init__ 
from components.sidebar import render_sidebar
from utils.document_processor import process_receipt
from utils.json_storage import parse_ai_response
from utils.excel_manager import save_and_style, load_existing_data
from utils.ui_helper import load_css, render_header, render_metric_card
from utils.email_sender import send_email_with_excel
from config.settings import TARGET_EMAIL
import uuid
from utils.details_manager import append_details

# Configuración de página
st.set_page_config(
    page_title="Gestor de Gastos IA (Ollama)",
    page_icon="💸",
    layout="wide"
)

# Cargar estilos CSS
load_css()

# Renderizar Sidebar y obtener página
page = render_sidebar()

if page == "📂 Procesador de Tickets":
    # Header Visual
    render_header()

    # Layout Principal
    # Centered Uploader: [1, 3, 1] ensures it's in the middle but wide enough
    c1, c2, c3 = st.columns([1, 4, 1])

    if 'uploader_key' not in st.session_state:
        st.session_state.uploader_key = 0

    with c2:
        st.markdown("<h3 style='text-align: center; margin-bottom: 5px;'>📤 Cargar Tickets</h3>", unsafe_allow_html=True)
        uploaded_files = st.file_uploader(
            "Arrastra tus imágenes o PDFs aquí", 
            type=["jpg", "jpeg", "png", "webp", "pdf", "heic"], 
            accept_multiple_files=True,
            label_visibility="visible",
            key=f"uploader_{st.session_state.uploader_key}"
        )

    if uploaded_files:
        # Contenedor de estado
        status_container = st.empty()
        
        # Almacenar datos extraídos
        extracted_data = []
        
        # Si es la primera vez que procesamos estos archivos
        # Identificar archivos por sus IDs (para evitar reprocesar si no cambian)
        file_ids = [f.file_id for f in uploaded_files]
        
        # Si es la primera vez o los archivos han cambiado
        if 'processed_file_ids' not in st.session_state or st.session_state.processed_file_ids != file_ids:
            st.session_state.processed_file_ids = file_ids
            st.session_state.processed_data = []
            
            # Procesamiento solo cuando cambia la entrada
            with status_container.container():
                st.info(f"⚡ Procesando {len(uploaded_files)} documentos con IA...")
                progress_bar = st.progress(0)
            
            for i, uploaded_file in enumerate(uploaded_files):
                bytes_data = uploaded_file.getvalue()
                
                # Determine MIME type
                file_type = uploaded_file.type
                # Fallback basics if browser/streamlit misses it
                if uploaded_file.name.lower().endswith(".pdf"):
                    file_type = "application/pdf"
                elif uploaded_file.name.lower().endswith(".heic"):
                    file_type = "image/heic"
                
                # 1. Procesar con Ollama
                raw_response = process_receipt(bytes_data, mime_type=file_type)
                
                if "QUOTA_EXCEEDED" in raw_response:
                    st.error("⚠️ Error de cuota o límite en el motor de IA. Por favor espera un momento.")
                    continue
                
                # 2. Parsear JSON
                parsed_data = parse_ai_response(raw_response)
                
                # REGLA: Si la IA devuelve error de lectura o vacío, saltar
                if not parsed_data or "Error de lectura" in str(parsed_data) or parsed_data.get("comercio") == "Desconocido":
                     # Double check if it's a real failure or just missing fields.
                     # User request: "si pone Error de lectura, no los incluyas"
                     # Usually my prompt doesn't strictly output "Error de lectura" unless I trained it or it's an error string.
                     # Let's check for explicit key or empty dictionary.
                     pass 
                     
                if not parsed_data:
                    st.toast(f"No se pudo leer el archivo: {uploaded_file.name}", icon="⚠️")
                    continue
                    
                # Check for explicit failure strings if the AI is polite
                if isinstance(parsed_data, str) or  parsed_data.get("comercio") == "Error de lectura":
                     st.toast(f"Error de lectura en: {uploaded_file.name}", icon="❌")
                     continue
                
                # REGLA: Validación de Ticket
                if parsed_data.get("error") == "NO_ES_TICKET":
                    st.warning(f"⚠️ El archivo '{uploaded_file.name}' no parece ser un ticket de compra válido. Se ha omitido.")
                    continue
                
                # Generar UUID y separar items
                ticket_uuid = str(uuid.uuid4())
                parsed_data["uuid"] = ticket_uuid
                
                # Guardar items en mapa temporal para recuperarlos al guardar
                if "items" in parsed_data:
                    if "temp_items_map" not in st.session_state:
                         st.session_state.temp_items_map = {}
                    st.session_state.temp_items_map[ticket_uuid] = parsed_data["items"]
                    # Opcional: limpiar items del dict principal si no queremos que salgan en el dataframe (aunque el df filtra columnas)
                    # Pero dejémoslo por si acaso.
                
                # Mantener lista temporal con lo nuevo
                st.session_state.processed_data.append(parsed_data)
                
                progress_bar.progress((i + 1) / len(uploaded_files))
                
            status_container.empty() # Limpiar mensaje de carga
        
        # Usar datos cacheados
        extracted_data = st.session_state.processed_data
        
        # 3. Mostrar Resultados y Editor
        if extracted_data:
            st.markdown("---")
            
            # Crear DataFrame
            df = pd.DataFrame(extracted_data)
            
            # Corrección de fechas
            if "fecha" in df.columns:
                df["fecha"] = pd.to_datetime(df["fecha"], errors='coerce')

            # --- VERIFICACIÓN DE TOTALES (Auto-Correction) ---
            # Comprobar consistencia: Total vs (Base + IVA) vs Suma de Items
            for idx, row in df.iterrows():
                try:
                    extracted_total = float(row.get("total") or 0)
                    base = float(row.get("base") or 0)
                    cuota = float(row.get("cuota_iva") or 0)
                    
                    # 1. Calcular suma de items si están disponibles
                    ticket_uuid = row.get("uuid")
                    items = []
                    if ticket_uuid and "temp_items_map" in st.session_state:
                        items = st.session_state.temp_items_map.get(ticket_uuid, [])
                    
                    item_sum = sum(float(item.get("precio") or 0) for item in items) if items else 0
                    tax_sum = base + cuota
                    
                    # 2. Lógica de decisión:
                    # Si la suma de items es positiva y consistente con tax_sum o total, es la más fiable.
                    if item_sum > 0:
                        # Si item_sum difiere del total pero coincide con tax_sum (o viceversa), confiar en item_sum
                        if abs(item_sum - extracted_total) > 0.01:
                             df.at[idx, "total"] = item_sum
                             # Re-ajustar base si es necesario para mantener coherencia
                             if abs(item_sum - tax_sum) > 0.01 and base > 0:
                                 df.at[idx, "base"] = item_sum - cuota
                    elif abs(tax_sum - extracted_total) > 0.01 and tax_sum > 0:
                        # Si no hay items, confiar en la suma de base + iva
                        df.at[idx, "total"] = tax_sum
                except:
                    pass # Evitar que errores de conversión rompan el bucle

            # Reordenar columnas (User Request: Comercio First, Categoria Last)
            expected_cols = ["uuid", "comercio", "fecha", "total", "categoria"]
            cols_to_use = [c for c in expected_cols if c in df.columns]
            df = df[cols_to_use]
            
            # --- DASHBOARD METRICS ---
            m_col1, m_col2, m_col3 = st.columns(3)
            
            # Filter out errors for metrics to be accurate
            # "Error de lectura" comes from json_storage.py when parsing fails
            df_valid = df[df["comercio"] != "Error de lectura"]
            
            # Load all data for accurate counting (Historical)
            df_history = load_existing_data()
            total_history = len(df_history) 
            
            # Current Batch Metrics
            current_batch_count = len(df_valid)
            total_spent = df_valid["total"].sum() if "total" in df_valid.columns else 0.0
            
            # Principal Category Logic: Highest spending percentage
            if not df_valid.empty and "categoria" in df_valid.columns and "total" in df_valid.columns:
                cat_totals = df_valid.groupby("categoria")["total"].sum()
                top_cat_name = cat_totals.idxmax()
                top_cat_pct = (cat_totals.max() / total_spent * 100) if total_spent > 0 else 0
                top_category_display = f"{top_cat_name} ({top_cat_pct:.1f}%)"
            else:
                top_category_display = "N/A"
            
            with m_col1:
                render_metric_card("Total Gastado", f"{total_spent:,.2f}", suffix=" €")
            with m_col2:
                # Show valid tickets from THIS upload
                render_metric_card("Tickets Procesados", str(current_batch_count))
            with m_col3:
                render_metric_card("Categoría Principal", top_category_display)
                
            # --- CHART SECTION ---
            st.write("")
            st.markdown("### 📊 Distribución de Gastos")
            
            if "categoria" in df_valid.columns and "total" in df_valid.columns:
                chart_data = df_valid.groupby("categoria")["total"].sum().sort_values(ascending=True)
                st.bar_chart(chart_data, color="#82b1ff", height=300) # Light blue for dark mode

            st.markdown("### 📝 Revisión Detallada")
            
            # Add Selection and Distribution Columns
            df["seleccionar"] = False
            if total_spent > 0:
                df["distribucion"] = (df["total"] / total_spent)
            else:
                df["distribucion"] = 0.0
            
            # Configurar columnas para el editor
            column_config = {
                "uuid": None, # Ocultar columna UUID
                "seleccionar": st.column_config.CheckboxColumn("Ver Items", default=False, width="small"),
                "categoria": st.column_config.SelectboxColumn(
                    "Categoría",
                    options=["Alimentación", "Salud", "Transporte", "Ocio", "Hogar", "Tecnología", "Ropa", "Otros"],
                    required=True
                ),
                "fecha": st.column_config.DateColumn("Fecha", format="DD/MM/YYYY"),
                "total": st.column_config.NumberColumn("Total (€)", format="%.2f €", min_value=0),
                "distribucion": st.column_config.NumberColumn("% del Lote", format="%.1f %%", help="Porcentaje del gasto total de este lote"),
                "comercio": st.column_config.TextColumn("Comercio", required=True)
            }
            
            # Reorder columns to put checkbox first
            final_col_order = ["seleccionar"] + [c for c in df.columns if c != "seleccionar"]
            
            # Data Editor
            edited_df = st.data_editor(
                df,
                column_config=column_config,
                column_order=final_col_order,
                num_rows="dynamic",
                use_container_width=True,
                hide_index=True,
                key="editor"
            )
            
            # --- DETALLES E ÍTEMS (Single Select Logic) ---
            # Detectar selección por checkbox (Mutual Exclusivity)
            current_selected_indices = edited_df.index[edited_df["seleccionar"] == True].tolist()
            
            # Init tracker
            if "last_selected_indices" not in st.session_state:
                st.session_state.last_selected_indices = []
                
            # Logic: If we see multiple selections or a change, enforce single select
            # We assume user clicked a new one if it wasn't in last_selected_indices
            if len(current_selected_indices) > 0:
                # Identify newly clicked
                newly_clicked = [i for i in current_selected_indices if i not in st.session_state.last_selected_indices]
                
                if len(newly_clicked) == 1:
                    # Case 1: User checked a NEW box. Uncheck everything else.
                    unique_idx = newly_clicked[0]
                    # Update source data to uncheck others
                    for i in range(len(st.session_state.processed_data)):
                         if i != unique_idx:
                             st.session_state.processed_data[i]["seleccionar"] = False
                         else:
                             st.session_state.processed_data[i]["seleccionar"] = True
                    
                    st.session_state.last_selected_indices = [unique_idx]
                    st.rerun() # Force UI update immediately to clear other checkboxes
                    
                elif len(current_selected_indices) > 1 and len(newly_clicked) == 0:
                     # Case 2: User checked multiple but we missed the event diff? Or re-load.
                     # Just keep the LAST one in the list (highest index) or first. 
                     # Let's keep the last element of the list as the 'active' one.
                     unique_idx = current_selected_indices[-1]
                     for i in range(len(st.session_state.processed_data)):
                         if i != unique_idx:
                             st.session_state.processed_data[i]["seleccionar"] = False
                         else:
                             st.session_state.processed_data[i]["seleccionar"] = True
                             
                     st.session_state.last_selected_indices = [unique_idx]
                     st.rerun()

                else:
                    # Update tracker if stable single selection
                    st.session_state.last_selected_indices = current_selected_indices
            else:
                 # No selection
                 st.session_state.last_selected_indices = []

            selected_rows = edited_df[edited_df["seleccionar"] == True]
            
            if not selected_rows.empty:
                # Tomar el primero si hay varios
                selected_row = selected_rows.iloc[0]
                
                # Intentar recuperar items por UUID
                items_list = []
                comercio_name = selected_row.get("comercio", "Desconocido")
                
                if "uuid" in selected_row and "temp_items_map" in st.session_state:
                    uuid_val = selected_row["uuid"]
                    items_list = st.session_state.temp_items_map.get(uuid_val, [])
                
                # Fallback: Usar índice si no hay items por UUID (para compatibilidad o errores)
                if not items_list:
                    selected_idx = selected_rows.index[0]
                    if 0 <= selected_idx < len(extracted_data):
                        original_item = extracted_data[selected_idx]
                        items_list = original_item.get("items", [])
                        
                if items_list:
                    st.info(f"🛒 Detalles del Ticket: {comercio_name}")
                    
                    # Crear DF de items
                    df_items = pd.DataFrame(items_list)
                    
                    # Generar Links de Búsqueda
                    if "producto" in df_items.columns:
                        # Link Format: https://www.google.com/search?q=PRODUCTO
                        df_items["link"] = df_items["producto"].apply(
                            lambda x: f"https://www.google.com/search?q={x.replace(' ', '+')}" if x else "#"
                        )
                    
                    # Configuración de columnas de items
                    item_config = {
                        "producto": st.column_config.TextColumn("Producto"),
                        "precio": st.column_config.NumberColumn("Precio", format="%.2f €"),
                        "link": st.column_config.LinkColumn("Buscar", display_text="🔍 Google")
                    }
                    
                    # Mostrar tabla de items
                    st.dataframe(
                        df_items,
                        column_config=item_config,
                        hide_index=True,
                        use_container_width=True
                    )
                else:
                    st.warning("No se detectaron productos individuales en este ticket.")
            
            st.write("") # Spacer
            btn_save_bottom = False
            
            # Botón de Guardar Centrado y Grande
            c1, c2, c3 = st.columns([1, 2, 1])
            with c2:

                btn_save_top = st.button("💾 GUARDAR EN EXCEL", type="primary", use_container_width=True)
                if btn_save_top:
                     st.session_state.save_source = "top"
            
            # Container for top messages
            status_container_top = st.container()


                    
            # --- MONTHLY SUMMARY (Current Batch) ---
            from utils.excel_manager import get_monthly_summary
            # Pasamos edited_df para ver el resumen SOLO de lo que estamos subiendo
            batch_summary = get_monthly_summary(edited_df)
            
            if not batch_summary.empty:
                st.write("")
                st.markdown("---")
                st.markdown("### 📅 Resumen Mensual (Este Lote)")
                
                st.dataframe(
                    batch_summary[["Año", "Mes_Nombre", "total"]], 
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "Año": st.column_config.TextColumn("Año"),
                        "Mes_Nombre": "Mes",
                        "total": st.column_config.NumberColumn("Total", format="%.2f €")
                    }
                )
                
                if st.button("💾 Guardar y Finalizar", key="btn_save_bottom", use_container_width=True):
                    btn_save_bottom = True
                    st.session_state.save_source = "bottom"
                
                # Container for bottom messages
                status_container_bottom = st.container()

            else:
                st.info("No hay datos suficientes para mostrar resumen mensual de este lote.")





            # --- LOGICA DE GUARDADO CENTRALIZADA ---
            if btn_save_top or btn_save_bottom:
                # Determine target container
                source = st.session_state.get("save_source", "bottom")
                target_container = status_container_top if source == "top" else status_container_bottom
                
                with target_container:
                     # Progress Bar for Saving
                     save_bar_text = st.empty()
                     save_bar = st.progress(0)
                     
                     save_bar_text.text("Generando Excel...")
                     save_bar.progress(30)
                     
                     import time
                     time.sleep(0.5) # Fake delay for visibility
                     save_bar.progress(60)
                     
                     # 0. Asegurar que todas las filas tengan UUID (Filas añadidas manualmente)
                     import uuid
                     for idx, row in edited_df.iterrows():
                         if pd.isna(row.get("uuid")) or not row.get("uuid"):
                             edited_df.at[idx, "uuid"] = str(uuid.uuid4())

                     # 1. Guardar Detalles JSON primero
                     if "temp_items_map" in st.session_state:
                         for _, row in edited_df.iterrows():
                             if "uuid" in row:
                                 u_id = row["uuid"]
                                 items = st.session_state.temp_items_map.get(u_id, [])
                                 if items:
                                     append_details(u_id, items)
     
                     # 2. Guardar Excel (incluyendo UUIDs)
                     result = save_and_style(edited_df)
                     
                     save_bar.progress(100)
                     time.sleep(0.2)
                     save_bar.empty()
                     save_bar_text.empty()
                         
                     if "Error" in result:
                         st.error(result)
                     else:
                         # Flag to show feedback after rerun
                         st.session_state.show_email_confirm = True
                         st.session_state.show_success_feedback = True
                         st.rerun()
            
            # Confirmation Dialog
            if st.session_state.get("show_email_confirm"):
                 source = st.session_state.get("save_source", "bottom")
                 target_container = status_container_top if source == "top" else status_container_bottom
                 
                 # Show feedback that was delayed due to rerun
                 if st.session_state.get("show_success_feedback"):
                     with target_container:
                         st.success("¡Datos guardados correctamente!")
                         st.balloons()
                         st.toast("Archivo actualizado: documents/gastos.xlsx", icon="✅")
                     st.session_state.show_success_feedback = False # Clear flag
                 
                 with target_container:
                    # Use a placeholder so we can clear the question once answered
                    dialog_placeholder = st.empty()
                    
                    with dialog_placeholder.container():
                        st.markdown("---")
                        st.info("¿Quieres enviar este reporte por correo?")
                        col_yes, col_no = st.columns(2)
                        yes_clicked = col_yes.button("📧 Sí, enviar")
                        no_clicked = col_no.button("No, gracias")
                    
                    if yes_clicked:
                        dialog_placeholder.empty() # Clear the question UI
                        with st.spinner("Enviando correo..."):
    
                            # Determine file based on button source
                            source = st.session_state.get("save_source", "bottom")
                            
                            if source == "top":
                                 file_to_send = "documents/gastos.xlsx"
                            else:
                                 file_to_send = "documents/gastos_mensuales.xlsx"
                                 
                            email_result = send_email_with_excel(file_to_send)
                            
                        if email_result is True:
                            st.success(f"Resumen enviado a {TARGET_EMAIL}")
                        else:
                            st.error(f"Error enviando correo: {email_result}")
                        
                        import time
                        time.sleep(1.5) # Allow user to read success message before rerun
                        st.session_state.show_email_confirm = False
                        # Reset Uploader
                        st.session_state.uploader_key += 1
                        st.session_state.processed_file_ids = [] # Clear memory of files
                        st.rerun()
                        
                    if no_clicked:
                        dialog_placeholder.empty()
                        st.session_state.show_email_confirm = False
                        # Reset Uploader
                        st.session_state.uploader_key += 1
                        st.session_state.processed_file_ids = []
                        st.rerun()


                        
    else:
        # PANTALLA DE BIENVENIDA / DASHBOARD
        st.markdown("""
        <div style="text-align: center; color: #6c757d; margin-top: 2rem; margin-bottom: 2rem;">
            <h3>👆 Sube tus imágenes para comenzar</h3>
            <p>Soporta JPG, JPEG, PNG, WEBP, PDF y HEIC</p>
        </div>
        """, unsafe_allow_html=True)


