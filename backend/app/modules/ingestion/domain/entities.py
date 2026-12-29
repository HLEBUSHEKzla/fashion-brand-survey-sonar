from dataclasses import dataclass, field


@dataclass
class Turn:
    """Репліка або відповідь до знеособлення і збереження."""

    speaker_label: str
    text: str
    question_id: str | None = None
    start: float | None = None
    end: float | None = None
    low_confidence: list[str] = field(default_factory=list)


@dataclass
class ParsedSource:
    respondent_code: str
    source_type: str  # form | interview | transcript
    turns: list[Turn]
    service: str = ""
    answers: dict = field(default_factory=dict)
    known_names: list[str] = field(default_factory=list)
    known_contacts: list[str] = field(default_factory=list)
    minor: bool = False  # відповідь не зберігається, лише рахується
    audience: str = ""   # own | strangers | "" — ще не знаємо
    seconds: float | None = None
    versions: dict = field(default_factory=dict)


INTERVIEWER, RESPONDENT = "interviewer", "respondent"
