const NUMBER_WORDS = ["one", "two", "three", "four"] as const;
const ORDINAL_WORDS = ["first", "second", "third", "fourth"] as const;

export function normalizeSpokenChoice(text: string): string {
  return text
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}\s]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Match heard speech to a visible choice. Numbers, ordinals, then labels. */
export function spokenChoiceIndex(heard: string, labels: string[]): number | null {
  const cleaned = normalizeSpokenChoice(heard);
  if (!cleaned || labels.length === 0) return null;

  const numberAt = NUMBER_WORDS.indexOf(cleaned as (typeof NUMBER_WORDS)[number]);
  if (numberAt >= 0) return numberAt < labels.length ? numberAt : null;

  const ordinalAt = ORDINAL_WORDS.indexOf(cleaned as (typeof ORDINAL_WORDS)[number]);
  if (ordinalAt >= 0) return ordinalAt < labels.length ? ordinalAt : null;

  if (/^[1-4]$/.test(cleaned)) {
    const digitAt = Number(cleaned) - 1;
    return digitAt < labels.length ? digitAt : null;
  }

  for (let index = 0; index < labels.length; index += 1) {
    if (normalizeSpokenChoice(labels[index] ?? "") === cleaned) return index;
  }
  return null;
}
