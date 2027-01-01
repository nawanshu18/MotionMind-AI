import { useEffect, useState } from "react";
import { listVideos, deleteVideo, downloadVideo } from "../api";

export default function History({ onOpen, onDeleted }) {
  const [videos, setVideos] = useState(null);
  const [error, setError] = useState("");

  const load = () =>
    listVideos().then((v) => { setVideos(v); setError(""); }).catch((e) => setError(e.message));

  useEffect(() => {
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, []);

  async function remove(id) {
    try { await deleteVideo(id); onDeleted(id); load(); } catch (e) { setError(e.message); }
  }

  return (
    <div>
      <h1 className="mb-4 text-2xl font-extrabold">Video history</h1>
      {error && <p role="alert" className="mb-3 text-red-700">{error}</p>}
      {!videos && !error && <p>Loading videos…</p>}
      {videos?.length === 0 && <p>No videos yet. Open Create and describe your first scene.</p>}
      <ul className="divide-y divide-ink/10 rounded-2xl bg-white">
        {videos?.map((v) => (
          <li key={v.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <p className="truncate font-semibold">{v.prompt}</p>
              <p className="text-sm text-ink/60">
                {v.duration}s, {v.aspect_ratio}, {v.style}, {v.language}. Status: {v.status} {v.status === "processing" && `(${v.progress}%)`}
              </p>
            </div>
            <div className="flex shrink-0 gap-4 font-semibold">
              <button onClick={() => onOpen(v)} className="text-brand">View</button>
              {v.status === "completed" && <button onClick={() => downloadVideo(v)} className="text-brand">Download</button>}
              <button onClick={() => remove(v.id)} className="text-red-700">Delete</button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
