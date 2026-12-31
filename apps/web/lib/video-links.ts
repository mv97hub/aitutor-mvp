const MAX_VIDEO_LINKS = 12;
const MAX_VIDEO_URL_LENGTH = 2000;

export function videoLinksFrom(raw: unknown): string[] {
  if (!Array.isArray(raw)) return [];
  const links: string[] = [];
  for (const item of raw) {
    const text = typeof item === "string" ? item.trim() : "";
    if (text && !links.includes(text)) links.push(text);
  }
  return links;
}

export function videoLinkProblem(url: string): string | null {
  const text = url.trim();
  if (!text) return null;
  if (text.length > MAX_VIDEO_URL_LENGTH) return "A video link is too long.";
  if (/\s/.test(text)) return "A video link cannot contain spaces.";
  let parsed: URL;
  try {
    parsed = new URL(text);
  } catch {
    return "A video link must start with http:// or https://.";
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return "A video link must start with http:// or https://.";
  }
  if (!parsed.hostname || parsed.username || parsed.password) {
    return "A video link needs a host name.";
  }
  return null;
}

export function cleanVideoLinks(raw: string[]): { links: string[]; problem: string | null } {
  const links: string[] = [];
  for (const item of raw) {
    const text = item.trim();
    if (!text) continue;
    const problem = videoLinkProblem(text);
    if (problem) return { links: [], problem };
    if (!links.includes(text)) links.push(text);
  }
  if (links.length > MAX_VIDEO_LINKS) {
    return { links: [], problem: `A component can keep at most ${MAX_VIDEO_LINKS} video links.` };
  }
  return { links, problem: null };
}

export function videoLinkLabel(url: string): string {
  try {
    const host = new URL(url).hostname.replace(/^www\./, "");
    if (host === "youtu.be" || host === "youtube.com" || host.endsWith(".youtube.com")) return "YouTube";
    return host || url;
  } catch {
    return url;
  }
}
