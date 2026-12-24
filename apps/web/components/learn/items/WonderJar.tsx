import { isPlaceholderQuestion, type KcItemsPayload } from "@/lib/kc-items";

export function WonderJar({ items, embedded = false }: { items: KcItemsPayload; embedded?: boolean }) {
  const wonders = (items.wonders ?? []).filter((wonder) => !isPlaceholderQuestion(wonder.text));
  return (
    <section className="il-panel" aria-label="My Wonder Jar">
      {embedded ? null : <h2>My Wonder Jar</h2>}
      {wonders.length ? (
        <ul>
          {wonders.map((wonder) => (
            <li key={wonder.id}>{wonder.text}</li>
          ))}
        </ul>
      ) : (
        <p>No saved questions yet.</p>
      )}
    </section>
  );
}
