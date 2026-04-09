import api from "./api";
import type { RagQueryRequest, RagQueryResponse } from "./types";

export async function queryRag(data: RagQueryRequest): Promise<RagQueryResponse> {
    const res = await api.post<RagQueryResponse>("/api/v1/rag/query", data);
    return res.data;
}
