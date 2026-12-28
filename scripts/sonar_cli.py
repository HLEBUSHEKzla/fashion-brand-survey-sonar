"""Невеликий консольний клієнт для перевірки API без браузера.

Приклади:
    python scripts/sonar_cli.py demo            # завантажити демо-набір у демо-проєкт
    python scripts/sonar_cli.py run             # запустити конвеєр до наступної точки рішення
    python scripts/sonar_cli.py state           # стан конвеєра
    python scripts/sonar_cli.py decide codebook approve "причина"
    python scripts/sonar_cli.py get /signals    # будь-який GET відносно проєкту

Логін береться з backend/seed/demo_users.json (роль analyst). Паролі не друкуються.
"""
import json
import sys
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parents[1]


def client() -> tuple[httpx.Client, int]:
    users = json.loads((ROOT / "backend" / "seed" / "demo_users.json").read_text(encoding="utf-8"))["users"]
    u = next(x for x in users if x["role"] == "analyst")
    c = httpx.Client(base_url=BASE, timeout=600)
    tok = c.post("/api/auth/login", data={"username": u["email"], "password": u["password"]}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    pid = c.get("/api/projects").json()[0]["id"]
    return c, pid


def show(r: httpx.Response) -> None:
    try:
        print(r.status_code, json.dumps(r.json(), ensure_ascii=False, indent=1)[:6000])
    except ValueError:
        print(r.status_code, r.text[:6000])


def main() -> None:
    c, pid = client()
    cmd, args = sys.argv[1], sys.argv[2:]
    p = f"/api/projects/{pid}"
    if cmd == "demo":
        show(c.post(f"{p}/demo"))
    elif cmd == "run":
        show(c.post(f"{p}/pipeline/run"))
    elif cmd == "state":
        st = c.get(f"{p}/pipeline").json()
        print(st["status"], st.get("error") or "")
        for s in st["stages"]:
            print(f"  {s['key']:<13} {s['status']:<8} {json.dumps(s.get('result') or s.get('error') or '', ensure_ascii=False)[:160]}")
        if st["waiting_gate"]:
            print("ЧЕКАЄ РІШЕННЯ:", st["waiting_gate"]["title"], st["waiting_gate"]["choices"])
    elif cmd == "decide":
        show(c.post(f"{p}/decisions", json={"gate": args[0], "choice": args[1], "reason": args[2]}))
    elif cmd == "reset":
        show(c.post(f"{p}/pipeline/reset", json={"stage": args[0]}))
    elif cmd == "get":
        show(c.get(p + args[0]))
    elif cmd == "post":
        show(c.post(p + args[0], json=json.loads(args[1]) if len(args) > 1 else None))
    elif cmd == "budget":
        show(c.get("/api/llm/budget"))


if __name__ == "__main__":
    main()
