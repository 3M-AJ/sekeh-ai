import os
import re
from io import BytesIO

try:
    from fpdf import FPDF
except ImportError:  # pragma: no cover
    FPDF = None

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:  # pragma: no cover
    arabic_reshaper = None
    get_display = None


PERSIAN_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def _find_persian_font() -> str | None:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        os.path.join(base_dir, "assets", "fonts", "Vazirmatn-Regular.ttf"),
        os.path.join(base_dir, "assets", "fonts", "DejaVuSans.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/system/fonts/NotoNaskhArabic-Regular.ttf",
        "/system/fonts/DroidNaskh-Regular.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def shape_rtl_text(text: str) -> str:
    """Shape Persian/Arabic glyphs and apply BiDi display ordering for mixed RTL/LTR lines."""
    if not text:
        return ""
    if arabic_reshaper is not None and get_display is not None:
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    return text


def _wrap_line(line: str, max_chars: int = 82) -> list[str]:
    line = line.strip()
    if not line:
        return [""]
    words = line.split(" ")
    wrapped = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current = f"{current} {word}"
        else:
            wrapped.append(current)
            current = word
    if current:
        wrapped.append(current)
    return wrapped


def _sanitize_plain_text(text: str) -> str:
    """Ensure no raw HTML or control characters enter the PDF template."""
    cleaned = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    return cleaned


def _build_minimal_pdf_fallback(title: str, content: str) -> bytes:
    """
    Minimal valid PDF 1.4 fallback when fpdf2 is unavailable.
    Used only if optional PDF dependencies are missing.
    """
    safe_title = _sanitize_plain_text(title).encode("ascii", "replace").decode("ascii")
    safe_body = _sanitize_plain_text(content).encode("ascii", "replace").decode("ascii")
    lines = [safe_title, ""] + safe_body.splitlines()[:60]

    def _esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream_lines = ["BT", "/F1 11 Tf", "50 780 Td", "14 TL"]
    for idx, line in enumerate(lines):
        if idx == 0:
            stream_lines.append(f"({_esc(line[:95])}) Tj")
        else:
            stream_lines.append(f"T* ({_esc(line[:95])}) Tj")
    stream_lines.append("ET")
    stream_bytes = "\n".join(stream_lines).encode("latin-1", "replace")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream endobj\n",
    ]

    buf = BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def generate_resume_pdf(title: str, content: str) -> bytes:
    """
    Generate an application-controlled PDF for a Resume record.
    Supports Persian RTL text with mixed LTR tokens (e.g. Python, URLs) and pagination.
    """
    clean_title = _sanitize_plain_text(title).strip() or "Resume"
    clean_content = _sanitize_plain_text(content).strip()

    if FPDF is None:
        return _build_minimal_pdf_fallback(clean_title, clean_content)

    font_path = _find_persian_font()
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(16, 16, 16)
    pdf.add_page()

    has_unicode_font = False
    if font_path:
        try:
            pdf.add_font("PersianFont", "", font_path)
            has_unicode_font = True
        except Exception:
            has_unicode_font = False

    is_rtl_doc = bool(PERSIAN_CHAR_RE.search(clean_title + "\n" + clean_content))
    align = "R" if is_rtl_doc else "L"

    if has_unicode_font:
        pdf.set_font("PersianFont", size=16)
        rendered_title = shape_rtl_text(clean_title) if is_rtl_doc else clean_title
    else:
        pdf.set_font("Helvetica", style="B", size=15)
        rendered_title = clean_title.encode("latin-1", "replace").decode("latin-1")

    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 10, rendered_title, align=align, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    y = pdf.get_y()
    pdf.set_draw_color(180, 180, 180)
    pdf.line(16, y, 194, y)
    pdf.ln(5)

    if has_unicode_font:
        pdf.set_font("PersianFont", size=11)
    else:
        pdf.set_font("Helvetica", size=11)

    for raw_line in clean_content.split("\n"):
        stripped = raw_line.strip()
        if not stripped:
            pdf.ln(3)
            continue

        line_is_rtl = bool(PERSIAN_CHAR_RE.search(stripped))
        line_align = "R" if line_is_rtl else "L"

        for wrapped in _wrap_line(stripped, max_chars=78):
            if has_unicode_font:
                out_line = shape_rtl_text(wrapped) if line_is_rtl else wrapped
            else:
                out_line = wrapped.encode("latin-1", "replace").decode("latin-1")
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 7, out_line, align=line_align, new_x="LMARGIN", new_y="NEXT")

    raw_output = pdf.output()
    if isinstance(raw_output, (bytes, bytearray)):
        return bytes(raw_output)
    return raw_output.encode("latin-1")
