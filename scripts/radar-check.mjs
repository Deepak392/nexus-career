import { chromium } from "playwright-core";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const employers =
  /^(?:[\w-]+\.wd\d+\.myworkdayjobs\.com|[\w-]+\.fa\.us\d+\.oraclecloud\.com|jobs-ta\.pwc\.com|atoz\.amazon|stripe\.com|jobs\.lever\.co|(?:job-)?boards\.greenhouse\.io|jobs\.ashbyhq\.com|jobs\.smartrecruiters\.com)$/;
export function allowed(raw) {
  try {
    const u = new URL(raw);
    return (
      u.protocol === "https:" &&
      !u.username &&
      !u.password &&
      !u.port &&
      employers.test(u.hostname)
    );
  } catch {
    return false;
  }
}

export function classify(code, text, apply) {
  if (code === 410) return "closed";
  if (code === 404) return "missing";
  if (
    code !== 200 ||
    /captcha|verify you are human|access denied|too many requests/i.test(text)
  )
    return "unknown";
  // A rolling listing may describe when applications will close in the future.
  const current = text.replace(
    /\b(?:until|once|when|if)\s+(?:(?:this|the|a)\s+)?(?:role|job|position|vacancy|posting)\s+(?:has been filled|is (?:closed|no longer available))/gi,
    "",
  );
  if (
    /has been filled|no longer accepting applications|(?:posting|job|position|vacancy) (?:is |has )?(?:closed|expired|no longer available)|applications (?:have )?closed/i.test(
      current,
    )
  )
    return "closed";
  if (
    /page you are looking for (?:doesn['’]t|does not) exist|(?:job|page) (?:was )?not found/i.test(
      text,
    )
  )
    return "missing";
  if (!apply || text.length < 200) return "unknown";
  const years = text.match(
    /(?:year of graduation|graduation year|eligible batch(?:es)?)\s*[:–-]?\s*((?:20\d{2})(?:\s*(?:,|and|or|\/|–|-)\s*20\d{2})*)/i,
  )?.[1];
  if (
    years &&
    !years.includes("2027") &&
    !/202[0-6]\s*[-–]\s*202[89]/.test(years)
  )
    return "mismatch";
  return "active";
}

async function probe(browser, url) {
  if (!allowed(url)) return "unknown";
  const context = await browser.newContext({
    serviceWorkers: "block",
    acceptDownloads: false,
  });
  try {
    // Inspect every redirect, including subresources. Never submit an application.
    const page = await context.newPage();
    const session = await context.newCDPSession(page);
    await session.send("Fetch.enable");
    session.on(
      "Fetch.requestPaused",
      ({ requestId, request, resourceType }) => {
        const asset =
          resourceType !== "Document" &&
          /^https:\/\/(?:static\.oracle\.com|wd\d+\.myworkday\.com|[\w.-]+\.myworkdaycdn\.com)\//.test(
            request.url,
          );
        const permit =
          (asset || allowed(request.url)) &&
          !["Image", "Font", "Media"].includes(resourceType);
        const promise = permit
          ? session.send("Fetch.continueRequest", { requestId })
          : session.send("Fetch.failRequest", {
              requestId,
              errorReason: "BlockedByClient",
            });
        promise.catch(() => {});
      },
    );
    await context.routeWebSocket(/.*/, (socket) => socket.close());
    const response = await page.goto(url, {
      waitUntil: "domcontentloaded",
      timeout: 15000,
    });
    const code = response?.status();
    for (let i = 0; i < 10; i++) {
      const text = await page.locator("body").innerText({ timeout: 2000 });
      const apply = await page
        .locator('a,button,[role="button"]')
        .filter({
          hasText: /^\s*apply(?: now| for this (?:job|role|position))?\s*$/i,
        })
        .first()
        .isVisible();
      const result = classify(code, text, apply);
      if (
        result === "active" &&
        new URL(page.url()).pathname.replace(/\/$/, "") !==
          new URL(url).pathname.replace(/\/$/, "")
      )
        return "unknown";
      if (result !== "unknown" || code !== 200) return result;
      await page.waitForTimeout(800);
    }
    return "unknown";
  } catch {
    return "unknown";
  } finally {
    await context.close();
  }
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const targets = JSON.parse(readFileSync(process.argv[2], "utf8"));
  const browser = await chromium.launch({
    channel: "chrome",
    chromiumSandbox: true,
    env: Object.fromEntries(
      Object.entries(process.env).filter(([name]) =>
        /^(path|home|temp|tmp|systemroot|userprofile|localappdata|appdata|windir|programfiles.*)$/i.test(
          name,
        ),
      ),
    ),
  });
  const report = [];
  try {
    for (let i = 0; i < targets.length; i += 3) {
      const results = await Promise.all(
        targets.slice(i, i + 3).map(async ({ id, url, published }) => ({
          published,
          id,
          url,
          state: await probe(browser, url),
        })),
      );
      report.push(...results);
    }
    writeFileSync(process.argv[3], JSON.stringify(report));
    console.log(report.map((r) => r.state).join(" "));
  } finally {
    await browser.close();
  }
}
