/* Recognises the system of the reader, so that the button on the page downloads the right file.

   The page holds a button for every system; this script writes the name of the one to show on
   <html data-build="…">, and the styles do the rest. It runs before the page is painted, which is
   why it is a small file of its own. What a browser says at once is not always the whole truth
   (every PC says "x64"): when it accepts to say more, the answer is corrected a moment later.
   Nothing of this leaves the computer.

   Names: windows-x64, windows-arm64, macos (a Mac whose processor the browser does not tell),
   macos-arm64, macos-x64, linux-x64, linux-arm64, android; then ios, chromeos and old (a system
   that BDStyler does not run on). No name at all when nothing is recognised. */
(function (scope) {
  "use strict";

  /** The system, from what the browser says at once. `coarse`: the first pointer is a finger. */
  function guess(browser, coarse) {
    const agent = browser.userAgent || "";
    const platform = (browser.userAgentData && browser.userAgentData.platform) || "";
    const touches = browser.maxTouchPoints || 0;
    // An iPad says that it is a Mac, but no Mac has a touch screen.
    if (/iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && touches > 1)) return "ios";
    const android = /Android(?: (\d+))?/.exec(agent);
    if (android || platform === "Android") {
      return android && android[1] && Number(android[1]) < 8 ? "old" : "android";
    }
    if (/CrOS/.test(agent) || /^Chrom(e|ium) OS$/.test(platform)) return "chromeos";
    const windows = /Windows(?: NT (\d+))?/.exec(agent);
    if (windows || platform === "Windows") {
      if (windows && windows[1] && Number(windows[1]) < 10) return "old";
      if (/ARM64|aarch64/i.test(agent)) return "windows-arm64";
      return /Win64|WOW64|x64/i.test(agent) || platform ? "windows-x64" : "old";
    }
    if (/Macintosh|Mac OS X/.test(agent) || platform === "macOS") return "macos";
    if (/Linux|X11/.test(agent) || platform === "Linux") {
      // On a tablet, Chrome asks for the pages of a computer and hides the name of Android.
      if (coarse && touches > 1) return "android";
      const processor = `${agent} ${browser.platform || ""}`;
      if (/aarch64|arm64|armv8/i.test(processor)) return "linux-arm64";
      return /armv[5-7]|i[3-6]86(?! on x86_64)/i.test(processor) ? "old" : "linux-x64";
    }
    return "";
  }

  /** The same, corrected with the details that Chrome, Edge and Opera give when asked. */
  function refine(build, details) {
    const version = parseInt(details.platformVersion, 10);
    const arm = details.architecture === "arm";
    const narrow = details.bitness === "32";
    if (/^windows|^old$/.test(build) && details.platform === "Windows") {
      // The versions of Windows as Chrome counts them: 0 before Windows 10, 7 for the update of
      // October 2018 (1809), the oldest that BDStyler runs on, 13 and more for Windows 11.
      if (version < 7 || (arm && version < 13)) return "old";
      if (narrow && !arm && !details.wow64) return "old";
      return arm ? "windows-arm64" : "windows-x64";
    }
    if (/^macos/.test(build)) {
      if (version < 13) return "old";
      return details.architecture ? (arm ? "macos-arm64" : "macos-x64") : build;
    }
    if (/^linux/.test(build) && details.architecture) {
      return narrow ? "old" : arm ? "linux-arm64" : "linux-x64";
    }
    // Chrome calls every Android "10" in its name: only the details tell the real one.
    if (build === "android" && version < 8) return "old";
    return build;
  }

  /** The same, corrected with the name of the graphics card, for the other browsers (Firefox). */
  function refineWithGraphics(build, card) {
    if (build === "windows-x64" && /Qualcomm|Adreno/i.test(card)) return "windows-arm64";
    if (build === "macos" && /Apple M\d/.test(card)) return "macos-arm64";
    if (build === "macos" && /Intel|Radeon|AMD|NVIDIA|GeForce/i.test(card)) return "macos-x64";
    return build;
  }

  function graphics(page) {
    try {
      const context = page.createElement("canvas").getContext("webgl");
      if (!context) return "";
      const more = context.getExtension("WEBGL_debug_renderer_info");
      const names = [context.getParameter(context.RENDERER)];
      if (more) names.push(context.getParameter(more.UNMASKED_RENDERER_WEBGL));
      const leave = context.getExtension("WEBGL_lose_context");
      if (leave) leave.loseContext();
      return names.join(" ");
    } catch {
      return "";
    }
  }

  function show(page, build) {
    const root = page.documentElement;
    if (!build || root.dataset.build === build) return;
    root.dataset.build = build;
    root.dataset.system = build.split("-")[0];
    page.dispatchEvent(new scope.Event("build"));
  }

  if (scope.document) {
    const { document: page, navigator: browser } = scope;
    const coarse = scope.matchMedia ? scope.matchMedia("(pointer: coarse)").matches : false;
    const build = guess(browser, coarse);
    show(page, build);
    const data = browser.userAgentData;
    if (data && data.getHighEntropyValues) {
      data
        .getHighEntropyValues(["architecture", "bitness", "platformVersion", "wow64"])
        .then((details) => show(page, refine(build, details)))
        .catch(() => {});
    } else if (build === "windows-x64" || build === "macos") {
      scope.addEventListener("load", () => show(page, refineWithGraphics(build, graphics(page))));
    }
  } else {
    scope.detect = { guess, refine, refineWithGraphics };
  }
})(globalThis);
