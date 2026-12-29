"""Парсери вхідних форматів (патерн Strategy): новий формат = новий клас із тим самим інтерфейсом."""
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from typing import Protocol

from app.modules.ingestion.domain.entities import ParsedSource, Turn

META_COLUMNS = {"timestamp", "respondent_id", "name", "contact", "age_group", "city", "segment", "audience", "seconds"}
VERSION = "_version"  # стовпець «Q7_version» каже, яку з двох версій запитання бачила людина
STRANGERS, OWN = "strangers", "own"


def audience_of(text) -> str:
    """Чи знала людина бренд раніше. Незрозуміле лишаємо порожнім, а не вгадуємо."""
    low = str(text or "").strip().lower()
    if not low:
        return ""
    if re.search(r"stranger|незнайом|не зна|не чу|вперше|ніколи не|^ні\b|^no\b", low):
        return STRANGERS
    if re.search(r"\bown\b|\bсво|зна[юєл]|чу(в|ла|ли)|підпис|друз|знайом|купу|^так\b|^yes\b", low):
        return OWN
    return ""


class SourceParser(Protocol):
    extensions: tuple[str, ...]

    def parse(self, filename: str, data: bytes, plan_questions: dict[str, dict]) -> list[ParsedSource]: ...


def _code_from_name(filename: str, prefix: str) -> str:
    stem = Path(filename).stem
    m = re.search(r"([A-ZА-Я]\d{2,3})", stem.upper())
    return m.group(1) if m else f"{prefix}{int(hashlib.sha1(stem.encode()).hexdigest(), 16) % 1000:03d}"


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text).strip().lower()


def is_minor(row: dict) -> bool:
    """Вік до 18: колонка age_group або питання про вік своїми словами, варіант «до 18» або число."""
    for col, val in row.items():
        val = str(val or "").strip().lower()
        if not val or not (col == "age_group" or re.search(r"\bвік\b|скільки (тобі|вам) років|\bage\b", str(col).lower())):
            continue
        if re.search(r"до 18|менше 18|< ?18|under 18", val) or (val.isdigit() and int(val) < 18):
            return True
    return False


def _seconds(text) -> float | None:
    try:
        return float(str(text).replace(",", ".")) or None
    except (TypeError, ValueError):
        return None


class FormsCsvParser:
    """CSV з Google Forms / Typeform: рядок = респондент, колонки = питання."""

    extensions = (".csv",)

    def parse(self, filename, data, plan_questions):
        text = data.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
        # Google Forms ставить у заголовок текст питання, а не його id
        by_text = {_norm(q.get("text", "")): qid for qid, q in plan_questions.items()}
        out: list[ParsedSource] = []
        for i, row in enumerate(rows, start=1):
            code = (row.get("respondent_id") or f"F{i:02d}").strip()
            if is_minor(row):  # відповіді неповнолітніх не обробляються (ТЗ, «Приватність»)
                out.append(ParsedSource(respondent_code=code, source_type="form", turns=[], minor=True))
                continue
            turns, answers, versions = [], {}, {}
            audience = audience_of(row.get("audience"))
            for col, val in row.items():
                if col is None or col in META_COLUMNS or val is None or not str(val).strip():
                    continue
                val = str(val).strip()
                if col.endswith(VERSION):
                    versions[col.removesuffix(VERSION)] = val.upper()[:1]
                    continue
                col = by_text.get(_norm(col), col)
                if plan_questions.get(col, {}).get("method") == "knows_brand" and not audience:
                    audience = audience_of(val)
                qtype = plan_questions.get(col, {}).get("type")
                is_open = qtype == "open" or (qtype is None and len(val) > 40 and " " in val)
                if is_open:
                    turns.append(Turn(speaker_label="respondent", text=val, question_id=col))
                else:
                    answers[col] = val
            for meta in ("age_group", "city", "segment"):
                if row.get(meta):
                    answers[meta] = row[meta]
            out.append(ParsedSource(
                respondent_code=code, source_type="form", turns=turns, answers=answers,
                known_names=[row.get("name") or ""], known_contacts=[row.get("contact") or ""],
                audience=audience, seconds=_seconds(row.get("seconds")), versions=versions,
            ))
        return out


_SPEAKER_LINE = re.compile(r"^\s*([A-Za-zА-Яа-яІіЇїЄєҐґ'’ _0-9]{2,30})\s*:\s*(.*)$")


def _lines_to_turns(lines: list[str]) -> list[Turn]:
    turns: list[Turn] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        m = _SPEAKER_LINE.match(line)
        if m and len(m.group(1).split()) <= 3:
            turns.append(Turn(speaker_label=m.group(1).strip(), text=m.group(2).strip()))
        elif turns:
            turns[-1].text += " " + line
    return [t for t in turns if t.text]


class InterviewTextParser:
    """Письмове інтерв'ю txt/docx з репліками «Хто: текст»."""

    extensions = (".txt", ".docx", ".md")

    def parse(self, filename, data, plan_questions):
        if filename.lower().endswith(".docx"):
            import docx

            document = docx.Document(io.BytesIO(data))
            lines = [p.text for p in document.paragraphs]
        else:
            lines = data.decode("utf-8-sig").splitlines()
        return [ParsedSource(respondent_code=_code_from_name(filename, "I"), source_type="interview", turns=_lines_to_turns(lines))]


_TS = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")


def _secs(ts: str) -> float:
    m = _TS.search(ts)
    if not m:
        return 0.0
    h, mi, s, ms = m.groups()
    return int(h) * 3600 + int(mi) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def _split_label(text: str) -> tuple[str, str]:
    m = re.match(r"^\s*(?:\[)?((?:Speaker|SPEAKER|Спікер|Диктор)[ _]?\w+)(?:\])?\s*:\s*(.*)$", text, re.S)
    return (m.group(1), m.group(2)) if m else ("Speaker ?", text)


class SrtParser:
    extensions = (".srt",)

    def parse(self, filename, data, plan_questions):
        blocks = re.split(r"\n\s*\n", data.decode("utf-8-sig").replace("\r", ""))
        turns = []
        for b in blocks:
            lines = [l for l in b.strip().split("\n") if l.strip()]
            ts_i = next((i for i, l in enumerate(lines) if "-->" in l), None)
            if ts_i is None:
                continue
            start, end = (_secs(x) for x in lines[ts_i].split("-->"))
            label, text = _split_label(" ".join(lines[ts_i + 1:]))
            turns.append(Turn(speaker_label=label, text=text.strip(), start=start, end=end))
        return [ParsedSource(_code_from_name(filename, "T"), "transcript", _merge(turns), service="srt")]


class VttParser:
    extensions = (".vtt",)

    def parse(self, filename, data, plan_questions):
        blocks = re.split(r"\n\s*\n", data.decode("utf-8-sig").replace("\r", ""))
        turns = []
        for b in blocks:
            lines = [l for l in b.strip().split("\n") if l.strip()]
            ts_i = next((i for i, l in enumerate(lines) if "-->" in l), None)
            if ts_i is None:
                continue
            start, end = (_secs(x) for x in lines[ts_i].split("-->")[:2])
            body = " ".join(lines[ts_i + 1:])
            m = re.match(r"<v\s+([^>]+)>(.*?)(?:</v>)?$", body)
            label, text = (m.group(1).strip(), m.group(2)) if m else _split_label(body)
            turns.append(Turn(speaker_label=label, text=re.sub(r"<[^>]+>", "", text).strip(), start=start, end=end))
        return [ParsedSource(_code_from_name(filename, "T"), "transcript", _merge(turns), service="vtt")]


class JsonTranscriptParser:
    """JSON із сегментами {start, end, speaker, text, confidence}, як віддає більшість сервісів."""

    extensions = (".json",)
    LOW_CONFIDENCE = 0.6

    def parse(self, filename, data, plan_questions):
        doc = json.loads(data.decode("utf-8-sig"))
        segs = doc.get("segments", doc if isinstance(doc, list) else [])
        turns = []
        for s in segs:
            low = [s.get("text", "")] if (s.get("confidence") is not None and s["confidence"] < self.LOW_CONFIDENCE) else []
            turns.append(Turn(speaker_label=str(s.get("speaker", "Speaker ?")), text=s.get("text", "").strip(),
                              start=s.get("start"), end=s.get("end"), low_confidence=low))
        service = doc.get("service", "json") if isinstance(doc, dict) else "json"
        return [ParsedSource(_code_from_name(filename, "T"), "transcript", _merge(turns), service=service)]


def _merge(turns: list[Turn]) -> list[Turn]:
    """Сусідні сегменти одного диктора зливаються в одну репліку."""
    merged: list[Turn] = []
    for t in turns:
        if not t.text:
            continue
        if merged and merged[-1].speaker_label == t.speaker_label:
            m = merged[-1]
            m.text += " " + t.text
            m.end = t.end
            m.low_confidence += t.low_confidence
        else:
            merged.append(Turn(t.speaker_label, t.text, None, t.start, t.end, list(t.low_confidence)))
    return merged


PARSERS: list[SourceParser] = [FormsCsvParser(), InterviewTextParser(), SrtParser(), VttParser(), JsonTranscriptParser()]


def parser_for(filename: str) -> SourceParser:
    ext = Path(filename).suffix.lower()
    for p in PARSERS:
        if ext in p.extensions:
            return p
    raise ValueError(f"Формат {ext} не підтримується")


def guess_roles(turns: list[Turn]) -> dict[str, str]:
    """Пропозиція ролей дикторів. Людина перевіряє її на екрані «Дані»."""
    labels = {t.speaker_label for t in turns}
    roles: dict[str, str] = {}
    for label in labels:
        low = label.lower()
        if low.startswith(("інтерв", "interviewer", "модератор", "дослідни")):
            roles[label] = "interviewer"
        elif low.startswith(("респондент", "respondent", "учасни")):
            roles[label] = "respondent"
    unknown = labels - roles.keys()
    if unknown:
        # той, хто частіше ставить питання, найімовірніше інтерв'юер
        def q_share(label: str) -> float:
            own = [t for t in turns if t.speaker_label == label]
            return sum(t.text.rstrip().endswith("?") for t in own) / max(len(own), 1)

        ranked = sorted(unknown, key=q_share, reverse=True)
        if "interviewer" not in roles.values():
            roles[ranked[0]] = "interviewer"
            ranked = ranked[1:]
        for label in ranked:
            roles[label] = "respondent"
    return roles
