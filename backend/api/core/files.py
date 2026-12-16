from django.http import FileResponse, Http404
from rest_framework.renderers import JSONRenderer


class PDFDownloadRenderer(JSONRenderer):
    media_type = "application/pdf"
    format = "pdf"
    charset = None

    def render(self, data, accepted_media_type=None, renderer_context=None):
        # Successful downloads stream through FileResponse. DRF renders the error responses.
        if renderer_context:
            renderer_context["response"]["Content-Type"] = "application/json"
        return super().render(data, accepted_media_type, renderer_context)


PRIVATE_PDF_RENDERERS = (JSONRenderer, PDFDownloadRenderer)


def private_pdf_download(field, filename):
    if not field or not field.storage.exists(field.name):
        raise Http404("This document is unavailable.")
    try:
        document = field.open("rb")
    except FileNotFoundError as exc:
        raise Http404("This document is unavailable.") from exc
    response = FileResponse(document, as_attachment=True, filename=filename, content_type="application/pdf")
    response["Cache-Control"] = "private, no-store"
    return response
