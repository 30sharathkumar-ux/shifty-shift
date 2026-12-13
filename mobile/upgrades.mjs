import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  channel: process.env.CI ? undefined : "msedge",
  headless: true,
});
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
page.setDefaultTimeout(15000);
const errors = [];
page.on("pageerror", (e) => errors.push(e));
const click = (name) => page.getByRole("button", { name, exact: true }).click();
const tab = (name) => page.getByRole("tab", { name, exact: true }).click();
const see = (text) => page.getByText(text, { exact: false }).first().waitFor();
try {
  await page.goto("http://127.0.0.1:8000");
  await click("Ravi");
  await see("₹5,775");
  await tab("Plan");
  await click("Compare 30 days");
  await see("First day below reserve");
  await tab("Ask AI");
  await click("मेरी कमाई कितनी है?");
  await click("Ask");
  await see("पिछले");
  await tab("Income");
  const chooser = page.waitForEvent("filechooser");
  await click("Choose and scan");
  await (await chooser).setFiles("../demo/receipt.png");
  await see("OCR text confidence");
  await click("Review scan");
  assert.equal(
    await page.getByLabel("Amount (₹)", { exact: true }).inputValue(),
    "180.00",
  );
  await tab("Profile");
  await click("daily");
  await click("Review");
  await click("Confirm");
  await page
    .getByRole("button", { name: "Review", exact: true })
    .waitFor({ state: "hidden" });
  await page.waitForLoadState("networkidle");
  await tab("Home");
  await see("Briefing inbox");
  await tab("Profile");
  await click("Connect sample feed");
  await click("Confirm");
  await click("Review sample import");
  await click("Confirm");
  await see("No new sample shifts");
  await click("Disconnect sample feed");
  await click("Confirm");
  await see("Connect sample feed");
  await click("Create recovery code");
  await click("Confirm");
  const code = await page.getByText(/^[a-zA-Z0-9_-]{43}$/).innerText();
  await click("Sign out");
  await click("Confirm");
  await page.getByLabel("Recovery code", { exact: true }).fill(code);
  await click("Recover session");
  await click("Confirm");
  await see("Hello, Ravi");
  await see("₹4,510");
  await tab("Profile");
  await click("Delete demo profile");
  await click("Confirm");
  await see("Choose a sample worker");
  assert.deepEqual(errors, []);
  console.log(
    "PASS · forecast, timeline, Hindi, OCR, briefings, sign out and recovery",
  );
} catch (e) {
  console.log(
    (await page.locator("body").innerText())
      .slice(0, 600)
      .replace(/[a-zA-Z0-9_-]{43}/g, "[hidden]"),
  );
  throw e;
} finally {
  await browser.close();
}
