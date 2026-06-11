import api from "./api";
import type {
  RagQueryRequest,
  RagQueryResponse,
  RagAskRequest,
  RagAskResponse,
  TrainingPlanRequest,
  TrainingPlanResponse,
  VideoDebugRequest,
  VideoDebugResponse,
} from "./types";

export async function queryRag(data: RagQueryRequest): Promise<RagQueryResponse> {
  const res = await api.post<RagQueryResponse>("/api/v1/rag/query", data);
  return res.data;
}

export async function askRag(data: RagAskRequest): Promise<RagAskResponse> {
  const res = await api.post<RagAskResponse>("/api/v2/rag/ask", data);
  return res.data;
}

export async function generateTrainingPlan(data: TrainingPlanRequest): Promise<TrainingPlanResponse> {
  const res = await api.post<TrainingPlanResponse>("/api/v2/rag/training-plan", data);
  return res.data;
}

export async function debugVideo(data: VideoDebugRequest): Promise<VideoDebugResponse> {
  const res = await api.post<VideoDebugResponse>("/api/v2/rag/video-debug", data);
  return res.data;
}
