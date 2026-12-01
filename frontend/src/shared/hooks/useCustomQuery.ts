import {
	useQuery,
	type UseQueryResult,
	type QueryKey,
	type UseQueryOptions,
} from "@tanstack/react-query";
import type { ApiResponse } from "@/shared/api/client";
import type { AxiosError } from "axios";
import { useEffect, useRef } from "react";
import {
	extractApiErrorPayload,
	reportApiError,
} from "@/shared/api/resolveApiError";

export type CustomQueryConfig<TData = unknown, TError = AxiosError> = Omit<
	UseQueryOptions<ApiResponse<TData>, TError>,
	"queryKey" | "queryFn"
> & {
	queryKey: QueryKey;
	deduplicate?: boolean;
	debounceTime?: number;
	/** Skip the shared API error toast (rare; prefer central handling). */
	suppressErrorToast?: boolean;
};

function toastDedupeKey(error: unknown): string {
	const axiosLike = error as { response?: { data?: unknown; status?: number } };
	const payload = extractApiErrorPayload(axiosLike?.response?.data ?? error);
	return [
		payload?.errorKey ?? "",
		String(payload?.errorCode ?? ""),
		String(payload?.status ?? axiosLike?.response?.status ?? ""),
		typeof payload?.error === "string" ? payload.error : "",
	].join("|");
}

export function useCustomQuery<TData = unknown, TError = AxiosError>(
	func: () => Promise<ApiResponse<TData>>,
	config: CustomQueryConfig<TData, TError>,
): UseQueryResult<ApiResponse<TData>, TError> {
	const {
		queryKey,
		deduplicate = true,
		debounceTime = 300,
		suppressErrorToast = false,
		...options
	} = config;

	const requestCountRef = useRef(0);
	const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
	const lastToastedKeyRef = useRef<string | null>(null);

	const deduplicatedQueryFn = async () => {
		if (!deduplicate) {
			return func();
		}

		requestCountRef.current += 1;
		const currentRequestId = requestCountRef.current;

		if (timeoutRef.current) {
			clearTimeout(timeoutRef.current);
		}

		await new Promise((resolve) => {
			timeoutRef.current = setTimeout(resolve, debounceTime);
		});

		if (currentRequestId !== requestCountRef.current) {
			throw new Error("Request cancelled due to duplicate");
		}

		return func();
	};

	const query = useQuery<ApiResponse<TData>, TError>({
		queryKey,
		queryFn: deduplicatedQueryFn,
		...options,
		retry: options.retry ?? 1,
		refetchOnWindowFocus: options.refetchOnWindowFocus ?? false,
		staleTime: options.staleTime ?? 1000 * 10,
		refetchOnMount: options.refetchOnMount ?? true,
	});

	useEffect(() => {
		if (suppressErrorToast || !query.isError || !query.error) {
			if (!query.isError) lastToastedKeyRef.current = null;
			return;
		}
		const key = toastDedupeKey(query.error);
		if (lastToastedKeyRef.current === key) return;
		lastToastedKeyRef.current = key;
		reportApiError(query.error);
	}, [query.isError, query.error, suppressErrorToast]);

	return query;
}
