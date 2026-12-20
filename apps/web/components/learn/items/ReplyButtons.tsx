import { asksForQuestion, intentTag, replySubtitle, wonderOfferOpen, type KcItemsPayload } from "@/lib/kc-items";

export function ReplyButtons({
  buttons,
  goals,
  disabled,
  onPick,
}: {
  buttons: KcItemsPayload["buttons"];
  goals: KcItemsPayload["goals"];
  disabled: boolean;
  onPick: (button: KcItemsPayload["buttons"][number]) => void;
}) {
  if (!buttons.length) return null;
  const wonder = wonderOfferOpen(buttons);
  return (
    <div className="il-next">
      <p className="il-next-label">{wonder ? "Your question, your call" : "What next? Pick one, or just type."}</p>
      <div className="il-replies">
        {buttons.map((button, index) => {
          const tag = intentTag(button.intent);
          const named = replySubtitle(button, goals);
          return (
            <button key={button.id} type="button" disabled={disabled} onClick={() => onPick(button)}>
              <span className="il-reply-num">{index + 1}</span>
              <span className="il-reply-label">{asksForQuestion(button) ? "I have a question" : button.label}</span>
              {named ? <span className="il-reply-outcome">{named}</span> : null}
              {tag ? <span className="il-reply-tag">{tag}</span> : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}
