import type { KcItemsPayload } from "@/lib/kc-items";

export function ReplyButtons({
  buttons,
  disabled,
  onPick,
}: {
  buttons: KcItemsPayload["buttons"];
  disabled: boolean;
  onPick: (button: KcItemsPayload["buttons"][number]) => void;
}) {
  if (!buttons.length) return null;
  return (
    <div className="il-replies">
      {buttons.map((button) => (
        <button key={button.id} type="button" disabled={disabled} onClick={() => onPick(button)}>
          {button.label}
        </button>
      ))}
    </div>
  );
}
