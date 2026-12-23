/* Offers the page in the language of the reader, without ever imposing it.

   Under the header, the page holds a hidden line for each of its other languages: « this page is
   also available in… ». This script shows the one that the browser asks for, and remembers the
   language that the reader chose, or that the line was closed. It runs as soon as the lines are
   read, before the rest of the page is drawn, so that nothing moves afterwards: this is why it is
   a small file of its own.

   The page of a wrong address, the same for the whole site, holds its words in every language:
   the script shows those of the address (/BDStyler/fr/…), else those of the reader. */
(function (scope) {
  "use strict";

  const CHOICE = "bdstyler-language";

  /** The language to offer among `others`: the first one wanted that the page has, if it is not
      the one that the page is in. An empty text when there is nothing to offer. */
  function offer(wanted, current, others) {
    for (const name of wanted) {
      const language = String(name || "").split(/[-_]/)[0].toLowerCase();
      if (language === current) return "";
      if (others.includes(language)) return language;
    }
    return "";
  }

  /** The language for the words of a wrong address: its own, or the reader's. */
  function lost(path, wanted, current, others) {
    const own = path.split("/").find((part) => others.includes(part));
    return offer([own, ...wanted], current, others) || current;
  }

  if (!scope.document) {
    scope.language = { offer, lost };
    return;
  }
  const { document: page, navigator: browser } = scope;
  const current = page.documentElement.lang;

  function remembered() {
    try {
      return scope.localStorage.getItem(CHOICE);
    } catch {
      return null; // storage is forbidden: the line is shown again next time
    }
  }
  function remember(language) {
    try {
      scope.localStorage.setItem(CHOICE, language);
    } catch {
      // the same
    }
  }

  page.addEventListener("click", (event) => {
    const link = event.target.closest && event.target.closest("a[data-language]");
    if (link) remember(link.dataset.language);
  });

  const wanted = [remembered(), ...(browser.languages || [browser.language])];
  page.addEventListener("DOMContentLoaded", () => {
    const words = [...page.querySelectorAll("[data-wrong]")];
    const names = words.map((part) => part.dataset.wrong);
    const shown = lost(scope.location.pathname, wanted, current, names.filter((name) => name !== current));
    for (const part of words) part.hidden = part.dataset.wrong !== shown;
    if (words.length && shown !== current) translate(shown);
  });

  /** The rest of that page: the menus go, which are in one language, and the two choosers of the
      language say the one that is read. */
  function translate(shown) {
    page.documentElement.classList.add("translated");
    page.querySelector(".languages summary > span").textContent = shown.toUpperCase();
    for (const link of page.querySelectorAll("a[data-language]")) {
      link.removeAttribute("aria-current");
      if (link.dataset.language !== shown) continue;
      link.setAttribute("aria-current", "true");
      for (const logo of page.querySelectorAll("a.logo")) logo.href = link.href;
    }
  }

  const hint = page.querySelector(".hint");
  if (!hint) return;
  const lines = new Map([...hint.querySelectorAll("[data-hint]")].map((line) => [line.dataset.hint, line]));
  const line = lines.get(offer(wanted, current, [...lines.keys()]));
  if (!line) return;
  line.hidden = false;
  hint.hidden = false;
  line.querySelector("button").addEventListener("click", () => {
    remember(current);
    hint.hidden = true;
  });
})(globalThis);
