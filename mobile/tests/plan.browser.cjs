// Run against the disposable local Expo export and synthetic API in the Phase 05.1 report.
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

async function verifyPlan() {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 460, height: 980 } });
    page.setDefaultTimeout(60000);
    const errors = [];
    const statuses = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("response", response => {
      if (response.url().startsWith("http://127.0.0.1:18551/")) statuses.push(response.status());
    });
    const click = label => page.getByText(label, { exact: typeof label === "string" }).last().click();
    const visible = label => page.getByText(label, { exact: typeof label === "string" }).first().waitFor();
    const calculation = () => page.waitForResponse(response =>
      response.url().endsWith("/safe-to-spend") && response.request().method() === "POST"
    );
    const first = calculation();
    await page.goto("http://127.0.0.1:18552");
    await click(/Get Started/);
    await visible(/Ravi/);
    const initial = await (await first).json();
    console.log("Startup", statuses.length, initial.available_funds, initial.expected_income, initial.period_days);
    assert.equal(initial.expected_income, "0.00");
    await click("Plan");
    await visible(`Cash ₹${initial.available_funds} · Earn ₹0.00 (${initial.period_days}d)`);
    const amountText = value => Number(value).toLocaleString("en-IN", { minimumFractionDigits: 2 });
    await visible("₹ " + amountText(initial.estimated_safe_to_spend));
    await click(/Customize/);
    await click("Cash ₹4,500");
    await click("Earn ₹3,000");
    await click("7 Days");
    await visible("Cash ₹4500.00 · Earn ₹3000.00 (7d)");
    assert.equal(await page.getByText(/Reserve ₹/).count(), 0);

    async function recalculate(cash, income, days, total) {
      const pending = calculation();
      await click("Recalculate Safe-to-Spend");
      const response = await pending;
      assert.deepEqual(response.request().postDataJSON(), {
        available_funds: cash, expected_income: income, period_days: days,
        available_funds_provenance: "manual", expected_income_provenance: "estimated", currency: "INR",
      });
      const data = await response.json();
      const amount = data.is_shortfall ? data.estimated_shortfall : data.estimated_safe_to_spend;
      console.log("Plan", cash, income, days, amount, data.is_shortfall);
      assert.equal(amount, total);
      await visible((data.is_shortfall ? "-₹ " : "₹ ") + amountText(total));
      await visible(/Cash ₹.*\+ Earn ₹.*Reserve ₹/);
    }

    await recalculate("4500.00", "3000.00", 7, "1300.00");
    await click("Home");
    await click("Plan");
    await visible("Cash ₹4500.00 · Earn ₹3000.00 (7d)");
    await click("What if...?");
    await click("Income drops 35%");
    await visible(/Net change/);
    await click("30d Twin");
    await click("Simulate 30-Day Digital Twin");
    await visible(/DAY 30 EXPECTED/);
    await click(/^Expenses \(/);
    await visible(/Scheduled Bills/);
    await click("This Week");
    await click(/Customize/);
    await click("Cash ₹2,000");
    await click("Earn ₹0");
    await click("14 Days");
    await recalculate("2000.00", "0.00", 14, "4200.00");
    await visible("Estimated Shortfall (14d)");
    await click(/^Expenses \(/);
    const paid = calculation();
    await click("Mark Paid");
    const reduced = await (await paid).json();
    assert.ok(Number(reduced.known_essential_expenses) < Number(initial.known_essential_expenses));
    await visible("₹ " + amountText(reduced.estimated_safe_to_spend));
    await click(/^Expenses \(/);
    const undo = calculation();
    await click("Undo Paid");
    const restored = await (await undo).json();
    assert.equal(restored.estimated_safe_to_spend, initial.estimated_safe_to_spend);
    await visible("₹ " + amountText(restored.estimated_safe_to_spend));
    await click("Income");
    await click("Inbox");
    await visible(/Connect demo source/);
    assert.deepEqual(errors, []);
    assert.ok(statuses.length >= 16 && statuses.every(status => status >= 200 && status < 300));
    console.log("Passed", statuses.length, "successful API responses");
  } finally {
    await browser.close();
  }
}

verifyPlan().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
