// The button that downloads the right file (website/static/js/detect.js): what the browsers of each
// system say, and the file that they must be offered. Run by `node --test`, and by the tests in
// Python where Node is installed (tests/website/test_scripts.py).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../../website/static/js/detect.js", import.meta.url), "utf8");
vm.runInThisContext(source);
const { guess, refine, refineWithGraphics } = globalThis.detect;

const chrome = (system) =>
  `Mozilla/5.0 (${system}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36`;
const firefox = (system) => `Mozilla/5.0 (${system}; rv:146.0) Gecko/20100101 Firefox/146.0`;
const safari = (system) =>
  `Mozilla/5.0 (${system}) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Safari/605.1.15`;
const WINDOWS = "Windows NT 10.0; Win64; x64";
const MAC = "Macintosh; Intel Mac OS X 10_15_7";

const said = [
  ["Chrome on Windows", { userAgent: chrome(WINDOWS), platform: "Windows" }, "windows-x64"],
  ["Firefox on Windows", { userAgent: firefox(WINDOWS) }, "windows-x64"],
  ["Firefox made for Windows on Arm", { userAgent: firefox("Windows NT 10.0; Win64; ARM64") }, "windows-arm64"],
  ["32-bit Firefox on a 64-bit Windows", { userAgent: firefox("Windows NT 10.0; WOW64") }, "windows-x64"],
  ["Firefox on a 32-bit Windows 10", { userAgent: firefox("Windows NT 10.0") }, "old"],
  ["Firefox on Windows 7", { userAgent: firefox("Windows NT 6.1; Win64; x64") }, "old"],
  ["Safari on a Mac", { userAgent: safari(MAC) }, "macos"],
  ["Chrome on a Mac", { userAgent: chrome(MAC), platform: "macOS" }, "macos"],
  ["Safari on an iPad", { userAgent: safari(MAC), touches: 5 }, "ios"],
  ["Safari on an iPhone", { userAgent: safari("iPhone; CPU iPhone OS 18_7 like Mac OS X"), touches: 5 }, "ios"],
  ["Chrome on Linux", { userAgent: chrome("X11; Linux x86_64"), platform: "Linux" }, "linux-x64"],
  ["Firefox on Ubuntu", { userAgent: firefox("X11; Ubuntu; Linux x86_64") }, "linux-x64"],
  ["Firefox on a Raspberry Pi", { userAgent: firefox("X11; Linux aarch64") }, "linux-arm64"],
  ["Chromium on a Raspberry Pi", { userAgent: chrome("X11; Linux x86_64"), machine: "Linux aarch64" }, "linux-arm64"],
  ["Firefox on a 32-bit Linux", { userAgent: firefox("X11; Linux i686") }, "old"],
  ["32-bit Firefox on a 64-bit Linux", { userAgent: firefox("X11; Linux i686 on x86_64") }, "linux-x64"],
  ["Chrome on a laptop with a touch screen", { userAgent: chrome("X11; Linux x86_64"), touches: 10 }, "linux-x64"],
  ["Chrome on a phone", { userAgent: chrome("Linux; Android 10; K"), platform: "Android", touches: 5, coarse: true }, "android"],
  ["Firefox on Android 7", { userAgent: "Mozilla/5.0 (Android 7.0; Mobile; rv:140.0) Gecko/140.0 Firefox/140.0" }, "old"],
  ["Chrome on a tablet, the pages of a computer", { userAgent: chrome("X11; Linux x86_64"), touches: 10, coarse: true }, "android"],
  ["Chrome on a Chromebook", { userAgent: chrome("X11; CrOS x86_64 14541.0.0") }, "chromeos"],
  ["a program that says nothing of its system", { userAgent: "curl/8.17.0" }, ""],
  ["a browser that says nothing at all", {}, ""],
];

for (const [name, { userAgent, platform, machine, touches, coarse = false }, expected] of said) {
  test(`${name}: ${expected || "nothing"}`, () => {
    const browser = { userAgent, platform: machine, maxTouchPoints: touches };
    if (platform) browser.userAgentData = { platform };
    assert.equal(guess(browser, coarse), expected);
  });
}

const details = [
  ["a PC", "windows-x64", { platform: "Windows", architecture: "x86", bitness: "64", platformVersion: "19.0.0" }, "windows-x64"],
  ["a PC with an Arm processor", "windows-x64", { platform: "Windows", architecture: "arm", bitness: "64", platformVersion: "15.0.0" }, "windows-arm64"],
  ["Windows 10 on Arm", "windows-x64", { platform: "Windows", architecture: "arm", bitness: "64", platformVersion: "10.0.0" }, "old"],
  ["Windows 10 of 2018 (1809)", "windows-x64", { platform: "Windows", architecture: "x86", bitness: "64", platformVersion: "7.0.0" }, "windows-x64"],
  ["Windows 10 of before (1803)", "windows-x64", { platform: "Windows", architecture: "x86", bitness: "64", platformVersion: "6.0.0" }, "old"],
  ["Windows 8.1", "windows-x64", { platform: "Windows", architecture: "x86", bitness: "64", platformVersion: "0.3" }, "old"],
  ["a 32-bit Windows 10", "windows-x64", { platform: "Windows", architecture: "x86", bitness: "32", platformVersion: "10.0.0" }, "old"],
  ["32-bit Chrome on a 64-bit Windows", "windows-x64", { platform: "Windows", architecture: "x86", bitness: "32", wow64: true, platformVersion: "10.0.0" }, "windows-x64"],
  ["an Apple chip", "macos", { platform: "macOS", architecture: "arm", bitness: "64", platformVersion: "26.1.0" }, "macos-arm64"],
  ["a Mac with an Intel processor", "macos", { platform: "macOS", architecture: "x86", bitness: "64", platformVersion: "13.7.1" }, "macos-x64"],
  ["macOS 12", "macos", { platform: "macOS", architecture: "arm", bitness: "64", platformVersion: "12.7.6" }, "old"],
  ["a Mac that does not tell its processor", "macos", { platform: "macOS", architecture: "", platformVersion: "15.0.0" }, "macos"],
  ["Linux on Arm", "linux-x64", { platform: "Linux", architecture: "arm", bitness: "64" }, "linux-arm64"],
  ["Linux on a PC", "linux-x64", { platform: "Linux", architecture: "x86", bitness: "64" }, "linux-x64"],
  ["a phone", "android", { platform: "Android", architecture: "", platformVersion: "16.0.0" }, "android"],
  ["Android 8", "android", { platform: "Android", architecture: "", platformVersion: "8.0.0" }, "android"],
  ["Android 7", "android", { platform: "Android", architecture: "", platformVersion: "7.1.2" }, "old"],
  ["a tablet that asks for the pages of a computer", "android", { platform: "Linux", architecture: "", platformVersion: "" }, "android"],
  ["nothing more", "windows-x64", {}, "windows-x64"],
];

for (const [name, build, more, expected] of details) {
  test(`${build}, then the details of ${name}: ${expected}`, () => {
    assert.equal(refine(build, more), expected);
  });
}

test("the graphics card tells the processor to the browsers that do not", () => {
  const cards = [
    ["windows-x64", "ANGLE (Qualcomm, Adreno (TM) X1-85, D3D11)", "windows-arm64"],
    ["windows-x64", "ANGLE (NVIDIA, NVIDIA GeForce RTX 4070, D3D11)", "windows-x64"],
    ["macos", "Apple M1, or similar", "macos-arm64"],
    ["macos", "Intel(R) Iris(TM) Plus Graphics", "macos-x64"],
    ["macos", "Apple GPU", "macos"], // Safari says no more: both files are offered
    ["macos", "", "macos"],
  ];
  for (const [build, card, expected] of cards) assert.equal(refineWithGraphics(build, card), expected, card);
});
