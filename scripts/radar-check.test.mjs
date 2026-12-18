import assert from "node:assert/strict";
import { test } from "node:test";
import { allowed, classify } from "./radar-check.mjs";

test("only approved public application hosts", () => {
  assert.ok(allowed("https://citi.wd5.myworkdayjobs.com/job/1"));
  for (const url of [
    "http://stripe.com",
    "https://stripe.com@localhost",
    "https://stripe.com.example.org",
    "https://127.0.0.1",
    "https://stripe.com:444",
  ])
    assert.ok(!allowed(url));
});

test("distinguish application, batch, expired and inconclusive pages", () => {
  const text = "Job description ".repeat(20);
  assert.equal(
    classify(200, text + "2027 internship. Year of Graduation: 2028", true),
    "mismatch",
  );
  assert.equal(
    classify(200, text + "Graduation year 2026 or 2027", true),
    "active",
  );
  assert.equal(classify(200, text + "job has been filled", true), "closed");
  assert.equal(
    classify(200, "The page you are looking for doesn't exist.", false),
    "missing",
  );
  assert.equal(
    classify(200, text + "Apply until the position has been filled.", true),
    "active",
  );
  assert.equal(classify(410, "", false), "closed");
  assert.equal(classify(404, "", false), "missing");
  for (const status of [403, 429, 500])
    assert.equal(classify(status, text, true), "unknown");
  assert.equal(classify(200, text, false), "unknown");
});
