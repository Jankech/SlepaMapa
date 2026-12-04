import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.js";

const ORIGIN = "https://slepa-mapa.cz";
const request = (path, init = {}) => new Request("https://worker.test" + path, {
  ...init,
  headers: { Origin: ORIGIN, ...(init.headers || {}) },
});

test("GET /summary is readable without ADMIN_TOKEN", async () => {
  const response = await worker.fetch(request("/summary"), {
    ALLOWED_ORIGINS: ORIGIN,
    SESSIONS: { list: async () => ({ keys: [] }) },
  });
  assert.equal(response.status, 200);
  const data = await response.json();
  assert.equal(data.sessions, 0);
  assert.equal(data.completed, 0);
  assert.equal(data.exercises.length, 0);
});

test("GET /summary accepts the correct admin token", async () => {
  const response = await worker.fetch(request("/summary", {
    headers: { "X-Admin-Token": "correct-secret" },
  }), {
    ALLOWED_ORIGINS: ORIGIN,
    ADMIN_TOKEN: "correct-secret",
    SESSIONS: { list: async () => ({ keys: [] }) },
  });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).sessions, 0);
});

test("public writes are rate limited with an HMAC key", async () => {
  let observedKey = "";
  const response = await worker.fetch(request("/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "192.0.2.1" },
    body: JSON.stringify({ message: "test" }),
  }), {
    ALLOWED_ORIGINS: ORIGIN,
    IP_HASH_SECRET: "test-hmac-secret",
    WRITE_RATE_LIMITER: { limit: async ({ key }) => { observedKey = key; return { success: false }; } },
  });
  assert.equal(response.status, 429);
  assert.match(observedKey, /^[a-f0-9]{64}$/);
});

test("public writes remain available if the optional rate-limit binding is missing", async () => {
  let stored = false;
  const response = await worker.fetch(request("/request", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: "test" }),
  }), {
    ALLOWED_ORIGINS: ORIGIN,
    SESSIONS: { put: async () => { stored = true; } },
  });
  assert.equal(response.status, 201);
  assert.equal(stored, true);
});

test("public writes remain available if the rate-limit HMAC secret is missing", async () => {
  let stored = false, called = false;
  const response = await worker.fetch(request("/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: "test" }),
  }), {
    ALLOWED_ORIGINS: ORIGIN,
    SESSIONS: { put: async () => { stored = true; } },
    WRITE_RATE_LIMITER: { limit: async () => { called = true; return { success: true }; } },
  });
  assert.equal(response.status, 201);
  assert.equal(stored, true);
  assert.equal(called, false);
});

test("POST /delete rejects requests without ADMIN_TOKEN", async () => {
  const response = await worker.fetch(request("/delete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "preview" }),
  }), {
    ALLOWED_ORIGINS: ORIGIN,
    SESSIONS: { list: async () => ({ keys: [] }) },
  });
  assert.equal(response.status, 401);
});

test("public writes reject payloads larger than 64 KB", async () => {
  const response = await worker.fetch(request("/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "x".repeat(65537),
  }), { ALLOWED_ORIGINS: ORIGIN });
  assert.equal(response.status, 413);
});
