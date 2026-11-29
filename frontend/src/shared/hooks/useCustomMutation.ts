import {
	useMutation,
	useQueryClient,
	type QueryKey,
	type UseMutationOptions,
	type UseMutationResult,
} from "@tanstack/react-query";
import type { AxiosError } from "axios";

// Types
import type { Exceptions } from "@/shared/api/client";
import { reportApiError } from "@/shared/api/resolveApiError";

export type CustomMutationConfig<
	TData = unknown,
	TError = AxiosError<Exceptions>,
	TVariables = void,
	TContext = unknown,
> = UseMutationOptions<TData, TError, TVariables, TContext> & {
	invalidateKeys?: QueryKey | QueryKey[];
	/** Skip the shared API error toast (rare; prefer central handling). */
	suppressErrorToast?: boolean;
};

export function useCustomMutation<
	TData = unknown,
	TVariables = void,
	TContext = unknown,
	TError = AxiosError<Exceptions>,
>(
	mutationFn: (variables: TVariables) => Promise<TData>,
	config?: CustomMutationConfig<TData, TError, TVariables, TContext>,
): UseMutationResult<TData, TError, TVariables, TContext> {
	const queryClient = useQueryClient();
	const { invalidateKeys, suppressErrorToast, ...options } = config ?? {};

	return useMutation<TData, TError, TVariables, TContext>({
		mutationFn,
		...options,
		onSuccess: (data, variables, onMutateResult, context) => {
			options?.onSuccess?.(data, variables, onMutateResult, context);

			if (invalidateKeys) {
				const keys: QueryKey[] =
					invalidateKeys.length > 0 && Array.isArray(invalidateKeys[0])
						? (invalidateKeys as QueryKey[])
						: [invalidateKeys as QueryKey];

				keys.forEach((key) => {
					queryClient.invalidateQueries({ queryKey: key });
				});
			}
		},
		onError: (data, variables, onMutateResult, context) => {
			options?.onError?.(data, variables, onMutateResult, context);
			if (!suppressErrorToast) {
				reportApiError(data);
			}
		},
	});
}
