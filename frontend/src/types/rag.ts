export interface DocumentItem {
  id: string;
  filename: string;
  page_count: number;
  status: string;
  created_at: string;
}

export interface Citation {
  page_number: number;
  section_title: string;
  snippet: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
}
