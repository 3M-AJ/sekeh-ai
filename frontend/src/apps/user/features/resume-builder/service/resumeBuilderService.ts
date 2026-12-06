import axios, { type AxiosResponse } from "axios";
import { api, type ApiResponse } from "@/shared/api/client";
import i18n from "@/shared/i18n";
import { removeTokens } from "@/shared/lib/authTokens";
import { getStorageItem, setStorageItem } from "@/shared/lib/storage";
import { toast } from "@/shared/lib/toast";
import type {
	CreateSessionPayload,
	ExportJsonPayload,
	FinalizeSessionData,
	FinalizeSessionPayload,
	ResumeBuilderSessionData,
	SavedResumeSummary,
	SubmitAnswerPayload,
} from "@/apps/user/features/resume-builder/types";

interface RefreshResponse {
	data: {
		accessToken: string;
		refreshToken: string;
	};
}

function resolveApiUrl(path: string): string {
	const base = String(import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
	return `${base}${path.startsWith("/") ? path : `/${path}`}`;
}

function parseFilenameFromDisposition(
	header: string | null,
	fallback: string,
): string {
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

function triggerBlobDownload(blob: Blob, filename: string): void {
	const objectUrl = URL.createObjectURL(blob);
	try {
		const link = document.createElement("a");
		link.href = objectUrl;
		link.download = filename;
		document.body.appendChild(link);
		link.click();
		document.body.removeChild(link);
	} finally {
		setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
	}
}

async function refreshAccessToken(): Promise<string> {
	const refreshToken = getStorageItem("refreshToken");
	if (!refreshToken) {
		throw new Error("Missing refresh token");
	}
	const res = await axios.post<
		RefreshResponse,
		AxiosResponse<RefreshResponse>
	>(
		resolveApiUrl("/api/auth/refresh"),
		{},
		{
			headers: {
				Authorization: `Bearer ${refreshToken}`,
			},
		},
	);
	const { accessToken, refreshToken: nextRefresh } = res.data.data;
	setStorageItem("accessToken", accessToken);
	setStorageItem("refreshToken", nextRefresh);
	return accessToken;
}

async function fetchWithBearer(
	path: string,
	acceptHeader: string,
	signal?: AbortSignal,
): Promise<Response> {
	const doFetch = (token: string | null) =>
		fetch(resolveApiUrl(path), {
			method: "GET",
			cache: "no-store",
			signal,
			headers: {
				...(token ? { Authorization: `Bearer ${token}` } : {}),
				Accept: acceptHeader,
			},
		});

	let response = await doFetch(getStorageItem("accessToken"));
	if (response.status === 401) {
		try {
			const freshToken = await refreshAccessToken();
			response = await doFetch(freshToken);
		} catch (err) {
			removeTokens();
			toast.error(i18n.t("toasts:auth.error.reloginRequired"));
			setTimeout(() => {
				window.dispatchEvent(new Event("unauthorized"));
			}, 1000);
			throw err;
		}
	}
	return response;
}

export const resumeBuilderAPI = {
	createSession: (payload: CreateSessionPayload, signal?: AbortSignal) =>
		api.post<ApiResponse<ResumeBuilderSessionData>, ApiResponse<ResumeBuilderSessionData>, CreateSessionPayload>(
			"/resume-builder/sessions",
			payload,
			{ signal },
		),

	getSession: (sessionId: string, signal?: AbortSignal) =>
		api.get<ApiResponse<ResumeBuilderSessionData>>(
			`/resume-builder/sessions/${encodeURIComponent(sessionId)}`,
			{ signal },
		),

	submitAnswer: (
		sessionId: string,
		payload: SubmitAnswerPayload,
		signal?: AbortSignal,
	) =>
		api.post<ApiResponse<ResumeBuilderSessionData>, ApiResponse<ResumeBuilderSessionData>, SubmitAnswerPayload>(
			`/resume-builder/sessions/${encodeURIComponent(sessionId)}/answers`,
			payload,
			{ signal },
		),

	finalizeSession: (
		sessionId: string,
		payload: FinalizeSessionPayload = {},
		signal?: AbortSignal,
	) =>
		api.post<ApiResponse<FinalizeSessionData>, ApiResponse<FinalizeSessionData>, FinalizeSessionPayload>(
			`/resume-builder/sessions/${encodeURIComponent(sessionId)}/finalize`,
			payload,
			{ signal },
		),

	deleteSession: (sessionId: string, signal?: AbortSignal) =>
		api.delete<ApiResponse<{ session_id: string }>>(
			`/resume-builder/sessions/${encodeURIComponent(sessionId)}`,
			{ signal },
		),

	listSavedResumes: (signal?: AbortSignal) =>
		api.get<{ data: SavedResumeSummary[] }>("/resumes", { signal }),

	importSavedResumeContent: (resumeId: number | string, signal?: AbortSignal) =>
		api.get<{ data: { content: string } }>(
			`/resumes/${encodeURIComponent(String(resumeId))}/import`,
			{ signal },
		),

	downloadSessionJson: async (
		sessionId: string,
		signal?: AbortSignal,
	): Promise<void> => {
		const response = await fetchWithBearer(
			`/api/resume-builder/sessions/${encodeURIComponent(sessionId)}/export/json`,
			"application/json",
			signal,
		);
		if (!response.ok) {
			throw new Error(`JSON export failed (${response.status})`);
		}

		const rawBlob = await response.blob();
		const text = await rawBlob.text();
		let formattedJson = text;
		try {
			const parsed = JSON.parse(text) as { data?: ExportJsonPayload };
			const target = parsed?.data ?? parsed;
			formattedJson = JSON.stringify(target, null, 2);
		} catch {
			// Preserve raw response text if already plain JSON
		}

		const filename = parseFilenameFromDisposition(
			response.headers.get("Content-Disposition"),
			`resume-${sessionId}.json`,
		);
		const jsonBlob = new Blob([formattedJson], {
			type: "application/json;charset=utf-8",
		});
		triggerBlobDownload(jsonBlob, filename);
	},

	downloadSessionPdf: async (
		sessionId: string,
		signal?: AbortSignal,
	): Promise<void> => {
		const response = await fetchWithBearer(
			`/api/resume-builder/sessions/${encodeURIComponent(sessionId)}/export/pdf`,
			"application/pdf",
			signal,
		);
		if (!response.ok) {
			throw new Error(`PDF export failed (${response.status})`);
		}

		const pdfBlob = await response.blob();
		const filename = parseFilenameFromDisposition(
			response.headers.get("Content-Disposition"),
			`resume-${sessionId}.pdf`,
		);
		triggerBlobDownload(pdfBlob, filename);
	},
};
