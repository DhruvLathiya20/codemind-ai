export interface RepoSummary {
  repo_id: string;
  owner: string;
  name: string;
  clone_url: string;
  branch: string;
  size_mb: number;
  file_count: number;
  chunk_count: number;
  languages: Record<string, number>;
  status: string;
  indexed_at?: string;
}

export interface RepoFile {
  file_name: string;
  file_path: string;
  language: string;
  size_kb: number;
}

export interface SourceReference {
  file_name: string;
  file_path: string;
  language: string;
  start_line: number;
  end_line: number;
  snippet: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources: SourceReference[];
  search_query?: string;
}

export interface IndexingProgressState {
  active: boolean;
  repo_url: string;
  stage: string;
  message: string;
  current: number;
  total: number;
  percent: number;
}
