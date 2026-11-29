import { api, type ApiResponse } from "@/shared/api/client";
import { resolveApiError } from "@/shared/api/resolveApiError";
import { getStorageItem } from "@/shared/lib/storage";
import type {
	ResumeFormObject,
	ResumeItem,
} from "@/apps/user/features/resume/types";

function resolveApiUrl(path: string): string {
	const base = String(import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
	return `${base}${path.startsWith("/") ? path : `/${path}`}`;
}

function parseFilenameFromDisposition(header: string | null, fallback: string): string {
	if (!header) return fallback;
	const utf8Match = header.match(/filename\*=UTF-8''([^;]+)/i);
	if (utf8Match?.[1]) {
		try {
			return decodeURIComponent(utf8Match[1]);
		} catch {
			return fallback;
		}
	}
	const asciiMatch = header.match(/filename="([^"]+)"/i);
	return asciiMatch?.[1] || fallback;
}

const resumeAPI = {
	createResume: (form: ResumeFormObject) =>
		api.post<ApiResponse<null>>("/resumes", form),
	updateResume: (id: number | string, form: ResumeFormObject) =>
		api.put<ApiResponse<null>>(`/resumes/${id}`, form),
	getResumes: () => api.get<ApiResponse<ResumeItem[]>>("/resumes"),
	getResumeById: (id: number | string) =>
		api.get<ApiResponse<ResumeItem>>(`/resumes/${id}`),
	deleteResume: (id: number | string) =>
		api.delete<ApiResponse<null>>(`/resumes/${id}`),

	/**
	 * Download resume PDF using Bearer-authenticated fetch + Blob (never JWT in URL).
	 */
	downloadResumePdf: async (id: number | string, fallbackName?: string): Promise<void> => {
		const token = getStorageItem("accessToken");
		const response = await fetch(resolveApiUrl(`/api/resumes/${encodeURIComponent(String(id))}/download`), {
			method: "GET",
			headers: {
				...(token ? { Authorization: `Bearer ${token}` } : {}),
				Accept: "application/pdf",
			},
		});

		if (!response.ok) {
			let payload: unknown = null;
			try {
				payload = await response.json();
			} catch {
				payload = null;
			}
			const resolved = resolveApiError(
				payload ?? {
					errorKey: "generic.unknown",
					error: `Failed to download resume (${response.status})`,
				},
			);
			const err = new Error(resolved.message) as Error & {
				errorKey?: string;
				errorCode?: number;
			};
			err.errorKey = resolved.errorKey;
			err.errorCode = resolved.errorCode;
			throw err;
		}

		const blob = await response.blob();
		const filename = parseFilenameFromDisposition(
			response.headers.get("Content-Disposition"),
			fallbackName ? `${fallbackName}.pdf` : `resume-${id}.pdf`,
		);

		const objectUrl = URL.createObjectURL(blob);
		try {
			const link = document.createElement("a");
			link.href = objectUrl;
			link.download = filename;
			document.body.appendChild(link);
			link.click();
			document.body.removeChild(link);
		} finally {
			URL.revokeObjectURL(objectUrl);
		}
	},
};

export type { ResumeFormObject, ResumeItem } from "@/apps/user/features/resume/types";
export { resumeAPI };
