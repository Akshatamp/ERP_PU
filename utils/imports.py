"""Base view class for Excel bulk-import endpoints."""

from rest_framework import serializers, status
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

    Subclasses may also define:
    - attachment_fields: ``{request field name: validator}`` for extra
      non-spreadsheet uploads sent alongside the workbook
    - after_commit(rows, report, request, attachments, upload): called once
      after a successful commit, never on a preview
    - allow_document_only: when True, a submission may carry just the
      attachments and no workbook
    - after_document_commit(attachments, request): called instead of
      after_commit when no workbook was sent; raise ValidationError to reject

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
    attachment_fields = {}
    allow_document_only = False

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

        attachments, attachment_errors = self.collect_attachments(request)
        if attachment_errors:
            return Response(
                {"detail": attachment_errors[0]['message'], "attachment_errors": attachment_errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if file is None:
            return self.post_document_only(request, attachments, preview)

        rows, header_errors = parse_xlsx(file, self.template_fields)
        report = ImportReport()
        for row_no, message in header_errors:
            report.add_error(row_no, message)

        self.process_rows(rows, report, request, save=not preview)

        payload = report.to_dict()
        if not preview:
            batch = self.after_commit(rows, report, request, attachments, file)
            if batch is not None:
                payload['batch_id'] = batch.pk
            if attachments:
                # Say explicitly whether the source documents were written;
                # an upload that could not be stored must never pass for a
                # saved one just because the row report came back 200.
                payload['attachment_stored'] = batch is not None
        return Response(payload, status=status.HTTP_200_OK)

    def post_document_only(self, request, attachments, preview):
        """Handle a submission that carried source documents but no workbook.

        Importers that do not opt in keep rejecting a missing file outright.
        """
        if not self.allow_document_only:
            return Response({"detail": "No file was uploaded."}, status=status.HTTP_400_BAD_REQUEST)

        if not attachments:
            return Response(
                {"detail": "Choose at least one file: the Excel workbook, an image, or a PDF."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if preview:
            return Response(self.document_only_payload(), status=status.HTTP_200_OK)

        try:
            batch = self.after_document_commit(attachments, request)
        except serializers.ValidationError as exc:
            detail = exc.detail
            message = '; '.join(detail) if isinstance(detail, (list, tuple)) else str(detail)
            return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST)

        if batch is None:
            return Response(
                {"detail": "The source document could not be stored."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payload = self.document_only_payload()
        payload['batch_id'] = batch.pk
        return Response(payload, status=status.HTTP_200_OK)

    @staticmethod
    def document_only_payload():
        return {'total': 0, 'created': 0, 'skipped': 0, 'errors': [], 'document_only': True}

    def collect_attachments(self, request):
        """Validate any extra uploads sent with the workbook.

        Runs on both the validate and the commit request so a rejected file is
        reported before rows are written, but nothing is persisted here - the
        validated uploads are handed to ``after_commit`` for storage.
        """
        validated = {}
        errors = []
        for field, validator in self.attachment_fields.items():
            upload = request.FILES.get(field)
            if upload is None:
                continue
            try:
                validated[field] = validator(upload)
            except serializers.ValidationError as exc:
                detail = exc.detail
                message = '; '.join(detail) if isinstance(detail, (list, tuple)) else str(detail)
                errors.append({'field': field, 'message': message})
        return validated, errors

    def after_commit(self, rows, report, request, attachments, upload):
        """Persist side-effect records for a committed import. Optional hook."""
        return None

    def after_document_commit(self, attachments, request):
        """Persist attachments submitted without a workbook. Optional hook.

        Raise ``serializers.ValidationError`` to reject the submission; the
        message is returned to the client as a 400.
        """
        return None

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
