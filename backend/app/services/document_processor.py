from dataclasses import dataclass
from io import BytesIO
from threading import Lock

import pymupdf
from PIL import Image, ImageOps

MAX_PIXELS = 25_000_000
PDF_LOCK = Lock()  # MuPDF calls must not run concurrently in the same process.


class DocumentError(ValueError):
    pass


@dataclass
class Document:
    text: list[str]
    images: list[bytes]
    suffix: str


def process(raw: bytes, max_pages: int) -> Document:
    if raw.startswith(b"%PDF-"):
        try:
            with PDF_LOCK, pymupdf.open(stream=raw, filetype="pdf") as pdf:
                if pdf.needs_pass or pdf.is_encrypted or pdf.xref_get_key(-1, "Encrypt")[0] != "null":
                    raise DocumentError("Password-protected PDFs are unsupported.")
                if pdf.is_repaired:
                    raise DocumentError("The PDF is damaged. Export or scan it again.")
                if not 1 <= len(pdf) <= max_pages:
                    raise DocumentError(f"PDFs must contain between 1 and {max_pages} pages.")
                texts, images = [], []
                for page in pdf:
                    texts.append(page.get_text()[:20_000])
                    images.append(render_pdf_page(page))
                return Document(texts, images, "pdf")
        except DocumentError:
            raise
        except (RuntimeError, ValueError, OverflowError) as exc:
            raise DocumentError("The PDF could not be read.") from exc

    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise DocumentError("The image exceeds 25 million pixels.")
            if getattr(image, "n_frames", 1) != 1:
                raise DocumentError("Animated or multi-frame images are unsupported.")
            image.verify()
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as image:
            suffix = image.format.lower()
            corrected = ImageOps.exif_transpose(image)
            corrected.thumbnail((2200, 2200))
            if "A" in corrected.getbands() or "transparency" in corrected.info:
                rgba = corrected.convert("RGBA")
                background = Image.new("RGBA", rgba.size, "white")
                corrected = Image.alpha_composite(background, rgba)
            target = BytesIO()
            corrected.convert("RGB").save(target, format="JPEG", quality=90)
            return Document([""], [target.getvalue()], suffix)
    except DocumentError:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise DocumentError("Choose a readable PDF, PNG or JPEG file.") from exc


def render_pdf_page(page):
    side = max(page.rect.width, page.rect.height)
    if side <= 0:
        raise DocumentError("The PDF contains an invalid page.")
    scale = min(2.4, 1800 / side)
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    return pixmap.tobytes("jpeg", jpg_quality=86)


def render_preview(raw: bytes, page: int) -> bytes:
    if not raw.startswith(b"%PDF-"):
        return process(raw, 1).images[0]
    try:
        with PDF_LOCK, pymupdf.open(stream=raw, filetype="pdf") as pdf:
            return render_pdf_page(pdf[page - 1])
    except (RuntimeError, ValueError, IndexError, OverflowError) as exc:
        raise DocumentError("The PDF page could not be read.") from exc

