// Headless-Chrome screenshot of the running Resolvr app, driven through a live
// resolution so the captured frame shows a real Ollama-drafted reply.
// Usage: URL=http://localhost:5173 OUT=../docs/screenshot.png node screenshot.mjs
import puppeteer from "puppeteer-core";

const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PAGE_URL = process.env.URL || "http://localhost:5173";
const OUT = process.env.OUT || new URL("../docs/screenshot.png", import.meta.url).pathname;

const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  args: ["--no-sandbox", "--force-color-profile=srgb", "--hide-scrollbars"],
  defaultViewport: { width: 1440, height: 980, deviceScaleFactor: 2 },
});

try {
  const page = await browser.newPage();
  await page.goto(PAGE_URL, { waitUntil: "networkidle2", timeout: 30000 });
  await page.waitForSelector("h1", { timeout: 15000 });
  await page.waitForFunction(() => document.querySelectorAll("section ul li").length >= 5, { timeout: 15000 });

  // Trigger a live resolution (default preset = password reset).
  await page.evaluate(() => {
    const b = [...document.querySelectorAll("button")].find((x) => /resolve ticket/i.test(x.textContent));
    if (b) b.click();
  });

  await page.waitForFunction(
    () => {
      const reply = document.querySelector("p.whitespace-pre-wrap");
      const badge = [...document.querySelectorAll("span")].some((s) => /ollama:|api:|rule:/.test(s.textContent || ""));
      return reply && reply.textContent.length > 40 && badge;
    },
    { timeout: 30000 },
  );

  await new Promise((r) => setTimeout(r, 700));
  await page.screenshot({ path: OUT });
  console.log("saved", OUT);
} finally {
  await browser.close();
}
