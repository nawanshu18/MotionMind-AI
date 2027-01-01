const OPTIONS = {
  duration: ["Video duration", [10, 15, 30, 60], (v) => `${v} seconds`],
  style: ["Video style", ["cinematic", "Animation", "3D render", "Realistic", "Watercolor"]],
  language: ["Language", ["English", "Hindi", "Marathi", "Tamil", "Spanish", "French"]],
};

export default function Settings({ form, update, disabled }) {
  return (
    <fieldset disabled={disabled} className="space-y-4">
      <div>
        <p className="mb-2 font-semibold">Aspect ratio</p>
        <div className="flex gap-2">
          {["16:9", "9:16", "1:1"].map((r) => (
            <button type="button" key={r} onClick={() => update("aspect_ratio", r)} aria-pressed={form.aspect_ratio === r}
              className={`flex-1 rounded-lg border-2 py-2 ${form.aspect_ratio === r ? "border-brand bg-brand text-white" : "border-ink/15"}`}>
              {r}
            </button>
          ))}
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        {Object.entries(OPTIONS).map(([key, [label, values, format = String]]) => (
          <label key={key} className="text-sm font-semibold">
            {label}
            <select value={form[key]} onChange={(e) => update(key, key === "duration" ? Number(e.target.value) : e.target.value)}
              className="mt-1 w-full rounded-lg border-2 border-ink/15 bg-white p-2 font-normal">
              {values.map((v) => <option key={v} value={v}>{format(v)}</option>)}
            </select>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
