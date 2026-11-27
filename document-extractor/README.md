# Paperlight — document extractor

A standalone browser app and HTTP API for extracting text from PDFs, scans, images, DOCX, UTF-8 text, Markdown and CSV. PDF pages with a substantial text layer use embedded text; other pages use Tesseract OCR. Multipage TIFFs are supported. Output can be edited, copied or downloaded as text.

## Run with Docker

```sh
cd document-extractor
docker build -t paperlight .
docker run --rm -p 8000:8000 paperlight
```

Open http://localhost:8000. For a local Python installation, install Python 3.10+, Tesseract and its English language data, then run `pip install -r requirements.txt` and `python app.py`. For production, use a WSGI server such as the Gunicorn command in the Dockerfile.

## API

```sh
curl -F 'file=@document.pdf' http://localhost:8000/api/extract
```

Returns JSON with `filename`, `text`, `page_count`, and `pages` (each page contains `page`, `text` and `method`). Errors return JSON with an `error` field and an appropriate 4xx status. `MAX_UPLOAD_MB` (default 25), `MAX_PAGES` (50), `OCR_WORKERS` (2, maximum 4), `OCR_TIMEOUT` (60 seconds per page), and `OCR_LANG` (`eng`) are configurable environment variables. Other OCR languages require their Tesseract language packs to be installed. OCR accuracy and processing time depend on document quality, language, and hardware; check output before relying on it. Image-only content within an otherwise text-heavy PDF page may not be extracted. DOCX embedded images, headers, footers and complex layout are not extracted.

Files are handled in memory and are not intentionally stored by the app; Tesseract may use temporary files which its library cleans up. Do not expose the service publicly without authentication, rate limiting, request concurrency controls, HTTPS and suitable infrastructure limits. There is no persistence or account system. Large or adversarial documents can consume substantial CPU and memory.

## Tests

`python -m unittest discover -s tests` from this directory. OCR integration requires Tesseract; unit tests mock OCR so they can run without it.
