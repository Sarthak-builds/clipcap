import Link from "next/link";
import { Brand } from "./Brand";
import { ArrowIcon } from "./Icons";
import { ThemeToggle } from "./ThemeToggle";

export function SiteNav() {
  return (
    <header className="nav">
      <div className="nav__inner">
        <Brand />
        <nav className="nav__links" aria-label="Main">
          <Link href="/#how-it-works">How it works</Link>
          <Link href="/#privacy">Privacy</Link>
        </nav>
        <div className="nav__end">
          <ThemeToggle />
          <Link href="/upload" className="pill pill--primary nav__cta">
            Upload a video
            <ArrowIcon />
          </Link>
        </div>
      </div>
    </header>
  );
}
