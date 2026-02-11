import pandas as pd
import os
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Border, Side, Font
from openpyxl.utils import get_column_letter

EXCEL_PATH = os.path.join("documents", "gastos.xlsx")

def load_existing_data():
    """Carga los datos existentes o devuelve un DataFrame vacío."""
    if os.path.exists(EXCEL_PATH):
        try:
            df = pd.read_excel(EXCEL_PATH, engine='openpyxl')
            
            # FILTRO: Eliminar filas vacías
            df = df.dropna(how='all')
            
            # FILTRO DE RESUMEN AGRESIVO:
            # Un registro válido DEBE tener un UUID asignado (generado al procesar).
            # Las filas de resumen o líneas de dibujo en el Excel no tienen UUID.
            if 'uuid' in df.columns:
                # Nos quedamos solo con los que tienen algo que parezca un ID (no nulo, no vacío)
                df = df[df['uuid'].notna()]
                df = df[df['uuid'].astype(str).str.strip() != ""]
                
                # Eliminar si contiene palabras clave de resumen (Doble check)
                summary_keywords = "RESUMEN|TOTAL|CATEGORÍA|GRAN TOTAL"
                df = df[~df['uuid'].astype(str).str.contains(summary_keywords, case=False, na=False)]
            
            # 2. Filtrar por 'comercio' (Resumenes a veces ponen números o etiquetas ahí)
            if 'comercio' in df.columns:
                summary_keywords_text = "RESUMEN|TOTAL|GRAN TOTAL"
                df = df[~df['comercio'].astype(str).str.contains(summary_keywords_text, case=False, na=False)]
                
                # Eliminar si 'comercio' es un número (es un Total filtrado en la columna equivocada)
                df = df[pd.to_numeric(df['comercio'], errors='coerce').isna()]
                # Asegurar que no hay vacíos en comercio para datos operativos
                df = df.dropna(subset=['comercio'])
                
            return df
        except Exception as e:
            # Si el archivo está vacío o corrupto, devolver DF vacío con columnas base
            return pd.DataFrame(columns=["uuid", "comercio", "fecha", "total", "categoria"])
    else:
        return pd.DataFrame(columns=["uuid", "comercio", "fecha", "total", "categoria"])

def save_and_style(dataframe):
    """Guarda el DataFrame añadiéndolo al historial y aplica estilos."""
    try:
        # 1. Cargar datos existentes
        df_history = load_existing_data()
        
        # 2. Asegurar columnas en el nuevo dataframe
        # Si no traen UUID, se generarán fuera, pero aquí nos aseguramos de pasarlo
        # User Request: Comercio First, Categoria Last
        cols = ["uuid", "comercio", "fecha", "total", "categoria"]
        # Filtrar solo columnas que existan en el input, pero uuid es crítico
        dataframe = dataframe[[c for c in cols if c in dataframe.columns]]
        
        # --- FIX: EVITAR DUPLICADOS ---
        # Si ya existen UUIDs en el historial, filtramos los que intentamos guardar de nuevo
        if not df_history.empty and "uuid" in df_history.columns and "uuid" in dataframe.columns:
            existing_uuids = set(df_history["uuid"].dropna().astype(str).tolist())
            # Filtramos el dataframe entrante
            dataframe = dataframe[~dataframe["uuid"].astype(str).isin(existing_uuids)]
            
            if dataframe.empty:
                # Si todos son duplicados, no hace falta concatenar ni guardar nada nuevo.
                # Pero podríamos querer regenerar estilos/reportes.
                # Devolvemos un mensaje informativo que no sea Error
                pass 

        
        # 3. Concatenar (Append)
        # Usamos concat para unir historial + nuevos
        if not df_history.empty:
            df_combined = pd.concat([df_history, dataframe], ignore_index=True)
        else:
            df_combined = dataframe
            
        # 4. Asegurar fechas y ordenar
        if "fecha" in df_combined.columns:
            df_combined["fecha"] = pd.to_datetime(df_combined["fecha"], errors='coerce')
            
            # Separar datos con fecha y sin fecha para ordenar
            df_dates = df_combined.dropna(subset=["fecha"]).sort_values(by="fecha", ascending=True)
            df_no_dates = df_combined[df_combined["fecha"].isna()].copy()
            
            # Remplazar NaT con "Sin Fecha"
            if not df_no_dates.empty:
                df_no_dates["fecha"] = "Sin Fecha"
                
            # Combinar: Fechas ordenadas primero, luego Sin Fecha
            df_combined = pd.concat([df_dates, df_no_dates], ignore_index=True)
            
        # Reordenar columnas finales para garantizar el orden pedido
        # Cols definition matches the one at the start of function
        final_cols = ["uuid", "comercio", "fecha", "total", "categoria"]
        # Filter to only existing columns (in case some are missing in old data/errors)
        final_cols_present = [c for c in final_cols if c in df_combined.columns]
        df_combined = df_combined[final_cols_present]
            
        # 5. Guardar (Sobrescribiendo con el dataset completo unido)
        # Asegurar directorio
        os.makedirs(os.path.dirname(EXCEL_PATH), exist_ok=True)
        
        with open(EXCEL_PATH, "a"):
            pass # Check permissions
            
        df_combined.to_excel(EXCEL_PATH, index=False, engine='openpyxl')
        
        # 6. Aplicar estilos
        apply_styles()
        
        # 7. Actualizar reporte mensual
        update_monthly_report()
        
        # 8. Sincronizar Detalles (Borrar huérfanos)
        if "uuid" in df_combined.columns:
            # Obtener lista de UUIDs válidos (como strings)
            valid_uuids = set(df_combined["uuid"].dropna().astype(str).tolist())
            from utils.details_manager import sync_details
            sync_details(valid_uuids)

        return "Guardado exitoso"
        
    except PermissionError:
        return "Error: El archivo Excel está abierto. Ciérralo y vuelve a intentar."
    except Exception as e:
        return f"Error al guardar: {str(e)}"

def apply_styles():
    wb = load_workbook(EXCEL_PATH)
    ws = wb.active
    
    # Colores por categoría
    colors = {
        "Comida": "90EE90",      # LightGreen
        "Transporte": "ADD8E6",  # LightBlue
        "Ocio": "FFA500",        # Orange
        "Otros": "D3D3D3",       # LightGray
        "Alimentación": "90EE90",
        "Salud": "FFB6C1",      # LightPink
        "Hogar": "F0E68C",      # Khaki
        "Tecnología": "E0FFFF", # LightCyan
        "Ropa": "D8BFD8"        # Thistle
    }
    
    # Bordes
    thin_border = Border(left=Side(style='thin'), 
                         right=Side(style='thin'), 
                         top=Side(style='thin'), 
                         bottom=Side(style='thin'))
    
    # Headers
    if ws.max_row >= 1:
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
            cell.border = thin_border
    
    # Filas de datos
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        # Category is now at the END (Column H, index 7) assuming UUID is first
        # But wait, did we save UUID? Yes.
        # Order: uuid, comercio, fecha, total, base, iva_percent, cuota_iva, categoria
        
        # Indices in 'row' tuple (0-based)
        # 0: uuid
        # 1: comercio
        # 2: fecha
        # 3: total
        # 4: categoria
        
        # Check bounds just in case old files dont have UUID or structure matches
        if len(row) > 4:
            category_cell = row[4]
            cat_value = category_cell.value
        else:
            category_cell = row[-1] # Last one
            cat_value = category_cell.value
        
        fill_color = colors.get(cat_value, "FFFFFF")
        fill = PatternFill(start_color=fill_color, end_color=fill_color, fill_type="solid")
        
        for cell in row:
            cell.border = thin_border
            # Aplicar formato moneda
            # 1 (0): UUID
            # 2 (1): Comercio
            # 3 (2): Fecha -> Date
            # 4 (3): Total -> Currency
            # 5 (4): Base -> Currency
            # 6 (5): IVA % -> Percentage
            # 7 (6): Cuota IVA -> Currency
            # 8 (7): Categoria
            
            # Using cell.col_idx (1-based)
            c_idx = cell.col_idx
            
            if c_idx == 4: # Total
                cell.number_format = '#,##0.00€'
            elif c_idx == 3: # Fecha
                # Si es "Sin Fecha" (string), no aplicar formato de fecha
                val = cell.value
                if val != "Sin Fecha":
                    cell.number_format = 'DD/MM/YYYY'
        
        # Colorear la celda de categoría (y tal vez toda la fila? No, solo la celda solía ser)
        # El código anterior solo coloreaba `category_cell`.
        if cat_value in colors:
            category_cell.fill = fill
            
    # AutoFilter
    ws.auto_filter.ref = ws.dimensions
    
    # Resumen Inteligente
    create_summary(ws, colors)

    # Ajustar ancho de columnas automáticamente
    for column_cells in ws.columns:
        length = max(len(str(cell.value) or "") for cell in column_cells)
        # Añadir un poco de margen, especialmente para fechas
        adjusted_width = (length + 2) * 1.2
        ws.column_dimensions[get_column_letter(column_cells[0].column)].width = adjusted_width
        
    # Ocultar columna UUID (A)
    ws.column_dimensions['A'].hidden = True
        
    wb.save(EXCEL_PATH)

def create_summary(ws, colors):
    # Calcular totales
    data = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        # Order: uuid, comercio, fecha, total, categoria
        # Index: 0,    1,        2,     3,     4
        
        if len(row) > 4 and row[3] is not None: # Total at index 3
            try:
                val = float(row[3])
                cat = row[4] # Category at index 4
                data.append((cat, val))
            except: 
                pass
    
    df_calc = pd.DataFrame(data, columns=["categoria", "total"])
    if not df_calc.empty:
        summary = df_calc.groupby("categoria")["total"].sum()
        grand_total = summary.sum()
        
        # Estilos comunes
        gray_fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
        thin_border = Border(left=Side(style='thin'), 
                         right=Side(style='thin'), 
                         top=Side(style='thin'), 
                         bottom=Side(style='thin'))

        # Encontrar dónde escribir (dejar 2 filas vacías)
        start_row = ws.max_row + 3
        
        # Header Resumen
        # Usar columnas 2 (B) y 3 (C) porque la 1 (A/UUID) está oculta
        ws.merge_cells(start_row=start_row, start_column=2, end_row=start_row, end_column=3)
        header_cell = ws.cell(row=start_row, column=2, value="RESUMEN POR CATEGORÍA")
        header_cell.font = Font(bold=True)
        header_cell.fill = gray_fill
        header_cell.border = thin_border
        
        # Alineación centrada para el merged cell
        from openpyxl.styles import Alignment
        header_cell.alignment = Alignment(horizontal='center', vertical='center')
        
        r = start_row + 1
        for cat, total in summary.items():
            # Celda Categoría (Column 2/B)
            cat_cell = ws.cell(row=r, column=2, value=cat)
            
            # Color de la categoría
            fill_color = colors.get(cat, "FFFFFF")
            cat_cell.fill = PatternFill(start_color=fill_color, end_color=fill_color, fill_type="solid")
            cat_cell.border = thin_border
            
            # Celda Total (Column 3/C)
            c = ws.cell(row=r, column=3, value=total)
            c.number_format = '#,##0.00€'
            c.border = thin_border
            r += 1
            
        # Gran Total
        r += 1
        grand_total_label = ws.cell(row=r, column=2, value="GRAN TOTAL")
        grand_total_label.font = Font(bold=True, size=12, color="FF0000") # Mantenemos letras rojas? User dijo "fondo que le acabas de poner a Resumen".
        # El user dijo: "mismo color de fondo que le acabas de poner a RESUMEN POR CATEGORIA"
        # Asumo que quiere el fondo gris, pero ¿mantiene el texto rojo? Probablemente.
        grand_total_label.fill = gray_fill
        grand_total_label.border = thin_border
        
        c = ws.cell(row=r, column=3, value=grand_total)
        c.font = Font(bold=True, size=12)
        c.number_format = '#,##0.00€'
        c.border = thin_border

def get_monthly_summary(df=None):
    """Calcula el gasto total por mes y año. Si df is None, carga histórico."""
    if df is None:
        df = load_existing_data()
    else:
        df = df.copy() # Avoid modifying original
        
    if df.empty or "fecha" not in df.columns or "total" not in df.columns:
        return pd.DataFrame()
        
    # Asegurar tipo fecha
    df["fecha"] = pd.to_datetime(df["fecha"], errors='coerce')
    
    # Separar datos con y sin fecha
    df_valid = df.dropna(subset=["fecha"]).copy()
    df_nodate = df[df["fecha"].isna()].copy()
    
    # Process Valid Dates
    summary_valid = pd.DataFrame()
    if not df_valid.empty:
        df_valid["Año"] = df_valid["fecha"].dt.year.astype(str)
        df_valid["Mes"] = df_valid["fecha"].dt.month
        
        # Mapeo de meses a español
        meses_es = {
            1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
            7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
        }
        df_valid["Mes_Nombre"] = df_valid["Mes"].map(meses_es)
        
        summary_valid = df_valid.groupby(["Año", "Mes", "Mes_Nombre"])["total"].sum().reset_index()
        summary_valid = summary_valid.sort_values(by=["Año", "Mes"], ascending=[False, False])
    
    # Process No Dates
    summary_nodate = pd.DataFrame()
    if not df_nodate.empty:
        total_nodate = df_nodate["total"].sum()
        # Create a matching dataframe structure using a placeholder for Year to ensure it appears at the top or bottom as desired
        # Using "Sin Fecha" as Year string.
        summary_nodate = pd.DataFrame([{
            "Año": "Sin Fecha", 
            "Mes": 0, 
            "Mes_Nombre": "Sin Fecha", 
            "total": total_nodate
        }])
        
    # Combine
    if not summary_valid.empty and not summary_nodate.empty:
        summary = pd.concat([summary_nodate, summary_valid], ignore_index=True)
    elif not summary_valid.empty:
        summary = summary_valid
    elif not summary_nodate.empty:
        summary = summary_nodate
    else:
        summary = pd.DataFrame()
        
    return summary

def update_monthly_report():
    """Genera y guarda el reporte mensual en un Excel separado."""
    summary = get_monthly_summary()
    if summary.empty:
        return
        
    MONTHLY_EXCEL_PATH = os.path.join("documents", "gastos_mensuales.xlsx")
    
    # Crear Excel con openpyxl
    wb = load_workbook(MONTHLY_EXCEL_PATH) if os.path.exists(MONTHLY_EXCEL_PATH) else None
    
    # Si no existe o queremos recrearlo limpio (mejor recrear para garantizar orden y subtotales frescos)
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Resumen Mensual"
    
    # Estilos
    header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid") # Azul
    subtotal_fill = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid") # Gris claro
    white_font = Font(color="FFFFFF", bold=True)
    bold_font = Font(bold=True)
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
    
    # Encabezados
    headers = ["Año", "Mes", "Total Mensual"]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = white_font
        cell.border = thin_border
        
    # Datos con Subtotales por Año
    current_year = None
    year_total = 0
    row_idx = 2
    
    # Iterar sobre los grupos
    for year, group in summary.groupby("Año", sort=False): # sort=False porque ya ordenamos summary
        # Datos del año
        for _, row in group.iterrows():
            ws.cell(row=row_idx, column=1, value=row["Año"]).border = thin_border
            ws.cell(row=row_idx, column=2, value=row["Mes_Nombre"]).border = thin_border
            
            c = ws.cell(row=row_idx, column=3, value=row["total"])
            c.number_format = '#,##0.00€'
            c.border = thin_border
            
            row_idx += 1
            
        # Subtotal del año
        year_sum = group["total"].sum()
        
        # Fila Subtotal
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=2)
        sub_cell = ws.cell(row=row_idx, column=1, value=f"Total {year}")
        sub_cell.font = bold_font
        sub_cell.fill = subtotal_fill
        sub_cell.alignment = openpyxl.styles.Alignment(horizontal='right')
        sub_cell.border = thin_border
        
        # Corrección borde celda merges (el borde derecho del merge necesita aplicarse a la col 2 visiblemente?)
        # Openpyxl a veces es tricky con bordes en merged cells. Aplicamos borde a la celda 2 explicita tambien.
        ws.cell(row=row_idx, column=2).border = thin_border 
        
        val_cell = ws.cell(row=row_idx, column=3, value=year_sum)
        val_cell.font = bold_font
        val_cell.fill = subtotal_fill
        val_cell.number_format = '#,##0.00€'
        val_cell.border = thin_border
        
        row_idx += 1
        
    # Ajustar anchos
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 20
    
    wb.save(MONTHLY_EXCEL_PATH)
    return MONTHLY_EXCEL_PATH

def clear_all_data():
    """
    Elimina todos los archivos de datos (Excel y JSON) de la carpeta documents.
    """
    files_to_delete = [
        "documents/gastos.xlsx",
        "documents/gastos_mensuales.xlsx",
        "documents/ticket_details.json"
    ]
    
    deleted_any = False
    try:
        import os
        for file_path in files_to_delete:
            if os.path.exists(file_path):
                os.remove(file_path)
                deleted_any = True
        return True, "Datos eliminados correctamente."
    except Exception as e:
        return False, f"Error al eliminar datos: {e}"
