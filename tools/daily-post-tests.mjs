import test from "node:test";
import assert from "node:assert/strict";
import { dailyPost } from "./daily-post.mjs";

test("uses the India date, not the UTC date", () => {
  const post = dailyPost(new Date("2026-12-31T20:00:00Z"));
  assert.equal(post.day, "2027-01-01");
  assert.match(post.message, /आज नवीन वर्ष/);
});

test("counts down to an occasion within seven days, across the year boundary", () => {
  assert.match(dailyPost(new Date("2026-12-25T02:00:00Z")).message, /नवीन वर्ष 7 दिवसांवर/);
});

test("falls back to the weekday message and always carries the link", () => {
  const { message } = dailyPost(new Date("2026-12-24T02:00:00Z"));
  assert.match(message, /बायोडाटा/);
  assert.match(message, /https:\/\/marathi-design-studio-full\.pages\.dev\//);
});
