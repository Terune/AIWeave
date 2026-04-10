export type DraftStatus = "pending" | "approved" | "rejected" | "stale" | "merged";
export type DraftSection = "overview" | "background" | "methodology" | "findings" | "conclusion" | "other";
export type ReviewDecision = "approve" | "reject";

export interface Citation {
  id: string;
  source_id: string;
  source_title?: string;
  excerpt: string;
  page?: number;
  position?: number;
}

export interface Review {
  id: string;
  draft_id: string;
  reviewer_id: string;
  reviewer_name?: string;
  decision: ReviewDecision;
  comment?: string;
  created_at: string;
}

export interface Interaction {
  id: string;
  question: string;
  answer: string;
  created_at: string;
}

export interface Draft {
  id: string;
  project_id: string;
  title: string;
  content: string;
  status: DraftStatus;
  section: DraftSection;
  author_id: string;
  author_name?: string;
  citations: Citation[];
  reviews: Review[];
  interaction?: Interaction;
  created_at: string;
  updated_at: string;
}

export interface DraftFilters {
  status?: DraftStatus;
  section?: DraftSection;
}

export interface CreateDraftInput {
  title: string;
  content: string;
  section: DraftSection;
  interaction_id?: string;
  citation_ids?: string[];
}

export interface UpdateDraftInput {
  title?: string;
  content?: string;
  section?: DraftSection;
}

export interface SubmitReviewInput {
  decision: ReviewDecision;
  comment?: string;
}

export interface DraftListResponse {
  drafts: Draft[];
  total: number;
}

export const DRAFT_SECTIONS: { value: DraftSection; label: string }[] = [
  { value: "overview", label: "Overview" },
  { value: "background", label: "Background" },
  { value: "methodology", label: "Methodology" },
  { value: "findings", label: "Findings" },
  { value: "conclusion", label: "Conclusion" },
  { value: "other", label: "Other" },
];

export const DRAFT_STATUSES: { value: DraftStatus; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "stale", label: "Stale" },
  { value: "merged", label: "Merged" },
];
