// Demo mode only: nothing is planned or generated. Sample data stands in.
const SAMPLE = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4";
const KEY = "motionmind-demo";
const read = () => JSON.parse(localStorage.getItem(KEY) || "[]");
const write = (v) => localStorage.setItem(KEY, JSON.stringify(v));

const advance = (job) => {
  const done = Date.now() - job.created > 5000;
  const scene = { scene_id: 1, duration_sec: job.duration, story_purpose: "Sample scene", visual_prompt: job.prompt, camera: "Sample", voiceover: "Sample voiceover" };
  return { ...job, status: done ? "COMPLETED" : "PLANNING", scenes: done ? [scene] : [], video_url: done ? SAMPLE : null };
};

export function generateVideo(settings) {
  const job = { ...settings, id: crypto.randomUUID(), created: Date.now() };
  write([job, ...read()]);
  return advance(job);
}

export function getVideo(id) {
  const job = read().find((j) => j.id === id);
  if (!job) throw new Error("Job not found");
  return advance(job);
}

export const listVideos = () => read().map(advance);
export const deleteVideo = (id) => write(read().filter((j) => j.id !== id));
