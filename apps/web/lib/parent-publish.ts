/** Plain sentences for the publish step. No model is called. */

export function publishGap(gap: string): { title: string; sentence: string } {
  const mark = gap.indexOf(": ");
  const title = mark === -1 ? "" : gap.slice(0, mark);
  const rest = mark === -1 ? gap : gap.slice(mark + 2);
  const known: Record<string, string> = {
    "no outline": "This lesson needs an outline.",
    "no truth": "This lesson needs its main idea.",
    "no blocks": "This lesson needs an activity.",
    "placeholder text": "This lesson still has placeholder text.",
    "stock passage": "This lesson still has the stock passage.",
    "The course has no components.": "Add a lesson before publishing.",
  };
  return { title, sentence: known[rest] ?? rest };
}

export function checksPassed(sentences: string[]): number {
  return sentences.filter((sentence) => /: Looks good\.|: Fixed\./.test(sentence)).length;
}
