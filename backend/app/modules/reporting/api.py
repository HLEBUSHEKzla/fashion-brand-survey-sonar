"""Звіт у Markdown. Збирається з публічних API інших модулів, власних таблиць не має."""
from sqlalchemy.orm import Session

from app.modules.analysis.api import insights, saturation_data, themes
from app.modules.coding.api import codebook
from app.modules.ingestion.api import data_quality
from app.modules.orchestration.api import decisions
from app.modules.prioritization.api import closed_summary, group_contrasts, planned_split, signals
from app.modules.projects.api import get_context
from app.modules.quant.api import wave2
from app.modules.strategy.api import alternatives
from app.modules.reporting.application.tables import TABLES, table_csv
from app.modules.survey_plan.api import audit, get_plan, question_index

__all__ = ["report_markdown", "table_csv", "TABLES"]

VERDICT = {"holds": "тримається", "weakens": "слабшає", "fails": "не тримається"}
HYP = {"supported": "підтримано", "contradicted": "суперечить даним", "not_enough": "даних недостатньо"}
SOURCE = {"form": "форма", "interview": "інтерв'ю", "transcript": "розшифровка", "team": "команда", "survey": "анкета", "web": "інтернет", "knowledge": "база знань"}
SEVERITY = {"high": "висока", "medium": "середня", "low": "низька"}
KIND = {"coverage": "покриття цілей", "depth": "глибина", "sample": "вибірка"}


def report_markdown(s: Session, project_id: int) -> str:
    ctx = get_context(s, project_id)
    out = [f"# Звіт дослідження: {ctx.name}", "",
           "Звіт зібрано Сонаром автоматично. Біля кожного висновку стоїть рівень доказовості. "
           "Рішення ухвалює команда, звіт лише показує, на чому вони можуть триматися.", ""]

    quality = data_quality(s, project_id, question_index(get_plan(s, project_id)))
    out += ["## Межі цих даних", ""] + [f"- {w}" for w in quality["sample"]["warnings"]]
    out += [f"- {r['code']}: {'; '.join(f['note'] for f in r['flags'])}" for r in quality["respondents"]] + [""]

    a = audit(s, project_id)
    out += ["## Етап 0: аудит плану", ""]
    for f in a["findings"]:
        where = f["question_id"] or f["goal_id"] or "план"
        out.append(f"- **{where}** ({SEVERITY.get(f['severity'], f['severity'])}, {f['problem_code'] or KIND.get(f['kind'], f['kind'])}): {f['problem']}"
                   + (f" Пропозиція: {f['suggestion']}" if f["suggestion"] else ""))
    out.append("")

    cb = codebook(s, project_id)
    if cb:
        rel = cb.get("reliability")
        out += [f"## Кодбук (версія {cb['version']}, {'затверджено' if cb['status'] == 'approved' else 'чернетка'})", "",
                f"Кодів: {len(cb['codes'])}." + (f" Альфа Кріппендорфа другого кодувальника: {rel['alpha']} на {rel['n_fragments']} фрагментах." if rel else ""), ""]

    sat = saturation_data(s, project_id)
    if sat:
        out += ["## Стабілізація кодів", "", sat.get("summary", ""), sat.get("caveat", ""), ""]

    sg = signals(s, project_id)
    out += ["## Сигнали", ""]
    for x in sg["signals"]:
        if x["review"].get("status") == "rejected":
            out += [f"### {x['key']}. {x['title']} (відхилено)", "", f"{x['review']['by']}: {x['review']['note']}", ""]
            continue
        sh = x["share"] or {"k": x["n_respondents"], "n": 0, "low": 0, "high": 0}
        cc = x["counter_check"]
        sk = (x.get("skeptic") or {}).get("verdict")
        out += [f"### {x['key']}. {x['title']}", "",
                f"{x['claim']}", "",
                f"- Рівень: **{x['level_label']}** (респондентів: {x['n_respondents']}; джерела: {', '.join(SOURCE.get(t, t) for t in x['source_types'])})",
                f"- Про це сказали {sh['k']} з {sh['n']} опитаних (95% інтервал {sh['low']:.0%}–{sh['high']:.0%}, лише для цієї вибірки)",
                f"- Довіра (за мотивами CERQual): {(x['confidence'] or {}).get('label', 'не оцінено')}. "
                + " ".join(c["reason"] for c in (x["confidence"] or {}).get("concerns", [])),
                f"- Чому такий рівень: {'; '.join(x['reasons'])}",
                f"- Частка протидоказів: {round(x['counter_share'] * 100)}%"
                + (" · сигнал крихкий" if (x.get("fragility") or {}).get("fragile") or x.get("top_k_fragile") else ""),
                f"- Скептик: {VERDICT.get(sk, 'не перевіряв')}" + (f". {x['skeptic'].get('summary', '')}" if sk else "")]
        for e in x["evidence"][:3]:
            out.append(f"  - за: «{e['quote']}» ({e['fragment']})")
        for e in x["counter_evidence"][:3]:
            out.append(f"  - проти: «{e['quote']}» ({e['fragment']})")
        if not x["counter_evidence"]:
            out.append(f"  - проти: переглянуто фрагментів: {cc['fragments']}, людей: {cc['respondents']}, не знайшли" if cc["searched"]
                       else "  - проти: спростувань ще не шукали")
        if x["sensitivity"] and x["sensitivity"]["changed"]:
            out.append(f"  - без сумнівних анкет рівень був би «{x['sensitivity']['level_label']}»")
        out.append("")
    if sg["hypotheses"]:
        out += ["## Гіпотези команди проти даних", ""]
        for h in sg["hypotheses"]:
            out.append(f"- **{h['id']}** {h['text']} — {HYP.get(h['status'], h['status'])}. {h['explanation']}")
            for c in (h["numbers"] or {}).get("checks", []):
                mark = {True: "виконано", False: "не виконано"}.get(c["result"], "замало даних")
                out.append(f"  - {'підтвердження' if c['side'] == 'support' else 'спростування'}: {c['text']} — {mark}" + (", поріг у межах похибки" if c["shaky"] else ""))
        out.append("")

    closed = closed_summary(s, project_id)
    if closed["questions"]:
        out += ["## Закриті питання анкети", "", f"Анкет у підрахунку: {closed['n']}."
                + (" Не враховано: " + "; ".join(f"{e['code']} ({e['reason']})" for e in closed["excluded"]) + "." if closed["excluded"] else ""), ""]
        for q in closed["questions"]:
            out.append(f"- **{q['id']}** {q['text']} (відповіли {q['n']})")
            if q.get("mean") is not None:
                out.append(f"  - середнє {q['mean']:.1f}, медіана {q['median']:g}")
            out += [f"  - {o['option']}: {o['k']} ({o['share']:.0%}, 95% інтервал {o['low']:.0%}–{o['high']:.0%})" for o in q["options"] if o["k"]]
        split = planned_split(s, project_id)
        if split:
            diff = group_contrasts(s, project_id, split)
            out += ["", f"### Хто відповідає інакше (розріз {split})", "",
                    f"Порівнянь {diff['tested']}, показано різниці з q ≤ {diff['fdr']} (точний тест Фішера, поправка Бенджаміні — Гохберга). На малій вибірці це підстава перевірити, а не доказ.", ""]
            out += [f"- «{d['option']}» ({d['question']}): {d['k']} з {d['n']} у групі «{d['group']}», {d['rest_k']} з {d['rest_n']} серед решти, q = {d['q']:.3f}"
                    for d in diff["differences"]] or ["- Різниць, що витримують поправку, немає."]
            out.append("")
        p = closed["psm"]
        if p and p.get("opp"):
            out.append(f"- Ціна за Van Westendorp ({p['n']} анкет): прийнятний діапазон {p['pmc'] or 0:.0f}–{p['pme'] or 0:.0f} грн, оптимальна ціна {p['opp']:.0f} грн")
        out.append("")

    ins = insights(s, project_id)
    if ins["segments"]:
        out += ["## Сегменти", ""]
        for g in ins["segments"]:
            out += [f"### {g['name']} ({len(g['respondents'])})", "", g["description"], ""]
            out += [f"- «{e['quote']}» ({e['fragment']})" for e in g.get("evidence", [])[:3]] + [""]
    if ins["say_do_gaps"]:
        out += ["## Кажуть одне, роблять інше", ""]
        for g in ins["say_do_gaps"]:
            out.append(f"- {g['respondent']}: «{g['says']}» ({g['says_fragment']}), але «{g['does']}» ({g['does_fragment']})")
        out.append("")

    th = themes(s, project_id)
    if th["themes"]:
        out += ["## Перехресна перевірка тематичною моделлю", ""]
        for t in th["themes"]:
            out.append(f"- {t['key']} {t['name']}: збіг з темою NMF {round((t['nmf']['overlap'] or 0) * 100)}%, поріг випадковості {round((t['nmf']['threshold'] or 0) * 100)}% ({', '.join(t['nmf']['words'][:5])})")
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
        if res.get("synthetic"):
            out += ["**Синтетичні відповіді для показу розрахунків. Висновків про людей з них робити не можна.**", ""]
        out += [f"- {n}" for n in (res.get("quality") or {}).get("notes", [])]
        for k in res.get("kano", []):
            out.append(f"- Кано · {k['feature']}: категорія {k['category']}{'' if k.get('significant') else ' (різниця незначуща)'}{' · на перегляд' if k.get('needs_review') else ''}, CS+ {k['cs_plus']}, CS− {k['cs_minus']}")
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
