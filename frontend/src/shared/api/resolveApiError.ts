import type { AxiosError } from "axios";
import i18n from "@/shared/i18n";
import { toast } from "@/shared/lib/toast";

export type ApiErrorPayload = {
	status?: number | string;
	error?: string;
	message?: string;
	errorKey?: string;
	errorCode?: number | string;
	code?: string;
	data?: unknown;
};

export type ResolvedApiError = {
	message: string;
	errorKey?: string;
	errorCode?: number;
	data?: unknown;
	status?: number;
};

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function extractApiErrorPayload(value: unknown): ApiErrorPayload | null {
	if (!isRecord(value)) return null;
	return value as ApiErrorPayload;
}

/**
 * Resolve a backend error payload into a localized user-facing message.
 * Prefers errorKey → errors:{key}, then English fallback fields, then unknown.
 */
export function resolveApiError(payload: unknown): ResolvedApiError {
	const data = extractApiErrorPayload(payload);
	const errorKey =
		data && typeof data.errorKey === "string" && data.errorKey.trim()
			? data.errorKey.trim()
			: undefined;

	let message: string | undefined;

	if (errorKey) {
		const i18nKey = `errors:${errorKey}`;
		const translated = i18n.t(i18nKey, { defaultValue: "" });
		if (translated && translated !== i18nKey && translated !== errorKey) {
			message = translated;
		}
	}

	if (!message && data) {
		for (const candidate of [data.error, data.message]) {
			if (typeof candidate === "string" && candidate.trim()) {
				message = candidate.trim();
				break;
			}
		}
	}

	if (!message) {
		message = i18n.t("toasts:common.error.unknown");
	}

	const rawCode = data?.errorCode ?? data?.code;
	const errorCode =
		typeof rawCode === "number"
			? rawCode
			: typeof rawCode === "string" && /^\d+$/.test(rawCode)
				? Number(rawCode)
				: undefined;

	const status =
		typeof data?.status === "number"
			? data.status
			: typeof data?.status === "string" && /^\d+$/.test(data.status)
				? Number(data.status)
				: undefined;

	if (import.meta.env.DEV && errorKey) {
		console.debug("[api-error]", {
			errorKey,
			errorCode,
			status,
			message,
		});
	}

	return {
		message,
		errorKey,
		errorCode,
		data: data?.data,
		status,
	};
}

function isCancelledDedupeError(error: unknown): boolean {
	return (
		error instanceof Error &&
		error.message === "Request cancelled due to duplicate"
	);
}

/**
 * Resolve an Axios/query error and toast the localized message.
 * Intended for useCustomQuery / useCustomMutation only.
 */
export function reportApiError(error: unknown): ResolvedApiError {
	if (isCancelledDedupeError(error)) {
		return {
			message: "",
			errorKey: undefined,
			errorCode: undefined,
		};
	}

	const axiosError = error as AxiosError<ApiErrorPayload> | undefined;
	const payload = axiosError?.response?.data ?? error;
	const resolved = resolveApiError(payload);
	toast.error(resolved.message);
	return resolved;
}
