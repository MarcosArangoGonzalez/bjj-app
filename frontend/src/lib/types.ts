// ============================================================
// Auth types
// ============================================================

export interface UserDto {
  id?: number;
  userName?: string;
  password?: string;
  firstName?: string;
  lastName?: string;
  email?: string;
  role?: string;
  belt?: "WHITE" | "BLUE" | "PURPLE" | "BROWN" | "BLACK";
}

export interface AuthenticatedUserDto {
  serviceToken: string;
  user: UserDto;
}

export interface LoginParamsDto {
  userName: string;
  password: string;
}

export interface ChangePasswordParamsDto {
  oldPassword: string;
  newPassword: string;
}

// ============================================================
// Publication types
// ============================================================

export type PublicationStatus = "UPLOADED" | "PROCESSING" | "COMPLETED" | "ERROR";
export type PracticeType = "gi" | "nogi";
export type SourceType = "local" | "youtube" | "direct_url";

export interface PublicationDto {
  id: number;
  title: string;
  description: string;
  videoUrl: string;
  sourceType?: SourceType;
  status: PublicationStatus;
  published: boolean;
  knowledgeUnitsCreated: boolean;
  ragReviewed: boolean;
  ragEnabled: boolean;
  ragReviewedBy?: number;
  ragReviewedAt?: string;
  primaryDetectedClass?: string;
  primaryTechnique?: string;
  primaryPosition?: string;
  language?: string;
  practiceType?: PracticeType;
  practiceTypes?: PracticeType[];
  tags: string[];
  combatStory?: Record<string, unknown>[];
  athletes?: string[];
  instructor?: string;
  eventName?: string;
  academy?: string;
  levelTarget?: "beginner" | "intermediate" | "advanced" | "all_levels";
  curatorName?: string;
  curatedAt?: string;
  metadataConfidence?: Record<string, unknown>;
  canonicalDataset?: boolean;
  datasetBatchId?: string;
  treeId?: string;
  treeName?: string;
  treeType?: string;
  treeSubtype?: string;
  treePathNames?: string[];
  clipStartSeconds?: number;
  clipEndSeconds?: number;
  authorName?: string;
  authorId?: number;
  createdAt?: string;
  updatedAt?: string;
}

export interface CreatePublicationDto {
  title: string;
  description: string;
  videoUrl: string;
  sourceType?: SourceType;
  tags?: string[];
  canonicalDataset?: boolean;
  datasetBatchId?: string;
  treeId?: string;
  treeName?: string;
  treeType?: string;
  treeSubtype?: string;
  treePathNames?: string[];
  clipStartSeconds?: number;
  clipEndSeconds?: number;
  primaryTechnique?: string;
  primaryPosition?: string;
  language?: string;
  levelTarget?: "beginner" | "intermediate" | "advanced" | "all_levels";
}

export interface PublicationsBlockDto {
  items: PublicationDto[];
  existMoreItems: boolean;
}

// ============================================================
// Annotation types
// ============================================================

export interface JointAngles {
  leftElbowAngle?: number;
  rightElbowAngle?: number;
  leftKneeAngle?: number;
  rightKneeAngle?: number;
  hipSpineAngle?: number;
  spineTiltAngle?: number;
}

export interface AnnotationDto {
  id: number;
  frameIndex: number;
  timestampSeconds: number;
  detectedClass: string;
  confidence?: number;
  jointAngles?: string; // raw JSON string from backend
  feedback: string;
  createdAt?: string;
}

export interface CombatBlock {
  label: string;
  technique?: string;
  category?: string;
  status?: string;
  description?: string;
  visuals?: string[];
  start?: number;
  start_timestamp?: number;
  end?: number;
  duration: number;
  peak_confidence?: number;
  confidence?: number;
}

// ============================================================
// RAG types
// ============================================================

export interface RagQueryFilters {
  category?: string;
  technique?: string;
}

export interface RagQueryRequest {
  query: string;
  filters?: RagQueryFilters;
  session_summary?: string;
  publication_id?: number;
  debug?: boolean;
}

export interface RagSource {
  knowledge_unit_id?: string | null;
  publication_id?: string | null;
  title?: string | null;
  source_type?: string | null;
  unit_type?: string | null;
  segment_type?: string | null;
  technique?: string | null;
  category?: string | null;
  timestamp_start_ms?: number | null;
  timestamp_end_ms?: number | null;
  page?: number | null;
  relevance_score?: number | null;
  confidence?: number | null;
  visuals?: string[] | null;
  evidence_text?: string | null;
  context_prev?: string | null;
  context_next?: string | null;
  is_primary_evidence?: boolean;
}

export interface RagQueryResponse {
  answer: string;
  sources: RagSource[];
  confidence?: number | null;
  warnings?: string[] | null;
  mode?: string | null;
  session_summary?: string | null;
  agent_metrics?: Record<string, unknown> | null;
}

export interface RagAskRequest {
  query: string;
  filters?: RagQueryFilters;
  strict_grounding?: boolean;
  session_id?: string;
  session_summary?: string;
  debug?: boolean;
}

export interface RagAskResponse {
  answer: string;
  key_points: string[];
  sources: RagSource[];
  confidence?: number | null;
  warnings: string[];
  insufficient_information: boolean;
  mode: string;
  session_summary?: string | null;
  agent_metrics?: Record<string, unknown> | null;
}

export interface TrainingPlanRequest {
  goal: string;
  experience_level?: string;
  gi_no_gi?: string;
  days_per_week?: number;
  minutes_per_session?: number;
  horizon_weeks?: number;
  competition_date?: string;
  limitations?: string[];
}

export interface TrainingSession {
  week: number;
  session: number;
  objective: string;
  blocks: Array<{ name: string; minutes: number; details: string }>;
  tips: string[];
  progress_check: string;
}

export interface TrainingPlanResponse {
  summary: string;
  plan_horizon_weeks: number;
  sessions: TrainingSession[];
  risks_or_gaps: string[];
  sources: RagSource[];
  confidence?: number | null;
  warnings: string[];
  mode: string;
}

export interface VideoDebugRequest {
  publication_id: number;
  query?: string;
  focus_technique?: string;
  strict_grounding?: boolean;
  include_reference_sources?: boolean;
}

export interface TimelineFeedback {
  timestamp_start_ms: number;
  timestamp_end_ms: number;
  observed: string;
  issue: string;
  correction: string;
  why_it_matters: string;
  reference_source_ids: string[];
}

export interface VideoDebugResponse {
  summary: string;
  timeline_feedback: TimelineFeedback[];
  top_corrections: string[];
  follow_up_drills: string[];
  sources: RagSource[];
  confidence?: number | null;
  warnings: string[];
  mode: string;
}
