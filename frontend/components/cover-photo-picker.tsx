"use client";

import { useRef, useState } from "react";
import { Check, ImageUp, Sparkles } from "lucide-react";
import { api, type PhotoSuggestions } from "@/lib/api";
import { PhotoFrame } from "@/components/photo-frame";

export type CoverMode = "auto" | "upload";

type Props = {
  fields: { title: string; location: string; description: string; city: string; style: string };
  mode: CoverMode;
  url: string | null;
  error?: string;
  skipHint?: string;
  onChange: (mode: CoverMode, url: string | null) => void;
};

const MAX_BYTES = 5 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png", "image/webp"];

// Cover photo for a hosted walk: the Event Planner reads the walk and chooses an unused photo from the Pictures folder, or the host uploads one.
export function CoverPhotoPicker({ fields, mode, url, error, skipHint = "If you skip this, a photo is chosen when you save.", onChange }: Props) {
  const [result, setResult] = useState<PhotoSuggestions | null>(null);
  const [resultFor, setResultFor] = useState("");
  const [analysing, setAnalysing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");
  const [upload, setUpload] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const ready = fields.title.trim().length >= 5 && !!fields.city && !!fields.style;
  const fieldsKey = JSON.stringify(fields);
  const stale = !!result && resultFor !== fieldsKey;

  // The LLM takes a few seconds on a local CPU, so the host asks for a pick rather than one firing on every keystroke.
  const choose = async () => {
    setAnalysing(true);
    setMessage("");
    try {
      const r = await api.suggestPhoto(fields);
      setResult(r);
      setResultFor(fieldsKey);
      onChange("auto", r.suggestions[0]?.url ?? null);
    } catch {
      setMessage("Couldn't analyse the walk right now. A photo will still be picked when you save.");
    } finally {
      setAnalysing(false);
    }
  };

  const pickFile = async (file: File | undefined) => {
    if (!file) return;
    setMessage("");
    if (!TYPES.includes(file.type)) return setMessage("Choose a JPG, PNG or WebP photo.");
    if (file.size > MAX_BYTES) return setMessage("The photo must be 5 MB or smaller.");
    setUploading(true);
    try {
      const { url: uploaded } = await api.uploadPhoto(file);
      setUpload(uploaded);
      onChange("upload", uploaded);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Upload failed. Please try again.");
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  const switchTo = (next: CoverMode) => {
    setMessage("");
    onChange(next, next === "auto" ? result?.suggestions[0]?.url ?? null : upload);
  };

  const tab = (value: CoverMode, label: string, Icon: typeof Sparkles) => (
    <button type="button" role="radio" aria-checked={mode === value} onClick={() => switchTo(value)}
      className={`flex flex-1 items-center justify-center gap-2 rounded-full px-4 py-2 text-sm transition ${mode === value ? "bg-orange-500 font-semibold text-black" : "text-zinc-300 hover:text-white"}`}>
      <Icon size={15} /> {label}
    </button>
  );

  return (
    <fieldset className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
      <legend className="px-1 text-sm text-zinc-300">Cover photo</legend>
      <div role="radiogroup" aria-label="Cover photo source" className="flex gap-1 rounded-full border border-white/10 bg-black/30 p-1">
        {tab("auto", "Pick automatically (AI)", Sparkles)}
        {tab("upload", "Upload my own", ImageUp)}
      </div>

      {mode === "auto" && (
        <div className="mt-4">
          {!ready ? (
            <p className="text-xs text-zinc-500">Add a title, city and category, then the Event Planner will choose a matching photo from the Pictures folder for that city.</p>
          ) : (
            <div className="flex flex-wrap items-center gap-3">
              <button type="button" onClick={choose} disabled={analysing}
                className="inline-flex items-center gap-2 rounded-full bg-orange-500 px-4 py-2 text-sm font-semibold text-black transition hover:bg-orange-400 disabled:opacity-60">
                <Sparkles size={14} /> {analysing ? "Choosing…" : result ? "Choose again" : "Choose a photo with AI"}
              </button>
              {!analysing && !result && <span className="text-xs text-zinc-500">{skipHint}</span>}
              {!analysing && stale && <span className="text-xs text-amber-400">You changed the walk details. Choose again to update the photo.</span>}
            </div>
          )}
          {result && (
            <>
              <p className="mt-3 text-xs text-zinc-400">
                <span className="text-orange-300">Event Planner read your walk:</span>{" "}
                {[...new Set([...result.analysis.places, ...result.analysis.themes, result.analysis.style.toLowerCase(), result.analysis.city].filter(Boolean))].join(" · ")}
                {" "}· {result.available} of {result.total} photos in Pictures/{result.analysis.city} are unused
              </p>
              {result.note && <p className="mt-1 text-xs text-amber-400">{result.note}</p>}
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                {result.suggestions.map((s, i) => {
                  const selected = url === s.url;
                  return (
                    <button key={s.url} type="button" onClick={() => onChange("auto", s.url)} aria-pressed={selected}
                      className={`overflow-hidden rounded-xl border text-left transition ${selected ? "border-orange-400 ring-2 ring-orange-400/40" : "border-white/10 hover:border-white/30"}`}>
                      <PhotoFrame src={s.url} alt={s.label} className="h-24" sizes="200px" shade={false}>
                        {selected && <span className="absolute right-2 top-2 rounded-full bg-orange-500 p-1 text-black"><Check size={12} /></span>}
                        {i === 0 && <span className="absolute left-2 top-2 rounded-full bg-black/70 px-2 py-0.5 text-[10px]">{result.chosen_by === "llm" ? "Chosen by the LLM" : "Best match"}</span>}
                      </PhotoFrame>
                      <div className="p-2">
                        <p className="text-xs font-medium text-zinc-100">{s.label}</p>
                        <p className="mt-0.5 text-[11px] leading-snug text-zinc-400">{s.reasons[0]}</p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </>
          )}
        </div>
      )}

      {mode === "upload" && (
        <div className="mt-4">
          {upload && <PhotoFrame src={upload} alt="Your cover photo" className="mb-3 h-40 rounded-xl" shade={false} />}
          <input ref={fileInput} type="file" accept={TYPES.join(",")} className="hidden" onChange={(e) => pickFile(e.target.files?.[0])} />
          <button type="button" onClick={() => fileInput.current?.click()} disabled={uploading}
            className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:border-orange-400 disabled:opacity-60">
            {uploading ? "Uploading…" : upload ? "Choose a different photo" : "Choose a photo"}
          </button>
          <p className="mt-2 text-xs text-zinc-500">JPG, PNG or WebP, up to 5 MB. Use a photo you took or have the rights to.</p>
        </div>
      )}

      {(message || error) && <p role="alert" className="mt-3 text-xs text-red-400">{message || error}</p>}
    </fieldset>
  );
}
