import io
import unittest
from unittest.mock import patch
import pymupdf as fitz
from PIL import Image
from docx import Document
from app import app, extract, ExtractionError

class ExtractTests(unittest.TestCase):
    def test_text_and_api(self):
        with app.test_client() as client:
            response = client.post('/api/extract', data={'file': (io.BytesIO(b'hello'), 'hello.txt')})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['text'], 'hello')
            self.assertEqual(client.post('/api/extract').status_code, 400)
    def test_pdf_embedded_text(self):
        doc = fitz.open(); page = doc.new_page(); page.insert_text((72, 72), 'This is a reasonably long piece of embedded text for extraction.')
        data = doc.tobytes(); doc.close()
        result = extract(data, 'a.pdf')
        self.assertIn('embedded text', result['text'])
        self.assertEqual(result['pages'][0]['method'], 'embedded text')
    @patch('app.ocr', return_value='scanned')
    def test_scanned_pdf_and_image(self, mock):
        doc = fitz.open(); doc.new_page(); data = doc.tobytes(); doc.close()
        self.assertEqual(extract(data, 'scan.pdf')['text'], 'scanned')
        image = io.BytesIO(); Image.new('RGB', (10, 10), 'white').save(image, format='PNG')
        self.assertEqual(extract(image.getvalue(), 'scan.png')['text'], 'scanned')
    def test_docx_and_invalid(self):
        doc = Document(); doc.add_paragraph('Hello document'); data = io.BytesIO(); doc.save(data)
        self.assertEqual(extract(data.getvalue(), 'a.docx')['text'], 'Hello document')
        with self.assertRaises(ExtractionError): extract(b'bad', 'a.pdf')
        with self.assertRaises(ExtractionError): extract(b'bad', 'a.exe')

if __name__ == '__main__': unittest.main()
