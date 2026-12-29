"""Публічний фасад ingestion."""
from app.modules.ingestion.application.commands import delete_respondent, edit_fragment, import_file, set_audience, update_respondent
from app.modules.ingestion.application.queries import data_quality, duplicates, fragment_index, fragments, groups, respondents
from app.modules.ingestion.domain.anonymizer import Anonymizer
from app.modules.ingestion.domain.quality import suspicious

__all__ = ["set_audience", "groups", "suspicious", "import_file", "edit_fragment", "delete_respondent", "data_quality", "duplicates", "update_respondent", "fragments", "respondents", "fragment_index", "Anonymizer", "corpus_documents"]


def corpus_documents(frags: list[dict]) -> list[dict]:
    """Фрагменти у вигляді, який іде в XML-блок <documents> для моделі."""
    docs = []
    for f in frags:
        d = {"id": f["code"], "respondent": f["respondent"], "source_type": f["source_type"]}
        if f.get("question_id"):
            d["question"] = f["question_id"]
        if f["source_type"] == "transcript":
            d["verified"] = "yes" if f.get("transcript_verified") else "no"
        text = f["text"] if not f.get("context") else f"[питання: {f['context'][:300]}]\n{f['text']}"
        d["text"] = text
        docs.append(d)
    return docs
