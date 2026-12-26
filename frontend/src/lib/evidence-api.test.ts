import { expect, it } from "vitest";
import { splitExcerpt } from "./evidence-api";

it("applies server code-point offsets without normalizing emoji, combining marks or whitespace", () => {
  const text = "  🧪\r\nCafe\u0301 文 👨‍🔧  ";
  const points = Array.from(text);
  const start = points.indexOf("C");
  const end = points.lastIndexOf("🔧") + 1;
  const split = splitExcerpt(text, start, end);
  expect(split).toEqual({ before: "  🧪\r\n", match: "Cafe\u0301 文 👨‍🔧", after: "  " });
  expect(splitExcerpt(text, -1, 3)).toBeNull();
  expect(splitExcerpt(text, 2, points.length + 1)).toBeNull();
});
