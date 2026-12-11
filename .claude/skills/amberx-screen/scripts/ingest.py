"""AmberX - Step 0: turn CV / JD files (PDF, DOCX, TXT, MD) into plain text.

Only the text is kept: document metadata (author, title, comments), which often
carries the candidate's real name, is never read (spec 06 D-2).

Output for CVs: 01-input/cv-original/CAND-NNN.md plus an ingest record in
01-input/identity_vault.json (source file name -> candidate_id, kept stable
across re-runs). File names often contain the candidate's name, so they are
stored only in the vault and never printed.
"""
from __future__ import annotations

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}
MIN_CHARS = 200  # below this a PDF is treated as a scan without a text layer


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _xml_paragraphs(xml: bytes) -> list[str]:
    """Paragraph texts in document order; a table row becomes one 'cell | cell' line."""
    root = ET.fromstring(xml)
    out = []

    def para(p):
        return "".join((t.text or "") if t.tag == W + "t" else "\t" if t.tag == W + "tab" else "\n"
                       for t in p.iter() if t.tag in (W + "t", W + "tab", W + "br"))

    def walk(el):
        for ch in el:
            if ch.tag == W + "p":
                out.append(para(ch))
            elif ch.tag == W + "tbl":
                for tr in ch.iter(W + "tr"):
                    cells = []
                    for tc in tr.findall(W + "tc"):
                        txt = " ".join(para(p) for p in tc.iter(W + "p")).strip()
                        if txt and txt not in cells:  # merged cells repeat their text
                            cells.append(txt)
                    out.append(" | ".join(cells))
            else:
                walk(ch)
    walk(root)
    return out


def docx_text(path: Path) -> str:
    """Stdlib-only DOCX reader: headers (names and contacts often sit there), body, footers.
    docProps/* (author, title, comments metadata) is never opened (spec 06 D-2)."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        headers = sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n))
        footers = sorted(n for n in names if re.fullmatch(r"word/footer\d*\.xml", n))
        parts = []
        for n in headers + ["word/document.xml"] + footers:
            if n in names:
                parts += _xml_paragraphs(z.read(n))
    return "\n".join(parts)


def extract_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="replace")
    if ext == ".docx":
        return docx_text(path)
    if ext == ".pdf":
        import logging

        import pypdf

        logging.getLogger("pypdf").setLevel(logging.ERROR)  # font-table warnings are noise here
        r = pypdf.PdfReader(str(path))
        return "\n".join((pg.extract_text() or "") for pg in r.pages)
    raise ValueError(f"unsupported file type {ext}")


def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text)  # one Unicode form for Vietnamese diacritics
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ").replace("­", "-")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def ingest_cvs(run: Path) -> list[dict]:
    raw = run / "01-input" / "cv-raw"
    out = run / "01-input" / "cv-original"
    out.mkdir(parents=True, exist_ok=True)
    vault_p = run / "01-input" / "identity_vault.json"
    vault = json.loads(vault_p.read_text(encoding="utf-8")) if vault_p.exists() else {}
    by_src = {v.get("source_file"): k for k, v in vault.items() if v.get("source_file")}
    next_n = max([int(k.split("-")[1]) for k in vault] + [0]) + 1

    results = []
    for f in sorted(p for p in raw.iterdir() if p.is_file()):
        if f.suffix.lower() not in SUPPORTED:
            results.append({"candidate_id": None, "status": "unsupported", "ext": f.suffix.lower()})
            continue
        cid = by_src.get(f.name)
        if cid is None:
            cid = f"CAND-{next_n:03d}"
            next_n += 1
            vault[cid] = {"source_file": f.name}
            by_src[f.name] = cid
        try:
            text = clean(extract_text(f))
        except Exception as e:  # noqa: BLE001 - report the type only, never the content
            vault[cid]["ingest"] = {"status": "read_failed", "error": type(e).__name__}
            results.append({"candidate_id": cid, "status": "read_failed", "error": type(e).__name__})
            continue
        status = "ok"
        if f.suffix.lower() == ".pdf" and len(text) < MIN_CHARS:
            status = "no_text_layer"  # scanned PDF: needs OCR, not supported yet
        vault[cid]["ingest"] = {"status": status, "source_type": f.suffix.lower().lstrip("."), "chars": len(text)}
        if status == "ok":
            (out / f"{cid}.md").write_text(text, encoding="utf-8")
        results.append({"candidate_id": cid, "status": status, "source_type": f.suffix.lower().lstrip("."), "chars": len(text)})
    vault_p.write_text(json.dumps(vault, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def ingest_jd(run: Path) -> Path | None:
    jd_dir = run / "01-input" / "jd"
    files = sorted(p for p in jd_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED and p.name != "jd.md")
    if not files:
        return (jd_dir / "jd.md") if (jd_dir / "jd.md").exists() else None
    target = jd_dir / "jd.md"
    target.write_text("\n\n".join(clean(extract_text(f)) for f in files), encoding="utf-8")
    return target
