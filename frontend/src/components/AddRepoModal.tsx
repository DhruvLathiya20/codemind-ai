import { useEffect, useRef, useState } from "react";
import { AlertCircle, Github, Loader2, Sparkles, X } from "lucide-react";

interface AddRepoModalProps {
  open: boolean;
  indexing: boolean;
  onClose: () => void;
  onSubmit: (url: string, overwrite: boolean) => Promise<void>;
}

const QUICK_EXAMPLES = [
  "https://github.com/octocat/Hello-World",
  "https://github.com/encode/httpx",
  "https://github.com/pallets/flask",
];

export function normalizeGitHubUrl(raw: string): string {
  const value = raw.trim();
  if (!value) return "";

  if (value.startsWith("https://")) return value;
  if (value.startsWith("http://")) return value.replace("http://", "https://");
  if (value.startsWith("github.com/") || value.startsWith("www.github.com/")) {
    return `https://${value}`;
  }

  // Allow shorthand like "owner/repo"
  if (/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(value)) {
    return `https://github.com/${value}`;
  }

  return value;
}

export function AddRepoModal({ open, indexing, onClose, onSubmit }: AddRepoModalProps) {
  const [url, setUrl] = useState("");
  const [overwrite, setOverwrite] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setLocalError(null);
      setTimeout(() => inputRef.current?.focus(), 40);
    }
  }, [open]);

  if (!open) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const normalized = normalizeGitHubUrl(url);

    if (!normalized) {
      setLocalError("Please enter a public GitHub repository URL.");
      return;
    }

    if (!normalized.startsWith("https://github.com/")) {
      setLocalError("Use a GitHub link like https://github.com/owner/repo or owner/repo.");
      return;
    }

    setLocalError(null);
    onClose();
    await onSubmit(normalized, overwrite);
    setUrl("");
    setOverwrite(false);
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg animate-fade-in-up rounded-2xl border border-white/[0.12] bg-[#1e1e1e] p-6 shadow-2xl shadow-black/70"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#2a2a2a] text-white">
              <Github className="h-4.5 w-4.5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-white">Add GitHub Repository</h3>
              <p className="text-[11px] text-[#8e8e8e]">
                Public repos only · cloned safely and indexed locally
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full p-1.5 text-[#8e8e8e] transition hover:bg-white/[0.08] hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#d4d4d4]">
              Repository URL or owner/repo
            </label>
            <input
              ref={inputRef}
              type="text"
              value={url}
              onChange={(e) => {
                setUrl(e.target.value);
                if (localError) setLocalError(null);
              }}
              placeholder="https://github.com/owner/repo"
              className="w-full rounded-xl border border-white/[0.12] bg-[#141414] px-3.5 py-2.5 text-sm text-white placeholder-[#666] focus:border-white/35 focus:outline-none"
            />
            {localError && (
              <div className="mt-2 flex items-center gap-1.5 text-xs text-red-300">
                <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                <span>{localError}</span>
              </div>
            )}
          </div>

          <label className="flex cursor-pointer items-center gap-2 text-xs text-[#9a9a9a]">
            <input
              type="checkbox"
              checked={overwrite}
              onChange={(e) => setOverwrite(e.target.checked)}
              className="h-3.5 w-3.5 rounded accent-white"
            />
            Re-clone and overwrite if already indexed
          </label>

          <div className="space-y-1.5">
            <div className="text-[11px] text-[#777]">Quick examples:</div>
            <div className="flex flex-wrap gap-1.5">
              {QUICK_EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => {
                    setUrl(example);
                    setLocalError(null);
                  }}
                  className="rounded-full border border-white/[0.08] bg-[#262626] px-2.5 py-1 font-mono text-[11px] text-[#d4d4d4] transition hover:border-white/25 hover:text-white"
                >
                  {example.replace("https://github.com/", "")}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-full px-4 py-2 text-xs font-medium text-[#b8b8b8] transition hover:bg-white/[0.08] hover:text-white"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={indexing}
              className="inline-flex items-center gap-2 rounded-full bg-white px-5 py-2 text-xs font-semibold text-[#171717] transition hover:bg-[#e5e5e5] disabled:opacity-50"
            >
              {indexing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              Analyze Repository
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
