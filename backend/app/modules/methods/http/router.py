from fastapi import APIRouter

from app.modules.methods.api import REGISTRY_VERSION, list_methods

router = APIRouter(prefix="/api/methods", tags=["methods"])


@router.get("")
def get_methods():
    """Реєстр методик відкритий: у ньому немає даних проєктів."""
    return {"version": REGISTRY_VERSION, "methods": [
        {"id": m.method_id, "name": m.name, "purpose": m.purpose, "source_title": m.source_title,
         "source_url": m.source_url, "params": {k: v for k, v in m.params.items() if k != "example"}, "thresholds": m.thresholds, "verified": m.verified,
         "version": m.version, "notes": m.notes, "conditions": m.conditions, "example": m.example} for m in list_methods()]}
