"""
HOSPIGLOBAL - PDF Generator (Pixel-Perfect Documents)
======================================================
Generate A4 PDF documents from HTML templates.
Supports: Prescriptions, Invoices, Lab Reports, Discharge Summaries.

Uses: WeasyPrint + Jinja2

Usage:
    from app.core.pdf import PDFGenerator
    
    pdf = PDFGenerator()
    pdf_bytes = await pdf.generate(
        "prescription",
        {"patient": patient, "medications": meds}
    )
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional
from io import BytesIO

from jinja2 import Environment, FileSystemLoader, select_autoescape
try:
    from weasyprint import HTML, CSS
except (ImportError, OSError):
    HTML = None
    CSS = None

logger = logging.getLogger(__name__)


# =============================================================================
# TEMPLATE CONFIGURATION
# =============================================================================

TEMPLATES_DIR = Path(__file__).parent.parent / "templates" / "pdf"

# Base CSS for A4 documents
BASE_CSS = """
@page {
    size: A4;
    margin: 1.5cm;
    @top-center {
        content: element(header);
    }
    @bottom-center {
        content: counter(page) " / " counter(pages);
        font-size: 10px;
        color: #666;
    }
}

body {
    font-family: 'Helvetica', 'Arial', sans-serif;
    font-size: 11pt;
    line-height: 1.4;
    color: #333;
}

.header {
    position: running(header);
    text-align: center;
    border-bottom: 1px solid #ccc;
    padding-bottom: 10px;
    margin-bottom: 20px;
}

.logo {
    max-height: 60px;
}

h1 { font-size: 16pt; margin-bottom: 10px; }
h2 { font-size: 14pt; margin-bottom: 8px; }
h3 { font-size: 12pt; margin-bottom: 6px; }

table {
    width: 100%;
    border-collapse: collapse;
    margin: 15px 0;
}

th, td {
    border: 1px solid #ddd;
    padding: 8px;
    text-align: left;
}

th {
    background-color: #f5f5f5;
    font-weight: bold;
}

.signature-block {
    margin-top: 40px;
    text-align: right;
}

.signature-line {
    border-top: 1px solid #333;
    width: 200px;
    margin-left: auto;
    padding-top: 5px;
}

.footer-legal {
    font-size: 9pt;
    color: #666;
    margin-top: 30px;
    border-top: 1px solid #ccc;
    padding-top: 10px;
}
"""


class PDFGenerator:
    """
    Generate professional PDF documents from templates.
    """
    
    def __init__(self, templates_dir: Optional[Path] = None):
        """
        Initialize PDF generator.
        
        Args:
            templates_dir: Path to HTML templates (default: app/templates/pdf)
        """
        self.templates_dir = templates_dir or TEMPLATES_DIR
        
        # Ensure templates directory exists
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup Jinja2
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=select_autoescape(['html', 'xml']),
            trim_blocks=True,
            lstrip_blocks=True
        )
        
        # Register custom filters
        self.env.filters['format_date'] = self._format_date
        self.env.filters['format_money'] = self._format_money
    
    def _format_date(self, value, format: str = "%d/%m/%Y") -> str:
        """Format date for display."""
        if hasattr(value, 'strftime'):
            return value.strftime(format)
        return str(value)
    
    def _format_money(self, value, currency: str = "USD") -> str:
        """Format monetary value."""
        try:
            amount = float(value)
            return f"{currency} {amount:,.2f}"
        except (ValueError, TypeError):
            return str(value)
    
    async def generate(
        self,
        template_name: str,
        context: Dict[str, Any],
        extra_css: Optional[str] = None
    ) -> bytes:
        """
        Generate PDF from template.
        
        Args:
            template_name: Template file name (without .html)
            context: Variables to pass to template
            extra_css: Additional CSS to apply
            
        Returns:
            PDF file as bytes
        """
        # Load and render template
        try:
            template = self.env.get_template(f"{template_name}.html")
        except Exception:
            # Fallback to default template
            template = self.env.from_string(self._get_default_template(template_name))
        
        html_content = template.render(**context)
        
        # Combine CSS
        css = BASE_CSS
        if extra_css:
            css += "\n" + extra_css
        
        # Generate PDF
        html = HTML(string=html_content)
        pdf_buffer = BytesIO()
        html.write_pdf(pdf_buffer, stylesheets=[CSS(string=css)])
        
        logger.info(f"Generated PDF: {template_name}")
        return pdf_buffer.getvalue()
    
    async def generate_from_html(
        self,
        html_content: str,
        extra_css: Optional[str] = None
    ) -> bytes:
        """
        Generate PDF from raw HTML.
        
        Args:
            html_content: Full HTML document
            extra_css: Additional CSS
            
        Returns:
            PDF as bytes
        """
        css = BASE_CSS
        if extra_css:
            css += "\n" + extra_css
        
        html = HTML(string=html_content)
        pdf_buffer = BytesIO()
        html.write_pdf(pdf_buffer, stylesheets=[CSS(string=css)])
        
        return pdf_buffer.getvalue()
    
    def _get_default_template(self, template_type: str) -> str:
        """Get default template for common document types."""
        templates = {
            "prescription": """
<!DOCTYPE html>
<html>
<head><title>Prescription</title></head>
<body>
    <div class="header">
        <h1>{{ tenant.name }}</h1>
        <p>{{ tenant.address }}</p>
    </div>
    
    <h2>ORDONNANCE MÉDICALE</h2>
    
    <p><strong>Patient:</strong> {{ patient.full_name }}<br>
    <strong>Date:</strong> {{ date | format_date }}</p>
    
    <table>
        <thead>
            <tr><th>Médicament</th><th>Posologie</th><th>Durée</th></tr>
        </thead>
        <tbody>
        {% for med in medications %}
            <tr>
                <td>{{ med.name }}</td>
                <td>{{ med.dosage }}</td>
                <td>{{ med.duration }}</td>
            </tr>
        {% endfor %}
        </tbody>
    </table>
    
    <div class="signature-block">
        <p>{{ doctor.full_name }}<br>{{ doctor.specialty }}</p>
        <div class="signature-line">Signature</div>
    </div>
    
    <div class="footer-legal">
        <p>Document généré électroniquement. Non valide sans signature.</p>
    </div>
</body>
</html>
            """,
            
            "invoice": """
<!DOCTYPE html>
<html>
<head><title>Facture</title></head>
<body>
    <div class="header">
        <h1>{{ tenant.name }}</h1>
        <p>FACTURE N° {{ invoice.number }}</p>
    </div>
    
    <p><strong>Client:</strong> {{ patient.full_name }}<br>
    <strong>Date:</strong> {{ invoice.date | format_date }}</p>
    
    <table>
        <thead>
            <tr><th>Description</th><th>Qté</th><th>Prix Unit.</th><th>Total</th></tr>
        </thead>
        <tbody>
        {% for item in invoice.items %}
            <tr>
                <td>{{ item.description }}</td>
                <td>{{ item.quantity }}</td>
                <td>{{ item.unit_price | format_money }}</td>
                <td>{{ item.total | format_money }}</td>
            </tr>
        {% endfor %}
        </tbody>
        <tfoot>
            <tr>
                <td colspan="3"><strong>TOTAL</strong></td>
                <td><strong>{{ invoice.total | format_money }}</strong></td>
            </tr>
        </tfoot>
    </table>
    
    <div class="footer-legal">
        <p>{{ tenant.legal_notice }}</p>
    </div>
</body>
</html>
            """
        }
        
        return templates.get(template_type, templates["prescription"])
