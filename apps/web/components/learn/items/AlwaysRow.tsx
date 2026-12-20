const BUTTONS = [
  { label: "Say it another way", intent: "again" },
  { label: "Show an example", intent: "example" },
  { label: "Quiz me", intent: "check" },
  { label: "I wonder…", intent: "wonder" },
  { label: "I'm stuck", intent: "stuck" },
] as const;

export function AlwaysRow({
  disabled,
  onPick,
}: {
  disabled: boolean;
  onPick: (label: string, intent: string) => void;
}) {
  return (
    <div className="il-always">
      {BUTTONS.map((button) => (
        <button key={button.intent} type="button" disabled={disabled} onClick={() => onPick(button.label, button.intent)}>
          {button.label}
        </button>
      ))}
    </div>
  );
}
