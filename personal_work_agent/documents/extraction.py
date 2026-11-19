"""Local parsers only. No downloads, external URLs or mutation of source files."""
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django.conf import settings
from django.core.exceptions import ValidationError

ALLOWED = {'.pdf', '.docx', '.xlsx', '.txt', '.jpg', '.jpeg', '.png'}
MAX_TEXT = 2_000_000
MAX_PAGES = 200


def validate_file(upload):
    ext = Path(upload.name).suffix.lower()
    if ext not in ALLOWED:
        raise ValidationError('Chỉ hỗ trợ PDF, DOCX, XLSX, TXT, JPG, JPEG, PNG.')
    if not 0 < upload.size <= settings.DOCUMENT_MAX_BYTES:
        raise ValidationError('Tài liệu phải có nội dung và không vượt quá 10 MB.')
    head = upload.read(16)
    upload.seek(0)
    signatures = {'.pdf': b'%PDF-', '.png': b'\x89PNG\r\n\x1a\n', '.jpg': b'\xff\xd8\xff', '.jpeg': b'\xff\xd8\xff'}
    if ext in signatures and not head.startswith(signatures[ext]):
        raise ValidationError('Nội dung không khớp định dạng tài liệu.')
    if ext in {'.docx', '.xlsx'}:
        try:
            with ZipFile(upload) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(e.file_size for e in entries) > 50_000_000:
                    raise ValidationError('Tệp nén vượt giới hạn xử lý.')
                required = 'word/document.xml' if ext == '.docx' else 'xl/workbook.xml'
                if required not in archive.namelist():
                    raise ValidationError('Cấu trúc Office không hợp lệ.')
                if any('vbaproject' in e.filename.lower() or '/embeddings/' in e.filename.lower() for e in entries):
                    raise ValidationError('Không chấp nhận macro hoặc đối tượng nhúng.')
        except BadZipFile as exc:
            raise ValidationError('Tệp Office bị hỏng.') from exc
        finally:
            upload.seek(0)
    return ext


def ocr(image):
    import pytesseract
    from PIL import ImageOps
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    prepared = ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(image)))
    return pytesseract.image_to_string(prepared, lang='vie+eng', timeout=60).strip()


def extract(path):
    ext = Path(path).suffix.lower()
    pages = []
    if ext == '.txt':
        content = Path(path).read_text(encoding='utf-8-sig')
        if '\x00' in content:
            raise ValueError('Binary text')
        pages = [(1, 'Văn bản (không phân trang)', content, 'text')]
    elif ext == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(path)
        if reader.is_encrypted or len(reader.pages) > MAX_PAGES:
            raise ValueError('Encrypted or oversized PDF')
        renderer = None
        try:
            for number, page in enumerate(reader.pages, 1):
                content = (page.extract_text() or '').strip()
                method = 'text'
                if not content:
                    import pypdfium2
                    if renderer is None:
                        renderer = pypdfium2.PdfDocument(str(path))
                    pdf_page = renderer[number - 1]
                    try:
                        width, height = pdf_page.get_size()
                        if width * height * 4 > 25_000_000:
                            raise ValueError('Page too large')
                        bitmap = pdf_page.render(scale=2)
                        try:
                            with bitmap.to_pil() as image:
                                content = ocr(image)
                        finally:
                            bitmap.close()
                    finally:
                        pdf_page.close()
                    method = 'ocr'
                pages.append((number, f'Trang {number}', content, method))
        finally:
            if renderer is not None:
                renderer.close()
    elif ext in {'.png', '.jpg', '.jpeg'}:
        from PIL import Image
        with Image.open(path) as image:
            if image.width * image.height > 25_000_000:
                raise ValueError('Image too large')
            pages = [(1, 'Ảnh 1', ocr(image), 'ocr')]
    elif ext == '.docx':
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs]
        parts.extend(' | '.join(c.text for c in row.cells) for t in doc.tables for row in t.rows)
        pages = [(1, 'DOCX (không có số trang ổn định)', '\n'.join(parts), 'text')]
    elif ext == '.xlsx':
        from openpyxl import load_workbook
        workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for number, sheet in enumerate(workbook.worksheets, 1):
                if number > 50 or sheet.max_row > 10000 or sheet.max_column > 100:
                    raise ValueError('Workbook too large')
                content = '\n'.join(' | '.join(str(v) if v is not None else '' for v in row)
                                    for row in sheet.iter_rows(values_only=True))
                pages.append((number, f'Sheet: {sheet.title}', content, 'text'))
        finally:
            workbook.close()
    if not pages or any(not p[2].strip() for p in pages) or sum(len(p[2]) for p in pages) > MAX_TEXT:
        raise ValueError('Empty page or text limit exceeded')
    return pages
