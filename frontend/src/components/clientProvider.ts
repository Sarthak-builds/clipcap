import { HttpApiClient } from "../api/client";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const apiClient = new HttpApiClient(API_BASE);
