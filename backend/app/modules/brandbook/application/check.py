"""«Перевірити на відповідність»: уривок, правило, пояснення. Якщо правила немає, так і кажемо."""
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.brandbook.application.platform import no_words, rules
from app.modules.brandbook.domain.promises import forbidden_in, unproven
from app.modules.brandbook.infrastructure.models import DraftRow
from app.modules.llm.api import get_gateway, rough_price
from app.modules.methods.api import is_verbatim
from app.shared.prompts import load_prompt

KEEP = 20


class FindingOut(BaseModel):
    excerpt: str = Field(description="дослівний уривок тексту")
    rule_id: str
    why: str
    instead: str = ""


class CheckOut(BaseModel):
    findings: list[FindingOut]
    no_rule: list[str] = []


def check_text(s: Session, project_id: int, text: str, title: str = "") -> dict:
    known = rules(s, project_id)
    if not known:
        raise ValueError("Ще немає з чим звіряти: спершу домовтеся про межі, цінності й тон")
    by_id = {r["id"]: r for r in known}
    ban = next((r for r in known if r["kind"] == "no_words"), None)
    found = [{"excerpt": part, "rule": ban, "why": f"Слово «{word}» ви домовились не вживати.", "instead": "", "by": "code"} for part, word in forbidden_in(text, no_words(s, project_id))]
    system, _ = load_prompt("brandbook", "check")
    listing = "\n".join(f'<rule id="{r["id"]}" source="{r["source"]}">{r["text"]}</rule>' for r in known)
    res = get_gateway().run(task="brandbook.check", system=system, schema=CheckOut, effort="low", max_tokens=4000, project_id=project_id,
                            user=f"<rules_agreed>\n{listing}\n</rules_agreed>\n<text>\n{text}\n</text>\nЗвір текст із правилами.")
    seen = {(f["excerpt"], f["rule"]["id"]) for f in found}
    for f in res.parsed.findings:
        if f.rule_id in by_id and f.excerpt.strip() and (f.excerpt, f.rule_id) not in seen and is_verbatim(f.excerpt, text, case_sensitive=False):
            seen.add((f.excerpt, f.rule_id))
            found.append({"excerpt": f.excerpt.strip(), "rule": by_id[f.rule_id], "why": f.why.strip(), "instead": f.instead.strip(), "by": "model"})
    row = DraftRow(project_id=project_id, kind="check", data={"title": title.strip()[:120], "text": text, "findings": found, "no_rule": [x.strip() for x in res.parsed.no_rule if x.strip()][:3],
                                                              "unproven": unproven([text])})
    s.add(row)
    s.commit()
    for old in list(s.scalars(select(DraftRow).where(DraftRow.project_id == project_id, DraftRow.kind == "check").order_by(DraftRow.id.desc())))[KEEP:]:
        s.delete(old)
    s.commit()
    return out(row)


def out(row: DraftRow) -> dict:
    return {"id": row.id, "at": row.created_at.isoformat(), **row.data}


def history(s: Session, project_id: int) -> dict:
    rows = s.scalars(select(DraftRow).where(DraftRow.project_id == project_id, DraftRow.kind == "check").order_by(DraftRow.id.desc()))
    known = rules(s, project_id)
    return {"rules": known, "price": rough_price(3000 + sum(len(r["text"]) for r in known), 700), "checks": [out(r) for r in rows]}
