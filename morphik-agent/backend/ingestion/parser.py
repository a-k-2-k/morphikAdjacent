"""
Document parser — converts raw file bytes into (content, metadata) chunk tuples.
For PDFs/images, pages are rasterized and stored as image chunks (ColPali-style).
"""
import base64
import io
from pathlib import Path
from typing import Optional


ChunkTuple = tuple[str, dict]  # (text_or_caption, extra_metadata)


def _split(text: str, size: int = 1200, overlap: int = 200) -> list[str]:
    if not text.strip():
        return []
    chunks, start = [], 0
    while start < len(text):
        end = start + size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


# ----------------------------------------------------------------- PDF ------

def parse_pdf(data: bytes) -> list[ChunkTuple]:
    try:
        from pdf2image import convert_from_bytes
        import pypdf
    except ImportError:
        raise ImportError("pdf2image and pypdf are required")

    results: list[ChunkTuple] = []
    reader = pypdf.PdfReader(io.BytesIO(data))

    # Rasterize all pages at once for ColPali-style page embeddings
    try:
        pil_pages = convert_from_bytes(data, dpi=150)
    except Exception:
        pil_pages = []

    for page_num, page in enumerate(reader.pages):
        text = page.extract_text() or ""

        # Always add the rasterized page as a visual chunk
        if page_num < len(pil_pages):
            pil_img = pil_pages[page_num]
            pil_img.thumbnail((1024, 1024))
            buf = io.BytesIO()
            pil_img.save(buf, format="PNG")
            b64 = base64.standard_b64encode(buf.getvalue()).decode()
            caption = f"[Page {page_num + 1} visual content]"
            if text.strip():
                caption = text[:200] + ("..." if len(text) > 200 else "")
            results.append((caption, {
                "page": page_num + 1,
                "is_image": True,
                "image_b64": b64,
                "image_media_type": "image/png",
            }))

        # Also add text chunks if there's substantial text
        if text.strip():
            for chunk in _split(text):
                results.append((chunk, {"page": page_num + 1, "is_image": False}))

    return results


# --------------------------------------------------------------- images -----

def parse_image(data: bytes, filename: str) -> list[ChunkTuple]:
    from PIL import Image as PILImage
    img = PILImage.open(io.BytesIO(data))
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    fmt = (img.format or "PNG").upper()
    if fmt not in ("PNG", "JPEG", "GIF", "WEBP"):
        fmt = "PNG"
    img.save(buf, format=fmt)
    b64 = base64.standard_b64encode(buf.getvalue()).decode()
    return [(f"[Image: {filename}]", {
        "is_image": True,
        "image_b64": b64,
        "image_media_type": f"image/{fmt.lower()}",
    })]


# ------------------------------------------------------------- text/code ----

def parse_text(data: bytes, ext: str = ".txt") -> list[ChunkTuple]:
    text = data.decode("utf-8", errors="replace")

    if ext in (".md", ".markdown"):
        try:
            import markdown
            from bs4 import BeautifulSoup
            html = markdown.markdown(text)
            text = BeautifulSoup(html, "html.parser").get_text(separator="\n")
        except ImportError:
            pass

    elif ext in (".html", ".htm"):
        try:
            from bs4 import BeautifulSoup
            text = BeautifulSoup(text, "html.parser").get_text(separator="\n")
        except ImportError:
            pass

    return [(c, {"is_image": False}) for c in _split(text)]


# -------------------------------------------------------------- docx --------

def parse_docx(data: bytes) -> list[ChunkTuple]:
    from docx import Document
    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [(c, {"is_image": False}) for c in _split(text)]


# -------------------------------------------------------------- xlsx --------

def parse_excel(data: bytes) -> list[ChunkTuple]:
    import pandas as pd
    xl = pd.ExcelFile(io.BytesIO(data))
    results = []
    for sheet in xl.sheet_names:
        df = xl.parse(sheet)
        text = f"Sheet: {sheet}\n{df.to_string()}"
        for c in _split(text):
            results.append((c, {"sheet": sheet, "is_image": False}))
    return results


# -------------------------------------------------------------- csv ---------

def parse_csv(data: bytes) -> list[ChunkTuple]:
    import pandas as pd
    df = pd.read_csv(io.BytesIO(data))
    text = df.to_string()
    return [(c, {"is_image": False}) for c in _split(text)]


# -------------------------------------------------------------- pptx --------

def parse_pptx(data: bytes) -> list[ChunkTuple]:
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    results = []
    for slide_num, slide in enumerate(prs.slides, 1):
        parts = [
            p.text.strip()
            for shape in slide.shapes
            if shape.has_text_frame
            for p in shape.text_frame.paragraphs
            if p.text.strip()
        ]
        if parts:
            for c in _split("\n".join(parts)):
                results.append((c, {"slide": slide_num, "is_image": False}))
    return results


# --------------------------------------------------------------- router -----

def parse_file(data: bytes, filename: str) -> list[ChunkTuple]:
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        return parse_pdf(data)
    elif ext == ".docx":
        return parse_docx(data)
    elif ext in (".xlsx", ".xls"):
        return parse_excel(data)
    elif ext == ".csv":
        return parse_csv(data)
    elif ext in (".pptx", ".ppt"):
        return parse_pptx(data)
    elif ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"):
        return parse_image(data, filename)
    else:
        return parse_text(data, ext)
