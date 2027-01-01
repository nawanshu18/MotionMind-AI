import * as demo from "./mockApi";

export const MOCK = import.meta.env.VITE_USE_MOCK === "true";
async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

// TODO: match these paths and fields to the team's backend contract
export async function generateVideo(settings) {
  if (MOCK) return demo.generateVideo(settings);
  return request("/videos", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
}

export const getVideo = async (id) => (MOCK ? demo.getVideo(id) : request(`/videos/${id}`));
export const listVideos = async () => (MOCK ? demo.listVideos() : request("/videos"));
export const deleteVideo = async (id) =>
  MOCK ? demo.deleteVideo(id) : request(`/videos/${id}`, { method: "DELETE" });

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
