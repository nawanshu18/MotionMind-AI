import { downloadVideo, MOCK, ACTIVE, STATUS } from "../api";

const FRAME = { "16:9": "aspect-video w-full", "9:16": "aspect-[9/16] h-[28rem]", "1:1": "aspect-square w-full max-w-md" };

export default function Preview({ video, ratio }) {
  const shape = video?.aspect_ratio || ratio;

  return (
    <section aria-label="Job status and preview" className="space-y-4 rounded-2xl bg-ink p-4 text-white">
      {!MOCK && !video?.video_url && (
        <p className="rounded-lg border border-sun p-3 text-sun">
          Video generation is unavailable: no generation provider is connected yet. Scene planning still works.
        </p>
      )}
      {video && (
        <p role="status" className="font-semibold">
          Status: {STATUS[video.status] || video.status}
          {ACTIVE.includes(video.status) && "…"}
        </p>
      )}
      {video?.error && <p role="alert" className="text-red-300">{video.error}</p>}
      {video?.composition?.error && <p role="alert" className="text-red-300">{video.composition.error}</p>}
      <div className="flex min-h-64 items-center justify-center">
        <div className={`flex items-center justify-center overflow-hidden rounded-lg border border-dashed border-white/30 ${FRAME[shape]}`}>
          {video?.video_url ? (
            <video key={video.video_url} src={video.video_url} controls playsInline className="h-full w-full object-contain" />
          ) : (
            <p className="p-4 text-center text-white/70">No video available</p>
          )}
        </div>
      </div>
      {video?.video_url && (
        <button onClick={() => downloadVideo(video)} className="w-full rounded-lg bg-sun py-3 font-semibold text-ink">
          {MOCK ? "Open sample clip" : "Download video"}
        </button>
      )}
      {video?.scenes?.length > 0 && (
        <div>
          <h2 className="mb-2 text-lg font-semibold">{MOCK ? "Sample scene plan" : video.plan?.project_title || "Scene plan"}</h2>
          <ol className="space-y-2">
            {video.scenes.map((s) => (
              <li key={s.scene_id} className="rounded-lg bg-white/10 p-3 text-sm">
                <p className="font-semibold">Scene {s.scene_id}: {s.story_purpose} ({s.duration_sec}s)</p>
                <p>{s.visual_prompt}</p>
                <p className="text-white/70">Camera: {s.camera}</p>
                <p className="text-white/70">Voiceover: {s.voiceover}</p>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
