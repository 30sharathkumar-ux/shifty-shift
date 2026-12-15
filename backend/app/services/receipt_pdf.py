"""Read selected PDF text in a short-lived process with no file output."""

from io import BytesIO
import sys

from pypdf import PdfReader


def extract_text(data: bytes) -> str:
    source = PdfReader(BytesIO(data), strict=True)
    if source.is_encrypted or not 1 <= len(source.pages) <= 10:
        raise ValueError("Expected an unencrypted PDF with at most ten pages")
    pages = []
    length = 0
    for page in source.pages:
        text = page.extract_text()
        length += len(text.encode("utf-8")) + 1
        if length > 16384:
            raise ValueError("PDF text exceeds the limit")
        pages.append(text)
    return "\n".join(pages)


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(extract_text(sys.stdin.buffer.read(4 * 1024 * 1024)).encode("utf-8"))
    except Exception:
        sys.exit(1)
