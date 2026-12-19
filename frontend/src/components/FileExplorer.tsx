import { useMemo, useState } from "react";
import { FileCode2, Loader2, Search, X } from "lucide-react";
import type { RepoFile } from "../types";
import { getLanguageColor } from "../utils/languageMeta";
import { CodeBlock } from "./CodeBlock";

interface FileExplorerProps {
  files: RepoFile[];
  selectedFile: { path: string; language: string; content: string } | null;
  loadingFile: boolean;
  onOpenFile: (file: RepoFile) => void;
}

export function FileExplorer({
  files,
  selectedFile,
  loadingFile,
  onOpenFile,
}: FileExplorerProps) {
  const [search, setSearch] = useState("");
  const [langFilter, setLangFilter] = useState<string>("all");

  const availableLanguages = useMemo(() => {
    const counts = new Map<string, number>();
    for (const file of files) {
      counts.set(file.language, (counts.get(file.language) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [files]);

  const filteredFiles = useMemo(() => {
    const q = search.trim().toLowerCase();
    return files.filter((file) => {
      const matchesLang = langFilter === "all" || file.language === langFilter;
      const matchesQuery = !q || file.file_path.toLowerCase().includes(q);
      return matchesLang && matchesQuery;
    });
  }, [files, search, langFilter]);

  return (
    <div className="flex min-h-0 flex-1 gap-3 animate-fade-in-up">
      {/* Left File List */}
      <aside className="stitch-surface flex w-80 shrink-0 flex-col overflow-hidden rounded-2xl">
        <div className="space-y-2.5 border-b border-white/[0.06] p-3">
          <div className="flex items-center gap-2 rounded-full bg-white/[0.06] px-3.5 py-2 focus-within:ring-1 focus-within:ring-white/25">
            <Search className="h-3.5 w-3.5 text-[#8e8e8e]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter files..."
              className="flex-1 bg-transparent text-xs text-white placeholder-[#8e8e8e] focus:outline-none"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                className="text-[#8e8e8e] hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {availableLanguages.length > 1 && (
            <div className="flex flex-wrap gap-1">
              <button
                type="button"
                onClick={() => setLangFilter("all")}
                className={`rounded-full px-2.5 py-1 text-[10.5px] font-medium transition ${
                  langFilter === "all"
                    ? "bg-white text-[#141414]"
                    : "bg-white/[0.05] text-[#9a9a9a] hover:bg-white/[0.1] hover:text-white"
                }`}
              >
                All · {files.length}
              </button>
              {availableLanguages.slice(0, 6).map(([lang, count]) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => setLangFilter(lang)}
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[10.5px] font-medium transition ${
                    langFilter === lang
                      ? "bg-white text-[#141414]"
                      : "bg-white/[0.05] text-[#9a9a9a] hover:bg-white/[0.1] hover:text-white"
                  }`}
                >
                  <span
                    className="h-1.5 w-1.5 rounded-full"
                    style={{ backgroundColor: getLanguageColor(lang) }}
                  />
                  {lang} {count}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-2">
          {filteredFiles.length === 0 ? (
            <p className="p-6 text-center text-xs text-[#777]">No matching files.</p>
          ) : (
            <div className="space-y-0.5">
              {filteredFiles.map((file) => {
                const isSelected = selectedFile?.path === file.file_path;
                return (
                  <button
                    key={file.file_path}
                    type="button"
                    onClick={() => onOpenFile(file)}
                    className={`flex w-full items-center justify-between gap-2 rounded-xl px-2.5 py-2 text-left text-xs transition ${
                      isSelected
                        ? "bg-white/[0.1] text-white"
                        : "text-[#c4c4c4] hover:bg-white/[0.045] hover:text-white"
                    }`}
                  >
                    <span className="flex min-w-0 items-center gap-2 font-mono">
                      <span
                        className="h-2 w-2 shrink-0 rounded-full"
                        style={{ backgroundColor: getLanguageColor(file.language) }}
                      />
                      <span className="truncate">{file.file_path}</span>
                    </span>
                    <span className="shrink-0 font-mono text-[10px] text-[#6f6f6f]">
                      {file.size_kb}K
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </aside>

      {/* Right Code Preview */}
      <section className="stitch-surface flex flex-1 flex-col overflow-hidden rounded-2xl">
        {loadingFile ? (
          <div className="flex flex-1 items-center justify-center gap-2.5 text-sm text-[#9a9a9a]">
            <Loader2 className="h-4 w-4 animate-spin text-white" />
            <span>Loading source file...</span>
          </div>
        ) : selectedFile ? (
          <>
            <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-3">
              <div className="flex min-w-0 items-center gap-2.5">
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: getLanguageColor(selectedFile.language) }}
                />
                <span className="truncate font-mono text-xs text-white">
                  {selectedFile.path}
                </span>
              </div>
              <span className="shrink-0 rounded-full bg-white/[0.07] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-[#d4d4d4]">
                {selectedFile.language}
              </span>
            </div>
            <div className="flex-1 overflow-y-auto p-4">
              <CodeBlock
                code={selectedFile.content}
                language={selectedFile.language}
                showLineNumbers
                compact
              />
            </div>
          </>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center p-8 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-white/[0.05] text-[#777]">
              <FileCode2 className="h-5 w-5" />
            </div>
            <p className="text-sm font-medium text-[#d4d4d4]">Select a file to inspect</p>
            <p className="mt-1 max-w-xs text-xs text-[#777]">
              Search by filename or filter by language from the panel on the left.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
