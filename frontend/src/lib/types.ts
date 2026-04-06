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

export interface PublicationDto {
  id: number;
  title: string;
  description: string;
  videoUrl: string;
  status: PublicationStatus;
  published: boolean;
  primaryDetectedClass?: string;
  tags: string[];
  authorName?: string;
  authorId?: number;
  createdAt?: string;
  updatedAt?: string;
}

export interface CreatePublicationDto {
  title: string;
  description: string;
  videoUrl: string;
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
