from fpdf import FPDF
import os

class DBDocumentationPDF(FPDF):
    def header(self):
        # Arial bold 15
        self.set_font('Arial', 'B', 15)
        # Move to the right
        self.cell(80)
        # Title
        self.cell(30, 10, 'Documentación de Base de Datos - CAD-INEN', 0, 0, 'C')
        # Line break
        self.ln(20)

    def footer(self):
        # Position at 1.5 cm from bottom
        self.set_y(-15)
        # Arial italic 8
        self.set_font('Arial', 'I', 8)
        # Page number
        self.cell(0, 10, 'Página ' + str(self.page_no()) + '/{nb}', 0, 0, 'C')

    def chapter_title(self, title):
        self.set_font('Arial', 'B', 12)
        self.set_fill_color(219, 234, 254)  # Light blue #DBEAFE
        self.cell(0, 10, f"  {title}", 0, 1, 'L', fill=True)
        self.ln(4)

    def chapter_body(self, text):
        self.set_font('Arial', '', 10)
        self.multi_cell(0, 5, text)
        self.ln()

    def draw_table(self, header, data):
        # Colors, line width and bold font
        self.set_fill_color(59, 130, 246) # Blue
        self.set_text_color(255)
        self.set_draw_color(0)
        self.set_line_width(.3)
        self.set_font('', 'B')
        
        # Header
        w = [40, 50, 100]
        for i in range(len(header)):
            self.cell(w[i], 7, header[i], 1, 0, 'C', 1)
        self.ln()
        
        # Color and font restoration
        self.set_fill_color(243, 244, 246)
        self.set_text_color(0)
        self.set_font('')
        
        # Data
        fill = False
        for row in data:
            self.cell(w[0], 6, row[0], 'LR', 0, 'L', fill)
            self.cell(w[1], 6, row[1], 'LR', 0, 'L', fill)
            self.cell(w[2], 6, row[2], 'LR', 0, 'L', fill)
            self.ln()
            fill = not fill
        self.cell(sum(w), 0, '', 'T')
        self.ln(10)

def generate_pdf():
    pdf = DBDocumentationPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    
    pdf.chapter_title("1. Introducción y Arquitectura")
    pdf.chapter_body("El sistema CAD-INEN utiliza una arquitectura de persistencia híbrida. "
                    "PostgreSQL gestiona los metadatos y la lógica relacional, mientras que "
                    "el sistema de archivos externo (C:\\CAD_INEN_DATA) almacena las imágenes médicas "
                    "y los resultados de análisis de IA.")

    # 1. Patients
    pdf.chapter_title("2. Tabla: patients (Pacientes)")
    header = ['Columna', 'Tipo', 'Descripción']
    data = [
        ['id', 'Integer', 'Clave primaria autoincremental.'],
        ['dni', 'String(15)', 'Documento de identidad (DNI). Único.'],
        ['full_name', 'String(150)', 'Nombre completo del paciente.'],
        ['age', 'SmallInt', 'Edad al momento del registro.'],
        ['gender', 'String(15)', 'Género (Femenino / Masculino).'],
        ['phone', 'String(20)', 'Teléfono de contacto.'],
        ['address', 'Text', 'Dirección domiciliaria.'],
    ]
    pdf.draw_table(header, data)

    # 2. Studies
    pdf.chapter_title("3. Tabla: studies (Estudios)")
    data = [
        ['id', 'Integer', 'Clave primaria.'],
        ['study_code', 'String(30)', 'Código único (ej. STD-5A2B1C).'],
        ['status', 'String(20)', 'pending, analyzed, reported.'],
        ['predicted_class', 'String(20)', 'normal, benign, malignant.'],
        ['study_date', 'Date', 'Fecha de toma de la mamografía.'],
        ['laterality', 'String(20)', 'bilateral, izquierdo, derecho.'],
    ]
    pdf.draw_table(header, data)

    # 3. Acquisitions
    pdf.chapter_title("4. Tabla: acquisitions (Imágenes DICOM)")
    data = [
        ['id', 'Integer', 'Clave primaria.'],
        ['acquisition_code', 'String(30)', 'Código de la toma.'],
        ['view_type', 'String(10)', 'mlo o cc.'],
        ['laterality', 'String(20)', 'izquierdo o derecho.'],
        ['image_path', 'Text', 'Ruta absoluta en C:\\CAD_INEN_DATA\\uploads.'],
        ['status', 'String(30)', 'acquired, processing, failed.'],
    ]
    pdf.draw_table(header, data)

    # 4. Predictions
    pdf.chapter_title("5. Tabla: predictions (Resultados IA)")
    data = [
        ['id', 'Integer', 'Clave primaria.'],
        ['study_id', 'Integer', 'Relación con el estudio analizado.'],
        ['prob_malignant', 'Numeric', 'Probabilidad de cáncer (0-1).'],
        ['processed_image_mlo', 'Text', 'Ruta al PNG con realce de IA.'],
        ['mask_path_mlo', 'Text', 'Ruta a la máscara de segmentación.'],
        ['inference_ms', 'Integer', 'Tiempo de ejecución en milisegundos.'],
    ]
    pdf.draw_table(header, data)

    # 5. Detections
    pdf.chapter_title("6. Tabla: detections (Hallazgos Focalizados)")
    data = [
        ['id', 'Integer', 'Clave primaria.'],
        ['cls', 'String(50)', 'Tipo de hallazgo: mass, calcification.'],
        ['confidence', 'Numeric', 'Confianza de la detección (0-1).'],
        ['bbox_x, y, w, h', 'Integer', 'Coordenadas de la caja en píxeles.'],
        ['view_type', 'String(10)', 'mlo o cc.'],
    ]
    pdf.draw_table(header, data)

    output_path = "../DOCUMENTACION_TECNICA_BD.pdf"
    pdf.output(output_path)
    print(f"PDF generado exitosamente en: {os.path.abspath(output_path)}")

if __name__ == "__main__":
    generate_pdf()
