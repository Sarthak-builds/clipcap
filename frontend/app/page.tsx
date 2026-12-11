import Link from "next/link";
import { Brand } from "../src/components/Brand";
import {
  FrameApproval,
  FrameCaptions,
  FrameDiff,
  FrameScript,
  FrameScriptWide,
  FrameStage,
  FrameWordEdit,
} from "../src/components/Frames";
import { ArrowIcon } from "../src/components/Icons";
import { SiteNav } from "../src/components/SiteNav";

const REPO_URL = "https://github.com/Sarthak-builds/clipcap";

export default function LandingPage() {
  return (
    <div className="landing">
      <SiteNav />
      <main id="main">
        <section className="hero" aria-labelledby="hero-title">
          <div className="hero__copy">
            <h1
              id="hero-title"
              className="display reveal"
              style={{ "--i": 0 } as React.CSSProperties}
            >
              <span>Captions that</span> <span>understand Hinglish.</span>
            </h1>
            <p className="hero__sub reveal" style={{ "--i": 1 } as React.CSSProperties}>
              Upload a video. ClipCap writes the captions in Roman or Devanagari script, you edit
              them, and an agent proposes changes that you approve.
            </p>
            <div className="hero__cta reveal" style={{ "--i": 2 } as React.CSSProperties}>
              <Link href="/upload" className="pill pill--primary pill--lg">
                Upload a video
                <ArrowIcon />
              </Link>
              <a href="#how-it-works" className="pill pill--outline pill--lg">
                See how it works
              </a>
            </div>
          </div>

          <div
            className="showcase reveal"
            style={{ "--i": 3 } as React.CSSProperties}
            role="img"
            aria-label="The ClipCap editor: a caption list, a video with a burned-in caption, a chat proposal with Approve and Reject, and a Roman and Devanagari script switch."
          >
            <FrameCaptions className="showcase__a" />
            <FrameStage className="showcase__b" />
            <FrameDiff className="showcase__c" />
            <FrameScript className="showcase__d" />
            <p className="sticker" aria-hidden="true">
              Edit without re-running speech recognition
            </p>
          </div>
        </section>

        <section id="how-it-works" className="features" aria-labelledby="how-title">
          <h2 id="how-title" className="sr-only">
            How it works
          </h2>

          <article className="feature">
            <div className="feature__copy">
              <h3 className="section-title">Hinglish in Roman or Devanagari</h3>
              <p>
                Hindi and English mix in one sentence. ClipCap keeps both, and you pick the script
                the captions use. The words stay the same when you switch.
              </p>
            </div>
            <FrameScriptWide className="feature__frame" />
          </article>

          <article className="feature feature--flip">
            <div className="feature__copy">
              <h3 className="section-title">Edit text, timing and style</h3>
              <p>
                Click a word to fix its spelling, move its start and end, or split the line. Words
                the model was unsure about are marked. Pick one of two caption styles. The preview
                uses the same style data as the export.
              </p>
            </div>
            <FrameWordEdit className="feature__frame" />
          </article>

          <article className="feature">
            <div className="feature__copy">
              <h3 className="section-title">Chat edits you approve</h3>
              <p>
                Ask for a change in plain words. The agent shows a before and after for each line it
                would touch. Only Approve saves it, and you can undo.
              </p>
            </div>
            <FrameApproval className="feature__frame" />
          </article>
        </section>

        <section id="privacy" className="privacy" aria-labelledby="privacy-title">
          <h2 id="privacy-title" className="section-title">
            Speech recognition runs on your machine. Cloud transcription is opt-in, per video.
          </h2>
          <p>
            Hosted transcription is off by default. When you turn it on for a video, the upload page
            tells you that the audio leaves your machine.
          </p>
        </section>

        <section className="closing" aria-labelledby="closing-title">
          <h2 id="closing-title" className="section-title">
            Caption your first video.
          </h2>
          <Link href="/upload" className="pill pill--primary pill--lg">
            Upload a video
            <ArrowIcon />
          </Link>
        </section>
      </main>

      <footer className="footer">
        <div className="footer__inner">
          <Brand />
          <nav aria-label="Footer">
            <a href={REPO_URL} rel="noreferrer">
              GitHub
            </a>
            <Link href="/#privacy">Privacy</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
