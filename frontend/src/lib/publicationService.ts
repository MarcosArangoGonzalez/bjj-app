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

export async function getAnnotations(
  publicationId: number
): Promise<AnnotationDto[]> {
  const res = await api.get<AnnotationDto[]>(
    `/api/v1/publications/${publicationId}/annotations`
  );
  return res.data;
}

export async function uploadVideo(file: File): Promise<{ videoUrl: string }> {
  const form = new FormData();
  form.append("file", file);
  // undefined removes the axios-instance default "application/json",
  // letting axios detect FormData and set the correct multipart boundary automatically.
  const res = await api.post<{ videoUrl: string }>("/api/v1/publications/upload", form, {
    headers: { "Content-Type": undefined },
  });
  return res.data;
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
  biometricTracking = false
): Promise<void> {
  await api.post(`/api/v1/analysis/${publicationId}/start`, null, {
    params: { autoTag, biometricTracking },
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
