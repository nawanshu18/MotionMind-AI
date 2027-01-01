const MOCK = import.meta.env.VITE_USE_MOCK === "true";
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

async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

export async function generateVideo(settings) {
  if (!MOCK)
    return request("/videos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    });
  const job = { ...settings, id: crypto.randomUUID(), created_at: Date.now() };
  write([job, ...read()]);
  return advance(job);
}

export async function getVideo(id) {
  if (!MOCK) return request(`/videos/${id}`);
  const job = read().find((j) => j.id === id);
  if (!job) throw new Error("Video not found");
  return advance(job);
}

export async function listVideos() {
  return MOCK ? read().map(advance) : request("/videos");
}

export async function deleteVideo(id) {
  if (!MOCK) return request(`/videos/${id}`, { method: "DELETE" });
  write(read().filter((j) => j.id !== id));
}

export async function downloadVideo(video) {
  try {
    const res = await fetch(video.video_url);
    if (!res.ok) throw new Error();
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: `motionmind-${video.id}.mp4` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch {
    window.open(video.video_url, "_blank"); // fallback if CORS blocks the fetch
  }
}
