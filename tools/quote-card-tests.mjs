import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const source = await readFile(new URL("../js/core/studio-content.mjs", import.meta.url), "utf8");
const app = await readFile(new URL("../js/app.mjs", import.meta.url), "utf8");

test("square quote card keeps the signature below the panel", () => {
  const top = 330, height = Number(source.match(/story \? 650 : (\d+),/)[1]);
  const label = 1080 - Number(source.match(/h - \(story \? 380 : (\d+)\)/)[1]);
  assert.ok(label > top + height, `signature at ${label} overlaps panel ending at ${top + height}`);
});

test("changing theme recolours existing text layers", () => {
  const body = app.slice(app.indexOf("function selectTheme("), app.indexOf("function selectFormat("));
  assert.match(body, /forceStyle: \{ fill: previousColor \}/);
});
