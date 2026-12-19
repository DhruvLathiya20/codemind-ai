export const LANGUAGE_COLORS: Record<string, string> = {
  python: "#3572A5",
  javascript: "#f1e05a",
  typescript: "#3178c6",
  java: "#b07219",
  c: "#7b8491",
  cpp: "#f34b7d",
  go: "#00ADD8",
  php: "#4F5D95",
  ruby: "#CC342D",
  html: "#e34c26",
  css: "#663399",
  sql: "#e38c00",
  json: "#9ca3af",
  yaml: "#cb171e",
  markdown: "#38bdf8",
};

export function getLanguageColor(language: string): string {
  return LANGUAGE_COLORS[language.toLowerCase()] || "#64748b";
}

export function formatTimeAgo(isoDate?: string): string {
  if (!isoDate) return "Recently";
  const diffMs = Date.now() - new Date(isoDate).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}
