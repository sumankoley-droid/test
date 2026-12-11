import "server-only";

import { ApiError } from "@/lib/api/errors";
import { serverApi } from "@/lib/api/server";
import type { ExamOverview } from "@/types/exams";

/** The student's view of a test, or null when it does not exist for them (404). */
export async function loadOverview(id: string): Promise<ExamOverview | null> {
  if (!/^\d+$/.test(id)) return null;
  try {
    return await serverApi<ExamOverview>(`/exams/${id}/overview`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}
