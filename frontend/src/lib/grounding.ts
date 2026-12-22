const NUMBER = /(?<![A-Za-z\d.])-?\d[\d,]*(?:\.\d+)?(?![A-Za-z\d])/g;
const numbers = (text: string) => [...text.matchAll(NUMBER)].map((m) => Math.round(Number(m[0].replace(/,/g, "")) * 10) / 10);

/** Numbers in `text` that `facts` does not contain (same rule and tolerance as backend/engine/assistant.validate). */
export function ungrounded(text: string, facts: string) {
  const allowed = numbers(facts);
  return numbers(text).filter((n) => !allowed.some((a) => Math.abs(n - a) <= Math.max(0.051, Math.abs(a) * 0.005)));
}
