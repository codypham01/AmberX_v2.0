"""AmberX file reading: text and JSON as people really save them (Notepad, Excel, Word on Windows)."""
from __future__ import annotations

import codecs
import json
from pathlib import Path


def decode(data: bytes) -> str:
    """UTF-8 with or without a mark, UTF-16 ("Unicode" in Notepad), else the Vietnamese Windows code page ("ANSI")."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    head = data[:2000]
    if head.count(0) > len(head) // 5:  # UTF-16 without a mark: Latin letters leave a zero byte on one side
        return data.decode("utf-16-le" if head[1::2].count(0) >= head[::2].count(0) else "utf-16-be", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1258", errors="replace")


def read_text(path: Path) -> str:
    return decode(Path(path).read_bytes()).replace("\r\n", "\n").replace("\r", "\n")


def read_json(path: Path):
    """The parsed file, or a one-line stop that names the file and the place of the mistake."""
    try:
        return json.loads(read_text(path))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{Path(path).name}: không đọc được, sai cú pháp JSON ở dòng {e.lineno}, cột {e.colno}") from None
