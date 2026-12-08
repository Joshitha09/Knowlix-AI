import axios from 'axios';
import { supabase } from './supabase';
import { DocumentItem, DocumentStatus, QueryResponse, ConversationItem, SummarizeResponse } from '../types';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 300000, // 5 minutes — upload + embedding pipeline can be slow on first run
});

// Interceptor to attach Supabase session JWT bearer token
apiClient.interceptors.request.use(async (config) => {
  try {
    const { data: { session } } = await supabase.auth.getSession();
    if (session?.access_token) {
      config.headers.Authorization = `Bearer ${session.access_token}`;
    } else {
      // Fallback bearer token for local development mode
      config.headers.Authorization = `Bearer test-token`;
    }
  } catch (e) {
    config.headers.Authorization = `Bearer test-token`;
  }
  return config;
}, (error) => {
  return Promise.reject(error);
});

export const api = {
  // Health
  checkHealth: async () => {
    const res = await apiClient.get('/health');
    return res.data;
  },

  // Documents
  uploadDocument: async (file: File): Promise<DocumentItem> => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await apiClient.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return res.data;
  },

  getDocuments: async (): Promise<DocumentItem[]> => {
    const res = await apiClient.get('/documents');
    return res.data;
  },

  getDocumentStatus: async (documentId: string): Promise<DocumentStatus> => {
    const res = await apiClient.get(`/documents/${documentId}/status`);
    return res.data;
  },

  deleteDocument: async (documentId: string): Promise<void> => {
    await apiClient.delete(`/documents/${documentId}`);
  },

  // Query & RAG
  query: async (queryText: string, conversationId?: string): Promise<QueryResponse> => {
    const res = await apiClient.post('/query', {
      query: queryText,
      conversation_id: conversationId,
    });
    return res.data;
  },

  // Summarization
  summarizeDocument: async (documentId: string, mode: 'concise' | 'detailed'): Promise<SummarizeResponse> => {
    const res = await apiClient.post('/summarize', {
      document_id: documentId,
      mode,
    });
    return res.data;
  },

  // Conversations
  getConversations: async (): Promise<ConversationItem[]> => {
    const res = await apiClient.get('/conversations');
    return res.data;
  },

  getConversationDetails: async (id: string): Promise<ConversationItem> => {
    const res = await apiClient.get(`/conversations/${id}`);
    return res.data;
  },

  deleteConversation: async (id: string): Promise<void> => {
    await apiClient.delete(`/conversations/${id}`);
  },
};
