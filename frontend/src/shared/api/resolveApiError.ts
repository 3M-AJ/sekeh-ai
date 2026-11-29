import type { AxiosError } from "axios";
import i18n from "@/shared/i18n";
import { toast } from "@/shared/lib/toast";

export type ApiErrorPayload = {
	status?: number | string;
	error?: string;
	message?: string;
	errorKey?: string;
	errorCode?: number | string;
	data?: unknown;
	params?: Record<string, unknown> | null;
	retryable?: boolean;
};

export type ResolvedApiError = {
	message: string;
	errorKey?: string;
	errorCode?: number;
	data?: unknown;
	params?: Record<string, unknown>;
	status?: number;
	retryable?: boolean;
};

const ENTRY_LABEL_KEYS: Record<string, string> = {
	username: "errors:entries.username",
	password: "errors:entries.password",
	email: "errors:entries.email",
	phone: "errors:entries.phone",
	title: "errors:entries.title",
	content: "errors:entries.content",
	job_url: "errors:entries.jobUrl",
	job_title: "errors:entries.jobTitle",
	company_name: "errors:entries.companyName",
	resume_text: "errors:entries.resumeText",
	manual_job_title: "errors:entries.manualJobTitle",
	manual_job_description: "errors:entries.manualJobDescription",
};

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function extractApiErrorPayload(value: unknown): ApiErrorPayload | null {
	if (!isRecord(value)) return null;
	return value as ApiErrorPayload;
}

function localizeParams(
	params?: Record<string, unknown> | null,
): Record<string, unknown> {
	if (!params) return {};
	const next = { ...params };
	if (typeof next.entry === "string") {
		const labelKey = ENTRY_LABEL_KEYS[next.entry];
		if (labelKey) {
			const label = i18n.t(labelKey, { defaultValue: next.entry });
			next.entry = label;
		}
	}
	return next;
}

/**
 * Resolve a backend error payload into a localized user-facing message.
 * Prefers errorKey → errors:{key} with params, then English fallback, then unknown.
 */
export function resolveApiError(payload: unknown): ResolvedApiError {
	const data = extractApiErrorPayload(payload);
	const errorKey =
		data && typeof data.errorKey === "string" && data.errorKey.trim()
			? data.errorKey.trim()
			: undefined;

	const rawParams = isRecord(data?.params) ? data.params : undefined;
	const params = localizeParams(rawParams);

	let message: string | undefined;

	if (errorKey) {
		const i18nKey = `errors:${errorKey}`;
		const translated = i18n.t(i18nKey, {
			...params,
			defaultValue: "",
		});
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

	const rawCode = data?.errorCode;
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
			params,
			message,
		});
	}

	return {
		message,
		errorKey,
		errorCode,
		data: data?.data,
		params: rawParams,
		status,
		retryable: typeof data?.retryable === "boolean" ? data.retryable : undefined,
	};
}

function isCancelledDedupeError(error: unknown): boolean {
	return (
		error instanceof Error &&
		error.message === "Request cancelled due to duplicate"
	);
}

function isAxiosNetworkError(error: unknown): boolean {
	const axiosError = error as AxiosError | undefined;
	return Boolean(
		axiosError &&
			typeof axiosError === "object" &&
			"isAxiosError" in axiosError &&
			axiosError.isAxiosError &&
			!axiosError.response,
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

	if (isAxiosNetworkError(error)) {
		const resolved = resolveApiError({
			errorKey: "generic.network",
			errorCode: 9002,
		});
		toast.error(resolved.message);
		return resolved;
	}

	if (error instanceof Error) {
		const withMeta = error as Error & {
			errorKey?: string;
			errorCode?: number;
			params?: Record<string, unknown>;
		};
		if (withMeta.errorKey) {
			const resolved = resolveApiError({
				errorKey: withMeta.errorKey,
				errorCode: withMeta.errorCode,
				error: withMeta.message,
				params: withMeta.params,
			});
			toast.error(resolved.message);
			return resolved;
		}
	}

	const axiosError = error as AxiosError<ApiErrorPayload> | undefined;
	const payload = axiosError?.response?.data ?? error;
	const resolved = resolveApiError(payload);
	toast.error(resolved.message);
	return resolved;
}
