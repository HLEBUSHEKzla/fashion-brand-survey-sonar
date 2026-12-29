"""Вигаданий бренд проходить увесь шлях через ті самі адреси API, що й екрани.

Запуск з папки backend:
    python -m app.walk raincoat                 # пройти шлях у поточній базі й показати, що помітив Сонар
    python -m app.walk raincoat --until 5       # зупинитися після зустрічі 5
    python -m app.walk bag                      # другий бренд, з іншої категорії
    python -m app.walk raincoat --delete        # прибрати лише цей проєкт

Працює тільки з LLM_MODE=fake: платна модель не викликається. Решта проєктів у базі не змінюється.
У даних бренду навмисно є помилки. Для кожного кроку рахуємо, які з них помічено і що Сонар сказав зайвого.
"""
import argparse
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import yaml
from sqlalchemy import select, update

from app.shared.config import ROOT_DIR, get_settings
from app.shared.db import SessionLocal, utcnow

SEEDS = ROOT_DIR / "backend" / "seed"
GATES = [("data", "approve"), ("codebook", "approve"), ("signals", "approve"), ("alternative", "all")]
PNG = b"\x89PNG\r\n\x1a\n"


def _dated(x):
    """«+120d» у даних означає «через 120 днів від сьогодні»: інакше бренд застаріє разом із календарем."""
    if isinstance(x, dict):
        return {k: _dated(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_dated(v) for v in x]
    m = re.fullmatch(r"([+-]\d+)d", x) if isinstance(x, str) else None
    return (date.today() + timedelta(days=int(m[1]))).isoformat() if m else x


class Walk:
    """client — будь-що з методами get/post/put/patch, як у httpx. auth — заголовки кожного учасника."""

    def __init__(self, client, project_id: int, auth: dict[str, dict], seed: Path):
        self.c, self.pid, self.auth, self.seed = client, project_id, auth, seed
        self.brand = yaml.safe_load((seed / "path.yaml").read_text(encoding="utf-8"))
        self.lead = next(iter(auth))
        self.report: dict[int, dict] = {}

    def call(self, method: str, path: str, who: str | None = None, **kw):
        r = getattr(self.c, method)(f"/api/projects/{self.pid}{self._ids(path)}", headers=self.auth[who or self.lead], **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{method.upper()} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if "json" in r.headers.get("content-type", "") else r

    def _ids(self, path: str) -> str:
        """{item:Плащ} і {name:Мряка} → номер запису."""
        find = {"item": lambda n: self.item(n)["id"], "name": lambda n: next(x["id"] for x in self.call("get", "/book/names")["names"] if x["name"] == n)}
        return re.sub(r"\{(item|name):([^}]+)\}", lambda m: str(find[m[1]](m[2])), path)

    def item(self, name: str) -> dict:
        return next(i for i in self.call("get", "/collection")["items"] if i["name"] == name)

    def test_id(self, item: str, name: str) -> int:
        samples = self.call("get", "/collection/samples")["samples"]
        return next(t["id"] for s in samples if s["id"] == self.item(item)["id"] for t in s["tests"] if t["name"] == name)

    # --- дії з path.yaml ---

    def do(self, a: dict, step: int) -> None:
        method = next((m for m in ("get", "post", "put", "patch", "delete") if m in a), None)
        if method:
            return self._request(method, a)
        kind = next(iter(a))
        getattr(self, f"_{kind}")(a, step)

    def _request(self, method: str, a: dict) -> None:
        kw = {}
        if "file" in a:
            p = self.seed / a["file"]
            kw["files"] = {"file": (p.name, p.read_bytes(), "text/plain")}
            kw["data"] = {k: str(v) for k, v in a.get("form", {}).items()}
        elif "plan" in a:
            kw["json"] = json.loads((self.seed / a["plan"]).read_text(encoding="utf-8"))
        elif "doubts" in a:
            kw["json"] = {"data": [{"doubt": d["text"], "answer": a["doubts"]} for d in self.call("get", "/book/doubts")["doubts"]]}
        elif "json" in a:
            kw["json"] = _dated(a["json"])
        self.call(method, a[method], **kw)

    def _pipeline(self, a, step) -> None:
        self.call("post", "/pipeline/run")
        for gate, choice in [*GATES, (None, None)]:
            end = time.time() + 180
            while (st := self.call("get", "/pipeline"))["status"] == "running" and time.time() < end:
                time.sleep(.2)
            if st["status"] == "done" or gate is None:
                break
            if st["status"] != "waiting":
                raise RuntimeError(f"Розбір відповідей зупинився: {st.get('error') or st['status']}")
            self.call("post", "/decisions", json={"gate": st["waiting_gate"]["key"], "choice": choice, "reason": "вигаданий бренд, перевірено", "own_opinion": "Очікував саме цього"})
            self.call("post", "/pipeline/run")

    def _hints(self, a, step) -> None:
        """Посеред виправлень: чи з'явилися саме ці вказівки."""
        seen = {h["code"] for h in self.seen(step)}
        self.report[step]["on_the_way"] = {"found": sorted(seen & set(a["hints"])), "missed": sorted(set(a["hints"]) - seen)}

    def _wishes(self, a, step) -> None:
        """Кожен засновник оцінює всі пункти: названі явно, решта «байдуже»."""
        points = [(i["point"], i["title"]) for i in self.call("get", "/sides")["items"]]
        for who, wants in a["wishes"].items():
            lost = [t for t in wants if not any(t in point or t in title for point, title in points)]
            if lost:
                raise RuntimeError(f"Такого люди не казали, а засновник це оцінив: {', '.join(lost)}")
            for point, title in points:
                wish = next((w for t, w in wants.items() if t in point or t in title), 1)
                self.call("put", "/sides/wishes", who, json={"point": point, "wish": wish})

    def _forecast(self, a, step) -> None:
        f = next(x for x in self.call("get", "/journey/forecasts")["items"] if a["forecast"] in x["statement"])
        self.call("post", f"/journey/forecasts/{f['id']}", json=a["json"])

    def _open(self, a, step) -> None:
        """Автор сам показує закриту відповідь."""
        for who in a["who"]:
            self.call("post", f"/journey/answers/{a['open']}/open", who, json={"opened": True})

    def _numbers(self, a, step) -> None:
        for k, v in a["numbers"].items():
            self.call("put", f"/money/numbers/{k}", json={"value": v, "precision": a.get("precision", "guess")})

    def _image(self, a, step) -> None:
        for i, caption in enumerate(a["captions"]):
            self.call("post", "/collection/images", files={"file": (f"{i}.png", picture(i), "image/png")}, data={"source": a["image"], "caption": caption})

    def _archive_image(self, a: dict, step: int) -> None:
        """Прибрати з дошки одне зображення з названого джерела."""
        first = next(i for i in self.call("get", "/collection")["board"]["images"] if i["source"] == a["archive_image"] and not i["archived"])
        self.call("patch", f"/collection/images/{first['id']}", json={"archived": True})

    def _captions(self, a, step) -> None:
        for i in self.call("get", "/collection")["board"]["images"]:
            if not i["caption"]:
                self.call("patch", f"/collection/images/{i['id']}", json={"caption": a["captions"]})

    def _decide(self, a, step) -> None:
        d = dict(a["decide"])
        self.decide(d.pop("step"), d.pop("topic"), d)

    def _item(self, a, step) -> None:
        self.call("post", "/collection/items", json=a["item"])
        self.call("patch", f"/collection/items/{{item:{a['item']['name']}}}", json={"card": a.get("card", {}), "numbers": a.get("numbers", {})})

    def _card(self, a, step) -> None:
        self.call("patch", f"/collection/items/{{item:{a['card']}}}", json={"card": a.get("card_fields", {}), "numbers": a.get("numbers", {})})

    def _test(self, a, step) -> None:
        self.call("post", f"/collection/items/{{item:{a['test']}}}/tests", json={k: a[k] for k in ("name", "must", "threshold") if k in a})

    def _set_threshold(self, a, step) -> None:
        self.call("put", f"/collection/tests/{self.test_id(a['set_threshold'], a['name'])}/threshold", json={"threshold": a["text"], "why": a.get("why", "")})

    def _result(self, a, step) -> None:
        self.call("put", f"/collection/tests/{self.test_id(a['result'], a['name'])}/result", json=a["json"])

    def _worn(self, a, step) -> None:
        self.call("post", f"/collection/items/{{item:{a['worn']}}}/worn", json=a["json"])

    def _demand(self, a, step) -> None:
        self.call("put", f"/collection/items/{{item:{a['demand']}}}/demand", json=a["json"])

    def _verdict(self, a, step) -> None:
        self.call("put", f"/collection/items/{{item:{a['verdict']}}}/verdict", json=a["json"])

    def _after(self, a, step) -> None:
        self.call("patch", f"/collection/items/{{item:{a['after']}}}", json={"after": a["value"]})

    def _need(self, a, step) -> None:
        n, needs = a["need"], self.call("get", "/collection/needs")["needs"]
        text = next((x["need"] for x in needs if n["match"] in f"{x['need']} {x['title']}".lower()), None)
        if text is None:
            raise RuntimeError(f"Немає потреби зі словом «{n['match']}»: {[x['need'][:60] for x in needs]}")
        self.call("put", "/collection/needs", json={"item_id": self.item(n["item"])["id"], "need": text, "strength": n["strength"], "value": n.get("value", "")})

    # --- крок ---

    def answer(self, step: int, answers: dict) -> None:
        for who, qs in answers.items():
            for q, body in qs.items():
                if not isinstance(body, dict):
                    body = {"text": body}
                elif "votes" in body:
                    body = {"value": {str(self.item(k)["id"]): {"vote": v[0], "why": v[1]} for k, v in body["votes"].items()}}
                self.call("put", f"/journey/steps/{step}/answers/{q}", who, json=body)
            self.call("post", f"/journey/steps/{step}/answers/send", who)

    def decide(self, step: int, topic: str, body: dict) -> None:
        self.call("post", f"/journey/steps/{step}/topics/{topic}/decide", json={"outcome": "agreed", **body})

    def hints(self, step: int) -> list[dict]:
        """Закриті числа видно лише їхнім авторам, тому збираємо вказівки всіх учасників."""
        self.call("post", f"/journey/steps/{step}/hints/check")
        return self.seen(step)

    def seen(self, step: int) -> list[dict]:
        return list({h["code"]: h for who in self.auth for h in self.call("get", f"/journey/steps/{step}", who)["hints"]}.values())

    def meet(self, step: int, topics: dict, opinions: dict) -> None:
        order = self.call("post", f"/journey/steps/{step}/meeting")["order"]
        for t, said in opinions.items():
            for who, (option, text) in said.items():
                self.call("post", f"/journey/steps/{step}/topics/{t}/opinion", who, json={"text": text, "option": option})
        for i, t in enumerate(order):
            if t["id"] in topics:
                self.call("post", f"/journey/steps/{step}/meeting/move", json={"position": i})
                self.decide(step, t["id"], topics[t["id"]])
        self.call("post", f"/journey/steps/{step}/meeting/close")

    def step(self, n: int, *, meet: bool = True) -> dict:
        b = self.brand["steps"][n]
        r = self.report[n] = {}
        self.answer(n, b["answers"])
        for a in b.get("before", []):
            self.do(a, n)
        found = {h["code"]: h["text"] for h in self.hints(n)}
        planted, fair = set(b.get("planted", [])), set(b.get("fair", []))
        r.update(found=sorted(planted & set(found)), missed=sorted(planted - set(found)), false={c: t for c, t in found.items() if c not in planted | fair}, fair=sorted(fair & set(found)))
        for a in b.get("fix", []):
            self.do(a, n)
        if meet:
            self.meet(n, b.get("decide", {}), b.get("opinions", {}))
        r["left"] = sorted(h["code"] for h in self.seen(n) if h["code"] in planted - set(b.get("stays", [])))
        return r

    def all(self, until: int = 11):
        for n in sorted(self.brand["steps"]):
            if n <= until:
                yield n, self.step(n)


def picture(i: int) -> bytes:
    """Справжній маленький PNG з однотонною плямою: щоб дошка на екрані не була порожня."""
    import struct
    import zlib
    w, h = 48, 60
    tone = [(52, 60, 70), (120, 130, 140), (205, 170, 60), (90, 105, 100)][i % 4]
    raw = b"".join(b"\x00" + bytes(c for x in range(w) for c in (min(255, tone[0] + (x + y) // 3), min(255, tone[1] + y // 2), tone[2])) for y in range(h))
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
    return PNG + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw)) + part(b"IEND", b"")


def project_for(brand: dict, users: list[int]) -> int:
    from app.modules.identity.api import Role, grant
    from app.modules.projects.api import create_project
    with SessionLocal() as s:
        pid = create_project(s, brand["project"], "Вигаданий бренд: усі люди, числа й відповіді придумані", category=brand["category"]).id
        for uid, role in zip(users, brand["people"].values()):
            grant(s, uid, pid, Role(role))
    return pid


def night_passed(project_id: int) -> None:
    """Історія дропу має пережити ніч. Вигаданому бренду переводимо годинник."""
    from app.modules.journey.infrastructure.models import DecisionRow
    with SessionLocal() as s:
        s.execute(update(DecisionRow).where(DecisionRow.project_id == project_id, DecisionRow.slot == "concept").values(created_at=utcnow() - timedelta(days=1)))
        s.commit()


def show(n: int, r: dict) -> str:
    line = f"Крок {n}: помічено {len(r['found'])} з {len(r['found']) + len(r['missed'])}"
    if r["missed"]:
        line += f", пропущено {', '.join(r['missed'])}"
    line += f"; доречних без помилки {len(r['fair'])}; зайвих {len(r['false'])}"
    if r["left"]:
        line += f"; після виправлень лишилося {', '.join(r['left'])}"
    return "\n".join([line, *(f"    зайва {c}: {t}" for c, t in r["false"].items())])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.walk", description="Вигаданий бренд проходить увесь шлях")
    ap.add_argument("brand", choices=sorted(p.parent.name for p in SEEDS.glob("*/path.yaml")))
    ap.add_argument("--until", type=int, default=11)
    ap.add_argument("--delete", action="store_true")
    args = ap.parse_args(argv)
    st = get_settings()
    if st.llm_mode != "fake":
        print("Потрібен LLM_MODE=fake: цей прохід не має витрачати гроші", file=sys.stderr)
        return 1

    from fastapi.testclient import TestClient

    from app.main import app
    from app.modules.identity.domain.services import make_token
    from app.modules.identity.infrastructure.models import UserRow
    from app.modules.projects.api import delete_project
    from app.modules.projects.infrastructure.models import ProjectRow
    seed = SEEDS / args.brand
    brand = yaml.safe_load((seed / "path.yaml").read_text(encoding="utf-8"))
    with TestClient(app) as client:
        with SessionLocal() as s:
            old = s.scalar(select(ProjectRow).where(ProjectRow.name == brand["project"]))
            if args.delete:
                if old:
                    delete_project(s, old.id)
                print("Проєкт прибрано." if old else "Такого проєкту в базі немає.")
                return 0
            if old:
                print(f"Проєкт «{brand['project']}» уже є. Щоб пройти знову, додайте --delete.", file=sys.stderr)
                return 1
            wanted = [f"{who}@sonar.local" for who in ("owner", "founder2", "founder3")][:len(brand["people"])]
            by = {u.email: u.id for u in s.scalars(select(UserRow).where(UserRow.email.in_(wanted)))}
        if len(by) < len(wanted):
            print(f"Немає користувачів: {', '.join(e for e in wanted if e not in by)}. Додайте їх у demo_users.json", file=sys.stderr)
            return 1
        users = [by[e] for e in wanted]
        pid = project_for(brand, users)
        auth = {who: {"Authorization": f"Bearer {make_token(u, 'access', st.jwt_secret, timedelta(hours=2))}"} for who, u in zip(brand["people"], users)}
        w = Walk(client, pid, auth, seed)
        for n, r in w.all(args.until):
            if n == 6:
                night_passed(pid)
            print(show(n, r))
        print(f"Готово: проєкт {pid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
