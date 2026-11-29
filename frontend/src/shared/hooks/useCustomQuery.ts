import {
	useQuery,
	type UseQueryResult,
	type QueryKey,
	type UseQueryOptions,
} from "@tanstack/react-query";
import type { ApiResponse } from "@/shared/api/client";
import type { AxiosError } from "axios";
import { useRef } from "react";

export type CustomQueryConfig<TData = unknown, TError = AxiosError> = Omit<
	UseQueryOptions<ApiResponse<TData>, TError>,
	"queryKey" | "queryFn"
> & {
	queryKey: QueryKey;
	deduplicate?: boolean;
	debounceTime?: number;
};

export function useCustomQuery<TData = unknown, TError = AxiosError>(
	func: () => Promise<ApiResponse<TData>>,
	config: CustomQueryConfig<TData, TError>,
): UseQueryResult<ApiResponse<TData>, TError> {
	const {
		queryKey,
		deduplicate = true,
		debounceTime = 300,
		...options
	} = config;

	const requestCountRef = useRef(0);
	const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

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

	return useQuery<ApiResponse<TData>, TError>({
		queryKey,
		queryFn: deduplicatedQueryFn,
		...options,
		retry: options.retry ?? 1,
		refetchOnWindowFocus: options.refetchOnWindowFocus ?? false,
		staleTime: options.staleTime ?? 1000 * 10,
		refetchOnMount: options.refetchOnMount ?? true,
	});
}
