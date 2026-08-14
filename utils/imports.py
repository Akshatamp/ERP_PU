"""Base view class for Excel bulk-import endpoints."""

from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.authentication import InstitutionAwareJWTAuthentication, QueryParamsJWTAuthentication
from .xlsx import ImportReport, generate_template_xlsx, parse_xlsx, xlsx_response


class BaseExcelImportView(APIView):
    """
    Shared GET/POST behavior for Excel imports.

    Subclasses must define:
    - template_fields: list of XLSXTemplateField
    - template_filename: download name for the template
    - template_sheet_title: sheet name used in the template
    - process_rows(rows, report, request, save): per-row logic

    GET  <url>template/ -> downloadable template workbook
    POST <url>          -> validate (?preview=true) or import rows from an uploaded file

    The template GET accepts the access token either via the Authorization header
    or via a ``?token=<access>`` query parameter (used by direct download links).
    """

    permission_classes = []
    parser_classes = (MultiPartParser, FormParser)
    authentication_classes = [InstitutionAwareJWTAuthentication, QueryParamsJWTAuthentication]

    template_fields = []
    template_filename = "import_template.xlsx"
    template_sheet_title = "Import Template"
    template_note = ""

    def get(self, request, *args, **kwargs):
        wb = generate_template_xlsx(
            self.template_fields,
            sheet_title=self.template_sheet_title,
            note=self.template_note,
        )
        return xlsx_response(wb, self.template_filename)

    def post(self, request, *args, **kwargs):
        preview = request.query_params.get('preview', '').lower() in ('true', '1', 'yes')
        file = request.FILES.get('file')
        if file is None:
            return Response({"detail": "No file was uploaded."}, status=status.HTTP_400_BAD_REQUEST)

        rows, header_errors = parse_xlsx(file, self.template_fields)
        report = ImportReport()
        for row_no, message in header_errors:
            report.add_error(row_no, message)

        self.process_rows(rows, report, request, save=not preview)
        return Response(report.to_dict(), status=status.HTTP_200_OK)

    def process_rows(self, rows, report, request, save):
        raise NotImplementedError

    @staticmethod
    def flatten_serializer_errors(errors):
        import json
        parts = []
        for key, value in errors.items():
            if isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, dict):
                        parts.append(f"{key}: {json.dumps(item)}")
                    else:
                        parts.append(f"{key}: {item}")
            else:
                parts.append(f"{key}: {value}")
        return '; '.join(parts)
