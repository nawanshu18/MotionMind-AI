// Demo mode only: no video is generated. A sample clip stands in.
const SAMPLE = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4";
const KEY = "motionmind-mock";

const read = () => JSON.parse(localStorage.getItem(KEY) || "[]");
const write = (v) => localStorage.setItem(KEY, JSON.stringify(v));

// Mock job progress is worked out from its age (about 10 seconds to finish)
const advance = (job) => {
  const progress = Math.min(100, Math.floor((Date.now() - job.created_at) / 100));
  const done = progress === 100;
  return { ...job, progress, status: done ? "completed" : "processing", video_url: done ? SAMPLE : null };
};

export function generateVideo(settings) {
  const job = { ...settings, id: crypto.randomUUID(), created_at: Date.now() };
  write([job, ...read()]);
  return advance(job);
}

export function getVideo(id) {
  const job = read().find((j) => j.id === id);
  if (!job) throw new Error("Video not found");
  return advance(job);
}

export const listVideos = () => read().map(advance);
export const deleteVideo = (id) => write(read().filter((j) => j.id !== id));
