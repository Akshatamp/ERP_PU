import os
from django.core.management.base import BaseCommand
from django.conf import settings
from student.models import Document
from datetime import datetime

class Command(BaseCommand):
    help = 'Create dummy document PDF files for testing'

    def handle(self, *args, **kwargs):
        self.stdout.write("Creating dummy PDF document files...")

        # Get documents without files or with empty files
        documents = Document.objects.filter(file__isnull=True) | Document.objects.filter(file='')

        if not documents.exists():
            self.stdout.write(self.style.WARNING("No documents found without files."))
            return

        # Create documents directory if it doesn't exist
        documents_dir = os.path.join(settings.MEDIA_ROOT, 'documents')
        os.makedirs(documents_dir, exist_ok=True)

        # Create current month directory
        current_month_dir = os.path.join(documents_dir, datetime.now().strftime('%Y'), datetime.now().strftime('%m'))
        os.makedirs(current_month_dir, exist_ok=True)

        created_count = 0

        for document in documents:
            try:
                # Create a simple PDF file
                filename = document.file_name or f'document_{document.id}.pdf'
                filepath = os.path.join(current_month_dir, filename)

                # Create a minimal valid PDF file
                self.create_minimal_pdf(filepath, document)

                # Update the document record
                from pathlib import Path
                relative_path = Path(filepath).relative_to(settings.MEDIA_ROOT)
                document.file.name = str(relative_path).replace('\\', '/')
                document.file_size = os.path.getsize(filepath) // 1024  # Size in KB
                document.save()

                created_count += 1
                self.stdout.write(f"Created PDF for document {document.id}")

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Failed to create file for document {document.id}: {str(e)}"))

        self.stdout.write(self.style.SUCCESS(f"Successfully created {created_count} dummy PDF document files."))

    def create_minimal_pdf(self, filepath, document):
        """Create a minimal valid PDF file"""
        # Minimal valid PDF structure
        pdf_content = f"""%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
/Contents 4 0 R
/Resources <<
/Font <<
/F1 5 0 R
>>
>>
>>
endobj
4 0 obj
<<
/Length {len(self.get_pdf_text(document))}
>>
stream
{self.get_pdf_text(document)}
endstream
endobj
5 0 obj
<<
/Type /Font
/Subtype /Type1
/BaseFont /Helvetica
>>
endobj
xref
0 6
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000262 00000 n
0000000397 00000 n
trailer
<<
/Size 6
/Root 1 0 R
>>
startxref
{self.get_pdf_xref_length()}
%%EOF
"""

        with open(filepath, 'w', encoding='latin-1') as f:
            f.write(pdf_content)

    def get_pdf_text(self, document):
        """Get text content for the PDF"""
        text = f"""BT
/F1 12 Tf
50 700 Td
(Document Type: {document.document_type}) Tj
0 -20 Td
(Student Document) Tj
0 -20 Td
(Uploaded: {datetime.now().strftime('%Y-%m-%d')}) Tj
0 -20 Td
(Document ID: {document.id}) Tj
0 -20 Td
(This is a dummy document for testing purposes) Tj
ET
"""
        return text

    def get_pdf_xref_length(self):
        """Calculate the xref offset"""
        return len("%PDF-1.4\n1 0 obj\n") + 200  # Approximate length
