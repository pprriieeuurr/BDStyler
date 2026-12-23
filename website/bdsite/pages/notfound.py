"""The page of an address that leads nowhere: an empty case. GitHub Pages shows it at any depth,
and there is only one for the whole site: it holds its words in every language, and
``language.js`` shows those of the reader. Without a script, they are in English.
"""

from __future__ import annotations

import dataclasses

from ..site import Content, View
from .docs import search_box


def render(view: View) -> Content:
    case = (
        '<div class="blank-case" aria-hidden="true"><div class="blank-top"></div>'
        f'<div class="blank-face">{view.icon("disc", 96)}<b>404</b></div></div>'
    )
    words = []
    for language in view.site.texts:
        own = View(view.site, dataclasses.replace(view.page, language=language))
        home = own.to(own.site.find("home", language))
        hidden = "" if language == view.language else " hidden"
        words.append(
            f'<div lang="{language}" data-wrong="{language}"{hidden}>'
            f"<h1>{own.tt('notfound.heading')}</h1><p>{own.t('notfound.text')}</p>\n"
            f'<a class="btn white" href="{home}">{own.t("notfound.home")}</a>{search_box(own)}</div>'
        )
    parts = "\n".join([case, *words])
    body = f'<section class="empty"><div class="in">\n{parts}\n</div></section>'
    return Content(
        title=f"{view.words(view.get('notfound.title'))} | BDStyler",
        description=view.words(view.get("notfound.description")),
        body=body,
        kind="notfound",
    )
