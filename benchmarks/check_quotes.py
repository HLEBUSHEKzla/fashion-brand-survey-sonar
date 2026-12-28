"""Перевірка вільної відповіді: чи дослівні цитати і чи сказала їх названа людина.

python check_quotes.py <відповідь.md> <папка з даними>
"""
import csv
import re
import sys
from pathlib import Path

from docx import Document


def norm(t: str) -> str:
    return re.sub(r"[^\w]+", " ", t.lower().replace("'", "").replace("’", "")).strip()


def sources(folder: Path) -> dict[str, str]:
    out = {}
    with open(folder / "forms.csv", encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), 1):
            out[f"F{i:02d}"] = norm(" ".join(row.values()))
    for p in [*folder.glob("interviews/*"), *folder.glob("transcripts/*")]:
        text = "\n".join(x.text for x in Document(p).paragraphs) if p.suffix == ".docx" else p.read_text(encoding="utf-8")
        if p.suffix in (".vtt", ".srt"):  # репліка може бути розбита на кілька титрів
            text = "\n".join(x for x in text.splitlines() if "-->" not in x and not x.strip().isdigit())
            text = re.sub(r"<[^>]+>|^\w+ ?\d*:", " ", text, flags=re.M)
        out[p.stem[:3]] = norm(text)
    return out


def check(md: str, src: dict[str, str]) -> dict:
    res = {"цитат": 0, "дослівних": 0, "не знайдено": [], "без автора": 0, "не той автор": []}
    for m in re.finditer(r"«([^»]{12,})»(?:[.,;:]?\s*\(([^)]*)\))?", md):
        parts = [norm(x) for x in re.split(r"…|\.\.\.", m[1]) if len(norm(x)) > 8]
        who = re.findall(r"\b[FIT]\d\d\b", m[2] or "")
        found = [k for k, t in src.items() if parts and all(x in t for x in parts)]
        res["цитат"] += 1
        res["дослівних"] += bool(found)
        if not found:
            res["не знайдено"].append(m[1][:110])
        if not who:
            res["без автора"] += 1
        elif found and not set(who) & set(found):
            res["не той автор"].append((who, found))
    return res


if __name__ == "__main__":
    src = sources(Path(sys.argv[2]))
    for k, v in check(Path(sys.argv[1]).read_text(encoding="utf-8"), src).items():
        print(k, len(v) if isinstance(v, list) else v)
        if isinstance(v, list):
            print(*("   " + str(x) for x in v), sep="\n")
