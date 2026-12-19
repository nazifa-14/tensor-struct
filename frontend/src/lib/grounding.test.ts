import { test } from "node:test";
import assert from "node:assert/strict";
import { ungrounded } from "./grounding.ts";

test("flags numbers the facts do not contain", () => {
  const facts = "P015 lowers the result from 3,924 to 3,076.2 K·h at a likely cost of 63,100 BDT.";
  assert.deepEqual(ungrounded("It drops to 3076.2 K·h for 63,100 BDT.", facts), []);
  assert.deepEqual(ungrounded("It will cut your bills by 73%.", facts), [73]);
  assert.deepEqual(ungrounded("Gate G1 and P10 to P90 bands", facts), []);
});
