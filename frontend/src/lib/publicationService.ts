import api from "./api";
import type {
  PublicationDto,
  CreatePublicationDto,
  PublicationsBlockDto,
  AnnotationDto,
  CombatBlock,
} from "./types";

export async function createPublication(
  data: CreatePublicationDto
): Promise<PublicationDto> {
  const res = await api.post<PublicationDto>("/api/v1/publications", data);
  return res.data;
}

export async function findPublications(params?: {
  keywords?: string;
  tags?: string[];
  semantic?: boolean;
  page?: number;
  size?: number;
}): Promise<PublicationsBlockDto> {
  const res = await api.get<PublicationsBlockDto>("/api/v1/publications", {
    params: {
      keywords: params?.keywords || undefined,
      tags: params?.tags,
      semantic: params?.semantic ?? false,
      page: params?.page ?? 0,
      size: params?.size ?? 12,
    },
  });
  return res.data;
}

export async function getPublication(id: number): Promise<PublicationDto> {
  const res = await api.get<PublicationDto>(`/api/v1/publications/${id}`);
  return res.data;
}

export async function deletePublication(id: number): Promise<void> {
  await api.delete(`/api/v1/publications/${id}`);
}

export async function updatePublication(
  id: number,
  data: {
    title?: string;
    description?: string;
    practiceTypes?: ("gi" | "nogi")[];
    tags?: string[];
    primaryTechnique?: string;
    primaryPosition?: string;
    language?: string;
    athletes?: string[];
    instructor?: string;
    eventName?: string;
    academy?: string;
    levelTarget?: "beginner" | "intermediate" | "advanced" | "all_levels";
  }
): Promise<PublicationDto> {
  const res = await api.patch<PublicationDto>(`/api/v1/publications/${id}`, data);
  return res.data;
}

export async function publishPublication(id: number): Promise<PublicationDto> {
  const res = await api.post<PublicationDto>(`/api/v1/publications/${id}/publish`);
  return res.data;
}

export async function reviewPublicationForRag(
  id: number,
  ragEnabled: boolean
): Promise<PublicationDto> {
  const res = await api.post<PublicationDto>(`/api/v1/publications/${id}/rag-review`, {
    ragEnabled,
  });
  return res.data;
}

export async function getAnnotations(
  publicationId: number
): Promise<AnnotationDto[]> {
  const res = await api.get<AnnotationDto[]>(
    `/api/v1/publications/${publicationId}/annotations`
  );
  return res.data;
}

/** Legacy local upload — used when R2 is not configured (dev environment). */
export async function uploadVideoLocal(file: File): Promise<{ videoUrl: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await api.post<{ videoUrl: string }>("/api/v1/publications/upload", form, {
    headers: { "Content-Type": undefined },
  });
  return res.data;
}

/** Get a presigned S3/R2 PUT URL from the backend. */
export async function getPresignedUploadUrl(
  filename: string,
  contentType: string
): Promise<{ objectKey: string; uploadUrl: string }> {
  const res = await api.post<{ objectKey: string; uploadUrl: string }>(
    "/api/v1/publications/presigned-upload",
    { filename, contentType }
  );
  return res.data;
}

/** Upload a file directly to R2 (or any S3-compatible store) using a presigned PUT URL. */
export async function uploadToStorage(uploadUrl: string, file: File): Promise<void> {
  const response = await fetch(uploadUrl, {
    method: "PUT",
    body: file,
    headers: { "Content-Type": file.type },
  });
  if (!response.ok) {
    throw new Error(`Storage upload failed: ${response.status} ${response.statusText}`);
  }
}

/**
 * Upload a video file, choosing the right path automatically:
 * - If the backend supports R2 presigned URLs → upload directly to R2.
 * - Otherwise (local dev without R2) → fall back to multipart upload.
 * Returns the videoUrl / objectKey to pass to createPublication().
 */
export async function uploadVideo(file: File): Promise<{ videoUrl: string }> {
  try {
    const { objectKey, uploadUrl } = await getPresignedUploadUrl(file.name, file.type);
    await uploadToStorage(uploadUrl, file);
    return { videoUrl: objectKey };
  } catch (err: unknown) {
    const status = (err as { response?: { status?: number } })?.response?.status;
    if (status === 503) {
      // R2 not configured — fall back to local upload (dev only)
      return uploadVideoLocal(file);
    }
    throw err;
  }
}

export async function getMyPublications(): Promise<PublicationDto[]> {
  const res = await api.get<PublicationDto[]>("/api/v1/publications/mine");
  return res.data;
}

export interface PublicationStatusDto {
  id: number;
  status: string;
  annotationCount: number;
}

export async function getPublicationStatus(id: number): Promise<PublicationStatusDto> {
  const res = await api.get<PublicationStatusDto>(`/api/v1/publications/${id}/status`);
  return res.data;
}

export async function getCombatStory(id: number): Promise<CombatBlock[]> {
  const res = await api.get<CombatBlock[]>(`/api/v1/publications/${id}/story`);
  return res.data;
}

export async function startAnalysis(
  publicationId: number,
  autoTag = true,
  biometricTracking = false,
  force = false
): Promise<void> {
  await api.post(`/api/v1/analysis/${publicationId}/start`, null, {
    params: { autoTag, biometricTracking, force },
  });
}

export interface TagRecommendationDto {
  name: string;
  supportCount: number;
}

export async function getRecommendedTags(params?: {
  keywords?: string;
  tags?: string[];
  limit?: number;
}): Promise<TagRecommendationDto[]> {
  const res = await api.get<TagRecommendationDto[]>(
    "/api/v1/publications/recommended-tags",
    {
      params: {
        keywords: params?.keywords || undefined,
        tags: params?.tags,
        limit: params?.limit ?? 12,
      },
    }
  );
  return res.data;
}
