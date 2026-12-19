import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AdminResumeDetail,
	AdminResumesResponse,
} from "@/apps/admin/features/resumes/types";

export const adminResumesAPI = {
	list: (params: { q?: string; page?: number; per_page?: number }) =>
		api.get<ApiResponse<AdminResumesResponse>>("/admin/resumes", { params }),

	detail: (resumeId: number) =>
		api.get<ApiResponse<{ resume: AdminResumeDetail }>>(
			`/admin/resumes/${resumeId}`,
		),

	remove: (resumeId: number) =>
		api.delete<ApiResponse<null>>(`/admin/resumes/${resumeId}`),
};
