from io import BytesIO
from pathlib import Path
from urllib.parse import quote

from django.http import HttpResponse
from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

import arabic_reshaper
from bidi.algorithm import get_display


PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 1.4 * cm


def _register_fonts():
    base_dir = Path(__file__).resolve().parent.parent
    font_candidates = [
        (
            base_dir / 'static' / 'fonts' / 'Amiri-Regular.ttf',
            base_dir / 'static' / 'fonts' / 'Amiri-Bold.ttf',
        ),
        (
            base_dir / 'static' / 'fonts' / 'Cairo-Regular.ttf',
            base_dir / 'static' / 'fonts' / 'Cairo-Bold.ttf',
        ),
        (
            base_dir / 'static' / 'fonts' / 'Cairo-Regular.ttf',
            base_dir / 'static' / 'fonts' / 'Cairo-SemiBold.ttf',
        ),
        (Path('C:/Windows/Fonts/arial.ttf'), Path('C:/Windows/Fonts/arialbd.ttf')),
        (Path('C:/Windows/Fonts/tahoma.ttf'), Path('C:/Windows/Fonts/tahomabd.ttf')),
    ]
    for regular, bold in font_candidates:
        if regular.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont('InvoiceArabic', str(regular)))
            pdfmetrics.registerFont(TTFont('InvoiceArabicBold', str(bold)))
            return 'InvoiceArabic', 'InvoiceArabicBold'
    return 'Helvetica', 'Helvetica-Bold'


FONT_REGULAR, FONT_BOLD = _register_fonts()


def _rtl(value):
    text = '' if value is None else str(value)
    return get_display(arabic_reshaper.reshape(text))


def _money(value):
    return f'{value:.2f}'


def _right_text(pdf, x, y, text, size=10, bold=False, color=colors.black):
    pdf.setFillColor(color)
    pdf.setFont(FONT_BOLD if bold else FONT_REGULAR, size)
    pdf.drawRightString(x, y, _rtl(text))
    pdf.setFillColor(colors.black)


def _center_text(pdf, x, y, text, size=10, bold=False, color=colors.black):
    pdf.setFillColor(color)
    pdf.setFont(FONT_BOLD if bold else FONT_REGULAR, size)
    pdf.drawCentredString(x, y, _rtl(text))
    pdf.setFillColor(colors.black)


def _line(pdf, y, color=colors.HexColor('#d1d5db')):
    pdf.setStrokeColor(color)
    pdf.line(MARGIN, y, PAGE_WIDTH - MARGIN, y)
    pdf.setStrokeColor(colors.black)


def _new_page(pdf, document_title='فاتورة'):
    pdf.showPage()
    _draw_header(pdf, document_title)
    return PAGE_HEIGHT - 5.0 * cm


def _draw_header(pdf, document_title='فاتورة'):
    from django.conf import settings

    pdf.setFillColor(colors.HexColor('#063970'))
    pdf.rect(0, PAGE_HEIGHT - 0.5 * cm, PAGE_WIDTH, 0.5 * cm, fill=True, stroke=False)

    logo_path = Path(settings.BASE_DIR) / 'static' / 'img' / 'logo.jpg'
    if logo_path.exists():
        pdf.drawImage(
            str(logo_path),
            MARGIN,
            PAGE_HEIGHT - 4.0 * cm,
            width=3.5 * cm,
            height=3.5 * cm,
            preserveAspectRatio=True,
            mask='auto',
        )

    _right_text(pdf, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 1.8 * cm, 'شركة البدر للكيماويات', 24, True, colors.HexColor('#063970'))
    _right_text(pdf, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 2.5 * cm, 'Al-Badr Chemicals', 14, False, colors.HexColor('#38bdf8'))

    pdf.setFillColor(colors.HexColor('#063970'))
    pdf.roundRect(PAGE_WIDTH - MARGIN - 5.0 * cm, PAGE_HEIGHT - 3.8 * cm, 5.0 * cm, 1.0 * cm, 4, fill=True, stroke=False)
    _center_text(pdf, PAGE_WIDTH - MARGIN - 2.5 * cm, PAGE_HEIGHT - 3.45 * cm, document_title, 14, True, colors.white)

    pdf.setStrokeColor(colors.HexColor('#38bdf8'))
    pdf.setLineWidth(2)
    pdf.line(MARGIN, PAGE_HEIGHT - 4.3 * cm, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 4.3 * cm)
    pdf.setLineWidth(1)
    pdf.setStrokeColor(colors.black)


def _draw_info(pdf, invoice, invoice_type):
    y = PAGE_HEIGHT - 4.3 * cm
    if invoice_type in {'sale', 'quote'}:
        partner = invoice.customer
        partner_label = 'بيانات العميل'
    else:
        partner = invoice.supplier
        partner_label = 'بيانات المورد'
    if invoice_type == 'quote':
        title = 'عرض سعر'
    elif invoice_type == 'sale':
        title = 'فاتورة بيع'
    else:
        title = 'فاتورة شراء'
    created_at = timezone.localtime(invoice.created_at)

    y -= 0.65 * cm
    _right_text(pdf, PAGE_WIDTH - MARGIN, y, f'{partner_label} : {partner.name}', 12, True, colors.HexColor('#063970'))
    y -= 0.65 * cm
    _right_text(pdf, PAGE_WIDTH - MARGIN, y, f'التاريخ : {created_at:%Y / %m / %d}', 11, False, colors.HexColor('#334155'))
    y -= 0.65 * cm
    _right_text(pdf, PAGE_WIDTH - MARGIN, y, f'{title} رقم : {invoice.pk}', 11, True, colors.HexColor('#334155'))
    y -= 1.0 * cm
    _right_text(pdf, PAGE_WIDTH - MARGIN, y, 'السيد الفاضل مدير المشتريات / المحترم', 12, True, colors.HexColor('#063970'))
    y -= 0.55 * cm
    _right_text(pdf, PAGE_WIDTH - MARGIN, y, 'تحية طيبة وبعد ،،', 11, False, colors.HexColor('#334155'))
    y -= 0.55 * cm
    _right_text(
        pdf,
        PAGE_WIDTH - MARGIN,
        y,
        'نود أن نشكركم على ثقتكم الغالية، ويسعدنا أن نحيطكم علماً ببيانات الأصناف المطلوبة:',
        11,
        False,
        colors.HexColor('#334155'),
    )
    return y - 0.95 * cm


def _draw_table_header(pdf, y):
    x = MARGIN
    width = PAGE_WIDTH - (2 * MARGIN)
    pdf.setFillColor(colors.HexColor('#063970'))
    pdf.rect(x, y - 0.8 * cm, width, 0.8 * cm, fill=True, stroke=False)
    headers = [
        ('م', 1.0 * cm),
        ('المنتج', 5.0 * cm),
        ('الوصف', 3.2 * cm),
        ('الكمية', 2.5 * cm),
        ('سعر الوحدة', 3.0 * cm),
        ('الإجمالي', 3.2 * cm),
    ]
    right = PAGE_WIDTH - MARGIN
    for label, col_width in headers:
        _right_text(pdf, right - 0.2 * cm, y - 0.55 * cm, label, 10, True, colors.white)
        right -= col_width
    return y - 0.8 * cm


def _draw_items(pdf, invoice, y, document_title='فاتورة'):
    y = _draw_table_header(pdf, y)
    row_height = 0.75 * cm
    widths = [1.0 * cm, 5.0 * cm, 3.2 * cm, 2.5 * cm, 3.0 * cm, 3.2 * cm]
    for index, item in enumerate(invoice.items.select_related('product'), start=1):
        if y < 4.5 * cm:
            y = _new_page(pdf, document_title)
            y = _draw_table_header(pdf, y)
        pdf.setFillColor(colors.white if index % 2 else colors.HexColor('#f8fafc'))
        pdf.rect(MARGIN, y - row_height, PAGE_WIDTH - 2 * MARGIN, row_height, fill=True, stroke=False)
        values = [
            index,
            item.product.name,
            getattr(item.product, 'unit', ''),
            item.quantity,
            _money(item.unit_price),
            _money(item.total_price),
        ]
        right = PAGE_WIDTH - MARGIN
        for value, col_width in zip(values, widths):
            _right_text(pdf, right - 0.2 * cm, y - 0.5 * cm, value, 10, False, colors.HexColor('#1e293b'))
            right -= col_width
        pdf.setStrokeColor(colors.HexColor('#cbd5e1'))
        pdf.rect(MARGIN, y - row_height, PAGE_WIDTH - 2 * MARGIN, row_height, fill=False, stroke=True)
        pdf.setStrokeColor(colors.black)
        y -= row_height
    return y - 0.4 * cm


def _draw_totals(pdf, invoice, y, invoice_type):
    if y < 4.5 * cm:
        y = _new_page(pdf, 'عرض سعر' if invoice_type == 'quote' else 'فاتورة')
    right = PAGE_WIDTH - MARGIN
    lines = [('الإجمالي قبل التوصيل', invoice.subtotal)]
    if invoice_type == 'sale':
        lines.append(('تكلفة التوصيل', invoice.delivery_fee))
    elif invoice_type == 'quote':
        lines.append(('تكلفة التوصيل', invoice.delivery_fee))
    else:
        lines.append(('مصاريف التوصيل', invoice.delivery_fee))
    if invoice_type == 'quote':
        lines.append(('الإجمالي النهائي', invoice.total_amount))
    else:
        lines.extend([
            ('المدفوع', invoice.paid_amount),
            ('المتبقي', invoice.remaining_amount),
            ('حالة الدفع', invoice.get_payment_status_display()),
            ('الإجمالي النهائي', invoice.total_amount),
        ])

    box_width = 8.5 * cm
    box_x = right - box_width
    row_h = 0.7 * cm
    box_height = len(lines) * row_h + 0.3 * cm

    pdf.setFillColor(colors.HexColor('#f0f9ff'))
    pdf.setStrokeColor(colors.HexColor('#38bdf8'))
    pdf.setLineWidth(1.5)
    pdf.roundRect(box_x, y - box_height, box_width, box_height, 6, fill=True, stroke=True)
    pdf.setStrokeColor(colors.black)

    yy = y - 0.65 * cm
    for label, value in lines:
        is_total = label == 'الإجمالي النهائي'
        if is_total:
            pdf.setStrokeColor(colors.HexColor('#38bdf8'))
            pdf.setLineWidth(1)
            pdf.line(box_x, yy + 0.5 * cm, right, yy + 0.5 * cm)

            _right_text(pdf, right - 0.3 * cm, yy + 0.05 * cm, label, 12, True, colors.HexColor('#063970'))
            _right_text(pdf, box_x + 3.0 * cm, yy + 0.05 * cm, str(value), 12, True, colors.HexColor('#063970'))
        else:
            is_remaining = label == 'المتبقي'
            _right_text(pdf, right - 0.3 * cm, yy, label, 10, is_remaining, colors.HexColor('#063970'))
            _right_text(pdf, box_x + 3.0 * cm, yy, str(value), 10, is_remaining, colors.HexColor('#334155'))
        yy -= row_h

    return y - box_height - 0.8 * cm


def build_invoice_pdf(invoice, invoice_type):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setTitle(f'{invoice_type}-invoice-{invoice.pk}')
    document_title = 'عرض سعر' if invoice_type == 'quote' else 'فاتورة'
    _draw_header(pdf, document_title)
    y = _draw_info(pdf, invoice, invoice_type)
    section_title = 'بيانات عرض السعر:' if invoice_type == 'quote' else 'بيانات الفاتورة:'
    _right_text(pdf, PAGE_WIDTH - MARGIN, y, section_title, 12, True)
    y -= 0.45 * cm
    y = _draw_items(pdf, invoice, y, document_title)
    _draw_totals(pdf, invoice, y, invoice_type)
    _line(pdf, 1.6 * cm)
    _center_text(pdf, PAGE_WIDTH / 2, 1.05 * cm, 'شكراً لتعاملكم معنا', 10, True, colors.HexColor('#0f172a'))
    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


def pdf_response(content, filename):
    response = HttpResponse(content, content_type='application/pdf')
    ascii_filename = ''.join(char if ord(char) < 128 else '-' for char in filename)
    ascii_filename = ascii_filename.replace(' ', '-').strip('-') or 'download.pdf'
    response['Content-Disposition'] = (
        f'attachment; filename="{ascii_filename}"; '
        f"filename*=UTF-8''{quote(filename)}"
    )
    return response

