"""Document extraction service. Files are processed in memory and not retained."""
import io
import os
import re
from concurrent.futures import ThreadPoolExecutor

import pymupdf as fitz
import pytesseract
from docx import Document
from flask import Flask, jsonify, render_template, request, send_file
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_UPLOAD_MB', '25')) * 1024 * 1024
MAX_PAGES = int(os.getenv('MAX_PAGES', '50'))
OCR_LANG = os.getenv('OCR_LANG', 'eng')
OCR_TIMEOUT = int(os.getenv('OCR_TIMEOUT', '60'))
WORKERS = max(1, min(int(os.getenv('OCR_WORKERS', '2')), 4))

class ExtractionError(Exception):
    pass

def ocr(image):
    if image.width * image.height > 40_000_000:
        raise ExtractionError('Image is too large (maximum 40 megapixels).')
    image = ImageOps.exif_transpose(image).convert('RGB')
    try:
        return pytesseract.image_to_string(image, lang=OCR_LANG, timeout=OCR_TIMEOUT).strip()
    except pytesseract.TesseractNotFoundError as exc:
        raise ExtractionError('OCR engine is not installed. See the setup instructions.') from exc
    except (pytesseract.TesseractError, RuntimeError) as exc:
        raise ExtractionError('OCR failed or timed out. Check the image and OCR language configuration.') from exc

def pdf_page(data, index):
    # Separate document handles make parallel processing safe.
    with fitz.open(stream=data, filetype='pdf') as doc:
        page = doc[index]
        text = page.get_text('text').strip()
        # Pages with little embedded text may be scans with a stray text layer.
        if len(re.sub(r'\s', '', text)) >= 40:
            return {'page': index + 1, 'text': text, 'method': 'embedded text'}
        if page.rect.width * page.rect.height * 4 > 40_000_000:
            raise ExtractionError('PDF page is too large to process.')
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        if pix.width * pix.height > 40_000_000:
            raise ExtractionError('PDF page is too large to process.')
        image = Image.frombytes('RGB', [pix.width, pix.height], pix.samples)
        scanned = ocr(image)
        return {'page': index + 1, 'text': scanned or text, 'method': 'OCR'}

def extract(data, filename):
    ext = os.path.splitext(filename.lower())[1]
    if not data:
        raise ExtractionError('The uploaded file is empty.')
    if ext == '.pdf':
        try:
            with fitz.open(stream=data, filetype='pdf') as doc:
                if doc.needs_pass:
                    raise ExtractionError('Password-protected PDFs are not supported.')
                count = len(doc)
                if not count or count > MAX_PAGES:
                    raise ExtractionError(f'PDF must have between 1 and {MAX_PAGES} pages.')
            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                pages = list(pool.map(lambda i: pdf_page(data, i), range(count)))
        except ExtractionError:
            raise
        except (ValueError, RuntimeError, fitz.FileDataError) as exc:
            raise ExtractionError('Could not read this PDF. It may be damaged.') from exc
    elif ext in ('.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff', '.bmp'):
        try:
            with Image.open(io.BytesIO(data)) as image:
                count = getattr(image, 'n_frames', 1)
                if count > MAX_PAGES:
                    raise ExtractionError(f'Image must have at most {MAX_PAGES} frames.')
                pages = []
                for i in range(count):
                    image.seek(i)
                    pages.append({'page': i + 1, 'text': ocr(image.copy()), 'method': 'OCR'})
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise ExtractionError('Could not read this image. It may be damaged or too large.') from exc
    elif ext == '.docx':
        try:
            doc = Document(io.BytesIO(data))
            # Preserve paragraph and table order in the document body.
            from docx.text.paragraph import Paragraph
            from docx.table import Table
            parts = []
            for child in doc.element.body.iterchildren():
                if child.tag.endswith('}p'):
                    parts.append(Paragraph(child, doc).text)
                elif child.tag.endswith('}tbl'):
                    parts.extend('\t'.join(cell.text for cell in row.cells) for row in Table(child, doc).rows)
            pages = [{'page': 1, 'text': '\n'.join(parts).strip(), 'method': 'document text'}]
        except Exception as exc:
            raise ExtractionError('Could not read this DOCX document.') from exc
    elif ext in ('.txt', '.md', '.csv'):
        try:
            pages = [{'page': 1, 'text': data.decode('utf-8-sig'), 'method': 'document text'}]
        except UnicodeDecodeError as exc:
            raise ExtractionError('Text files must be UTF-8 encoded.') from exc
    else:
        raise ExtractionError('Unsupported file type. Use PDF, image, DOCX, TXT, Markdown, or CSV.')
    return {'filename': os.path.basename(filename.replace('\\', '/')), 'pages': pages,
            'text': '\n\n'.join(p['text'] for p in pages), 'page_count': len(pages)}

@app.get('/')
def index():
    return render_template('index.html', max_upload=app.config['MAX_CONTENT_LENGTH'] // 1024 // 1024)

@app.post('/api/extract')
def extract_route():
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify(error='Select a file to extract.'), 400
    try:
        return jsonify(extract(file.read(), file.filename))
    except ExtractionError as exc:
        return jsonify(error=str(exc)), 400

@app.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return jsonify(error=f'File exceeds the {app.config["MAX_CONTENT_LENGTH"] // 1024 // 1024} MB upload limit.'), 413

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', '8000')))
