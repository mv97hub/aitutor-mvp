"use client";

import { useMemo, useState } from "react";

import { ScrollIcon, TargetIcon } from "@/components/learn/art/KinderIcons";
import { splitPassageIntoParagraphSentences } from "@/lib/learn";
import { playTap } from "@/lib/learn-sound";

export function SplitPassageReader({
  title,
  genre,
  passageText,
  substep,
  evidencePrompt,
  busy,
  onCiteSentence,
}: {
  title: string;
  genre?: string;
  passageText: string;
  substep: string;
  evidencePrompt?: string;
  busy?: boolean;
  onCiteSentence: (verbatimSentence: string) => void;
}) {
  const paragraphs = useMemo(() => splitPassageIntoParagraphSentences(passageText), [passageText]);
  const [selectedQuote, setSelectedQuote] = useState<string | null>(null);
  const tapToCiteActive = substep === "cite_evidence";

  if (!passageText.trim()) return null;

  return (
    <section className="dfa-passage-reader" aria-label={title || "Reading passage"}>
      <header className="dfa-stage-card-head">
        <div className="dfa-passage-title-row">
          <ScrollIcon size={18} />
          <div>
            <span className="eyebrow">{genre || "Close Reading"}</span>
            <strong>{title || "Reading Passage"}</strong>
          </div>
        </div>
        {tapToCiteActive ? (
          <span className="dfa-rung-badge">
            <TargetIcon size={15} />
            <span>Tap a sentence to cite evidence</span>
          </span>
        ) : null}
      </header>

      {tapToCiteActive && evidencePrompt ? <p className="learn-quiet">{evidencePrompt}</p> : null}

      <div className="dfa-passage-body">
        {paragraphs.map((para) => (
          <p key={para.paragraphNumber} className="dfa-passage-para">
            <small className="dfa-para-num">¶{para.paragraphNumber} </small>
            {para.sentences.map((sentence, sIdx) => {
              if (!tapToCiteActive) {
                return <span key={sIdx}>{sentence} </span>;
              }
              const cited = selectedQuote === sentence;
              return (
                <span
                  key={sIdx}
                  role="button"
                  tabIndex={0}
                  className={`dfa-passage-sentence${cited ? " is-cited" : ""}`}
                  onClick={() => {
                    playTap();
                    setSelectedQuote(sentence);
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      playTap();
                      setSelectedQuote(sentence);
                    }
                  }}
                >
                  {sentence}{" "}
                </span>
              );
            })}
          </p>
        ))}
      </div>

      {tapToCiteActive && selectedQuote ? (
        <div className="dfa-cite-confirm">
          <p className="learn-quiet">Selected quote: &ldquo;{selectedQuote}&rdquo;</p>
          <button
            type="button"
            className="learn-btn primary"
            disabled={busy}
            onClick={() => {
              playTap();
              onCiteSentence(selectedQuote);
            }}
          >
            Submit Cited Evidence →
          </button>
        </div>
      ) : null}
    </section>
  );
}
