/* The search in the documentation, the tutorials and the questions. The index is a file of the
   site, read when the field is first used: what is typed never leaves the computer. */

const MOST = 24;

/** The letters of a text without accents nor capitals, the same apostrophe and the same decimal
    point everywhere, one sign for one: the places stay the same. */
export function fold(text) {
  let out = "";
  for (const letter of text) {
    const plain = letter.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
    // One character for one: "ß" or a ligature keeps its place in the text.
    out += (plain[0] ?? " ").padEnd(letter.length, " ");
  }
  return out.replace(/’/g, "'").replace(/(\p{N}),(?=\p{N})/gu, "$1.");
}

const LETTER = /[\p{L}\p{N}]/u;

/** Words that are also written in another way than on the site: the British spelling, since the
    documentation in English has the American one, and a few names of discs. */
const TWINS = new Map(
  `analyse analyze analysed analyzed analysing analyzing bdr bd-r bdre bd-re behaviour behavior
   bluray blu-ray blurays blu-ray cancelled canceled centre center centred centered colour color
   coloured colored colours colors dialogue dialog disk disc disks discs grey gray greyed grayed
   licence license neighbour neighbor neighbours neighbors normalisation normalization
   normalise normalize normalised normalized popup pop-up programme program programmes programs
   recognise recognize recognised recognized synchronise synchronize`
    .match(/\S+\s+\S+/g)
    .map((pair) => pair.split(/\s+/)),
);

/** Where `word` is in the folded `text`: at the beginning of a word if it is a short one, and alone
    if it is a single sign. Where it is not, its twin will do. */
function places(text, word) {
  const found = [];
  let at = text.indexOf(word);
  while (at >= 0) {
    const end = at + word.length;
    const starts = at === 0 || !LETTER.test(text[at - 1]);
    const ends = end === text.length || !LETTER.test(text[end]);
    if (word.length > 4 || (starts && (ends || word.length > 1))) found.push({ at, end, starts, ends });
    at = text.indexOf(word, end);
  }
  return !found.length && TWINS.has(word) ? places(text, TWINS.get(word)) : found;
}

/** How much `word` counts in a text: more as a whole word than as the beginning of one. */
function weight(text, word) {
  let best = 0;
  for (const { starts, ends } of places(text, word)) {
    best = Math.max(best, starts && ends ? 3 : starts ? 2 : 1);
  }
  return best;
}

/** The index as it is searched: its texts folded once. */
export function prepare(index) {
  return index.sections.map(([page, anchor, heading, text]) => {
    const [folder, title, kind, foreign] = index.pages[page];
    return {
      folder,
      anchor,
      title,
      kind,
      foreign,
      heading,
      text,
      foldedTitle: fold(title),
      // What comes before the first heading of a page is under its title.
      foldedHeading: fold(heading || title),
      foldedText: fold(text),
    };
  });
}

/** The words that ask without saying what about, in the five languages, as `fold` writes them. Not
    those that say something in another one ("son" and "ton" are a sound), nor "not", "without",
    "before" and "after". */
const SMALL = new Set(
  `an and are as at be by can could do does for from has have how if in into is it its me my of on or
   should so than that the their them then there these they this those to was we what when where
   which who why will with would you your
   au aux avec ce ces cet cette comment dans de des du elle en est est-ce et il ils je la le les leur
   ma mes mon nos notre nous ou par peut peut-on peux pour pourquoi puis puis-je qu quand que quel
   quelle quelles quels qui quoi sa se ses si sont sur ta tes un une vos votre vous
   als am auf aus bei beim das dass dem den der die diese dieser dieses du ein eine einem einen einer
   eines er es fur habe haben hat ich ihr ihre im ist kann man mein meine meinem meinen meiner mich
   mir mit muss oder sich sie sind und vom von wann warum welche welcher welches wenn wer werden wie
   wir wird wo zu zum zur
   al como con cual cuales cuando del desde donde el ella esta este esto hay las lo los mi mis para
   pero por porque puede puedo quien su sus te tu tus una unas unos ya
   agli ai alla alle allo che chi ci col com come cos cosa da dai dal dalla dei della delle dello di
   dov dove ed gli ho io mia mie miei mio nei nel nella nelle per perche posso puo quale quali quando
   quanto sono sua sui sul sulla suo tua tuo uno`.split(/\s+/),
);

/** The words of a question. A hyphen joins ("Blu-ray"), and so does the point of a number ("5.1");
    the other signs separate. A letter alone ("a disc", "l'image") and the small words ("how do I")
    count when there is no more. */
export function words(question) {
  const all = fold(question).match(/[\p{L}\p{N}-]+(?:\.\p{N}+)*/gu) ?? [];
  const found = [...new Set(all)].filter((word) => /[^-]/.test(word));
  const longer = found.filter((word) => word.length > 1 || /\p{N}/u.test(word));
  const telling = longer.filter((word) => !SMALL.has(word));
  return [telling, longer, found].find((list) => list.length) ?? [];
}

/** The sections that hold the words of the question, but for `spared` of them, with their score. */
function holding(sections, asked, phrase, spared) {
  const found = [];
  sections.forEach((section, order) => {
    let score = 0;
    let missing = 0;
    for (const word of asked) {
      const heading = weight(section.foldedHeading, word);
      const title = weight(section.foldedTitle, word);
      const text = weight(section.foldedText, word);
      // A word of the title of the page is not enough: the section must be about it.
      if (!heading && !text) {
        missing += 1;
        if (missing > spared) return;
        continue;
      }
      score += heading * 8 + title * 3 + text * 2;
      score += Math.min(places(section.foldedText, word).length, 6) * 0.4;
    }
    // The words as they were typed, one after the other: a title, a label, a message.
    if (phrase.includes(" ") && section.foldedHeading.includes(phrase)) score += 40;
    if (phrase.includes(" ") && section.foldedText.includes(phrase)) score += 24;
    found.push({ section, score: score - missing * 20, order });
  });
  return found;
}

/** The sections that answer: those in the language of the reader, the best ones first. They hold
    the two words of "burn copies". A longer question has words that no section says: half of them
    are enough, and each one that misses counts against the section. When nothing is found, one more
    may miss. */
export function find(sections, question) {
  const asked = words(question);
  if (!asked.length) return [];
  const phrase = fold(question).trim().replace(/\s+/g, " ");
  const spared = asked.length < 3 ? 0 : Math.floor(asked.length / 2);
  let found = holding(sections, asked, phrase, spared);
  if (!found.length && asked.length > 1) found = holding(sections, asked, phrase, spared + 1);
  found.sort(
    (a, b) => a.section.foreign - b.section.foreign || b.score - a.score || a.order - b.order,
  );
  return found.map(({ section }) => section);
}

/** A few words of a text around the first word found, cut in pieces: [text, is it found?]. */
export function extract(text, question, length = 150) {
  const folded = fold(text);
  const asked = words(question);
  const marks = asked
    .flatMap((word) => places(folded, word).map(({ at, end }) => [at, end]))
    .sort((a, b) => a[0] - b[0]);
  let start = marks.length ? Math.max(0, marks[0][0] - 50) : 0;
  if (start) start = text.indexOf(" ", start) + 1 || start;
  let end = Math.min(text.length, start + length);
  if (end < text.length) end = Math.max(text.lastIndexOf(" ", end), start + 1);
  const pieces = [];
  let at = start;
  for (const [from, to] of marks) {
    if (from < at || to > end) continue;
    if (from > at) pieces.push([text.slice(at, from), false]);
    pieces.push([text.slice(from, to), true]);
    at = to;
  }
  if (at < end) pieces.push([text.slice(at, end), false]);
  if (start) pieces.unshift(["… ", false]);
  if (end < text.length) pieces.push(["…", false]);
  return pieces;
}

function marked(name, pieces) {
  const element = document.createElement(name);
  for (const [text, found] of pieces) {
    if (found) element.appendChild(document.createElement("mark")).textContent = text;
    else element.append(text);
  }
  return element;
}

/** Gives life to a search field: the results under it, the arrows, Enter and Escape. */
export function install(form) {
  const input = form.querySelector("input");
  const box = form.querySelector(".results");
  const { index: address, root, one, many, none, error } = input.dataset;
  let sections;
  let last = "";

  const load = () => {
    sections ??= fetch(address)
      .then((answer) => (answer.ok ? answer.json() : Promise.reject(answer.status)))
      .then(prepare);
    return sections;
  };
  const say = (text) => {
    const line = document.createElement("p");
    line.setAttribute("role", "status");
    line.textContent = text;
    return line;
  };
  const show = async () => {
    const question = input.value.trim();
    last = question;
    if (words(question).join("").length < 2) {
      box.hidden = true;
      return;
    }
    let found;
    try {
      found = find(await load(), question);
    } catch {
      sections = undefined;
      box.replaceChildren(say(error));
      box.hidden = false;
      return;
    }
    if (last !== question) return; // something else was typed in the meantime
    const count = found.length;
    const lines = [say(!count ? none : count === 1 ? one : many.replace("{count}", count))];
    for (const section of found.slice(0, MOST)) {
      const link = document.createElement("a");
      link.href = `${root}${section.folder}${section.anchor ? `#${encodeURIComponent(section.anchor)}` : ""}`;
      const where = document.createElement("i");
      where.textContent = section.heading ? `${section.kind} › ${section.title}` : section.kind;
      link.append(marked("strong", extract(section.heading || section.title, question, 200)), where);
      if (section.text) link.append(marked("span", extract(section.text, question)));
      lines.push(link);
    }
    box.replaceChildren(...lines);
    box.scrollTop = 0;
    box.hidden = false;
  };

  let timer;
  input.addEventListener("focus", () => load().catch(() => (sections = undefined)), { once: true });
  input.addEventListener("focus", () => box.children.length && input.value.trim() && (box.hidden = false));
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(show, 90);
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearTimeout(timer);
    await show();
    box.querySelector("a")?.click();
  });
  form.addEventListener("keydown", (event) => {
    const links = [...box.querySelectorAll("a")];
    const here = links.indexOf(document.activeElement);
    if (event.key === "Escape" && !box.hidden) {
      box.hidden = true;
      input.focus();
      box.hidden = true;
    } else if (event.key === "ArrowDown" && !box.hidden && links.length) {
      links[Math.min(here + 1, links.length - 1)].focus();
    } else if (event.key === "ArrowUp" && here >= 0) {
      (links[here - 1] ?? input).focus();
    } else {
      return;
    }
    event.preventDefault();
  });
  document.addEventListener("click", (event) => {
    if (!form.contains(event.target)) box.hidden = true;
  });
  box.addEventListener("click", (event) => {
    // A result of the page itself: the panel makes way for it.
    if (event.target.closest("a")) box.hidden = true;
  });

  const asked = new URLSearchParams(location.search).get("q");
  if (asked && form.classList.contains("large")) {
    input.value = asked;
    show();
  }
}
