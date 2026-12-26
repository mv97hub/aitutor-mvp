import { GPT6_LUNA_MODEL } from "./kc-models.ts";

/** Kid chat default. OPENAI_MODEL overrides this. The same OPENAI_API_KEY is used either way. */
export const DEFAULT_OPENAI_MODEL = GPT6_LUNA_MODEL;

/** OPENAI_MODEL overrides the default. The same OPENAI_API_KEY is used either way. */
export function openaiModelName(): string {
  const configured = process.env.OPENAI_MODEL?.trim();
  return configured || DEFAULT_OPENAI_MODEL;
}
