export type FileCheck = { ok: true } | { ok: false; error: string };

const EXTENSIONS = [".mp4", ".mov"];
const MIME = ["video/mp4", "video/quicktime"];

/** Client-side filter for convenience only. The server checks type and size again. */
export function checkVideoFile(file: { name: string; type: string }): FileCheck {
  const name = file.name.toLowerCase();
  if (EXTENSIONS.some((ext) => name.endsWith(ext)) || MIME.includes(file.type)) {
    return { ok: true };
  }
  return { ok: false, error: "ClipCap reads mp4 or mov files. Pick a file of one of these types." };
}
