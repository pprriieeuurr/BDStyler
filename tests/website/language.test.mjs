// The line that offers the page in the language of the reader (website/static/js/language.js): for
// what the browser asks and what the reader chose before, the language offered. Run by `node --test`,
// and by the tests in Python where Node is installed (tests/website/test_scripts.py).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../../website/static/js/language.js", import.meta.url), "utf8");
vm.runInThisContext(source);
const { offer, lost } = globalThis.language;

const ALL = ["en", "fr", "de", "es", "it"];
const cases = [
  // What the reader chose, the languages of the browser, the page, the language offered.
  ["a French browser on the English page", null, ["fr-FR", "fr", "en-US", "en"], "en", "fr"],
  ["an English browser on the English page", null, ["en-US", "en"], "en", ""],
  ["a French browser on the French page", null, ["fr"], "fr", ""],
  ["an English browser on the French page", null, ["en-GB"], "fr", "en"],
  ["a Mexican browser on the English page", null, ["es-MX", "es", "en"], "en", "es"],
  ["English first, then French, on the English page", null, ["en", "fr"], "en", ""],
  ["a language that the site has not, then German", null, ["nl-NL", "de-DE"], "en", "de"],
  ["a language that the site has not, and nothing else", null, ["pt-BR", "pt"], "en", ""],
  ["a name that only begins like French", null, ["fry", "frr"], "en", ""],
  ["a name written with an underscore, in capitals", null, ["IT_CH"], "en", "it"],
  ["a French browser, English chosen before", "en", ["fr"], "en", ""],
  ["a French browser, English chosen before, on the French page", "en", ["fr"], "fr", "en"],
  ["an English browser, Italian chosen before", "it", ["en"], "en", "it"],
  ["a choice that is no language of the site any more", "nl", ["fr"], "en", "fr"],
  ["a browser that says nothing", null, [undefined], "en", ""],
];

for (const [name, chosen, languages, page, expected] of cases) {
  test(`${name}: ${expected || "nothing"}`, () => {
    const others = ALL.filter((language) => language !== page);
    assert.equal(offer([chosen, ...languages], page, others), expected);
  });
}

const wrong = [
  // The wrong address, what the reader chose, the languages of the browser, the words shown.
  ["below the French pages", "/BDStyler/fr/nothing/", null, ["en"], "fr"],
  ["below the English pages, a German browser", "/BDStyler/nothing/", null, ["de-AT", "de"], "de"],
  ["below the English pages, English chosen before", "/BDStyler/nothing/", "en", ["de"], "en"],
  ["below the English pages, a Dutch browser", "/BDStyler/nothing", null, ["nl"], "en"],
  ["a word that only holds the name of a language", "/BDStyler/italian/", null, ["en"], "en"],
];

for (const [name, path, chosen, languages, expected] of wrong) {
  test(`a wrong address, ${name}: ${expected}`, () => {
    const others = ALL.filter((language) => language !== "en");
    assert.equal(lost(path, [chosen, ...languages], "en", others), expected);
  });
}

test("a page that exists in English alone offers nothing", () => {
  assert.equal(offer([null, "fr"], "en", []), "");
});
