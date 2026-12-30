"""AmberX - Step 0: turn CV / JD files into plain text.

CVs: PDF, DOCX, TXT, MD, and images (PNG, JPG, TIFF) through OCR. They may sit in
sub-folders of cv-raw/ or inside ZIP archives there. A PDF without a text layer
(a scan) is OCR'd when Tesseract is installed; `amberx.py doctor` says whether it is.
JD: the same formats plus XLSX; pasted text can be saved as a .txt in 01-input/jd/.

Only the text is kept: document metadata (author, title, comments), which often
carries the candidate's real name, is never read (spec 06 D-2).

Output for CVs: 01-input/cv-original/CAND-NNN.md plus an ingest record in
01-input/identity_vault.json (source path -> candidate_id, kept stable across
re-runs). File names often contain the candidate's name, so they are stored only
in the vault and never printed.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

import files

TEXT_TYPES = {".pdf", ".docx", ".txt", ".md"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
CV_TYPES = TEXT_TYPES | IMAGE_TYPES
JD_TYPES = TEXT_TYPES | {".xlsx"}
MIN_CHARS = 200  # below this a PDF is treated as a scan without a text layer
ZIP_MEMBER_MAX = 20 * 1024 * 1024  # bytes per file inside a ZIP
ZIP_TOTAL_MAX = 300 * 1024 * 1024  # bytes per ZIP, uncompressed
OCR_MAX_PAGES = 10

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
LAYOUT_PARAS = 3  # a table cell with more paragraphs than this is page layout, not data
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


# ---------------------------------------------------------------- DOCX / XLSX (stdlib only)

def _xml_paragraphs(xml: bytes) -> list[str]:
    """Paragraph texts in document order. A table row of data becomes one 'cell | cell' line; a table used to lay out
    the page (columns of a CV) keeps its lines, one cell after the other. A text box comes right after the paragraph
    that holds it."""
    marks = {W + "tab": "\t", W + "br": "\n", W + "cr": "\n", W + "noBreakHyphen": "-"}

    def children(el):
        """Word stores a text box twice (new and old format) and keeps moved text at its old place: read each once."""
        for ch in el:
            if ch.tag == MC + "AlternateContent":
                one = ch.find(MC + "Choice")
                yield from children(one if one is not None else ch)
            elif ch.tag != W + "moveFrom":
                yield ch

    def para(p) -> list[str]:
        text, boxes = [], []

        def inline(el):
            for ch in children(el):
                if ch.tag == W + "txbxContent":
                    boxes.extend(blocks(ch))
                elif ch.tag == W + "t":
                    text.append(ch.text or "")
                elif ch.tag in marks:
                    text.append(marks[ch.tag])
                else:
                    inline(ch)
        inline(p)
        own = "".join(text)
        return ([own] if own.strip() or not boxes else []) + boxes

    def find(el, tag):
        """Rows of this table, or cells of this row, also inside a content control; never those of a nested table."""
        for ch in children(el):
            if ch.tag == tag:
                yield ch
            elif ch.tag not in (W + "tbl", W + "tc", W + "p"):
                yield from find(ch, tag)

    def blocks(el) -> list[str]:
        out = []
        for ch in children(el):
            if ch.tag == W + "p":
                out += para(ch)
            elif ch.tag == W + "tbl":
                for tr in find(ch, W + "tr"):
                    cells = []
                    for tc in find(tr, W + "tc"):
                        lines = [ln for ln in blocks(tc) if ln.strip()]
                        if lines and lines not in cells:  # merged cells repeat their text
                            cells.append(lines)
                    if any(len(c) > (LAYOUT_PARAS if "".join(out).strip() else 1) for c in cells):  # the first row often is a letterhead
                        out += [ln for c in cells for ln in c]
                    else:
                        out.append(" | ".join(" ".join(c).strip() for c in cells))
            else:
                out += blocks(ch)
        return out

    return blocks(ET.fromstring(xml))


def docx_text(data: bytes) -> str:
    """Headers (names and contacts often sit there), body, footers.
    docProps/* (author, title, comments metadata) is never opened (spec 06 D-2)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        headers = sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n))
        footers = sorted(n for n in names if re.fullmatch(r"word/footer\d*\.xml", n))
        parts = []
        for n in headers + ["word/document.xml"] + footers:
            if n in names:
                parts += _xml_paragraphs(z.read(n))
    return "\n".join(parts)


def xlsx_text(data: bytes) -> str:
    """Every non-empty row of every sheet as 'cell | cell'. For JDs kept in a spreadsheet."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(S + "si"):
                shared.append("".join(t.text or "" for t in si.iter(S + "t")))
        sheets = sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                        key=lambda n: int(re.search(r"(\d+)", n.rsplit("/", 1)[1]).group(1)))
        lines = []
        for n in sheets:
            for row in ET.fromstring(z.read(n)).iter(S + "row"):
                cells = []
                for c in row.iter(S + "c"):
                    t = c.get("t")
                    if t == "inlineStr":
                        val = "".join(x.text or "" for x in c.iter(S + "t"))
                    else:
                        v = c.find(S + "v")
                        val = "" if v is None or v.text is None else v.text
                        if t == "s" and val.isdigit() and int(val) < len(shared):
                            val = shared[int(val)]
                    if val.strip():
                        cells.append(val.strip())
                if cells:
                    lines.append(" | ".join(cells))
    return "\n".join(lines)


# ---------------------------------------------------------------- OCR (optional: Tesseract)

def find_tesseract(cfg: dict | None = None) -> str | None:
    cmd = ((cfg or {}).get("ocr") or {}).get("tesseract_cmd") or ""
    if cmd and Path(cmd).exists():
        return cmd
    found = shutil.which("tesseract")
    if found:
        return found
    for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
              "/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract", "/usr/bin/tesseract"):
        if Path(p).exists():
            return p
    return None


def tesseract_languages(exe: str) -> set[str]:
    try:
        out = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=30)
        return {ln.strip() for ln in (out.stdout + out.stderr).splitlines()[1:] if ln.strip()}
    except (OSError, subprocess.SubprocessError):
        return set()


def _write_pgm(bitmap, path: Path):
    """pypdfium2 grayscale bitmap -> binary PGM, which Tesseract reads directly (no Pillow needed)."""
    w, h, stride = bitmap.width, bitmap.height, bitmap.stride
    buf = bytes(bitmap.buffer)
    rows = b"".join(buf[y * stride:y * stride + w] for y in range(h))
    path.write_bytes(f"P5 {w} {h} 255\n".encode() + rows)


def _ocr_file(exe: str, img: Path, langs: str) -> str:
    r = subprocess.run([exe, str(img), "stdout", "-l", langs], capture_output=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError("tesseract failed")
    return r.stdout.decode("utf-8", errors="replace")


def ocr(data: bytes, ext: str, cfg: dict | None) -> str:
    """OCR a scanned PDF or an image. Temporary page images are deleted on return."""
    exe = find_tesseract(cfg)
    if not exe:
        raise LookupError("tesseract not installed")
    o = (cfg or {}).get("ocr") or {}
    want = o.get("languages") or "vie+eng"
    have = tesseract_languages(exe)
    langs = "+".join(l for l in want.split("+") if l in have) or "eng"
    with tempfile.TemporaryDirectory(prefix="amberx-ocr-") as td:
        td = Path(td)
        if ext != ".pdf":
            img = td / f"page{ext}"
            img.write_bytes(data)
            return _ocr_file(exe, img, langs)
        import pypdfium2 as pdfium

        doc = pdfium.PdfDocument(data)
        texts = []
        try:
            for i in range(min(len(doc), OCR_MAX_PAGES)):
                page = doc[i]
                bitmap = page.render(scale=(o.get("dpi") or 300) / 72, grayscale=True)
                img = td / f"p{i}.pgm"
                _write_pgm(bitmap, img)
                texts.append(_ocr_file(exe, img, langs))
                bitmap.close()
                page.close()
        finally:
            doc.close()
        return "\n".join(texts)


# ---------------------------------------------------------------- text extraction

def pdf_text(data: bytes) -> str:
    import logging

    import pypdf

    logging.getLogger("pypdf").setLevel(logging.ERROR)  # font-table warnings are noise here
    r = pypdf.PdfReader(io.BytesIO(data))
    return "\n".join((pg.extract_text() or "") for pg in r.pages)


def extract_text(data: bytes, ext: str) -> str:
    if ext in (".txt", ".md"):
        return files.decode(data)
    if ext == ".docx":
        return docx_text(data)
    if ext == ".xlsx":
        return xlsx_text(data)
    if ext == ".pdf":
        return pdf_text(data)
    raise ValueError(f"unsupported file type {ext}")


def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text)  # one Unicode form for Vietnamese diacritics
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ").replace("\u00ad", "-")
    text = text.replace("\f", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


# ---------------------------------------------------------------- sources: files, folders, ZIPs

def _hidden(rel: Path) -> bool:
    return any(part.startswith((".", "~$", "__MACOSX")) for part in rel.parts)


def iter_sources(raw: Path):
    """Yield (source_key, ext, read_bytes) for every candidate file under cv-raw/.
    Top-level files keep their bare name as key, so vaults from earlier runs stay valid.
    ZIP members are read in memory and never extracted to disk."""
    for f in sorted(p for p in raw.rglob("*") if p.is_file()):
        rel = f.relative_to(raw)
        if _hidden(rel):
            continue
        key = rel.as_posix()
        ext = f.suffix.lower()
        if ext == ".zip":
            yield from _iter_zip(f, key)
        else:
            yield key, ext, f.read_bytes


def _iter_zip(path: Path, key: str):
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        yield key, ".zip", None  # reported as read_failed
        return
    with z:
        total = 0
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            name = info.filename.replace("\\", "/")
            if ".." in name.split("/") or name.startswith("/"):
                yield f"{key}::{name}", "unsafe_path", None  # never trusted, never extracted
                continue
            if info.is_dir() or _hidden(Path(name)):
                continue
            ext = Path(name).suffix.lower()
            total += info.file_size
            if info.file_size > ZIP_MEMBER_MAX or total > ZIP_TOTAL_MAX:
                yield f"{key}::{name}", "too_large", None
                continue
            if ext == ".zip":
                yield f"{key}::{name}", ".zip-nested", None  # nested archives are not opened
                continue
            try:
                data = z.read(info)
            except (RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error, OSError):  # RuntimeError: password-protected
                yield f"{key}::{name}", "zip_member_unreadable", None
                continue
            yield f"{key}::{name}", ext, (lambda d=data: d)


def ingest_cvs(run: Path, cfg: dict | None = None) -> list[dict]:
    raw = run / "01-input" / "cv-raw"
    out = run / "01-input" / "cv-original"
    out.mkdir(parents=True, exist_ok=True)
    vault_p = run / "01-input" / "identity_vault.json"
    vault = json.loads(vault_p.read_text(encoding="utf-8")) if vault_p.exists() else {}
    by_src = {v.get("source_file"): k for k, v in vault.items() if v.get("source_file")}
    next_n = max([int(k.split("-")[1]) for k in vault] + [0]) + 1

    results, texts = [], {}
    for key, ext, read in iter_sources(raw):
        if read is None or ext not in CV_TYPES:
            status = {".zip": "read_failed", "too_large": "too_large", "unsafe_path": "unsafe_path",
                      "zip_member_unreadable": "password-protected or damaged file in a ZIP; unzip it first"}.get(ext, "unsupported")
            results.append({"candidate_id": None, "status": status, "ext": ext})
            continue
        cid = by_src.get(key)
        if cid is None:
            cid = f"CAND-{next_n:03d}"
            next_n += 1
            vault[cid] = {"source_file": key, "received_at": dt.date.today().isoformat()}
            by_src[key] = cid
        stype = ext.lstrip(".")
        rec = {"candidate_id": cid, "source_type": stype, "in_archive": "::" in key}
        try:
            data = read()
            text, method = "", "text"
            if ext in TEXT_TYPES:
                text = clean(extract_text(data, ext))
            if ext in IMAGE_TYPES or (ext == ".pdf" and len(text) < MIN_CHARS):
                method = "ocr"
                text = clean(ocr(data, ext, cfg))
        except LookupError:  # no Tesseract: say so, do not guess
            vault[cid]["ingest"] = {"status": "needs_ocr", "source_type": stype}
            results.append({**rec, "status": "needs_ocr"})
            continue
        except Exception as e:  # noqa: BLE001 - report the type only, never the content
            vault[cid]["ingest"] = {"status": "read_failed", "source_type": stype, "error": type(e).__name__}
            results.append({**rec, "status": "read_failed", "error": type(e).__name__})
            continue
        status = "ok" if len(text.strip()) >= (MIN_CHARS if method == "ocr" else 1) else "no_text"
        vault[cid]["ingest"] = {"status": status, "source_type": stype, "method": method, "chars": len(text)}
        if status == "ok":
            (out / f"{cid}.md").write_text(text, encoding="utf-8")
            twin = texts.setdefault(" ".join(text.split()), cid)  # the same CV sent twice, whatever the file is called
            rec = rec if twin == cid else {**rec, "same_as": twin}
        else:
            (out / f"{cid}.md").unlink(missing_ok=True)
        results.append({**rec, "status": status, "method": method, "chars": len(text)})
    vault_p.write_text(json.dumps(vault, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def ingest_jd(run: Path) -> Path | None:
    """Every JD file in 01-input/jd/ (pdf, docx, txt, md, xlsx) -> jd.md. Pasted text: save it
    as a .txt there first. jd.md itself is the output and is only reused when it is alone."""
    jd_dir = run / "01-input" / "jd"
    files = sorted(p for p in jd_dir.iterdir() if p.is_file() and p.suffix.lower() in JD_TYPES and p.name != "jd.md")
    if not files:
        return (jd_dir / "jd.md") if (jd_dir / "jd.md").exists() else None
    parts = []
    for f in files:
        try:
            parts.append(clean(extract_text(f.read_bytes(), f.suffix.lower())))
        except Exception as e:  # noqa: BLE001 - a damaged or locked file, whatever the library calls it
            raise ValueError(f"cannot read the JD file {f.name} ({type(e).__name__}); save it again or paste the text into a .txt") from None
        if not parts[-1].strip():
            raise ValueError(f"no text in the JD file {f.name}: it is probably a scan; paste the text into a .txt instead")
    target = jd_dir / "jd.md"
    target.write_text("\n\n".join(parts), encoding="utf-8")
    return target
