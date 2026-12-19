import {
  Check,
  Copy,
  Database,
  FileCode2,
  GitBranch,
  HardDrive,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { useState } from "react";
import type { RepoSummary } from "../types";
import { formatTimeAgo, getLanguageColor } from "../utils/languageMeta";
import { LanguageBar } from "./LanguageBar";

interface OverviewTabProps {
  repo: RepoSummary;
  onReindex: () => void;
  onDelete: () => void;
  indexing: boolean;
}

export function OverviewTab({ repo, onReindex, onDelete, indexing }: OverviewTabProps) {
  const [copiedUrl, setCopiedUrl] = useState(false);
  const langEntries = Object.entries(repo.languages).sort((a, b) => b[1] - a[1]);
  const totalFiles = langEntries.reduce((sum, [, count]) => sum + count, 0) || 1;

  async function handleCopyUrl() {
    await navigator.clipboard.writeText(repo.clone_url);
    setCopiedUrl(true);
    setTimeout(() => setCopiedUrl(false), 1500);
  }

  const statCards = [
    { label: "Indexed Files", value: repo.file_count, sub: "Source files", icon: FileCode2 },
    { label: "Vector Chunks", value: repo.chunk_count, sub: "Stored in ChromaDB", icon: Database },
    { label: "Repository Size", value: `${repo.size_mb} MB`, sub: "Shallow clone", icon: HardDrive },
    { label: "Default Branch", value: repo.branch, sub: `Indexed ${formatTimeAgo(repo.indexed_at)}`, icon: GitBranch },
  ];

  return (
    <div className="flex-1 overflow-y-auto pr-1 animate-fade-in-up">
      <div className="mx-auto max-w-4xl space-y-4 py-1">
        {/* Refined Bento Stats Grid */}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {statCards.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.label}
                className="stitch-surface stitch-card-hover rounded-2xl p-4"
              >
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-[11px] font-medium text-[#8e8e8e]">{card.label}</span>
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-white/[0.06] text-[#d4d4d4]">
                    <Icon className="h-3.5 w-3.5" />
                  </div>
                </div>
                <div className="truncate text-2xl font-medium tracking-tight text-white">
                  {card.value}
                </div>
                <div className="mt-1 truncate text-[11px] text-[#6f6f6f]">{card.sub}</div>
              </div>
            );
          })}
        </div>

        {/* Language Distribution */}
        <div className="stitch-surface rounded-2xl p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-medium text-white">Language Breakdown</h3>
              <p className="mt-0.5 text-xs text-[#7a7a7a]">
                {langEntries.length} detected language{langEntries.length === 1 ? "" : "s"} across {repo.file_count} files
              </p>
            </div>
            <span className="rounded-full bg-white/[0.06] px-2.5 py-1 text-[11px] text-[#b8b8b8]">
              {formatTimeAgo(repo.indexed_at)}
            </span>
          </div>

          <LanguageBar languages={repo.languages} showLegend={false} />

          <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {langEntries.map(([lang, count]) => {
              const pct = (count / totalFiles) * 100;
              return (
                <div
                  key={lang}
                  className="rounded-xl border border-white/[0.05] bg-white/[0.02] px-3.5 py-2.5"
                >
                  <div className="mb-1.5 flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: getLanguageColor(lang) }}
                      />
                      <span className="font-medium capitalize text-white">{lang}</span>
                    </div>
                    <span className="font-mono text-[11px] text-[#9a9a9a]">
                      {count} · {pct.toFixed(1)}%
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
                    <div
                      className="h-full rounded-full transition-all duration-500"
                      style={{
                        width: `${pct}%`,
                        backgroundColor: getLanguageColor(lang),
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Repository Details & Actions */}
        <div className="stitch-surface rounded-2xl p-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-medium text-white">Repository Source</h3>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={indexing}
                onClick={onReindex}
                className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-1.5 text-xs font-medium text-[#171717] transition hover:bg-[#e5e5e5] disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${indexing ? "animate-spin" : ""}`} />
                Re-index
              </button>
              <button
                type="button"
                onClick={onDelete}
                className="inline-flex items-center gap-1.5 rounded-full border border-red-500/25 bg-red-500/10 px-4 py-1.5 text-xs font-medium text-red-300 transition hover:bg-red-500/20"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.07] bg-[#141414] px-4 py-3">
            <span className="truncate font-mono text-xs text-[#b8b8b8]">{repo.clone_url}</span>
            <button
              type="button"
              onClick={handleCopyUrl}
              className="inline-flex items-center gap-1.5 rounded-full bg-white/[0.08] px-3 py-1 text-xs text-white transition hover:bg-white/[0.15]"
            >
              {copiedUrl ? (
                <Check className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              {copiedUrl ? "Copied" : "Copy URL"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
