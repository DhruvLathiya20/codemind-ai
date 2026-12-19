import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  ArrowUp,
  BookOpen,
  Bug,
  Check,
  Code2,
  Copy,
  FolderTree,
  GitBranch,
  Github,
  Layers,
  LayoutDashboard,
  LayoutGrid,
  Link2,
  Loader2,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  checkHealth,
  clearChatHistory,
  deleteRepository,
  fetchChatHistory,
  fetchFileContent,
  fetchRepoFiles,
  fetchRepos,
  indexRepository,
  sendChatQuestion,
} from "./api";
import { AddRepoModal, normalizeGitHubUrl } from "./components/AddRepoModal";
import { FileExplorer } from "./components/FileExplorer";
import { IndexingProgress } from "./components/IndexingProgress";
import { LanguageBar } from "./components/LanguageBar";
import { MessageContent } from "./components/MessageContent";
import { OverviewTab } from "./components/OverviewTab";
import type { ChatMessage, RepoFile, RepoSummary } from "./types";
import { formatTimeAgo, getLanguageColor } from "./utils/languageMeta";

const EXAMPLE_REPOS = [
  {
    owner: "octocat",
    name: "Hello-World",
    url: "https://github.com/octocat/Hello-World",
    language: "markdown",
    desc: "Tiny starter repo for quick testing",
  },
  {
    owner: "pallets",
    name: "flask",
    url: "https://github.com/pallets/flask",
    language: "python",
    desc: "Python micro web framework",
  },
  {
    owner: "encode",
    name: "httpx",
    url: "https://github.com/encode/httpx",
    language: "python",
    desc: "Modern async HTTP client for Python",
  },
  {
    owner: "tiangolo",
    name: "fastapi",
    url: "https://github.com/tiangolo/fastapi",
    language: "python",
    desc: "High-performance API framework",
  },
];

const QUICK_ACTIONS = [
  {
    title: "Architecture",
    prompt: "Explain the project architecture and folder structure",
    icon: Layers,
  },
  {
    title: "Entry Point",
    prompt: "Where is the main entry point and how does startup work?",
    icon: Code2,
  },
  {
    title: "Key Flows",
    prompt: "Trace the most important functions, classes, or API endpoints",
    icon: Search,
  },
  {
    title: "Bugs & Improvements",
    prompt: "Suggest potential bugs, security checks, or code improvements",
    icon: Bug,
  },
];

function getPrimaryLanguage(languages: Record<string, number>): string {
  const entries = Object.entries(languages).sort((a, b) => b[1] - a[1]);
  return entries[0]?.[0] || "code";
}

function RepoThumbnail({ language, label }: { language: string; label: string }) {
  const color = getLanguageColor(language);
  const short = label.slice(0, 2).toUpperCase();
  return (
    <div
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-white/10 font-mono text-xs font-semibold text-white"
      style={{
        background: `linear-gradient(135deg, ${color}45 0%, ${color}18 100%)`,
      }}
    >
      {short}
    </div>
  );
}

export default function App() {
  const [repos, setRepos] = useState<RepoSummary[]>([]);
  const [activeRepo, setActiveRepo] = useState<RepoSummary | null>(null);
  const [repoUrl, setRepoUrl] = useState("");
  const [repoSearch, setRepoSearch] = useState("");
  const [sidebarTab, setSidebarTab] = useState<"repos" | "examples">("repos");
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [indexing, setIndexing] = useState(false);
  const [indexingTargetUrl, setIndexingTargetUrl] = useState("");

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  const [tab, setTab] = useState<"chat" | "files" | "overview">("chat");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [copiedMsgIdx, setCopiedMsgIdx] = useState<number | null>(null);

  const [files, setFiles] = useState<RepoFile[]>([]);
  const [selectedFile, setSelectedFile] = useState<{
    path: string;
    language: string;
    content: string;
  } | null>(null);
  const [loadingFile, setLoadingFile] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const heroInputRef = useRef<HTMLTextAreaElement>(null);
  const chatInputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    verifyHealth();
    loadRepos();
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, asking]);

  const filteredRepos = useMemo(() => {
    const q = repoSearch.trim().toLowerCase();
    if (!q) return repos;
    return repos.filter((r) =>
      `${r.owner}/${r.name}`.toLowerCase().includes(q)
    );
  }, [repos, repoSearch]);

  const filteredExamples = useMemo(() => {
    const q = repoSearch.trim().toLowerCase();
    if (!q) return EXAMPLE_REPOS;
    return EXAMPLE_REPOS.filter((r) =>
      `${r.owner}/${r.name} ${r.desc}`.toLowerCase().includes(q)
    );
  }, [repoSearch]);

  function showToast(text: string) {
    setToast(text);
    setTimeout(() => {
      setToast((current) => (current === text ? null : current));
    }, 2400);
  }

  async function verifyHealth() {
    try {
      await checkHealth();
      setApiOnline(true);
    } catch {
      setApiOnline(false);
    }
  }

  async function loadRepos() {
    try {
      const data = await fetchRepos();
      setRepos(data.repos);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not connect to backend API.");
    }
  }

  async function selectRepo(repo: RepoSummary) {
    setActiveRepo(repo);
    setError(null);
    setSelectedFile(null);

    try {
      const [historyData, filesData] = await Promise.all([
        fetchChatHistory(repo.repo_id),
        fetchRepoFiles(repo.repo_id),
      ]);
      setMessages(historyData.messages);
      setFiles(filesData.files);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load repository details.");
    }
  }

  async function handleIndex(urlToIndex: string, overwrite = false) {
    const trimmed = normalizeGitHubUrl(urlToIndex);
    if (!trimmed) {
      setError("Please enter a public GitHub repository URL.");
      return;
    }

    setError(null);
    setIndexing(true);
    setIndexingTargetUrl(trimmed);

    try {
      const summary = await indexRepository(trimmed, overwrite);
      setRepoUrl("");
      const data = await fetchRepos();
      setRepos(data.repos);
      await selectRepo(summary);
      setTab("chat");
      showToast(overwrite ? "Repository re-indexed" : "Repository indexed");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Indexing failed.");
    } finally {
      setIndexing(false);
      setIndexingTargetUrl("");
    }
  }

  async function handleDeleteRepo(repoId: string) {
    setError(null);
    try {
      await deleteRepository(repoId);
      const updated = repos.filter((r) => r.repo_id !== repoId);
      setRepos(updated);
      if (activeRepo?.repo_id === repoId) {
        setActiveRepo(null);
        setMessages([]);
        setFiles([]);
        setSelectedFile(null);
      }
      showToast("Repository deleted");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleAsk(textToSend?: string) {
    if (!activeRepo || asking) return;
    const prompt = (textToSend ?? question).trim();
    if (!prompt) return;

    setError(null);
    setQuestion("");
    if (chatInputRef.current) chatInputRef.current.style.height = "auto";
    setAsking(true);

    const userMessage: ChatMessage = { role: "user", content: prompt, sources: [] };
    setMessages((prev) => [...prev, userMessage]);

    try {
      const result = await sendChatQuestion(activeRepo.repo_id, prompt);
      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: result.answer,
        sources: result.sources,
        search_query: result.search_query,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to get answer.");
    } finally {
      setAsking(false);
    }
  }

  async function handleClearChat() {
    if (!activeRepo) return;
    setError(null);
    try {
      await clearChatHistory(activeRepo.repo_id);
      setMessages([]);
      showToast("Chat cleared");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not clear chat.");
    }
  }

  async function handleOpenFile(file: RepoFile) {
    if (!activeRepo) return;
    setLoadingFile(true);
    setError(null);
    try {
      const data = await fetchFileContent(activeRepo.repo_id, file.file_path);
      setSelectedFile({
        path: data.file_path,
        language: file.language,
        content: data.content,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open file.");
    } finally {
      setLoadingFile(false);
    }
  }

  async function handleJumpToFile(filePath: string, language: string) {
    const match = files.find((f) => f.file_path === filePath);
    setTab("files");
    await handleOpenFile(
      match || {
        file_name: filePath.split("/").pop() || filePath,
        file_path: filePath,
        language,
        size_kb: 0,
      }
    );
  }

  async function handleCopyAnswer(content: string, idx: number) {
    await navigator.clipboard.writeText(content);
    setCopiedMsgIdx(idx);
    showToast("Answer copied");
    setTimeout(() => setCopiedMsgIdx(null), 1500);
  }

  return (
    <div className="stitch-canvas flex h-screen flex-col overflow-hidden text-[#f3f3f3]">
      {/* Subtle Toast */}
      {toast && (
        <div className="fixed right-5 top-14 z-50 flex items-center gap-2 rounded-full border border-white/15 bg-[#262626]/95 px-4 py-1.5 text-xs font-medium text-white shadow-xl backdrop-blur-md animate-fade-in-up">
          <Check className="h-3.5 w-3.5 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Minimal Stitch-Style Top Bar */}
      <header className="flex h-14 shrink-0 items-center justify-between px-5">
        <div className="flex items-center gap-3">
          <button
            type="button"
            title={sidebarOpen ? "Hide sidebar" : "Show sidebar"}
            onClick={() => setSidebarOpen((v) => !v)}
            className="rounded-full p-1.5 text-[#9a9a9a] transition hover:bg-white/[0.08] hover:text-white"
          >
            {sidebarOpen ? (
              <PanelLeftClose className="h-4 w-4" />
            ) : (
              <PanelLeftOpen className="h-4 w-4" />
            )}
          </button>
          <button
            type="button"
            onClick={() => setActiveRepo(null)}
            className="text-lg font-semibold tracking-tight text-white transition hover:opacity-85"
          >
            CodeMind
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={verifyHealth}
            className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs text-[#b8b8b8] transition hover:bg-white/[0.08] hover:text-white"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                apiOnline === true
                  ? "bg-emerald-400 animate-soft-pulse"
                  : apiOnline === false
                  ? "bg-amber-400"
                  : "bg-[#666]"
              }`}
            />
            <span>{apiOnline === true ? "Online" : apiOnline === false ? "Offline" : "..."}</span>
          </button>
          <a
            href="http://127.0.0.1:8000/docs"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium text-[#d4d4d4] transition hover:bg-white/[0.08] hover:text-white"
          >
            <BookOpen className="h-3.5 w-3.5" />
            Docs
          </a>
          <a
            href="https://github.com"
            target="_blank"
            rel="noreferrer"
            className="rounded-full p-1.5 text-[#b8b8b8] transition hover:bg-white/[0.08] hover:text-white"
          >
            <Github className="h-4 w-4" />
          </a>
        </div>
      </header>

      {/* Main Split Workspace */}
      <div className="flex min-h-0 flex-1 gap-4 px-4 pb-4">
        {/* Floating Rounded Sidebar Card (Stitch-style) */}
        {sidebarOpen && (
          <aside className="stitch-surface flex w-76 shrink-0 flex-col rounded-2xl p-3">
            {/* Segmented Pill Toggle */}
            <div className="mb-3 grid grid-cols-2 rounded-full bg-[#2a2a2a] p-1">
              <button
                type="button"
                onClick={() => setSidebarTab("repos")}
                className={`inline-flex items-center justify-center gap-1.5 rounded-full py-1.5 text-xs font-medium transition ${
                  sidebarTab === "repos"
                    ? "bg-[#404040] text-white shadow-sm"
                    : "text-[#a3a3a3] hover:text-white"
                }`}
              >
                <LayoutGrid className="h-3.5 w-3.5" />
                My Repos
              </button>
              <button
                type="button"
                onClick={() => setSidebarTab("examples")}
                className={`inline-flex items-center justify-center gap-1.5 rounded-full py-1.5 text-xs font-medium transition ${
                  sidebarTab === "examples"
                    ? "bg-[#404040] text-white shadow-sm"
                    : "text-[#a3a3a3] hover:text-white"
                }`}
              >
                <Sparkles className="h-3.5 w-3.5" />
                Examples
              </button>
            </div>

            {/* Pill Search */}
            <div className="mb-3 flex items-center gap-2 rounded-full bg-[#2a2a2a] px-3.5 py-2 focus-within:ring-1 focus-within:ring-white/25">
              <Search className="h-3.5 w-3.5 text-[#8e8e8e]" />
              <input
                type="text"
                value={repoSearch}
                onChange={(e) => setRepoSearch(e.target.value)}
                placeholder="Search repos"
                className="flex-1 bg-transparent text-xs text-white placeholder-[#8e8e8e] focus:outline-none"
              />
            </div>

            <div className="mb-2 px-1 text-[11px] font-medium text-[#8e8e8e]">
              {sidebarTab === "repos"
                ? `Indexed (${filteredRepos.length})`
                : "Popular public repos"}
            </div>

            {/* Repo / Example List */}
            <div className="flex-1 space-y-1 overflow-y-auto pr-0.5">
              {sidebarTab === "repos" ? (
                filteredRepos.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-white/[0.08] p-4 text-center text-xs text-[#777]">
                    No repositories yet. Paste a GitHub URL on the right to start.
                  </div>
                ) : (
                  filteredRepos.map((repo) => {
                    const isActive = activeRepo?.repo_id === repo.repo_id;
                    const primaryLang = getPrimaryLanguage(repo.languages);
                    return (
                      <div
                        key={repo.repo_id}
                        className={`group flex items-center justify-between gap-2 rounded-xl px-2 py-2 transition ${
                          isActive ? "bg-[#2f2f2f]" : "hover:bg-white/[0.05]"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => selectRepo(repo)}
                          className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
                        >
                          <RepoThumbnail language={primaryLang} label={repo.name} />
                          <div className="min-w-0">
                            <div className="truncate text-[13px] font-medium text-white">
                              {repo.name}
                            </div>
                            <div className="truncate text-[11px] text-[#8e8e8e]">
                              {repo.chunk_count} chunks · {formatTimeAgo(repo.indexed_at)}
                            </div>
                          </div>
                        </button>

                        <div className="flex items-center gap-0.5 opacity-0 transition group-hover:opacity-100">
                          <button
                            type="button"
                            title="Re-index"
                            onClick={() => handleIndex(repo.clone_url, true)}
                            className="rounded-full p-1.5 text-[#8e8e8e] hover:bg-white/10 hover:text-white"
                          >
                            <RefreshCw className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            title="Delete"
                            onClick={() => handleDeleteRepo(repo.repo_id)}
                            className="rounded-full p-1.5 text-[#8e8e8e] hover:bg-red-500/20 hover:text-red-300"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    );
                  })
                )
              ) : (
                filteredExamples.map((ex) => (
                  <button
                    key={ex.url}
                    type="button"
                    onClick={() => {
                      setActiveRepo(null);
                      setRepoUrl(ex.url);
                      setTimeout(() => heroInputRef.current?.focus(), 50);
                    }}
                    className="flex w-full items-center gap-2.5 rounded-xl px-2 py-2 text-left transition hover:bg-white/[0.05]"
                  >
                    <RepoThumbnail language={ex.language} label={ex.name} />
                    <div className="min-w-0">
                      <div className="truncate text-[13px] font-medium text-white">
                        {ex.owner}/{ex.name}
                      </div>
                      <div className="truncate text-[11px] text-[#8e8e8e]">{ex.desc}</div>
                    </div>
                  </button>
                ))
              )}
            </div>

            {/* Bottom New Repo Button */}
            <button
              type="button"
              onClick={() => setAddModalOpen(true)}
              className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-full border border-white/[0.1] bg-[#2a2a2a] py-2 text-xs font-medium text-white transition hover:bg-[#383838]"
            >
              <Plus className="h-3.5 w-3.5" />
              New repository
            </button>
          </aside>
        )}

        {/* Right Main Stage */}
        <main className="flex min-w-0 flex-1 flex-col">
          {error && (
            <div className="mb-3 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-950/50 px-4 py-2.5 text-xs text-red-200">
              <AlertCircle className="h-4 w-4 shrink-0 text-red-400" />
              <span className="flex-1">{error}</span>
              <button
                type="button"
                onClick={() => setError(null)}
                className="rounded-full px-2 py-0.5 hover:bg-white/10 hover:text-white"
              >
                Dismiss
              </button>
            </div>
          )}

          {indexing && (
            <div className="mb-3">
              <IndexingProgress repoUrl={indexingTargetUrl} />
            </div>
          )}

          {!activeRepo ? (
            /* Stitch-Inspired Welcome Home Stage */
            <div className="flex flex-1 flex-col overflow-y-auto px-4 py-6 lg:px-12">
              <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center animate-fade-in-up">
                {/* Greeting + Pill Buttons Row */}
                <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
                  <h2 className="text-4xl font-normal tracking-tight text-white sm:text-5xl">
                    Welcome to CodeMind..
                  </h2>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setAddModalOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.12] bg-[#232323] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#303030]"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Import GitHub URL
                    </button>
                    <button
                      type="button"
                      onClick={() => handleIndex("https://github.com/octocat/Hello-World")}
                      className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.12] bg-transparent px-4 py-2 text-xs font-medium text-[#d4d4d4] transition hover:bg-white/[0.06] hover:text-white"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Try demo repo
                    </button>
                  </div>
                </div>

                {/* Iconic Glowing Prompt Box */}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleIndex(repoUrl);
                  }}
                  className="stitch-prompt-shell"
                >
                  <div className="stitch-prompt-inner flex min-h-[190px] flex-col justify-between p-5">
                    <textarea
                      ref={heroInputRef}
                      rows={3}
                      value={repoUrl}
                      onChange={(e) => setRepoUrl(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          handleIndex(repoUrl);
                        }
                      }}
                      placeholder="Paste a public GitHub repository URL to analyze..."
                      className="w-full resize-none bg-transparent text-base text-white placeholder-[#8e8e8e] focus:outline-none"
                    />

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-3">
                      <button
                        type="button"
                        title="Paste example URL"
                        onClick={() => setRepoUrl("https://github.com/encode/httpx")}
                        className="flex h-9 w-9 items-center justify-center rounded-full text-[#b8b8b8] transition hover:bg-white/[0.08] hover:text-white"
                      >
                        <Link2 className="h-4 w-4" />
                      </button>

                      <div className="flex items-center gap-2">
                        <div className="inline-flex items-center gap-2 rounded-full border border-white/[0.1] bg-[#2a2a2a]/90 px-3 py-1.5 text-xs font-medium text-[#e5e5e5]">
                          <span>Hybrid RAG</span>
                          <span className="rounded-full bg-white/[0.12] px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
                            NEW
                          </span>
                        </div>
                        <button
                          type="submit"
                          disabled={indexing || !repoUrl.trim()}
                          title="Analyze repository"
                          className="flex h-9 w-9 items-center justify-center rounded-full bg-white text-[#171717] transition hover:bg-[#e5e5e5] disabled:cursor-not-allowed disabled:bg-white/20 disabled:text-white/40"
                        >
                          {indexing ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <ArrowUp className="h-4 w-4" />
                          )}
                        </button>
                      </div>
                    </div>
                  </div>
                </form>

                {/* Centered Announcement Pill */}
                <div className="mt-7 flex justify-center">
                  <button
                    type="button"
                    onClick={() => {
                      setSidebarTab("examples");
                      setSidebarOpen(true);
                    }}
                    className="inline-flex flex-wrap items-center justify-center gap-2 rounded-full border border-white/[0.09] bg-[#1e1e1e]/90 px-4 py-2 text-xs transition hover:border-white/25 hover:bg-[#262626]"
                  >
                    <span className="font-semibold text-white">Hybrid Search</span>
                    <span className="text-[#9a9a9a]">
                      BM25 + Semantic vectors running locally in ChromaDB.
                    </span>
                    <span className="inline-flex items-center gap-1 font-medium text-white">
                      Try it <ArrowRight className="h-3 w-3" />
                    </span>
                  </button>
                </div>

                {/* Recent Repositories Strip ("Need inspiration?" area) */}
                {repos.length > 0 && (
                  <div className="mt-12">
                    <h3 className="mb-3 text-xl font-normal tracking-tight text-white">
                      Jump back into a repository
                    </h3>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      {repos.slice(0, 6).map((repo) => (
                        <button
                          key={repo.repo_id}
                          type="button"
                          onClick={() => selectRepo(repo)}
                          className="group rounded-2xl border border-white/[0.08] bg-[#1e1e1e]/90 p-4 text-left transition hover:border-white/25 hover:bg-[#242424]"
                        >
                          <div className="mb-3 flex items-center gap-3">
                            <RepoThumbnail
                              language={getPrimaryLanguage(repo.languages)}
                              label={repo.name}
                            />
                            <div className="min-w-0">
                              <div className="truncate text-sm font-medium text-white">
                                {repo.name}
                              </div>
                              <div className="truncate text-[11px] text-[#8e8e8e]">
                                {repo.owner} · {repo.file_count} files
                              </div>
                            </div>
                          </div>
                          <LanguageBar languages={repo.languages} showLegend={false} />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            /* Active Repo Workspace — 100% Consistent Stitch Aesthetic */
            <div className="flex min-h-0 flex-1 flex-col gap-3">
              {/* Single Sleek Floating Header with Integrated Hairline Language Bar */}
              <div className="stitch-surface relative overflow-hidden rounded-2xl px-5 py-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <RepoThumbnail
                      language={getPrimaryLanguage(activeRepo.languages)}
                      label={activeRepo.name}
                    />
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <h2 className="truncate text-[15px] font-semibold tracking-tight text-white">
                          {activeRepo.owner}
                          <span className="mx-1 font-normal text-[#666]">/</span>
                          {activeRepo.name}
                        </h2>
                        <span className="inline-flex items-center gap-1 rounded-full bg-white/[0.06] px-2 py-0.5 font-mono text-[10px] text-[#d4d4d4]">
                          <GitBranch className="h-3 w-3 text-[#9a9a9a]" />
                          {activeRepo.branch}
                        </span>
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-[#8e8e8e]">
                        <span>{activeRepo.file_count} files</span>
                        <span className="text-[#555]">·</span>
                        <span>{activeRepo.chunk_count.toLocaleString()} chunks</span>
                        <span className="text-[#555]">·</span>
                        <span>{activeRepo.size_mb} MB</span>
                        <span className="hidden text-[#555] sm:inline">·</span>
                        <span className="hidden text-[#7a7a7a] sm:inline">
                          {Object.entries(activeRepo.languages)
                            .sort((a, b) => b[1] - a[1])
                            .slice(0, 3)
                            .map(([lang]) => lang)
                            .join(", ")}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Pill Segmented Tabs + Quiet Controls */}
                  <div className="flex items-center gap-2">
                    <div className="flex rounded-full bg-white/[0.06] p-1">
                      <button
                        type="button"
                        onClick={() => setTab("chat")}
                        className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                          tab === "chat"
                            ? "bg-white text-[#171717] shadow-sm"
                            : "text-[#a3a3a3] hover:text-white"
                        }`}
                      >
                        <MessageSquare className="h-3.5 w-3.5" />
                        Chat
                      </button>
                      <button
                        type="button"
                        onClick={() => setTab("files")}
                        className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                          tab === "files"
                            ? "bg-white text-[#171717] shadow-sm"
                            : "text-[#a3a3a3] hover:text-white"
                        }`}
                      >
                        <FolderTree className="h-3.5 w-3.5" />
                        Files
                      </button>
                      <button
                        type="button"
                        onClick={() => setTab("overview")}
                        className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                          tab === "overview"
                            ? "bg-white text-[#171717] shadow-sm"
                            : "text-[#a3a3a3] hover:text-white"
                        }`}
                      >
                        <LayoutDashboard className="h-3.5 w-3.5" />
                        Overview
                      </button>
                    </div>

                    {tab === "chat" && messages.length > 0 && (
                      <button
                        type="button"
                        onClick={handleClearChat}
                        className="rounded-full border border-white/[0.09] px-3 py-1.5 text-xs text-[#a3a3a3] transition hover:bg-white/[0.08] hover:text-white"
                      >
                        Clear
                      </button>
                    )}
                  </div>
                </div>

                {/* Ultra-clean 3px hairline language bar along bottom edge */}
                <div className="absolute inset-x-0 bottom-0 flex h-[3px] w-full overflow-hidden bg-white/[0.03]">
                  {Object.entries(activeRepo.languages)
                    .sort((a, b) => b[1] - a[1])
                    .map(([lang, count]) => {
                      const total = Object.values(activeRepo.languages).reduce((s, n) => s + n, 0) || 1;
                      return (
                        <div
                          key={lang}
                          title={`${lang}: ${count} files`}
                          style={{
                            width: `${(count / total) * 100}%`,
                            backgroundColor: getLanguageColor(lang),
                          }}
                        />
                      );
                    })}
                </div>
              </div>

              {tab === "chat" ? (
                <div className="flex min-h-0 flex-1 gap-3">
                  {messages.length === 0 ? (
                    /* Seamless Stitch Hero Empty Chat (Matches Home Screen!) */
                    <section className="flex min-w-0 flex-1 flex-col overflow-y-auto px-4 py-6 lg:px-10">
                      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center animate-fade-in-up">
                        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                          <div>
                            <h3 className="text-3xl font-normal tracking-tight text-white sm:text-4xl">
                              Ask about {activeRepo.name}..
                            </h3>
                            <p className="mt-1.5 text-xs text-[#8e8e8e]">
                              Hybrid BM25 + semantic retrieval across {activeRepo.chunk_count.toLocaleString()} indexed chunks.
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => setTab("files")}
                            className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.12] bg-white/[0.04] px-3.5 py-1.5 text-xs font-medium text-[#d4d4d4] transition hover:bg-white/[0.1] hover:text-white"
                          >
                            <FolderTree className="h-3.5 w-3.5" />
                            Browse {activeRepo.file_count} files
                          </button>
                        </div>

                        {/* Signature Glowing Composer */}
                        <form
                          onSubmit={(e) => {
                            e.preventDefault();
                            handleAsk();
                          }}
                          className="stitch-prompt-shell"
                        >
                          <div className="stitch-prompt-inner flex min-h-[168px] flex-col justify-between p-5">
                            <textarea
                              ref={chatInputRef}
                              rows={3}
                              value={question}
                              onChange={(e) => setQuestion(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter" && !e.shiftKey) {
                                  e.preventDefault();
                                  handleAsk();
                                }
                              }}
                              placeholder={`Ask anything about ${activeRepo.owner}/${activeRepo.name}...`}
                              className="w-full resize-none bg-transparent text-[15px] text-white placeholder-[#8e8e8e] focus:outline-none"
                            />
                            <div className="flex items-center justify-between gap-2 pt-3">
                              <span className="text-[11px] text-[#777]">
                                Enter to send · Shift+Enter for new line
                              </span>
                              <div className="flex items-center gap-2">
                                <span className="rounded-full border border-white/[0.08] bg-white/[0.05] px-3 py-1 text-[11px] font-medium text-[#d4d4d4]">
                                  Hybrid RAG
                                </span>
                                <button
                                  type="submit"
                                  disabled={asking || !question.trim()}
                                  className="flex h-9 w-9 items-center justify-center rounded-full bg-white text-[#171717] transition hover:bg-[#e5e5e5] disabled:cursor-not-allowed disabled:bg-white/20 disabled:text-white/40"
                                >
                                  {asking ? (
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                  ) : (
                                    <ArrowUp className="h-4 w-4" />
                                  )}
                                </button>
                              </div>
                            </div>
                          </div>
                        </form>

                        {/* Sleek Floating Quick Action Pills */}
                        <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                          {QUICK_ACTIONS.map((action) => {
                            const Icon = action.icon;
                            return (
                              <button
                                key={action.title}
                                type="button"
                                onClick={() => handleAsk(action.prompt)}
                                className="stitch-surface stitch-card-hover flex items-start gap-3 rounded-2xl p-3.5 text-left"
                              >
                                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-white/[0.06] text-[#d4d4d4]">
                                  <Icon className="h-4 w-4" />
                                </div>
                                <div className="min-w-0">
                                  <div className="text-xs font-medium text-white">
                                    {action.title}
                                  </div>
                                  <p className="mt-0.5 truncate text-[11px] text-[#8e8e8e]">
                                    {action.prompt}
                                  </p>
                                </div>
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    </section>
                  ) : (
                    /* Open Editorial Chat Directly on the Canvas (No Box-in-Box!) */
                    <>
                      <section className="flex min-w-0 flex-1 flex-col">
                        <div className="flex-1 overflow-y-auto px-2 py-5 lg:px-8">
                          <div className="mx-auto max-w-4xl space-y-6">
                            {messages.map((msg, idx) => {
                              const isUser = msg.role === "user";

                              if (isUser) {
                                return (
                                  <div
                                    key={idx}
                                    className="flex justify-end animate-fade-in-up"
                                  >
                                    <div className="max-w-[80%] rounded-2xl rounded-tr-md border border-white/[0.1] bg-[#2a2a2a]/95 px-4 py-3 text-[13.5px] leading-6 text-white shadow-lg shadow-black/25">
                                      {msg.content}
                                    </div>
                                  </div>
                                );
                              }

                              return (
                                <article
                                  key={idx}
                                  className="group animate-fade-in-up space-y-2.5"
                                >
                                  <div className="flex items-center justify-between gap-2">
                                    <div className="flex items-center gap-2.5">
                                      <div className="flex h-6 w-6 items-center justify-center rounded-full border border-white/15 bg-white/[0.08] text-white">
                                        <Sparkles className="h-3 w-3" />
                                      </div>
                                      <span className="text-xs font-medium text-white">
                                        CodeMind
                                      </span>
                                      {msg.search_query && (
                                        <span
                                          title="Search query sent to Hybrid RAG"
                                          className="hidden items-center gap-1 rounded-full bg-white/[0.05] px-2.5 py-0.5 font-mono text-[10px] text-[#8e8e8e] sm:inline-flex"
                                        >
                                          <Search className="h-2.5 w-2.5" />
                                          <span className="max-w-[210px] truncate">
                                            {msg.search_query}
                                          </span>
                                        </span>
                                      )}
                                    </div>

                                    <button
                                      type="button"
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        handleCopyAnswer(msg.content, idx);
                                      }}
                                      className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] text-[#8e8e8e] opacity-70 transition hover:bg-white/[0.08] hover:text-white group-hover:opacity-100"
                                    >
                                      {copiedMsgIdx === idx ? (
                                        <Check className="h-3 w-3 text-emerald-400" />
                                      ) : (
                                        <Copy className="h-3 w-3" />
                                      )}
                                      <span>{copiedMsgIdx === idx ? "Copied" : "Copy"}</span>
                                    </button>
                                  </div>

                                  <div className="pl-8">
                                    <MessageContent content={msg.content} />

                                    {msg.sources.length > 0 && (
                                      <div className="mt-3.5 flex flex-wrap gap-1.5">
                                        {msg.sources.map((src, sIdx) => (
                                          <button
                                            key={`${src.file_path}-${sIdx}`}
                                            type="button"
                                            title="Open file in Files tab"
                                            onClick={() =>
                                              handleJumpToFile(src.file_path, src.language)
                                            }
                                            className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.09] bg-[#1f1f1f] px-2.5 py-1 font-mono text-[11px] text-[#d4d4d4] transition hover:border-white/30 hover:bg-[#2a2a2a] hover:text-white"
                                          >
                                            <span
                                              className="h-1.5 w-1.5 rounded-full"
                                              style={{ backgroundColor: getLanguageColor(src.language) }}
                                            />
                                            <span className="max-w-[160px] truncate">
                                              {src.file_path}
                                            </span>
                                            {src.start_line > 0 && (
                                              <span className="text-[#7a7a7a]">
                                                :{src.start_line}-{src.end_line}
                                              </span>
                                            )}
                                          </button>
                                        ))}
                                      </div>
                                    )}
                                  </div>
                                </article>
                              );
                            })}

                            {asking && (
                              <div className="flex items-start gap-2.5 pl-0 animate-fade-in-up">
                                <div className="flex h-6 w-6 items-center justify-center rounded-full border border-white/15 bg-white/[0.08]">
                                  <Loader2 className="h-3 w-3 animate-spin text-white" />
                                </div>
                                <div className="space-y-1.5 pt-0.5">
                                  <div className="text-xs text-[#b8b8b8]">
                                    Thinking across {activeRepo.name}...
                                  </div>
                                  <div className="relative h-1 w-48 overflow-hidden rounded-full bg-white/[0.08]">
                                    <div className="absolute inset-y-0 left-0 w-1/2 rounded-full bg-gradient-to-r from-transparent via-white/75 to-transparent animate-shimmer" />
                                  </div>
                                </div>
                              </div>
                            )}
                            <div ref={chatEndRef} />
                          </div>
                        </div>

                        {/* Floating Glowing Bottom Composer */}
                        <form
                          onSubmit={(e) => {
                            e.preventDefault();
                            handleAsk();
                          }}
                          className="px-2 pb-1 pt-2 lg:px-8"
                        >
                          <div className="stitch-prompt-shell-sm mx-auto max-w-4xl">
                            <div className="stitch-prompt-inner-sm flex items-end gap-2 px-4 py-2.5">
                              <textarea
                                ref={chatInputRef}
                                rows={1}
                                value={question}
                                onChange={(e) => {
                                  setQuestion(e.target.value);
                                  e.target.style.height = "auto";
                                  e.target.style.height = `${Math.min(e.target.scrollHeight, 130)}px`;
                                }}
                                onKeyDown={(e) => {
                                  if (e.key === "Enter" && !e.shiftKey) {
                                    e.preventDefault();
                                    handleAsk();
                                  }
                                }}
                                placeholder={`Follow up on ${activeRepo.name}...`}
                                className="max-h-32 flex-1 resize-none bg-transparent py-1 text-sm text-white placeholder-[#8e8e8e] focus:outline-none"
                              />
                              <span className="hidden rounded-full border border-white/[0.08] bg-white/[0.05] px-2.5 py-1 text-[10px] font-medium text-[#c9c9c9] sm:inline-flex">
                                Hybrid RAG
                              </span>
                              <button
                                type="submit"
                                disabled={asking || !question.trim()}
                                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-[#171717] transition hover:bg-[#e5e5e5] disabled:cursor-not-allowed disabled:bg-white/20 disabled:text-white/40"
                              >
                                <ArrowUp className="h-4 w-4" />
                              </button>
                            </div>
                          </div>
                        </form>
                      </section>
                    </>
                  )}
                </div>
              ) : tab === "files" ? (
                <FileExplorer
                  files={files}
                  selectedFile={selectedFile}
                  loadingFile={loadingFile}
                  onOpenFile={handleOpenFile}
                />
              ) : (
                <OverviewTab
                  repo={activeRepo}
                  indexing={indexing}
                  onReindex={() => handleIndex(activeRepo.clone_url, true)}
                  onDelete={() => handleDeleteRepo(activeRepo.repo_id)}
                />
              )}
            </div>
          )}
        </main>
      </div>

      <AddRepoModal
        open={addModalOpen}
        indexing={indexing}
        onClose={() => setAddModalOpen(false)}
        onSubmit={handleIndex}
      />
    </div>
  );
}
