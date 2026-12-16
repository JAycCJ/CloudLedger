import { test, expect } from "@playwright/test";
test.use({
  channel: process.env.CI ? undefined : "chrome",
  baseURL: process.env.BASE_URL || "http://127.0.0.1:8765",
});
test("reconcile, filter, export, persist, failure and lab", async ({
  page,
}) => {
  await page.goto("/");
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.getByText("Explore demo").waitFor();
  await page.screenshot({ path: "test-results/login.png" });
  await click("Explore demo");
  await click("Run sample");
  await expect(page.getByText("80%")).toBeVisible();
  await page.screenshot({ path: "test-results/report.png", fullPage: true });
  await click("Exceptions");
  await expect(page.getByText("1–10 of 24")).toBeVisible();
  await click("INV-4011");
  await expect(page.getByRole("dialog").getByText("TX-11")).toHaveCount(2);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await click("Next");
  await expect(page.getByText("11–20 of 24")).toBeVisible();
  await page.getByPlaceholder("Search records").fill("notfound");
  await expect(page.getByText("No records found")).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByText("Export CSV").click();
  const stream = await (await download).createReadStream();
  let result = "";
  for await (const data of stream) result += data;
  expect(result.trim().split("\n")).toHaveLength(121);
  await page.reload();
  await expect(page.getByText("80%")).toBeVisible();
  await page.setViewportSize({ width: 375, height: 800 });
  await page.screenshot({ path: "test-results/mobile.png", fullPage: false });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );
  await page.locator("input[type=file]").setInputFiles({
    name: "wrong.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("wrong"),
  });
  await expect(page.getByText(/Incorrect header/)).toBeVisible();
  await page
    .locator("input[type=file]")
    .setInputFiles("../examples/ledger.csv");
  await expect(page.getByText("80%")).toBeVisible();
  await click("History");
  await expect(page.locator(".history")).toHaveCount(3);
  await click("Scaling lab");
  await expect(page.getByText("190.8", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 960 });
  await page.screenshot({ path: "test-results/aws.png" });
  await page.locator("select").selectOption("reversed");
  await expect(page.getByText("620.97s")).toBeVisible();
  await click("Sign out");
  await expect(page.getByText("Explore demo")).toBeVisible();
});

test("offline study and timing sensitivity", async ({ page }) => {
  await page.goto("/story.html");
  await expect(page.getByText("TX-11")).toHaveCount(2);
  await page.getByRole("button", { name: "Short paid" }).click();
  await expect(page.getByText("-36.00")).toBeVisible();
  await page.getByRole("button", { name: "Unpaid" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "Matched" }).click();
  await expect(page.locator("#verdict")).toContainText("2 of 3");
  await page.locator("#delay").press("End");
  await expect(page.locator("#verdict")).toContainText("0 of 3");
  await page.locator("#delay").press("Home");
  await expect(page.locator("#verdict")).toContainText("3 of 3");
  await page.setViewportSize({ width: 375, height: 800 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );
});
