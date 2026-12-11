import { SiteNav } from "../../src/components/SiteNav";
import { UploadForm } from "../../src/components/UploadForm";

export const metadata = { title: "Upload a video - ClipCap" };

export default function UploadPage() {
  return (
    <>
      <SiteNav />
      <main id="main" className="page page--upload">
        <h1>Upload a video</h1>
        <p className="muted">
          Choose an mp4 or mov file. ClipCap writes the captions, then you edit them here.
        </p>
        <UploadForm />
      </main>
    </>
  );
}
