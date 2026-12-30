// Optional project browser check. Use the repository's own pages from both revisions.
const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const assert = require("node:assert/strict");

async function check() {
  const browser = await chromium.launch({ executablePath: process.env.BROWSER_EXECUTABLE });
  try {
    fs.mkdirSync("evidence", { recursive: true });
    for (const ref of ["main", "HEAD"]) {
      const page = await browser.newPage({ viewport: { width: 390, height: 520 }, locale: "en-US" });
      const source = execFileSync("git", ["show", ref + ":index.html"], { encoding: "utf8" });
      await page.setContent(source);
      const row = page.locator("article").nth(1);
      const button = row.getByRole("button");
      const title = await row.locator(".title").evaluate(async el => {
        await document.fonts.ready;
        const range = document.createRange();
        range.selectNodeContents(el.firstChild);
        return {
          width: range.getBoundingClientRect().width,
          clipped: el.scrollWidth > el.clientWidth,
        };
      });
      assert.ok(title.width > 0, "No visible title text. Check browser fonts.");
      const before = ref === "main";
      assert.equal(title.clipped, !before, "Check title overflow and font metrics.");
      const image = "evidence/" + (before ? "before" : "after") + ".png";
      await page.screenshot({ path: image });
      // A clipped element still has a bounding box. Check where a tap would land.
      const reachable = await button.evaluate(el => {
        const b = el.getBoundingClientRect();
        return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) === el;
      });
      console.log(ref, execFileSync("git", ["rev-parse", ref], { encoding: "utf8" }).trim(),
                  image, "Save reachable:", reachable);
      assert.equal(reachable, !before);
      if (reachable) {
        await button.click();
        assert.equal(await button.getAttribute("aria-pressed"), "true");
        assert.equal(await button.innerText(), "Saved");
        console.log("Click changed Save to Saved. No server involved.");
      }
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
check().catch(error => { console.error(error); process.exitCode = 1; });
