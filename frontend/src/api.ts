import type {
  ChatMessage,
  IndexingProgressState,
  RepoFile,
  RepoSummary,
  SourceReference,
} from "./types";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const message = data?.detail || `Request failed (${response.status})`;
    throw new Error(message);
  }

  return response.json();
}

export function checkHealth(): Promise<{ status: string; service: string }> {
  return request("/api/health");
}

export function fetchRepos(): Promise<{ repos: RepoSummary[] }> {
  return request("/api/repos");
}

export function fetchIndexingProgress(): Promise<IndexingProgressState> {
  return request("/api/repos/progress");
}

export function indexRepository(url: string, overwrite = false): Promise<RepoSummary> {
  return request("/api/repos/index", {
    method: "POST",
    body: JSON.stringify({ url, overwrite }),
  });
}

export function deleteRepository(repoId: string): Promise<{ deleted: boolean }> {
  return request(`/api/repos/${encodeURIComponent(repoId)}`, {
    method: "DELETE",
  });
}

export function fetchRepoFiles(repoId: string): Promise<{ files: RepoFile[] }> {
  return request(`/api/repos/${encodeURIComponent(repoId)}/files`);
}

export function fetchFileContent(
  repoId: string,
  filePath: string
): Promise<{ file_path: string; content: string }> {
  const encoded = encodeURIComponent(filePath);
  return request(`/api/repos/${encodeURIComponent(repoId)}/file?path=${encoded}`);
}

export function fetchChatHistory(repoId: string): Promise<{ messages: ChatMessage[] }> {
  return request(`/api/repos/${encodeURIComponent(repoId)}/chat`);
}

export function sendChatQuestion(
  repoId: string,
  question: string
): Promise<{ answer: string; sources: SourceReference[]; search_query: string }> {
  return request(`/api/repos/${encodeURIComponent(repoId)}/chat`, {
    method: "POST",
    body: JSON.stringify({ question, k: 8 }),
  });
}

export function clearChatHistory(repoId: string): Promise<{ cleared: boolean }> {
  return request(`/api/repos/${encodeURIComponent(repoId)}/chat`, {
    method: "DELETE",
  });
}
