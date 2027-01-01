import Settings from "../components/Settings";
import Preview from "../components/Preview";
import { MOCK } from "../api";

const IDEAS = ["A paper boat sailing through a monsoon street", "A robot watering plants at sunrise"];

export default function Create({ form, setForm, video, error, busy, generate }) {
  const update = (key, value) => setForm((f) => ({ ...f, [key]: value }));

  return (
    <div className="grid items-start gap-8 lg:grid-cols-2">
      <form onSubmit={(e) => { e.preventDefault(); generate(); }} className="space-y-5 rounded-2xl bg-white p-5">
        <div>
          <label htmlFor="prompt" className="text-2xl font-extrabold">Describe your video</label>
          <textarea id="prompt" rows="5" maxLength="600" value={form.prompt} disabled={busy}
            onChange={(e) => update("prompt", e.target.value)} placeholder="What should happen in the scene?"
            className="mt-3 w-full rounded-lg border-2 border-ink/15 p-3" />
          <p className="text-right text-sm text-ink/60">{form.prompt.length}/600</p>
          <div className="flex flex-wrap gap-2">
            {IDEAS.map((idea) => (
              <button type="button" key={idea} disabled={busy} onClick={() => update("prompt", idea)}
                className="rounded-full bg-mist px-3 py-1 text-sm">{idea}</button>
            ))}
          </div>
        </div>
        <Settings form={form} update={update} disabled={busy} />
        {error && <p role="alert" className="text-red-700">{error}</p>}
        <button disabled={busy || form.prompt.trim().length < 3} className="w-full rounded-lg bg-brand py-3 text-lg font-semibold text-white">
          {busy ? "Working…" : MOCK ? "Generate (demo)" : "Create scene plan"}
        </button>
      </form>
      <Preview video={video} ratio={form.aspect_ratio} />
    </div>
  );
}
