/* What moves in the pages. All of them can be read, and everything downloaded, without it. */

import { install } from "./search.js";

const root = document.documentElement;
const all = (selector, scope = document) => [...scope.querySelectorAll(selector)];
const wide = matchMedia("(min-width: 1000px)");

/** The element that an address names after its "#", if there is one. */
function named(hash) {
  try {
    return document.getElementById(decodeURIComponent(hash.slice(1)));
  } catch {
    return null; // "#100%": not the address of anything
  }
}

/* ------------------------------------------------ the system of the reader (see detect.js) */
let system;
function openSystem() {
  if (root.dataset.build === "linux-arm64") {
    for (const code of all(".cmd code")) {
      code.textContent = code.textContent.replace("_amd64.deb", "_arm64.deb");
    }
  }
  if (!root.dataset.system || root.dataset.system === system) return;
  system = root.dataset.system;
  for (const group of all(".cases, .hows")) {
    const its = group.querySelector(`details[data-system="${CSS.escape(system)}"]`);
    if (!its) continue;
    for (const details of all("details", group)) details.open = details === its;
  }
}
document.addEventListener("build", openSystem);
openSystem();

// One case stays open on the shelf: closing it would leave a hole.
for (const summary of all(".cases summary")) {
  summary.addEventListener("click", (event) => {
    if (wide.matches && summary.parentElement.open) event.preventDefault();
  });
}

/* ------------------------------------------------ an address with an anchor opens what it names */
function openTarget() {
  const target = named(location.hash);
  const details = target && target.closest("main details");
  if (!details || details.open) return;
  details.open = true;
  target.scrollIntoView();
}
addEventListener("hashchange", openTarget);
openTarget();

/* ------------------------------------------------ after a click on a download */
const after = document.querySelector("dialog.after");
if (after?.showModal) {
  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[data-download]");
    if (!link) return;
    for (const steps of all(".steps", after)) steps.hidden = steps.dataset.system !== link.dataset.download;
    // The link goes first: the browser starts the download, and stays on the page.
    setTimeout(() => after.open || after.showModal(), 500);
  });
  after.addEventListener("click", (event) => {
    const box = after.getBoundingClientRect();
    const inside =
      event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom;
    if (event.target === after && !inside) after.close();
    if (event.target.closest("a:not([href^='http'])")) after.close();
  });
}

/* ------------------------------------------------ the commands to copy */
if (navigator.clipboard) {
  for (const button of all(".copy")) {
    const label = button.getAttribute("aria-label");
    let timer;
    button.hidden = false;
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(button.previousElementSibling.textContent);
      button.classList.add("is-done");
      button.setAttribute("aria-label", button.dataset.done);
      clearTimeout(timer);
      timer = setTimeout(() => {
        button.classList.remove("is-done");
        button.setAttribute("aria-label", label);
      }, 2500);
    });
  }
}

/* ------------------------------------------------ the menus of the header */
const drops = all(".drop");
const closeDrops = (but) => drops.forEach((drop) => drop === but || (drop.open = false));
document.addEventListener("click", (event) => closeDrops(event.target.closest?.(".drop")));
document.addEventListener("focusin", (event) => closeDrops(event.target.closest?.(".drop")));
document.addEventListener("keydown", (event) => {
  const open = event.key === "Escape" && drops.find((drop) => drop.open);
  if (!open) return;
  open.open = false;
  open.querySelector("summary").focus();
});

/* ------------------------------------------------ the documentation */
all(".search").forEach(install);

// On a wide screen there is room for the contents: they are unfolded, and stay so.
const contents = all(".book-contents details, .inside details");
function unfold() {
  for (const details of contents) {
    details.open = wide.matches;
    details.querySelector("summary").tabIndex = wide.matches ? -1 : 0;
  }
}
for (const details of contents) {
  details.querySelector("summary").addEventListener("click", (event) => {
    if (wide.matches) event.preventDefault();
  });
}
if (contents.length) {
  unfold();
  wide.addEventListener("change", unfold);
  // The chapter that one reads is in sight in the contents. Only their column moves: the browser
  // has its own idea of where the page was, after "Back" or a reload.
  const chapter = document.querySelector(".book-contents [aria-current]");
  const column = chapter?.closest("details");
  const depth = chapter && chapter.getBoundingClientRect().bottom - column.getBoundingClientRect().top;
  if (depth > column?.clientHeight) column.scrollTop = depth - column.clientHeight / 2;
}

// Where one is in the chapter.
const parts = new Map(all(".inside a, .tutorial-contents a").map((link) => [named(link.hash), link]));
parts.delete(null);
if (parts.size) {
  const headings = [...parts.keys()];
  let here;
  const follow = () => {
    let last = headings[0];
    for (const heading of headings) if (heading.getBoundingClientRect().top < 140) last = heading;
    const link = parts.get(last);
    if (link === here) return;
    here?.classList.remove("is-here");
    here?.removeAttribute("aria-current");
    link.classList.add("is-here");
    link.setAttribute("aria-current", "true");
    here = link;
  };
  let waiting = false;
  addEventListener(
    "scroll",
    () => {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(() => {
        waiting = false;
        follow();
      });
    },
    { passive: true },
  );
  follow();
}
