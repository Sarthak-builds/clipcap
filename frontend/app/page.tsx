import { UploadForm } from "../src/components/UploadForm";

export default function HomePage() {
  return (
    <main className="page">
      <h1>Caption a video</h1>
      <p className="muted">
        Upload an mp4 or mov. ClipForge transcribes it, then you edit the captions here.
      </p>
      <UploadForm />
    </main>
  );
}
