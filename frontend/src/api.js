async function request(url, options = {}) {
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

export function checkHealth() {
  return request("/api/health");
}

export function fetchRepos() {
  return request("/api/repos");
}

export function fetchIndexingProgress() {
  return request("/api/repos/progress");
}

export function indexRepository(url, overwrite = false) {
  return request("/api/repos/index", {
    method: "POST",
    body: JSON.stringify({ url, overwrite }),
  });
}

export function deleteRepository(repoId) {
  return request(`/api/repos/${encodeURIComponent(repoId)}`, {
    method: "DELETE",
  });
}

export function fetchRepoFiles(repoId) {
  return request(`/api/repos/${encodeURIComponent(repoId)}/files`);
}

export function fetchFileContent(repoId, filePath) {
  const encoded = encodeURIComponent(filePath);
  return request(`/api/repos/${encodeURIComponent(repoId)}/file?path=${encoded}`);
}

export function fetchChatHistory(repoId) {
  return request(`/api/repos/${encodeURIComponent(repoId)}/chat`);
}

export function sendChatQuestion(repoId, question) {
  return request(`/api/repos/${encodeURIComponent(repoId)}/chat`, {
    method: "POST",
    body: JSON.stringify({ question, k: 8 }),
  });
}

export function clearChatHistory(repoId) {
  return request(`/api/repos/${encodeURIComponent(repoId)}/chat`, {
    method: "DELETE",
  });
}
