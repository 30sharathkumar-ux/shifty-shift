import { chromium } from "playwright";
import assert from "node:assert/strict";
const b = await chromium.launch({
  channel: process.env.CI ? undefined : "msedge",
  headless: true,
});
const paced = process.argv.includes("--rehearse");
const start = Date.now();
async function cue(seconds, topic) {
  if (!paced) return;
  await page.waitForTimeout(Math.max(0, start + seconds * 1000 - Date.now()));
  console.log(Math.round((Date.now() - start) / 1000), topic);
}
const page = await b.newPage({ viewport: { width: 390, height: 844 } });
page.setDefaultTimeout(6000);
const errors = [],
  times = [];
page.on("pageerror", (e) => {
  errors.push(e);
  console.error(e);
});
page.on("requestfinished", (r) => {
  if (r.url().includes("/api/")) times.push(r.timing().responseEnd);
});
const click = async (name) =>
  page.getByRole("button", { name, exact: true }).click();
const tab = async (name) =>
  page.getByRole("tab", { name, exact: true }).click();
const see = async (text) =>
  page.getByText(text, { exact: false }).first().waitFor();
const fill = (label, text) =>
  page.getByLabel(label, { exact: true }).fill(text);
try {
  await page.goto("http://127.0.0.1:8000");
  await click("View demo slides");
  for (let i = 0; i < 5; i++) {
    if (i) await click("Next");
    if (paced) {
      await page.waitForTimeout(300);
      await page.screenshot({ path: "../demo/slide-" + (i + 1) + ".png" });
    }
  }
  await see("What remains to test");
  await click("Close");
  await cue(35, "Ravi's ledger");
  await click("Ravi");
  await see("₹4,100");
  await see("-35.0%");
  await see("₹1,300");
  assert(
    await page.evaluate(() => document.documentElement.scrollWidth <= 390),
  );
  await page.screenshot({ path: "../demo/dashboard.png" });
  await cue(70, "Radar");
  await page.getByText("Income Shock Radar").scrollIntoViewIfNeeded();
  await cue(115, "Projection");
  await click("Test a scenario");
  await click("Run scenario");
  await see("₹1,300 → ₹250");
  await page.getByText("₹1,300 → ₹250").scrollIntoViewIfNeeded();
  await cue(165, "Kannada");
  await tab("Ask AI");
  await click("ಈ ತಿಂಗಳು ಬಾಡಿಗೆ ಕೊಡಬಹುದೇ?");
  await click("Ask");
  await see("ಮುಂದಿನ");
  await cue(205, "ScamShield");
  await click("Try sample");
  await click("Check message");
  await see("Threatens account");
  await cue(240, "Partner simulation");
  await tab("Profile");
  for (const action of [
    "Request demo incentive",
    "Simulate partner approval",
    "Simulate initiation",
    "Check mock result",
  ]) {
    await click(action);
    await click("Confirm");
    if (paced) await page.waitForTimeout(4500);
  }
  await see("Demo simulation · success");
  await cue(270, "Close");
  await cue(285, "End of demo, run remaining regression checks");
  await click("Allow CSV access");
  await click("Confirm");
  await see("Revoke CSV access");
  await tab("Income");
  const chooser = page.waitForEvent("filechooser");
  await click("Choose CSV");
  await (await chooser).setFiles("../demo/shifts.csv");
  await page.waitForFunction(() =>
    document.querySelector("textarea")?.value.includes("DEL-102"),
  );
  await click("Preview import");
  await see("2 new");
  await fill("CSV text", "day,source,amount\n2025-01-02,Rides,50");
  await click("Preview import");
  await see("1 new");
  await click("Confirm import");
  await see("Import complete");
  await click("Preview import");
  await see("1 duplicates");
  await click("Add expense");
  await fill("Amount (₹)", "120");
  await click("Review");
  await click("Confirm");
  await see("₹3,980");
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.screenshot({ path: "../demo/desktop.png" });
  await tab("Profile");
  await click("Delete demo profile");
  await click("Confirm");
  await see("Choose a sample worker");
  await fill("Display name", "Demo");
  await click("Driver");
  await fill("Income sources, separated by commas", "Trips");
  await click("Review profile");
  await click("Confirm");
  await see("Hello, Demo");
  await click("Add income");
  await fill("Base earnings (₹)", "650");
  await click("Review");
  await click("Confirm");
  await see("₹650");
  await tab("Profile");
  await click("Delete demo profile");
  await click("Confirm");
  await see("Choose a sample worker");
  assert.equal(errors.length, 0);
  console.log(
    "PASS · slides, radar, what-if, Kannada, scan, mock payout, consent, CSV, expense, deletion",
    times.length,
    "API requests, mean ms",
    Math.round(times.reduce((a, b) => a + b, 0) / times.length),
  );
} catch (e) {
  console.error((await page.locator("body").innerText()).slice(0, 780));
  throw e;
} finally {
  await b.close();
}
