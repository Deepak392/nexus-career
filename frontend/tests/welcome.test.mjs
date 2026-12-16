import assert from "node:assert/strict";
import test from "node:test";
import { dayPart, welcomeName } from "../src/utils/welcome.ts";

test("local greetings change at noon and 5 pm", () => {
  assert.deepEqual([0, 11, 12, 16, 17, 23].map(dayPart),
    ["morning", "morning", "afternoon", "afternoon", "evening", "evening"]);
});

test("greetings omit role suffixes and avoid guessing from IDs", () => {
  assert.equal(welcomeName("rahul_student"), "Rahul");
  assert.equal(welcomeName("deepak392"), "Deepak");
  assert.equal(welcomeName("student2026"), "");
  assert.equal(welcomeName("  ananya.s  "), "Ananya");
  assert.equal(welcomeName("José"), "José");
  for (const value of ["ipc_admin", "sys_admin", "test_76", "23CS041", ""]) {
    assert.equal(welcomeName(value), "");
  }
});
