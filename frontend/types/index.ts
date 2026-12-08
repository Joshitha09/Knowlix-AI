export interface UserProfile {
  id: string;
  email: string;
  full_name?: string;
  created_at?: string;
}

export interface DocumentItem {
  id: string;
  user_id: string;
  filename: string;
  file_type: string;
  file_size: number;
  storage_path?: string;
  status: 'UPLOADING' | 'PROCESSING' | 'EMBEDDING' | 'INDEXING' | 'COMPLETED' | 'FAILED';
  error_message?: string;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentStatus {
  id: string;
  filename: string;
  status: string;
  error_message?: string;
  chunk_count: number;
  updated_at: string;
  steps: Record<string, boolean>;
}

export interface Citation {
  document_name: string;
  page_number: number;
  document_id: string;
  chunk_id?: string;
  snippet?: string;
}

export interface QueryResponse {
  query: string;
  answer: string;
  citations: Citation[];
  conversation_id: string;
  message_id?: string;
  agent_steps: string[];
}

export interface MessageItem {
  id: string;
  conversation_id: string;
  user_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations: Citation[];
  created_at: string;
}

export interface SummarizeResponse {
  document_id: string;
  filename: string;
  mode: 'concise' | 'detailed';
  summary: string;
  key_points: string[];
  agent_steps: string[];
  chunk_count: number;
}

export interface ConversationItem {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages?: MessageItem[];
}
