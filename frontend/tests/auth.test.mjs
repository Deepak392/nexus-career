import assert from "node:assert/strict";
import test from "node:test";
import { authenticatedBlobRequest, authenticatedRequest, clearAuthTokens, getAccessToken } from "../src/services/auth.ts";

test("concurrent JSON and PDF requests share a rotating token refresh", async (t) => {
  const store = new Map([
    ["nexus_access_token", "old-access"],
    ["nexus_refresh_token", "old-refresh"],
  ]);
  const storage = {
    getItem: (key) => store.get(key) ?? null,
    setItem: (key, value) => store.set(key, value),
    removeItem: (key) => store.delete(key),
  };
  t.mock.method(globalThis, "fetch", async (url, { headers }) => {
    if (url.endsWith("/auth/refresh/")) {
      await refreshGate.promise;
      return Response.json({ access: "new-access", refresh: "new-refresh" });
    }
    if (headers.get("Authorization") === "Bearer old-access") return new Response(null, { status: 401 });
    assert.equal(headers.get("Authorization"), "Bearer new-access");
    return url.endsWith("/resume/") ? new Response("PDF") : Response.json({ ok: true });
  });
  Object.defineProperty(globalThis, "sessionStorage", { value: storage, configurable: true });
  Object.defineProperty(globalThis, "window", { value: new EventTarget(), configurable: true });
  const refreshGate = Promise.withResolvers();

  const json = authenticatedRequest("/applications/");
  const pdf = authenticatedBlobRequest("/resume/");
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(globalThis.fetch.mock.calls.filter(({ arguments: [url] }) => url.endsWith("/auth/refresh/")).length, 1);
  refreshGate.resolve();
  assert.deepEqual(await json, { ok: true });
  assert.equal(await (await pdf).text(), "PDF");
  assert.equal(getAccessToken(), "new-access");
  clearAuthTokens();
});
