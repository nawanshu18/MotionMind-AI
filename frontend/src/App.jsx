import { useEffect, useState } from "react";
import Create from "./pages/Create";
import History from "./pages/History";
import { generateVideo, getVideo, MOCK } from "./api";

export default function App() {
  const [page, setPage] = useState("create");
  const [form, setForm] = useState({ prompt: "", duration: 5, aspect_ratio: "16:9", style: "Cinematic", language: "English" });
  const [video, setVideo] = useState(null);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const busy = sending || video?.status === "queued" || video?.status === "processing";

  // Poll the job until it completes or fails. Lives here so it survives page switches.
  useEffect(() => {
    if (!video || !["queued", "processing"].includes(video.status)) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const next = await getVideo(video.id);
        if (active) { setVideo(next); setError(""); }
      } catch (e) {
        if (active) { setError(`${e.message}. Retrying…`); setVideo({ ...video }); }
      }
    }, 1000);
    return () => { active = false; clearTimeout(timer); };
  }, [video]);

  async function generate() {
    setError("");
    setSending(true);
    try {
      setVideo(await generateVideo({ ...form, prompt: form.prompt.trim() }));
    } catch (e) {
      setError(e.message);
    } finally {
      setSending(false);
    }
  }

  const open = (v) => { setVideo(v); setError(""); setPage("create"); };

  return (
    <div className="min-h-screen">
      <header className="bg-ink text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4">
          <span className="text-2xl font-extrabold">MotionMind AI</span>
          <nav className="flex gap-1">
            {[["create", "Create"], ["history", "History"]].map(([key, label]) => (
              <button key={key} onClick={() => setPage(key)} aria-current={page === key ? "page" : undefined}
                className={`rounded-full px-4 py-2 ${page === key ? "bg-sun font-semibold text-ink" : "text-white/80 hover:bg-white/10"}`}>
                {label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      {MOCK && (
        <p className="bg-sun px-4 py-2 text-center font-semibold text-ink">
          Demo mode: videos are samples, not generated from your prompt.
        </p>
      )}
      <main className="mx-auto max-w-6xl px-4 py-8">
        {page === "create"
          ? <Create {...{ form, setForm, video, error, busy, generate }} />
          : <History onOpen={open} onDeleted={(id) => video?.id === id && setVideo(null)} />}
      </main>
    </div>
  );
}
