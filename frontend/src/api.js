import * as demo from "./mockApi";

export const MOCK = import.meta.env.VITE_USE_MOCK === "true";
export const ACTIVE = ["PENDING", "PLANNING", "COMPOSING"];
export const STATUS = {
  PENDING: "Waiting to start", PLANNING: "Planning scenes", COMPLETED: "Scene plan ready",
  APPROVED: "Plan approved", COMPOSING: "Composing video", FAILED: "Failed",
};
const KEY = "motionmind-jobs"; // the backend has no "list jobs" route, so IDs are kept here

const readIds = () => {
  try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch { return []; }
};
const writeIds = (ids) => localStorage.setItem(KEY, JSON.stringify(ids));

async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body.detail;
    const message = typeof d === "string" ? d : Array.isArray(d) ? d.map((e) => e.msg).join(", ") : d?.message;
    throw Object.assign(new Error(message || `Request failed (${res.status})`), { status: res.status });
  }
  return body;
}

const toView = (job) => ({
  ...job,
  id: job.job_id,
  video_url: job.video_path ? `/api/jobs/${job.job_id}/video/content` : null,
});

export async function generateVideo(settings) {
  if (MOCK) return demo.generateVideo(settings);
  const { job } = await request("/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
  writeIds([job.job_id, ...readIds()]);
  return toView(job);
}

export const getVideo = async (id) => (MOCK ? demo.getVideo(id) : toView(await request(`/jobs/${id}`)));

export async function listVideos() {
  if (MOCK) return demo.listVideos();
  const jobs = await Promise.all(
    readIds().map((id) => getVideo(id).catch((e) => {
      if (e.status === 404) return null;
      throw e;
    }))
  );
  return jobs.filter(Boolean);
}

// Removes the job from this browser's list only; the backend has no delete route
export const removeVideo = async (id) =>
  MOCK ? demo.deleteVideo(id) : writeIds(readIds().filter((i) => i !== id));

export async function downloadVideo(video) {
  const a = Object.assign(document.createElement("a"), { href: video.video_url, download: `motionmind-${video.id}.mp4`, target: "_blank" });
  a.click();
}
