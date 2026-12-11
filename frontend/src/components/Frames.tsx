import type { ReactNode } from "react";

/*
 * Product frames for the landing page. Plain HTML and CSS drawn from real product states
 * (caption list, video stage, chat diff, script, word editor). No screenshots, no external
 * images. Sample text is illustrative and not a measured result.
 */

const DEVANAGARI_KYA_HAAL = "\u0915\u094d\u092f\u093e \u0939\u093e\u0932 \u0939\u0948";
const DEVANAGARI_KAL_MILTE = "\u0915\u0932 \u092e\u093f\u0932\u0924\u0947 \u0939\u0948\u0902";
const DEVANAGARI_THEEK = "\u0920\u0940\u0915 \u0939\u0948";

function Frame({
  className,
  title,
  children,
}: {
  className?: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className={`frame ${className ?? ""}`}>
      <div className="frame__bar">
        <span className="frame__dot" />
        <span className="frame__dot" />
        <span className="frame__dot" />
        <span className="frame__title">{title}</span>
      </div>
      <div className="frame__body">{children}</div>
    </div>
  );
}

export function FrameCaptions({ className }: { className?: string }) {
  return (
    <Frame className={className} title="Captions">
      <ul className="mock-list">
        <li className="mock-cap">
          <span className="mock-time">00:02.1</span>
          <span className="mock-words">
            <span>Namaste</span> <span>dosto</span>
          </span>
        </li>
        <li className="mock-cap mock-cap--active">
          <span className="mock-time">00:04.0</span>
          <span className="mock-words">
            <span>aaj</span> <span>hum</span> <span className="mock-word--now">achha</span>{" "}
            <span>idea</span> <span>dekhenge</span>
          </span>
        </li>
        <li className="mock-cap">
          <span className="mock-time">00:07.6</span>
          <span className="mock-words">
            <span>yeh</span> <span className="mock-word--low">kaam</span> <span>kaise</span>{" "}
            <span>karta</span> <span>hai</span>
          </span>
          <span className="mock-chip">Low confidence</span>
        </li>
        <li className="mock-cap">
          <span className="mock-time">00:11.3</span>
          <span className="mock-words">
            <span>chalo</span> <span>shuru</span> <span>karte</span> <span>hain</span>
          </span>
        </li>
      </ul>
    </Frame>
  );
}

export function FrameStage({ className }: { className?: string }) {
  return (
    <div className={`frame frame--stage ${className ?? ""}`}>
      <div className="stage-mock">
        <div className="stage-mock__scene" />
        <p className="stage-mock__caption">
          aaj hum <span className="stage-mock__now">achha</span> idea dekhenge
        </p>
        <div className="stage-mock__bar">
          <span className="stage-mock__play" />
          <span className="stage-mock__track">
            <span className="stage-mock__fill" />
          </span>
          <span className="stage-mock__time">00:04</span>
        </div>
      </div>
    </div>
  );
}

export function FrameDiff({ className }: { className?: string }) {
  return (
    <Frame className={className} title="Chat">
      <div className="mock-chat">
        <p className="mock-msg mock-msg--user">Fix the spelling of &quot;accha&quot;.</p>
        <section className="mock-diff" aria-hidden="true">
          <p className="mock-diff__title">Proposed change</p>
          <div className="mock-diff__cols">
            <div>
              <p className="mock-diff__label">Before</p>
              <p className="mock-diff__side mock-diff__side--before">aaj hum accha idea</p>
            </div>
            <div>
              <p className="mock-diff__label">After</p>
              <p className="mock-diff__side mock-diff__side--after">aaj hum achha idea</p>
            </div>
          </div>
          <div className="mock-actions">
            <span className="mock-btn mock-btn--primary">Approve</span>
            <span className="mock-btn">Reject</span>
          </div>
        </section>
      </div>
    </Frame>
  );
}

export function FrameScript({ className }: { className?: string }) {
  return (
    <Frame className={className} title="Script">
      <div className="mock-script">
        <div className="mock-seg">
          <span className="mock-seg__opt mock-seg__opt--on">Roman</span>
          <span className="mock-seg__opt">Devanagari</span>
        </div>
        <p className="mock-script__line">kya haal hai</p>
        <p className="mock-script__line mock-script__line--alt" lang="hi">
          {DEVANAGARI_KYA_HAAL}
        </p>
      </div>
    </Frame>
  );
}

export function FrameScriptWide({ className }: { className?: string }) {
  return (
    <Frame className={className} title="Same line, two scripts">
      <div className="mock-two">
        <div>
          <p className="mock-diff__label">Roman</p>
          <p className="mock-two__line">kal milte hain, theek hai?</p>
        </div>
        <div>
          <p className="mock-diff__label">Devanagari</p>
          <p className="mock-two__line" lang="hi">
            {DEVANAGARI_KAL_MILTE}, {DEVANAGARI_THEEK}?
          </p>
        </div>
      </div>
    </Frame>
  );
}

export function FrameWordEdit({ className }: { className?: string }) {
  return (
    <Frame className={className} title="Edit word">
      <div className="mock-edit">
        <p className="mock-words mock-words--lg">
          <span>aaj</span> <span>hum</span> <span className="mock-word--sel">accha</span>{" "}
          <span>idea</span>
        </p>
        <div className="mock-field-row">
          <span className="mock-field">achha</span>
          <span className="mock-btn mock-btn--primary">Save text</span>
          <span className="mock-btn">Split before</span>
        </div>
        <div className="mock-field-row">
          <span className="mock-field mock-field--mono">Start 4.02</span>
          <span className="mock-field mock-field--mono">End 4.48</span>
          <span className="mock-btn">Save timing</span>
        </div>
        <div className="mock-seg">
          <span className="mock-seg__opt mock-seg__opt--on">Default</span>
          <span className="mock-seg__opt">Alternate</span>
        </div>
      </div>
    </Frame>
  );
}

export function FrameApproval({ className }: { className?: string }) {
  return (
    <Frame className={className} title="Chat">
      <div className="mock-chat">
        <p className="mock-msg mock-msg--user">Make the second line shorter.</p>
        <p className="mock-msg">
          I can drop the filler words in that line. Review the change below.
        </p>
        <section className="mock-diff" aria-hidden="true">
          <p className="mock-diff__title">Proposed change</p>
          <div className="mock-diff__cols">
            <div>
              <p className="mock-diff__label">Before</p>
              <p className="mock-diff__side mock-diff__side--before">yeh na kaam kaise karta hai</p>
            </div>
            <div>
              <p className="mock-diff__label">After</p>
              <p className="mock-diff__side mock-diff__side--after">yeh kaam kaise karta hai</p>
            </div>
          </div>
          <div className="mock-actions">
            <span className="mock-btn mock-btn--primary">Approve</span>
            <span className="mock-btn">Reject</span>
          </div>
        </section>
        <p className="mock-note">Nothing is saved until you approve.</p>
      </div>
    </Frame>
  );
}
