export type SectionSlug =
  | "overview"
  | "background"
  | "key-findings"
  | "ideas-discussion"
  | "conclusion";

export const SECTION_ORDER: SectionSlug[] = [
  "overview",
  "background",
  "key-findings",
  "ideas-discussion",
  "conclusion",
];

export const SECTION_TITLES: Record<SectionSlug, string> = {
  overview: "Overview",
  background: "Background",
  "key-findings": "Key Findings",
  "ideas-discussion": "Ideas Discussion",
  conclusion: "Conclusion",
};

export interface MainDocument {
  id: string;
  project_id: string;
  created_at: string;
  updated_at: string;
}

export interface Section {
  id: string;
  main_document_id: string;
  section_id: SectionSlug;
  title: string;
  display_order: number;
  current_version: SectionVersion | null;
  has_pending_draft: boolean;
}

export interface SectionVersion {
  id: string;
  main_document_section_id: string;
  version_number: number;
  version_hash: string;
  content_markdown: string;
  created_by_user_id: string;
  created_at: string;
}

export interface RevisionHistoryItem {
  section_id: SectionSlug;
  section_version_id: string;
  version_number: number;
  version_hash: string;
  merge_event_id: string | null;
  merge_mode: string | null;
  merged_by_user_id: string | null;
  merged_at: string | null;
  is_revert: boolean;
}

export interface DiffResponse {
  diff_markdown: string;
}

export interface RevertRequest {
  target_version_id: string;
}

export interface MergeResponse {
  merge_event_id: string;
  new_section_version_id: string;
}

export interface MainDocumentData {
  main_document: MainDocument;
  sections: Section[];
}
