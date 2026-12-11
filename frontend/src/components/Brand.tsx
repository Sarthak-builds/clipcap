import Link from "next/link";

/** Mark: a rounded frame holding a caption bar and a highlighted word. Drawn for ClipCap. */
export function BrandMark({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="2" y="2" width="20" height="20" rx="6" fill="currentColor" />
      <rect x="6" y="13" width="7" height="3" rx="1.5" fill="var(--surface)" />
      <rect x="14.5" y="13" width="3.5" height="3" rx="1.5" fill="var(--signal)" />
    </svg>
  );
}

export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="ClipCap home">
      <BrandMark />
      <span translate="no">ClipCap</span>
    </Link>
  );
}
