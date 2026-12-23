"""Un PDF solo dai documenti caricati dagli operatori (PDF, foto, scansioni).
Funzioni pure: niente rete, niente database. Un file che non si legge SOLLEVA
ValueError con una frase da mostrare: mai una pagina mancante in silenzio."""
import io
from typing import List, Tuple

from PIL import Image, ImageOps, ImageSequence
from pypdf import PdfReader, PdfWriter

try:                                    # le foto dell'iPhone
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:                     # senza, le HEIC si dichiarano illeggibili
    pass

LATO_MAX = 2200                         # pixel: leggibile in stampa, senza file enormi
A4 = (8.27, 11.69)                      # pollici


def _da_immagine(raw: bytes) -> bytes:
    pagine = []
    with Image.open(io.BytesIO(raw)) as im:
        for q in ImageSequence.Iterator(im):
            p = ImageOps.exif_transpose(q).convert("RGBA")
            foglio = Image.new("RGB", p.size, "white")      # un PNG trasparente non diventa nero
            foglio.paste(p, mask=p.getchannel("A"))
            foglio.thumbnail((LATO_MAX, LATO_MAX))
            pagine.append(foglio)
    out = io.BytesIO()
    for p in pagine:
        w, h = p.size
        a, b = A4 if h >= w else A4[::-1]
        uno = io.BytesIO()
        p.save(uno, "PDF", resolution=max(w / a, h / b), quality=85)
        uno.seek(0)
        p.info["pdf"] = uno
    w_ = PdfWriter()
    for p in pagine:
        w_.append(PdfReader(p.info["pdf"]))
    w_.write(out)
    return out.getvalue()


def monta(file: List[Tuple[str, bytes]]) -> bytes:
    """[(nome, contenuto)] nell'ordine voluto -> un PDF solo."""
    w = PdfWriter()
    for nome, raw in file:
        try:
            raw = bytes(raw or b"")
            pdf = raw if b"%PDF-" in raw[:1024] else _da_immagine(raw)
            r = PdfReader(io.BytesIO(pdf))
            if r.is_encrypted and not r.decrypt(""):
                raise ValueError("protetto da password")
            if not len(r.pages):
                raise ValueError("senza pagine")
            w.append(r)
        except Exception as e:
            perche = str(e) if isinstance(e, ValueError) and str(e) in ("protetto da password", "senza pagine") else "non si legge"
            raise ValueError("il file \u00ab%s\u00bb %s" % (nome, ("e' " if perche != "non si legge" else "") + perche))
    if not len(w.pages):
        raise ValueError("nessun documento")
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()
