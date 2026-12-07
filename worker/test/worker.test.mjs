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

test("GET /summary includes average session duration and per-day exercise stats", async () => {
  const record = {
    session_id: "00000000-0000-4000-8000-000000000001",
    exercise_id: "europe-capitals",
    exercise_title: "Slepá mapa Evropy – hlavní města",
    started_at: new Date().toISOString(),
    status: "completed",
    attempts: 12,
    errors: 2,
    duration_seconds: 180,
    ip_hash: "visitor-hash",
    ip_hash_month: new Date().toISOString().slice(0,7),
  };
  const response = await worker.fetch(request("/summary"), {
    ALLOWED_ORIGINS: ORIGIN,
    SESSIONS: {
      list: async ({ prefix }) => prefix === "session:" ? ({ keys: [{ name: "session:" + record.session_id }] }) : ({ keys: [] }),
      get: async (keys) => new Map(keys.map(key => [key, key === "session:" + record.session_id ? record : null]).filter(([, value]) => value)),
    },
  });
  assert.equal(response.status, 200);
  const data = await response.json();
  assert.equal(data.average_duration_seconds, 180);
  const today = data.daily.at(-1);
  assert.equal(today.exercises[0].exercise_id, "europe-capitals");
  assert.equal(today.exercises[0].sessions, 1);
  assert.equal(today.exercises[0].attempts, 12);
});

test("GET /admin/leaderboards requires the admin token", async () => {
  const response = await worker.fetch(request("/admin/leaderboards"), {
    ALLOWED_ORIGINS: ORIGIN,
    ADMIN_TOKEN: "correct-secret",
    SESSIONS: { list: async () => ({ keys: [] }) },
  });
  assert.equal(response.status, 401);
});

test("GET /admin/leaderboards groups stored TOP 10 results by exercise and mode", async () => {
  const records = {
    "leaderboard:europe%3Acapitals:find:__top10": [
      { exercise_id: "europe:capitals", exercise_title: "Hlavní města Evropy", mode: "find", created_at: "2026-12-06T10:00:00.000Z" },
      { exercise_id: "europe:capitals", exercise_title: "Hlavní města Evropy", mode: "find", created_at: "2026-12-06T11:00:00.000Z" },
    ],
    "leaderboard:europe%3Acapitals:identify:__top10": [
      { exercise_id: "europe:capitals", exercise_title: "Hlavní města Evropy", mode: "identify", created_at: "2026-12-07T08:00:00.000Z" },
    ],
  };
  const response = await worker.fetch(request("/admin/leaderboards", {
    headers: { "X-Admin-Token": "correct-secret" },
  }), {
    ALLOWED_ORIGINS: ORIGIN,
    ADMIN_TOKEN: "correct-secret",
    SESSIONS: {
      list: async () => ({ keys: Object.keys(records).map(name => ({ name })) }),
      get: async keys => new Map(keys.map(key => [key, records[key]]).filter(([, value]) => value)),
    },
  });
  assert.equal(response.status, 200);
  const data = await response.json();
  assert.equal(data.groups.length, 2);
  assert.deepEqual(data.groups.map(group => group.mode), ["identify", "find"]);
  assert.equal(data.groups[0].exercise_id, "europe:capitals");
  assert.equal(data.groups[0].count, 1);
  assert.equal(data.groups[1].count, 2);
  assert.equal(data.groups[1].latest_at, "2026-12-06T11:00:00.000Z");
});
