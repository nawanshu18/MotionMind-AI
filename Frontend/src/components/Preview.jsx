import { downloadVideo, MOCK } from "../api";

const FRAME = { "16:9": "aspect-video w-full", "9:16": "aspect-[9/16] h-[28rem]", "1:1": "aspect-square w-full max-w-md" };

export default function Preview({ video, ratio, busy }) {
  const shape = video?.aspect_ratio || ratio;
  const done = video?.status === "completed";
  const progress = video?.progress ?? 0;

  return (
    <section aria-label="Video preview" className="rounded-2xl bg-ink p-4 text-white">
      <div className="flex min-h-72 items-center justify-center">
        <div className={`flex items-center justify-center overflow-hidden rounded-lg border border-dashed border-white/30 ${FRAME[shape]}`}>
          {done ? (
            <video key={video.id} src={video.video_url} controls playsInline className="h-full w-full object-contain" />
          ) : (
            <p className="p-4 text-center text-white/70" aria-live="polite">
              {video?.status === "failed" ? video.error || "Generation failed. Try again."
                : busy ? "Creating your video…" : `Your ${shape} video will appear here`}
            </p>
          )}
        </div>
      </div>
      {MOCK && done && <p className="mt-3 text-center font-semibold text-sun">Sample clip (demo mode)</p>}
      {busy && video && (
        <div className="mt-4">
          <div className="mb-1 flex justify-between text-sm">
            <span>{video.status === "queued" ? "Waiting in queue" : "Generating"}</span><span>{progress}%</span>
          </div>
          <div role="progressbar" aria-valuenow={progress} aria-valuemin="0" aria-valuemax="100" className="h-2 rounded-full bg-white/15">
            <div className="h-2 rounded-full bg-sun transition-all" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}
      {done && (
        <button onClick={() => downloadVideo(video)} className="mt-4 w-full rounded-lg bg-sun py-3 font-semibold text-ink">
          {MOCK ? "Download sample clip" : "Download video"}
        </button>
      )}
    </section>
  );
}
