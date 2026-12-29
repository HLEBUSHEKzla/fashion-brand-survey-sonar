"""Будова кроку. Сам зміст лежить у templates/*.yaml, тут лише перевірка, що файл заповнено правильно."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.modules.journey.domain import expr

GROUNDS = {"we_decided": "ми вирішили", "people_said": "люди сказали", "calculated": "порахували", "assumption": "поки припущення"}
OUTCOMES = {"agreed": "домовились", "check": "перевіримо", "later": "повернемось"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Option(Strict):
    id: str = ""
    t: str
    a: list[str] = []            # архетипи, на які натякає вибір
    back: str | None = None      # до якої теми повертаємось
    opens: bool = False          # відкриває наступні кроки

    @model_validator(mode="after")
    def _id(self):
        self.id = self.id or self.t
        return self


class Question(Strict):
    id: str
    part: int = 1
    text: str
    why: str
    used_in: str
    topic: str
    kind: Literal["text", "list", "number", "choice", "names", "forecast", "votes"] = "text"
    unit: str = ""
    weak: str = ""
    strong: str = ""
    options: list[Option] = []
    multi: bool = False
    private: bool = False        # бачить лише автор, доки не відкриє
    secret: bool = False         # голос: видно, скільки за, але не хто
    host: bool = False           # питаємо лише ведучого
    with_text: bool = False
    required_by: int | None = None
    fact: str | None = None
    helper: str | None = None


class Topic(Strict):
    id: str
    title: str
    ask: str
    slot: str
    ground: Literal["we_decided", "people_said", "calculated", "assumption"]
    questions: list[str] = []
    needs: list[str] = []
    gives: str | None = None
    helper: str | None = None
    sheet: str | None = None
    many: bool = False
    night: bool = False
    decision: int | None = None
    options: list[Option] = []


class SheetField(Strict):
    id: str
    label: str
    hint: str = ""
    kind: Literal["text", "number", "choice", "tick", "date"] = "text"
    options: dict[str, str] = {}
    long: bool = False
    must: bool = False


class Sheet(Strict):
    id: str
    title: str
    note: str = ""
    rows: bool = False
    max: int | None = None
    touch: str | None = None     # зміна таблиці змінює і це: платформу, ціну тощо
    preset: list[dict] = []
    fields: list[SheetField]


class Hint(Strict):
    id: str
    step: int = 0
    by: Literal["code", "model", "reminder", "pack"]
    level: Literal["stop", "warn", "note"]
    topic: str | None = None
    cost: int                    # ціна помилки 1..10, за нею впорядковано всередині рівня
    when: str | None = None
    check: str | None = None     # що має помітити модель
    pair: bool = False           # потрібні відповіді щонайменше двох
    text: str
    why: str
    source: str
    do: str
    to: str
    blocks: str | None = None
    shows: dict | None = None    # факти, за яких вказівка має з'явитися
    hides: dict | None = None    # і за яких не має

    @model_validator(mode="after")
    def _complete(self):
        if self.by == "model" and not (self.check or self.when):
            raise ValueError(f"{self.id}: не сказано, що перевіряє модель")
        if self.by != "model" and not self.when:
            raise ValueError(f"{self.id}: немає умови")
        if self.when:
            expr.parse(self.when)
        return self


class Need(Strict):
    text: str
    when: str
    do: str = ""
    how: str = ""
    to: str = ""

    @field_validator("when")
    @classmethod
    def _parses(cls, v):
        expr.parse(v)
        return v


class Pause(Strict):
    out: str
    back: str
    enough: str
    early: str | None = None


class Deeper(Strict):
    id: str
    text: str


class Step(Strict):
    n: int
    key: str
    title: str
    heading: str
    goal: str
    minutes: int
    lesson: str
    page: str
    parts: dict[int, str] = {}   # назви частин підготовки, коли їх більше ніж одна
    questions: list[Question]
    topics: list[Topic]
    sheets: list[Sheet] = []
    work: list[str] = []
    bring: list[Need] = []
    minimum: list[Need]
    already: str | None = None
    after: Pause
    hints: list[Hint]
    deeper: list[Deeper]
    funding: list[dict] = []
    maker_questions: list[str] = []
    sensitive_words: list[str] = []
    sensitive_check: str = ""
    glossary: str = ""
    archetypes: dict[str, str] = {}  # назва → чим живе така людина

    @model_validator(mode="after")
    def _links(self):
        topics = {t.id for t in self.topics}
        lost = [q.id for q in self.questions if q.topic not in topics] + [h.id for h in self.hints if h.topic and h.topic not in topics]
        if lost:
            raise ValueError(f"Крок {self.n}: немає теми для {lost}")
        for part in {q.part for q in self.questions}:
            if sum(q.part == part and not q.host for q in self.questions) > 8:
                raise ValueError(f"Крок {self.n}: більше восьми запитань за раз")
        return self

    def topic(self, topic_id: str) -> Topic | None:
        return next((t for t in self.topics if t.id == topic_id), None)

    def question(self, question_id: str) -> Question | None:
        return next((q for q in self.questions if q.id == question_id), None)


class PackQuestion(Question):
    step: int


class TestIdea(Strict):
    name: str
    threshold: str
    must: bool = False


class Pack(Strict):
    id: str
    title: str
    kind: Literal["category", "situation"]
    match: list[str] = []
    size_question: str = ""
    sizes: dict[str, int] = {}
    classes: str = ""
    questions: list[PackQuestion] = []
    tests: list[TestIdea] = []
    hints: list[Hint] = []
