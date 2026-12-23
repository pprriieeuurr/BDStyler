"""The questions: the ones that everybody asks in large letters, the others to be unfolded."""

from __future__ import annotations

from ..config import REPOSITORY
from ..layout import structured
from ..markdown import plain
from ..site import Content, View

SHADES = ("blue", "ink", "yellow", "blue", "ink")


def render(view: View) -> Content:
    groups = []
    search = []
    questions = []
    for group, shade in zip(view.get("faq.groups"), SHADES, strict=True):
        items = []
        for entry in group["list"]:
            question, answer = view.md(entry["question"]), view.md(entry["answer"])
            more = ""
            if entry.get("more"):
                address, attributes = view.link(entry["more"])
                more = (
                    f'<p class="more"><a href="{address}"{attributes}>{view.t("faq.more")}'
                    f"{view.icon('arrow_right', 20)}</a></p>"
                )
            if entry.get("open"):
                items.append(
                    f'<div class="answer" id="{entry["id"]}"><h3>{question}</h3><div><p>{answer}</p>{more}</div></div>'
                )
            else:
                items.append(
                    f'<details class="question" id="{entry["id"]}"><summary><h3>{question}</h3>'
                    f"{view.icon('plus', 28, 'plus')}</summary><div><p>{answer}</p>{more}</div></details>"
                )
            search.append((entry["id"], plain(question), plain(answer)))
            questions.append(
                {
                    "@type": "Question",
                    "name": plain(question),
                    "acceptedAnswer": {"@type": "Answer", "text": plain(answer)},
                }
            )
        groups.append(
            f'<section class="group {shade}" aria-labelledby="{group["id"]}"><h2 id="{group["id"]}">'
            f"<span>{view.md(group['title'])}</span></h2><div>{''.join(items)}</div></section>"
        )
    shorts = view.get("faq.short")
    short = "".join(
        f"<p>{view.md(question)} <b>{view.md(answer)}</b></p>" for question, answer in shorts
    )
    # As large as the window allows: a language with longer words has smaller letters.
    letters = max(len((question + answer).replace(" ", "")) for question, answer in shorts)
    size = " long" if letters > 16 else ""
    body = f"""<section class="faq-top"><div class="in"><h1>{view.t("faq.heading")}</h1>
<div class="shorts{size}">{short}</div><p class="faq-text">{view.t("faq.text")}</p></div></section>
<div class="groups">{"".join(groups)}</div>
<section class="help"><div class="in"><h2>{view.t("faq.help_title")}</h2><div><p>{view.t("faq.help_text")}</p>
<a class="btn ink" href="{REPOSITORY}/issues" rel="noopener">{view.icon("github", 24)}<span>{view.t("faq.help_button")}</span></a></div></div></section>"""
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": questions}
    return Content(
        title=view.words(view.get("faq.title")),
        description=view.words(view.get("faq.description")),
        body=body,
        kind="faq",
        head=structured(data),
        search=search,
    )
