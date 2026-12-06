export type DocumentStatus =
  | "queued"
  | "processing"
  | "needs_review"
  | "reviewed"
  | "failed";

export interface User {
  id: number;
  email: string;
  name: string;
  created_at: string;
}

export interface AuthStatus {
  setup_required: boolean;
  user: User | null;
}

export interface LineItem {
  id?: number;
  description: string;
  quantity: number | null;
  unit_price: number | null;
  amount: number | null;
  tax_amount: number | null;
}

export interface ExtractionMeta {
  confidence?: number;
  parser_confidence?: number;
  text_source?: string;
  ocr_engine?: string;
  docling_used?: boolean;
  llm_used?: boolean;
  warnings?: string[];
  parser_warnings?: string[];
  fields?: Record<string, boolean>;
  native_chars?: number;
  pages?: number;
  text_chars?: number;
  duration_ms?: number;
}

export interface DocumentRecord {
  id: number;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  status: DocumentStatus;
  vendor: string | null;
  doc_date: string | null;
  currency: string;
  subtotal: number | null;
  tax: number | null;
  total: number | null;
  invoice_number: string | null;
  category: string | null;
  notes: string | null;
  raw_text: string | null;
  extraction_meta: ExtractionMeta | null;
  error: string | null;
  created_at: string;
  updated_at: string;
  processed_at: string | null;
  line_items: LineItem[];
}

export interface DocumentListResponse {
  items: DocumentRecord[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface VendorCount {
  vendor: string;
  count: number;
  total: number;
}

export interface Stats {
  total_documents: number;
  needs_review: number;
  reviewed: number;
  processing: number;
  failed: number;
  month_spend: number;
  month_documents: number;
  currency: string;
  top_vendors: VendorCount[];
}

export interface Capability {
  name: string;
  available: boolean;
  detail: string;
}

export interface SystemInfo {
  name: string;
  version: string;
  environment: string;
  capabilities: Capability[];
  max_upload_mb: number;
  session_days: number;
  ollama_model: string | null;
  storage_bytes: number;
  document_count: number;
}

export interface DocumentUpdate {
  vendor?: string | null;
  doc_date?: string | null;
  currency?: string;
  subtotal?: number | null;
  tax?: number | null;
  total?: number | null;
  invoice_number?: string | null;
  category?: string | null;
  notes?: string | null;
  status?: DocumentStatus;
  line_items?: LineItem[];
}

export type ExportFormat = "csv" | "quickbooks" | "xero";
