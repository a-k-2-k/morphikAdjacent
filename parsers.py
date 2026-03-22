"""
Document parsers. Each parser returns a list of (text, metadata) tuples,
where metadata may include {"is_image": True, "image_b64": "..."} for visual chunks.
"""
import base64
import io
from pathlib import Path
from typing import Optional


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into overlapping chunks."""
    if not text.strip():
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def parse_pdf(data: bytes, chunk_size: int, overlap: int) -> list[tuple[str, dict]]:
    """
    Parse PDF pages. Text chunks + image chunks (page screenshots for visual pages).
    Returns list of (content, extra_metadata).
    """
    try:
        import pypdf
    except ImportError:
        raise ImportError("pypdf required: pip install pypdf")

    try:
        from PIL import Image
    except ImportError:
        Image = None

    results = []
    reader = pypdf.PdfReader(io.BytesIO(data))

    for page_num, page in enumerate(reader.pages):
        text = page.extract_text() or ""

        # Detect if this page has significant image content
        has_images = bool(page.images)

        if text.strip():
            for chunk in _chunk_text(text, chunk_size, overlap):
                results.append((chunk, {"page": page_num + 1, "is_image": False}))

        # For pages with embedded images, also store them as visual chunks
        if has_images and Image is not None:
            for img_idx, img in enumerate(page.images):
                try:
                    pil_img = Image.open(io.BytesIO(img.data))
                    # Resize if too large for API
                    pil_img.thumbnail((1024, 1024))
                    buf = io.BytesIO()
                    pil_img.save(buf, format="PNG")
                    b64 = base64.standard_b64encode(buf.getvalue()).decode()
                    # Caption placeholder — Claude will describe during query
                    caption = f"[Visual content from page {page_num + 1}, image {img_idx + 1}]"
                    results.append((caption, {
                        "page": page_num + 1,
                        "is_image": True,
                        "image_b64": b64,
                        "image_media_type": "image/png",
                    }))
                except Exception:
                    pass  # Skip unreadable images

    return results


def parse_text(data: bytes, chunk_size: int, overlap: int, extension: str = ".txt") -> list[tuple[str, dict]]:
    """Parse plain text, markdown, CSV, JSON, etc."""
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        return []

    if extension in (".md", ".markdown"):
        # Strip markdown syntax for cleaner embeddings
        try:
            import markdown
            from bs4 import BeautifulSoup
            html = markdown.markdown(text)
            text = BeautifulSoup(html, "html.parser").get_text(separator=" ")
        except ImportError:
            pass  # Fall back to raw text

    elif extension == ".html":
        try:
            from bs4 import BeautifulSoup
            text = BeautifulSoup(text, "html.parser").get_text(separator=" ")
        except ImportError:
            pass

    return [(chunk, {"is_image": False}) for chunk in _chunk_text(text, chunk_size, overlap)]


def parse_docx(data: bytes, chunk_size: int, overlap: int) -> list[tuple[str, dict]]:
    try:
        from docx import Document
    except ImportError:
        raise ImportError("python-docx required: pip install python-docx")

    doc = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [(chunk, {"is_image": False}) for chunk in _chunk_text(text, chunk_size, overlap)]


def parse_excel(data: bytes, chunk_size: int, overlap: int) -> list[tuple[str, dict]]:
    try:
        import pandas as pd
    except ImportError:
        raise ImportError("pandas required: pip install pandas openpyxl")

    results = []
    xl = pd.ExcelFile(io.BytesIO(data))
    for sheet_name in xl.sheet_names:
        df = xl.parse(sheet_name)
        text = f"Sheet: {sheet_name}\n{df.to_string()}"
        for chunk in _chunk_text(text, chunk_size, overlap):
            results.append((chunk, {"sheet": sheet_name, "is_image": False}))
    return results


def parse_csv(data: bytes, chunk_size: int, overlap: int) -> list[tuple[str, dict]]:
    try:
        import pandas as pd
    except ImportError:
        raise ImportError("pandas required: pip install pandas")

    df = pd.read_csv(io.BytesIO(data))
    text = df.to_string()
    return [(chunk, {"is_image": False}) for chunk in _chunk_text(text, chunk_size, overlap)]


def parse_pptx(data: bytes, chunk_size: int, overlap: int) -> list[tuple[str, dict]]:
    try:
        from pptx import Presentation
    except ImportError:
        raise ImportError("python-pptx required: pip install python-pptx")

    prs = Presentation(io.BytesIO(data))
    results = []
    for slide_num, slide in enumerate(prs.slides, 1):
        text_parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = para.text.strip()
                    if t:
                        text_parts.append(t)
        if text_parts:
            text = "\n".join(text_parts)
            for chunk in _chunk_text(text, chunk_size, overlap):
                results.append((chunk, {"slide": slide_num, "is_image": False}))
    return results


def parse_image(data: bytes, filename: str) -> list[tuple[str, dict]]:
    """Store image as a visual chunk."""
    try:
        from PIL import Image as PILImage
    except ImportError:
        raise ImportError("pillow required: pip install pillow")

    img = PILImage.open(io.BytesIO(data))
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    fmt = img.format or "PNG"
    if fmt not in ("PNG", "JPEG", "GIF", "WEBP"):
        fmt = "PNG"
    img.save(buf, format=fmt)
    b64 = base64.standard_b64encode(buf.getvalue()).decode()
    media_type = f"image/{fmt.lower()}"
    caption = f"[Image: {filename}]"
    return [(caption, {"is_image": True, "image_b64": b64, "image_media_type": media_type})]


def parse_file(
    data: bytes,
    filename: str,
    chunk_size: int = 1000,
    overlap: int = 200,
) -> list[tuple[str, dict]]:
    """Dispatch to the right parser based on file extension."""
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        return parse_pdf(data, chunk_size, overlap)
    elif ext in (".docx",):
        return parse_docx(data, chunk_size, overlap)
    elif ext in (".xlsx", ".xls"):
        return parse_excel(data, chunk_size, overlap)
    elif ext == ".csv":
        return parse_csv(data, chunk_size, overlap)
    elif ext in (".pptx", ".ppt"):
        return parse_pptx(data, chunk_size, overlap)
    elif ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"):
        return parse_image(data, filename)
    elif ext in (".txt", ".md", ".markdown", ".rst", ".log", ".html", ".htm",
                 ".json", ".yaml", ".yml", ".xml", ".py", ".js", ".ts", ".go",
                 ".java", ".c", ".cpp", ".h", ".cs", ".rb", ".php", ".sh"):
        return parse_text(data, chunk_size, overlap, ext)
    else:
        # Try as plain text
        return parse_text(data, chunk_size, overlap)
