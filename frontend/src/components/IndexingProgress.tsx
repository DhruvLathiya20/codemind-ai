import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { fetchIndexingProgress } from "../api";
import type { IndexingProgressState } from "../types";

interface IndexingProgressProps {
  repoUrl: string;
}

export function IndexingProgress({ repoUrl }: IndexingProgressProps) {
  const [elapsed, setElapsed] = useState(0);
  const [progress, setProgress] = useState<IndexingProgressState>({
    active: true,
    repo_url: repoUrl,
    stage: "starting",
    message: "Starting repository analysis...",
    current: 0,
    total: 0,
    percent: 4,
  });

  useEffect(() => {
    const secTimer = setInterval(() => {
      setElapsed((prev) => prev + 1);
    }, 1000);

    const pollTimer = setInterval(async () => {
      try {
        const data = await fetchIndexingProgress();
        if (data && data.message) {
          setProgress(data);
        }
      } catch {
        // Ignore transient network hiccup while polling
      }
    }, 800);

    return () => {
      clearInterval(secTimer);
      clearInterval(pollTimer);
    };
  }, []);

  const pct = Math.max(3, Math.min(100, progress.percent));

  return (
    <div className="mx-auto my-2 w-full max-w-2xl animate-fade-in-up rounded-2xl border border-white/[0.12] bg-[#1f1f1f] p-4 shadow-xl shadow-black/50">
      <div className="mb-2.5 flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-white" />
          <div className="min-w-0">
            <div className="truncate text-sm font-medium text-white">
              {progress.message || "Indexing repository..."}
            </div>
            <div className="truncate font-mono text-[11px] text-[#8e8e8e]">
              {repoUrl}
            </div>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2 font-mono text-[11px]">
          <span className="rounded-full bg-white/10 px-2.5 py-0.5 font-semibold text-white">
            {pct}%
          </span>
          <span className="rounded-full bg-[#2a2a2a] px-2.5 py-0.5 text-[#b8b8b8]">
            {elapsed}s
          </span>
        </div>
      </div>

      {/* Real progress bar */}
      <div className="h-2 overflow-hidden rounded-full bg-white/[0.08]">
        <div
          className="h-full rounded-full bg-white transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>

      <div className="mt-2 flex items-center justify-between text-[11px] text-[#8e8e8e]">
        <span className="capitalize">Stage: {progress.stage}</span>
        {progress.total > 0 ? (
          <span className="font-mono text-[#d4d4d4]">
            {progress.current.toLocaleString()} / {progress.total.toLocaleString()} chunks
          </span>
        ) : (
          <span>Preparing files...</span>
        )}
      </div>
    </div>
  );
}
