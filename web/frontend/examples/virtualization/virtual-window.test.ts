// node --test   (Node >= 23.6 запускает .ts без сборки)
import assert from "node:assert/strict";
import { test } from "node:test";
import { buildOffsets, computeWindow, findIndexAt } from "./virtual-window.ts";

test("50k строк -> в DOM только ~25", () => {
  const w = computeWindow({ count: 50_000, rowHeight: 40, viewportHeight: 600, scrollTop: 4_800 });
  assert.equal(w.totalHeight, 2_000_000);
  assert.deepEqual([w.start, w.end], [115, 139]); // видимые 120..134 + overscan 5
  assert.equal(w.end - w.start + 1, 25);
  assert.equal(w.offsetY, 115 * 40);
});

test("края списка", () => {
  assert.deepEqual(
    computeWindow({ count: 100, rowHeight: 40, viewportHeight: 600, scrollTop: 0 }).start,
    0,
  );
  assert.equal(
    computeWindow({ count: 100, rowHeight: 40, viewportHeight: 600, scrollTop: 3_400 }).end,
    99,
  );
  assert.equal(computeWindow({ count: 0, rowHeight: 40, viewportHeight: 600, scrollTop: 0 }).end, -1);
});

test("динамическая высота: бинарный поиск", () => {
  const offsets = buildOffsets([10, 50, 20, 100]); // [0, 10, 60, 80, 180]
  assert.equal(findIndexAt(offsets, 0), 0);
  assert.equal(findIndexAt(offsets, 59), 1);
  assert.equal(findIndexAt(offsets, 60), 2);
  assert.equal(findIndexAt(offsets, 179), 3);
});
