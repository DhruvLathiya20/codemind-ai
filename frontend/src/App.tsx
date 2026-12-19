import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Code2,
  FileCode2,
  FolderGit2,
  FolderTree,
  GitBranch,
  Loader2,
  MessageSquare,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  clearChatHistory,
  deleteRepository,
  fetchChatHistory,
  fetchFileContent,
  fetchRepoFiles,
  fetchRepos,
  indexRepository,
  sendChatQuestion,
} from "./api";
import { CodeBlock } from "./components/CodeBlock";
import { MessageContent } from "./components/MessageContent";
import type { ChatMessage, RepoFile, RepoSummary, SourceReference } from "./types";

const STARTER_PROMPTS = [
  "Explain the project architecture",
  "Where is the main entry point?",
  "List the important functions or API endpoints",
  "Suggest improvements or potential bugs",
];

function formatLineRange(source: SourceReference): string {
  if (source.start_line > 0 && source.end_line >= source.start_line) {
    return `L${source.start_line}–L${source.end_line}`;
  }
  return "Lines unknown";
}

export default function App() {
  const [repos, setRepos] = useState<RepoSummary[]>([]);
  const [activeRepo, setActiveRepo] = useState<RepoSummary | null>(null);
  const [repoUrl, setRepoUrl] = useState("");
  const [indexing, setIndexing] = useState(false);

  const [tab, setTab] = useState<"chat" | "files">("chat");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [activeSources, setActiveSources] = useState<SourceReference[]>([]);

  const [files, setFiles] = useState<RepoFile[]>([]);
  const [selectedFile, setSelectedFile] = useState<{
    path: string;
    language: string;
    content: string;
  } | null>(null);
  const [loadingFile, setLoadingFile] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadRepos();
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, asking]);

  async function loadRepos() {
    try {
      const data = await fetchRepos();
      setRepos(data.repos);
      if (data.repos.length > 0 && !activeRepo) {
        await selectRepo(data.repos[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load repositories.");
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

      // Show sources from the latest assistant answer
      const lastAssistant = [...historyData.messages]
        .reverse()
        .find((m) => m.role === "assistant" && m.sources.length > 0);
      setActiveSources(lastAssistant ? lastAssistant.sources : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load repository details.");
    }
  }

  async function handleIndex(urlToIndex: string, overwrite = false) {
    const trimmed = urlToIndex.trim();
    if (!trimmed) return;

    setError(null);
    setIndexing(true);

    try {
      const summary = await indexRepository(trimmed, overwrite);
      setRepoUrl("");
      const data = await fetchRepos();
      setRepos(data.repos);
      await selectRepo(summary);
      setTab("chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Indexing failed.");
    } finally {
      setIndexing(false);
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
        setActiveSources([]);
        setSelectedFile(null);
      }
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
    setAsking(true);

    const userMessage: ChatMessage = { role: "user", content: prompt, sources: [] };
    setMessages((prev) => [...prev, userMessage]);

    try {
      const result = await sendChatQuestion(activeRepo.repo_id, prompt);
      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: result.answer,
        sources: result.sources,
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setActiveSources(result.sources);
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
      setActiveSources([]);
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

  return (
    <div className="flex h-screen overflow-hidden bg-[#0d1117] text-[#e6edf3]">
      {/* Left Sidebar */}
      <aside className="flex w-72 shrink-0 flex-col border-r border-[#21262d] bg-[#11161d]">
        <div className="flex items-center gap-2.5 border-b border-[#21262d] px-4 py-3.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md border border-[#30363d] bg-[#161b22] text-[#58a6ff]">
            <Code2 className="h-4.5 w-4.5" />
          </div>
          <div>
            <h1 className="text-sm font-semibold text-white">CodeMind AI</h1>
            <p className="text-[11px] text-[#8b949e]">Local-First RAG Assistant</p>
          </div>
        </div>

        {/* GitHub URL Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleIndex(repoUrl);
          }}
          className="space-y-2 border-b border-[#21262d] p-3"
        >
          <label className="block text-[11px] font-medium uppercase tracking-wide text-[#8b949e]">
            Add Public Repository
          </label>
          <input
            type="url"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            placeholder="https://github.com/owner/repo"
            className="w-full rounded-md border border-[#30363d] bg-[#0d1117] px-2.5 py-2 text-xs text-white placeholder-[#6e7681] focus:border-[#58a6ff] focus:outline-none"
          />
          <button
            type="submit"
            disabled={indexing || !repoUrl.trim()}
            className="flex w-full items-center justify-center gap-2 rounded-md bg-[#238636] px-3 py-2 text-xs font-medium text-white hover:bg-[#2ea043] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {indexing ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>Indexing repository...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-3.5 w-3.5" />
                <span>Analyze Repository</span>
              </>
            )}
          </button>
        </form>

        {/* Recent Repositories */}
        <div className="flex-1 overflow-y-auto p-3">
          <div className="mb-2 text-[11px] font-medium uppercase tracking-wide text-[#8b949e]">
            Indexed Repositories ({repos.length})
          </div>
          {repos.length === 0 ? (
            <p className="rounded-md border border-dashed border-[#30363d] p-3 text-xs text-[#6e7681]">
              No repositories indexed yet. Paste a public GitHub URL above to begin.
            </p>
          ) : (
            <div className="space-y-1">
              {repos.map((repo) => {
                const isActive = activeRepo?.repo_id === repo.repo_id;
                return (
                  <div
                    key={repo.repo_id}
                    className={`group flex items-center justify-between rounded-md border px-2.5 py-2 text-xs ${
                      isActive
                        ? "border-[#388bfd]/50 bg-[#1f6feb]/10 text-white"
                        : "border-transparent text-[#c9d1d9] hover:bg-[#161b22]"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => selectRepo(repo)}
                      className="flex min-w-0 flex-1 items-center gap-2 text-left"
                    >
                      <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-[#8b949e]" />
                      <div className="min-w-0">
                        <div className="truncate font-medium">
                          {repo.owner}/{repo.name}
                        </div>
                        <div className="text-[11px] text-[#8b949e]">
                          {repo.file_count} files · {repo.chunk_count} chunks
                        </div>
                      </div>
                    </button>

                    <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100">
                      <button
                        type="button"
                        title="Re-index repository"
                        onClick={() => handleIndex(repo.clone_url, true)}
                        className="rounded p-1 text-[#8b949e] hover:bg-[#21262d] hover:text-white"
                      >
                        <RefreshCw className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        title="Delete repository"
                        onClick={() => handleDeleteRepo(repo.repo_id)}
                        className="rounded p-1 text-[#8b949e] hover:bg-[#21262d] hover:text-red-400"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex min-w-0 flex-1 flex-col">
        {error && (
          <div className="flex items-center gap-2 border-b border-red-900/60 bg-red-950/40 px-4 py-2 text-xs text-red-300">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span className="flex-1">{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              className="text-red-200 hover:text-white"
            >
              Dismiss
            </button>
          </div>
        )}

        {!activeRepo ? (
          <div className="flex flex-1 flex-col items-center justify-center px-6 text-center">
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-lg border border-[#30363d] bg-[#161b22] text-[#58a6ff]">
              <FolderGit2 className="h-6 w-6" />
            </div>
            <h2 className="text-xl font-semibold text-white">
              Ask questions about any public GitHub repo
            </h2>
            <p className="mt-2 max-w-md text-sm text-[#8b949e]">
              Paste a GitHub URL in the sidebar. CodeMind AI clones it safely, indexes source
              code with local embeddings + ChromaDB, and answers with exact file references.
            </p>
          </div>
        ) : (
          <>
            {/* Repo Overview Header */}
            <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#21262d] bg-[#0d1117] px-5 py-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="truncate text-sm font-semibold text-white">
                    {activeRepo.owner}/{activeRepo.name}
                  </h2>
                  <span className="inline-flex items-center gap-1 rounded border border-[#30363d] bg-[#161b22] px-1.5 py-0.5 text-[11px] text-[#8b949e]">
                    <GitBranch className="h-3 w-3" />
                    {activeRepo.branch}
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-[#8b949e]">
                  <span>{activeRepo.file_count} files</span>
                  <span>·</span>
                  <span>{activeRepo.chunk_count} chunks</span>
                  <span>·</span>
                  <span>{activeRepo.size_mb} MB</span>
                  {Object.entries(activeRepo.languages)
                    .slice(0, 5)
                    .map(([lang, count]) => (
                      <span
                        key={lang}
                        className="rounded bg-[#161b22] px-1.5 py-0.5 font-mono text-[#c9d1d9]"
                      >
                        {lang}: {count}
                      </span>
                    ))}
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setTab("chat")}
                  className={`flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium ${
                    tab === "chat"
                      ? "border-[#388bfd]/60 bg-[#1f6feb]/15 text-[#58a6ff]"
                      : "border-[#30363d] text-[#c9d1d9] hover:bg-[#161b22]"
                  }`}
                >
                  <MessageSquare className="h-3.5 w-3.5" />
                  Chat
                </button>
                <button
                  type="button"
                  onClick={() => setTab("files")}
                  className={`flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium ${
                    tab === "files"
                      ? "border-[#388bfd]/60 bg-[#1f6feb]/15 text-[#58a6ff]"
                      : "border-[#30363d] text-[#c9d1d9] hover:bg-[#161b22]"
                  }`}
                >
                  <FolderTree className="h-3.5 w-3.5" />
                  Files ({files.length})
                </button>
                {tab === "chat" && messages.length > 0 && (
                  <button
                    type="button"
                    onClick={handleClearChat}
                    className="rounded-md border border-[#30363d] px-2.5 py-1.5 text-xs text-[#8b949e] hover:bg-[#161b22] hover:text-white"
                  >
                    Clear Chat
                  </button>
                )}
              </div>
            </header>

            {tab === "chat" ? (
              <div className="flex min-h-0 flex-1">
                {/* Chat Stream */}
                <section className="flex min-w-0 flex-1 flex-col">
                  <div className="flex-1 overflow-y-auto px-6 py-5">
                    {messages.length === 0 ? (
                      <div className="mx-auto max-w-xl py-10 text-center">
                        <h3 className="text-base font-medium text-white">
                          Ready to explore {activeRepo.name}
                        </h3>
                        <p className="mt-1 text-xs text-[#8b949e]">
                          Ask anything about functions, flows, architecture, or improvements.
                        </p>
                        <div className="mt-5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {STARTER_PROMPTS.map((prompt) => (
                            <button
                              key={prompt}
                              type="button"
                              onClick={() => handleAsk(prompt)}
                              className="rounded-md border border-[#30363d] bg-[#161b22] px-3 py-2.5 text-left text-xs text-[#c9d1d9] hover:border-[#58a6ff]/60 hover:text-white"
                            >
                              {prompt}
                            </button>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <div className="mx-auto max-w-3xl space-y-5">
                        {messages.map((msg, idx) => (
                          <div
                            key={idx}
                            onClick={() => {
                              if (msg.sources.length > 0) setActiveSources(msg.sources);
                            }}
                            className={`rounded-lg border p-4 ${
                              msg.role === "user"
                                ? "ml-10 border-[#30363d] bg-[#161b22]"
                                : "cursor-pointer border-[#21262d] bg-[#11161d] hover:border-[#30363d]"
                            }`}
                          >
                            <div className="mb-1.5 flex items-center justify-between text-[11px] font-medium uppercase tracking-wide text-[#8b949e]">
                              <span>{msg.role === "user" ? "You" : "CodeMind AI"}</span>
                              {msg.sources.length > 0 && (
                                <span className="text-[#58a6ff]">
                                  {msg.sources.length} source{msg.sources.length > 1 ? "s" : ""}
                                </span>
                              )}
                            </div>
                            <MessageContent content={msg.content} />
                          </div>
                        ))}

                        {asking && (
                          <div className="flex items-center gap-2 rounded-lg border border-[#21262d] bg-[#11161d] p-4 text-xs text-[#8b949e]">
                            <Loader2 className="h-4 w-4 animate-spin text-[#58a6ff]" />
                            <span>Searching code and generating answer...</span>
                          </div>
                        )}
                        <div ref={chatEndRef} />
                      </div>
                    )}
                  </div>

                  {/* Question Input */}
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleAsk();
                    }}
                    className="border-t border-[#21262d] bg-[#0d1117] px-6 py-3"
                  >
                    <div className="mx-auto flex max-w-3xl items-center gap-2 rounded-md border border-[#30363d] bg-[#161b22] px-3 py-2 focus-within:border-[#58a6ff]">
                      <input
                        type="text"
                        value={question}
                        onChange={(e) => setQuestion(e.target.value)}
                        placeholder={`Ask a question about ${activeRepo.name}...`}
                        className="flex-1 bg-transparent text-sm text-white placeholder-[#6e7681] focus:outline-none"
                      />
                      <button
                        type="submit"
                        disabled={asking || !question.trim()}
                        className="flex h-8 w-8 items-center justify-center rounded-md bg-[#1f6feb] text-white hover:bg-[#388bfd] disabled:cursor-not-allowed disabled:opacity-40"
                      >
                        <Send className="h-4 w-4" />
                      </button>
                    </div>
                  </form>
                </section>

                {/* Right Panel: Source References */}
                <aside className="hidden w-96 shrink-0 flex-col border-l border-[#21262d] bg-[#11161d] lg:flex">
                  <div className="border-b border-[#21262d] px-4 py-3 text-xs font-semibold uppercase tracking-wide text-[#8b949e]">
                    Source References ({activeSources.length})
                  </div>
                  <div className="flex-1 space-y-3 overflow-y-auto p-3">
                    {activeSources.length === 0 ? (
                      <p className="p-2 text-xs text-[#6e7681]">
                        Ask a question to inspect the exact repository files and line ranges used
                        for the answer.
                      </p>
                    ) : (
                      activeSources.map((src, idx) => (
                        <div
                          key={`${src.file_path}-${src.start_line}-${idx}`}
                          className="rounded-md border border-[#30363d] bg-[#0d1117] p-2.5"
                        >
                          <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                            <span className="flex min-w-0 items-center gap-1.5 font-mono text-[#58a6ff]">
                              <FileCode2 className="h-3.5 w-3.5 shrink-0" />
                              <span className="truncate">{src.file_path}</span>
                            </span>
                            <span className="shrink-0 rounded bg-[#161b22] px-1.5 py-0.5 text-[10px] text-[#8b949e]">
                              {formatLineRange(src)}
                            </span>
                          </div>
                          <CodeBlock code={src.snippet} language={src.language} />
                        </div>
                      ))
                    )}
                  </div>
                </aside>
              </div>
            ) : (
              /* File Explorer Tab */
              <div className="flex min-h-0 flex-1">
                <aside className="w-72 shrink-0 overflow-y-auto border-r border-[#21262d] bg-[#11161d] p-2">
                  {files.map((file) => {
                    const isSelected = selectedFile?.path === file.file_path;
                    return (
                      <button
                        key={file.file_path}
                        type="button"
                        onClick={() => handleOpenFile(file)}
                        className={`flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left font-mono text-xs ${
                          isSelected
                            ? "bg-[#1f6feb]/15 text-[#58a6ff]"
                            : "text-[#c9d1d9] hover:bg-[#161b22]"
                        }`}
                      >
                        <FileCode2 className="h-3.5 w-3.5 shrink-0 text-[#8b949e]" />
                        <span className="truncate">{file.file_path}</span>
                      </button>
                    );
                  })}
                </aside>

                <section className="flex-1 overflow-y-auto p-5">
                  {loadingFile ? (
                    <div className="flex items-center gap-2 text-xs text-[#8b949e]">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span>Loading file...</span>
                    </div>
                  ) : selectedFile ? (
                    <div>
                      <div className="mb-2 font-mono text-xs text-[#58a6ff]">
                        {selectedFile.path}
                      </div>
                      <CodeBlock code={selectedFile.content} language={selectedFile.language} />
                    </div>
                  ) : (
                    <div className="py-12 text-center text-xs text-[#8b949e]">
                      Select a file from the left panel to preview its source code.
                    </div>
                  )}
                </section>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
