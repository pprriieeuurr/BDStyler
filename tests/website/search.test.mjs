// The search of the web site (website/static/js/search.js): how a question is read, which sections
// it finds and in what order, and the words that are shown around it. Run by `node --test`, and by
// the tests in Python where Node is installed (tests/website/test_scripts.py).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

// Read as a module whatever the version of Node makes of a ".js" file.
const source = readFileSync(new URL("../../website/static/js/search.js", import.meta.url));
const { extract, find, fold, prepare, words } = await import(
  `data:text/javascript;base64,${source.toString("base64")}`
);

const sections = prepare({
  pages: [
    ["docs/guide/10-burning/", "Burning", "User guide", 0],
    ["fr/docs/guide/05/", "Vidéos et titres", "Guide", 0],
    ["docs/advanced/08/", "The burning engine", "Advanced guide (EN)", 1],
  ],
  sections: [
    [0, "", "", "A burner writes the disc."],
    [0, "which-disc", "Which disc to buy", "A BD-RE is erased and burned again; a BD-R is not."],
    [0, "copies", "Burning several copies", "One disc after the other. The burner ejects each disc."],
    [1, "sous-titres", "Sous-titres", "Une piste de sous-titres par langue, déjà réglée."],
    [2, "speed", "Speed of a disc", "The burner decides: disc, disc, disc."],
  ],
});
const found = (question) => find(sections, question).map(({ anchor }) => anchor);

test("the accents and the capitals do not count, and every letter keeps its place", () => {
  assert.equal(fold("Été Ça"), "ete ca");
  const text = "Straße, œuvre, ﬁn, 𝄞 İstanbul";
  assert.equal(fold(text).length, text.length);
});

test("a hyphen joins two words, the other signs separate them", () => {
  assert.deepEqual(words("Blu-ray, BD-RE !"), ["blu-ray", "bd-re"]);
  assert.deepEqual(words(" - — ? "), []);
  assert.deepEqual(words("disc disc"), ["disc"]);
});

test("the point of a number does not cut it, and is the same as a comma", () => {
  assert.deepEqual(words("sound in 5.1?"), ["sound", "5.1"]);
  assert.deepEqual(words("23,976 fps."), ["23.976", "fps"]);
  const rates = prepare({
    pages: [["docs/guide/09/", "The disc", "User guide", 0]],
    sections: [
      [0, "rate", "The rate of the disc", "24 or 23,976 images a second, or 1080i."],
      [0, "sound", "The sound", "Two tracks: stereo and 5.1. Version 0.15.1 had one."],
    ],
  });
  assert.deepEqual(find(rates, "23.976").map(({ anchor }) => anchor), ["rate"]);
  assert.deepEqual(find(rates, "5.1").map(({ anchor }) => anchor), ["sound"]);
  const marked = extract(rates[1].text, "5.1").filter(([, found]) => found);
  assert.deepEqual(marked, [["5.1", true]]);
});

test("a letter alone counts when there is nothing else", () => {
  assert.deepEqual(words("burn a disc"), ["burn", "disc"]);
  assert.deepEqual(words("l'image, l’ISO"), ["image", "iso"]);
  assert.deepEqual(words("disc 2"), ["disc", "2"]);
  assert.deepEqual(words("R"), ["r"]);
  const text = "About a disc: an image of it, or 2 of the 25.";
  const marked = (question) =>
    extract(text, question).filter(([, found]) => found).map(([piece]) => piece);
  assert.deepEqual(marked("a disc"), ["disc"]);
  assert.deepEqual(marked("a"), ["a"]);
  assert.deepEqual(marked("2 disc"), ["disc", "2"]);
});

test("the small words of a question count when there is nothing else", () => {
  assert.deepEqual(words("How do I burn a disc?"), ["burn", "disc"]);
  assert.deepEqual(words("Où est mon image ISO ?"), ["image", "iso"]);
  assert.deepEqual(words("Wie brenne ich eine Disc?"), ["brenne", "disc"]);
  assert.deepEqual(words("¿Cómo grabar un disco?"), ["grabar", "disco"]);
  assert.deepEqual(words("Perché il disco non parte?"), ["disco", "non", "parte"]);
  assert.deepEqual(words("how to"), ["how", "to"]);
  // What they would change is kept, and what another language calls a sound.
  assert.deepEqual(words("a disc without a menu, not read"), ["disc", "without", "menu", "not", "read"]);
  assert.deepEqual(words("vor dem Menü, nach dem Film"), ["vor", "menu", "nach", "film"]);
  assert.deepEqual(words("le son, der Ton"), ["son", "ton"]);
  // What is left of a word before an apostrophe.
  assert.deepEqual(words("Qu’est-ce qu’un clip ?"), ["clip"]);
  assert.deepEqual(words("Dov'è il menu? Cos’è? Com’è?"), ["menu"]);
});

test("the words as they were typed count more, whatever the apostrophe", () => {
  const pages = prepare({
    pages: [["fr/docs/guide/10/", "Graver", "Guide", 0]],
    sections: [
      [0, "autre", "", "Graver une image: l’ISO est cette image."],
      [0, "voulu", "", "Graver l’image ISO, puis une autre image."],
    ],
  });
  assert.equal(find(pages, "graver l'image")[0].anchor, "voulu");
});

test("of two words a section holds both, unless none does", () => {
  assert.deepEqual(found("erased disc"), ["which-disc"]);
  assert.deepEqual(found("erased subtitles"), ["which-disc"]);
  assert.deepEqual(found("television subtitles"), []);
  assert.deepEqual(found(""), []);
});

test("the title of a page finds what comes before its first heading", () => {
  assert.deepEqual(found("burning").slice(0, 2), ["", "copies"]);
  assert.equal(found("Vidéos et titres")[0], "sous-titres");
});

test("a title typed word for word comes first, even when it is made of small words", () => {
  const pages = prepare({
    pages: [["docs/guide/09/", "The disc", "User guide", 0]],
    sections: [
      [0, "check", "Check the disc", "Check it, then check it again."],
      [0, "what", "What to check", "Its menus."],
    ],
  });
  assert.deepEqual(find(pages, "What to check").map(({ anchor }) => anchor), ["what", "check"]);
  assert.deepEqual(find(pages, "check").map(({ anchor }) => anchor), ["check", "what"]);
});

test("the other spelling of a word finds it, and what is found is marked", () => {
  const pages = prepare({
    pages: [["docs/guide/09/", "The disc", "User guide", 0]],
    sections: [
      [0, "gray", "The gray button", "Its color, in the center."],
      [0, "grey", "", "A file named grey.png on a Blu-ray disc."],
    ],
  });
  const answers = (question) => find(pages, question).map(({ anchor }) => anchor);
  assert.deepEqual(answers("grey button"), ["gray"]);
  assert.deepEqual(answers("colour centre"), ["gray"]);
  assert.deepEqual(answers("gray"), ["gray"]);
  assert.deepEqual(answers("bluray disk"), ["grey"]);
  const marked = (text, question) =>
    extract(text, question).filter(([, found]) => found).map(([piece]) => piece);
  assert.deepEqual(marked("Its color, in the center.", "colour, centre"), ["color", "center"]);
  assert.deepEqual(marked("On a Blu-ray disc.", "bluray"), ["Blu-ray"]);
});

test("a longer question may miss half of its words", () => {
  const pages = prepare({
    pages: [["docs/guide/11/", "Troubleshooting", "User guide", 0]],
    sections: [
      [0, "burner", "The burner is not found", "Plug it in, then look again."],
      [0, "player", "The player does not read the disc", "Try a BD-R."],
      [0, "television", "", "The television is not on the disc."],
    ],
  });
  const answers = (question) => find(pages, question).map(({ anchor }) => anchor);
  assert.deepEqual(answers("my new player does not read this disc"), ["player"]);
  assert.deepEqual(answers("player read television"), ["player"]);
  // One more may miss when nothing is found.
  assert.deepEqual(answers("my old player cannot really ever read this disc"), ["player"]);
  assert.deepEqual(answers("a sentence about something else"), []);
});

test("a word that misses counts against the section", () => {
  const pages = prepare({
    pages: [["docs/guide/06/", "Menus", "User guide", 0]],
    sections: [
      [0, "two", "The sound", "One of a menu."],
      [0, "three", "", "The sound of the menu is loud."],
    ],
  });
  const answers = (question) => find(pages, question).map(({ anchor }) => anchor);
  assert.deepEqual(answers("sound menu"), ["two", "three"]);
  assert.deepEqual(answers("loud sound menu"), ["three", "two"]);
});

test("the words are found without their accents, and by their beginning", () => {
  assert.deepEqual(found("deja regle"), ["sous-titres"]);
  assert.deepEqual(found("sous-tit"), ["sous-titres"]);
});

test("a short word is only looked for at the beginning of the words", () => {
  assert.deepEqual(found("bd-r"), ["which-disc"]);
  assert.deepEqual(found("isc"), []);
});

test("a heading counts more than the text, and the language of the reader comes first", () => {
  assert.deepEqual(found("copies"), ["copies"]);
  assert.equal(found("disc")[0], "which-disc");
  assert.equal(found("disc").at(-1), "speed");
});

test("the words found are marked in what is shown, and nothing is lost", () => {
  const pieces = extract("A BD-RE is erased and burned again.", "erased bd-re");
  assert.deepEqual(
    pieces.filter(([, marked]) => marked).map(([text]) => text),
    ["BD-RE", "erased"],
  );
  assert.equal(pieces.map(([text]) => text).join(""), "A BD-RE is erased and burned again.");
});

test("a long text is cut between two words, around the first one found", () => {
  const text = `${"before ".repeat(40)}needle ${"after ".repeat(60)}`.trim();
  const shown = extract(text, "needle").map(([piece]) => piece).join("");
  assert.ok(shown.length < 160, shown);
  assert.match(shown, /^… before .*needle.* after…$/);
});
