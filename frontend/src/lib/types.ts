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
  publication_id?: string;
  title?: string;
  block_index?: number | null;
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
