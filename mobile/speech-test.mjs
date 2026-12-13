// Web Speech contract test. No audio or microphone access.
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  channel: process.env.CI ? undefined : "msedge",
  headless: true,
});
const page = await browser.newPage({ viewport: { width: 360, height: 780 } });
page.setDefaultTimeout(5000);
const click = (name) => page.getByRole("button", { name, exact: true }).click();
const tab = (name) => page.getByRole("tab", { name, exact: true }).click();
const wait = (text) => page.getByText(text, { exact: false }).first().waitFor();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
try {
  await page.addInitScript(() => {
    window.SpeechRecognition = class {
      start() {
        const transcript =
          this.lang === "kn-IN"
            ? "ಈ ತಿಂಗಳು ಬಾಡಿಗೆ ಕೊಡಬಹುದೇ?"
            : "Spent 180 on petrol yesterday";
        setTimeout(() => {
          this.onresult({ results: [[{ transcript }]] });
          this.onend();
        }, 20);
      }
    };
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        speak(u) {
          window.spoken = [u.lang, u.text];
        },
      },
    });
    window.SpeechSynthesisUtterance = class {
      constructor(text) {
        this.text = text;
      }
    };
  });
  await page.goto("http://127.0.0.1:8000/");
  await click("Ravi");
  await wait("₹4,100");
  await tab("Ask AI");
  await click("Kannada");
  await click("Speak");
  await wait("Review the transcript");
  await click("Ask");
  await wait("ಮುಂದಿನ");
  await click("Read aloud");
  const [lang, text] = await page.evaluate(() => window.spoken);
  assert.equal(lang, "kn-IN");
  assert.match(text, /1300/);
  await click("English");
  await click("Speak");
  await page.waitForFunction(() =>
    document.querySelector("textarea").value.includes("180"),
  );
  await click("Ask");
  await click("Review draft");
  assert.equal(
    await page.getByLabel("Amount (₹)", { exact: true }).inputValue(),
    "180",
  );
  await click("Review");
  await click("Cancel");
  await tab("Home");
  await wait("₹4,100");
  await tab("Ask AI");
  await page.getByLabel("Your question").fill("earned 900");
  await click("Ask");
  await click("Review draft");
  assert.equal(
    await page.getByLabel("Date · YYYY-MM-DD", { exact: true }).inputValue(),
    "",
  );
  await tab("Profile");
  await click("Delete demo profile");
  await click("Confirm");
  await wait("Choose a sample worker");
  assert.deepEqual(errors, []);
  console.log(
    "PASS · simulated recognition and synthesis, English draft, cancellation and missing date",
  );
} finally {
  await browser.close();
}
