"""Звіт у Markdown. Збирається з публічних API інших модулів, власних таблиць не має."""
from sqlalchemy.orm import Session

from app.modules.analysis.api import saturation_data, themes
from app.modules.coding.api import codebook
from app.modules.orchestration.api import decisions
from app.modules.prioritization.api import signals
from app.modules.projects.api import get_context
from app.modules.quant.api import wave2
from app.modules.strategy.api import alternatives
from app.modules.survey_plan.api import audit

VERDICT = {"holds": "тримається", "weakens": "слабшає", "fails": "не тримається"}
HYP = {"supported": "підтримано", "contradicted": "суперечить даним", "not_enough": "даних недостатньо"}


def report_markdown(s: Session, project_id: int) -> str:
    ctx = get_context(s, project_id)
    out = [f"# Звіт дослідження: {ctx.name}", "",
           "Звіт зібрано Сонаром автоматично. Біля кожного висновку стоїть рівень доказовості. "
           "Рішення ухвалює команда, звіт лише показує, на чому вони можуть триматися.", ""]

    a = audit(s, project_id)
    out += ["## Етап 0: аудит плану", ""]
    for f in a["findings"]:
        where = f["question_id"] or f["goal_id"] or "план"
        out.append(f"- **{where}** ({f['severity']}, {f['problem_code'] or f['kind']}): {f['problem']}"
                   + (f" Пропозиція: {f['suggestion']}" if f["suggestion"] else ""))
    out.append("")

    cb = codebook(s, project_id)
    if cb:
        rel = cb.get("reliability")
        out += [f"## Кодбук (версія {cb['version']}, {cb['status']})", "",
                f"Кодів: {len(cb['codes'])}." + (f" Альфа Кріппендорфа другого кодувальника: {rel['alpha']} на {rel['n_fragments']} фрагментах." if rel else ""), ""]

    sat = saturation_data(s, project_id)
    if sat:
        out += ["## Насичення", "", sat.get("summary", ""), ""]

    sg = signals(s, project_id)
    out += ["## Сигнали", ""]
    for x in sg["signals"]:
        sk = (x.get("skeptic") or {}).get("verdict")
        out += [f"### {x['key']}. {x['title']}", "",
                f"{x['claim']}", "",
                f"- Рівень: **{x['level_label']}** ({x['n_respondents']} респондентів; джерела: {', '.join(x['source_types'])})",
                f"- Чому такий рівень: {'; '.join(x['reasons'])}",
                f"- Частка протидоказів: {round(x['counter_share'] * 100)}%"
                + (" · сигнал крихкий" if (x.get("fragility") or {}).get("fragile") or x.get("top_k_fragile") else ""),
                f"- Скептик: {VERDICT.get(sk, 'не перевіряв')}" + (f". {x['skeptic'].get('summary', '')}" if sk else "")]
        for e in x["evidence"][:3]:
            out.append(f"  - «{e['quote']}» ({e['fragment']})")
        for e in x["counter_evidence"][:2]:
            out.append(f"  - проти: «{e['quote']}» ({e['fragment']})")
        out.append("")
    if sg["hypotheses"]:
        out += ["## Гіпотези команди проти даних", ""]
        for h in sg["hypotheses"]:
            out.append(f"- **{h['id']}** {h['text']} — {HYP.get(h['status'], h['status'])}. {h['explanation']}")
        out.append("")

    th = themes(s, project_id)
    if th["themes"]:
        out += ["## Перехресна перевірка тематичною моделлю", ""]
        for t in th["themes"]:
            out.append(f"- {t['key']} {t['name']}: збіг з темою NMF {round((t['nmf']['overlap'] or 0) * 100)}% ({', '.join(t['nmf']['words'][:5])})")
        out.append("")

    alts = alternatives(s, project_id)
    if alts:
        out += ["## Альтернативи позиціонування", ""]
        for al in alts:
            out += [f"### {al['key']}. {al['title']}", "", f"- Сегмент: {al['segment']}", f"- Потреби: {'; '.join(al['needs'])}",
                    f"- Естетика: {al['aesthetic']}", f"- Від чого відмовляється: {al['gives_up']}",
                    f"- Сигнали: {', '.join(al['signal_keys']) or '—'}", f"- Ризики: {'; '.join(al['risks'])}",
                    f"- Контраргументи скептика: {'; '.join(al['counter_arguments'])}", ""]

    w2 = wave2(s, project_id)
    res = w2.get("results") or {}
    if res:
        out += [f"## Друга хвиля (n = {res['n']})", ""]
        for k in res.get("kano", []):
            out.append(f"- Кано · {k['feature']}: категорія {k['category']}, CS+ {k['cs_plus']}, CS− {k['cs_minus']}")
        for m in res.get("maxdiff", [])[:5]:
            out.append(f"- MaxDiff #{m['rank']}: {m['text']} ({m['score_100']})")
        vw = res.get("van_westendorp")
        if vw and vw.get("acceptable_range"):
            lo, hi = vw["acceptable_range"]
            out.append(f"- Van Westendorp: прийнятний діапазон {lo:.0f}–{hi:.0f} грн, оптимальна точка {vw['opp']:.0f} грн")
        out.append("")

    ds = decisions(s, project_id)
    if ds:
        out += ["## Журнал рішень", ""]
        for d in ds[::-1]:
            out.append(f"- {d['at'][:16].replace('T', ' ')} · {d['user']} · {d['gate_title']}: {d['choice']}. {d['reason']}")
    return "\n".join(out) + "\n"
