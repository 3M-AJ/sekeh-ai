import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

// Types
import type { Job } from "@/shared/types";
import type {
	ChatResumeBuilderState,
	InterviewState,
	ResumeCardPayload,
	SendMessagePayload,
} from "@/apps/user/features/chat/types";

// Utils
import { extractSseEvents, parseSseEvent } from "@/apps/user/features/chat/hooks/chatStreamUtils";
import { createIdempotencyKey } from "@/apps/user/features/chat/service/chatService";
import { getStorageItem } from "@/shared/lib/storage";
import i18n from "@/shared/i18n";
import { resolveApiError } from "@/shared/api/resolveApiError";

export type ChatStreamStatus =
	| "idle"
	| "sending"
	| "waiting"
	| "streaming"
	| "completed"
	| "failed"
	| "stopped";

export interface SendMessageResult {
	success: boolean;
	accepted: boolean;
	stopped: boolean;
	error?: string;
	errorKey?: string;
	errorCode?: number;
	errorData?: Record<string, unknown>;
	retryable?: boolean;
}

export interface UseChatStreamReturn {
	sendMessage: (
		input: string | SendMessagePayload,
		options?: { idempotencyKey?: string; requireIdempotencyKey?: boolean },
	) => Promise<SendMessageResult>;
	abort: () => void;
	resetStream: () => void;

	status: ChatStreamStatus;
	requestAccepted: boolean;

	isPending: boolean;
	isWaiting: boolean;
	isStreaming: boolean;
	isBusy: boolean;

	streamError: string | null;
	assistantStreamingText: string;
	jobs: Job[];
	resumeReady: ResumeCardPayload | null;
	liveInterviewState: InterviewState | null;
	liveResumeBuilderState: ChatResumeBuilderState | null;
}

interface ContentEvent {
	delta?: unknown;
}

interface JobsEvent {
	items?: unknown;
}

interface ActiveRequest {
	controller: AbortController;
	reader: ReadableStreamDefaultReader<Uint8Array> | null;
	accepted: boolean;
	manuallyStopped: boolean;
}

type TerminalStreamEvent =
	| { type: "done" }
	| {
			type: "error";
			message: string;
			errorKey?: string;
			errorCode?: number;
			retryable?: boolean;
	  }
	| { type: "stopped" };

const emptyMessageError = () => i18n.t("chat.emptyMessage");
const invalidChatError = () => i18n.t("chat.invalidChatId");
const defaultStreamError = () => i18n.t("chat.streamFailed");

export function useChatStream(id: number | string): UseChatStreamReturn {
	const queryClient = useQueryClient();

	const [status, setStatus] = useState<ChatStreamStatus>("idle");
	const [requestAccepted, setRequestAccepted] = useState(false);
	const [streamError, setStreamError] = useState<string | null>(null);
	const [assistantStreamingText, setAssistantStreamingText] = useState("");
	const [jobs, setJobs] = useState<Job[]>([]);
	const [resumeReady, setResumeReady] = useState<ResumeCardPayload | null>(null);
	const [liveInterviewState, setLiveInterviewState] = useState<InterviewState | null>(null);
	const [liveResumeBuilderState, setLiveResumeBuilderState] =
		useState<ChatResumeBuilderState | null>(null);

	const activeRequestRef = useRef<ActiveRequest | null>(null);

	const isPending = status === "sending" || status === "waiting";
	const isWaiting = status === "waiting";
	const isStreaming = status === "streaming";
	const isBusy =
		status === "sending" || status === "waiting" || status === "streaming";

	const refreshChatQueries = useCallback(async () => {
		await Promise.allSettled([
			queryClient.invalidateQueries({ queryKey: ["chatMessages", id] }),
			queryClient.invalidateQueries({ queryKey: ["chatHistory"] }),
			queryClient.invalidateQueries({ queryKey: ["resumes"] }),
		]);
	}, [id, queryClient]);

	const stopActiveRequest = useCallback((updateVisibleState: boolean) => {
		const activeRequest = activeRequestRef.current;
		if (!activeRequest) return;

		activeRequest.manuallyStopped = true;
		activeRequest.controller.abort();
		void activeRequest.reader?.cancel().catch(() => undefined);
		activeRequestRef.current = null;

		if (updateVisibleState) {
			setStatus("stopped");
			setStreamError(null);
		}
	}, []);

	const abort = useCallback(() => {
		stopActiveRequest(true);
	}, [stopActiveRequest]);

	const resetStream = useCallback(() => {
		stopActiveRequest(false);
		setStatus("idle");
		setRequestAccepted(false);
		setStreamError(null);
		setAssistantStreamingText("");
		setJobs([]);
		setResumeReady(null);
		setLiveInterviewState(null);
		setLiveResumeBuilderState(null);
	}, [stopActiveRequest]);

	useEffect(() => {
		return () => {
			stopActiveRequest(false);
		};
	}, [stopActiveRequest]);

	const sendMessage = useCallback(
		async (
			input: string | SendMessagePayload,
			options?: { idempotencyKey?: string; requireIdempotencyKey?: boolean },
		): Promise<SendMessageResult> => {
			const chatId = String(id).trim();
			const payload: SendMessagePayload =
				typeof input === "string" ? { content: input.trim() } : input;

			if (typeof input === "string" && !payload.content) {
				return {
					success: false,
					accepted: false,
					stopped: false,
					error: emptyMessageError(),
				};
			}

			if (!chatId) {
				return {
					success: false,
					accepted: false,
					stopped: false,
					error: invalidChatError(),
				};
			}

			stopActiveRequest(false);

			setStatus("sending");
			setRequestAccepted(false);
			setStreamError(null);
			setAssistantStreamingText("");
			setJobs([]);
			setResumeReady(null);
			setLiveInterviewState(null);

			const request: ActiveRequest = {
				controller: new AbortController(),
				reader: null,
				accepted: false,
				manuallyStopped: false,
			};
			activeRequestRef.current = request;

			const isCurrentRequest = () => activeRequestRef.current === request;

			const processEvents = (rawEvents: string[]): TerminalStreamEvent | null => {
				for (const rawEvent of rawEvents) {
					if (request.manuallyStopped || !isCurrentRequest()) {
						return { type: "stopped" };
					}

					const event = parseSseEvent(rawEvent);
					if (!event) continue;

					switch (event.eventType) {
						case "content": {
							const data = event.data as ContentEvent;
							const delta = typeof data?.delta === "string" ? data.delta : "";
							if (!delta) break;
							setStatus("streaming");
							setAssistantStreamingText((prev) => prev + delta);
							break;
						}

						case "jobs": {
							const data = event.data as JobsEvent;
							if (!Array.isArray(data?.items)) break;
							const nextJobs = data.items as Job[];
							setJobs(nextJobs);
							if (nextJobs.length > 0) setStatus("streaming");
							break;
						}

						case "resume_ready": {
							if (isRecord(event.data)) {
								setResumeReady(event.data as unknown as ResumeCardPayload);
								setStatus("streaming");
							}
							break;
						}

						case "interview_state": {
							if (isRecord(event.data)) {
								setLiveInterviewState(event.data as unknown as InterviewState);
								setStatus("streaming");
							}
							break;
						}

						case "resume_builder_state": {
							if (isRecord(event.data)) {
								setLiveResumeBuilderState(
									event.data as unknown as ChatResumeBuilderState,
								);
							}
							break;
						}

						case "done":
							return { type: "done" };

						case "error": {
							const resolved = resolveApiError(event.data);
							return {
								type: "error",
								message: resolved.message || getStreamEventErrorMessage(event.data),
								errorKey: resolved.errorKey,
								errorCode: resolved.errorCode,
								retryable: resolved.retryable,
							};
						}

						default:
							break;
					}
				}
				return null;
			};

			const finishFromTerminalEvent = async (
				terminalEvent: TerminalStreamEvent,
			): Promise<SendMessageResult> => {
				if (terminalEvent.type === "stopped") {
					return { success: false, accepted: request.accepted, stopped: true };
				}

				if (terminalEvent.type === "error") {
					if (isCurrentRequest()) {
						setStatus("failed");
						setStreamError(terminalEvent.message);
					}
					await refreshChatQueries();
					return {
						success: false,
						accepted: request.accepted,
						stopped: false,
						error: terminalEvent.message,
						errorKey: terminalEvent.errorKey,
						errorCode: terminalEvent.errorCode,
						retryable: terminalEvent.retryable,
					};
				}

				if (isCurrentRequest()) {
					setStatus("completed");
					setStreamError(null);
				}

				await refreshChatQueries();
				return { success: true, accepted: true, stopped: false };
			};

			try {
				const idemKey = options?.requireIdempotencyKey
					? options.idempotencyKey || createIdempotencyKey("msg")
					: options?.idempotencyKey;

				const response = await fetch(createMessagesEndpoint(chatId), {
					method: "POST",
					headers: createRequestHeaders(idemKey),
					body: JSON.stringify(payload),
					signal: request.controller.signal,
				});

				if (!response.ok) {
					const errInfo = await readStructuredResponseError(response);
					if (isCurrentRequest()) {
						setStatus("failed");
						setStreamError(errInfo.message);
					}
					return {
						success: false,
						accepted: false,
						stopped: false,
						error: errInfo.message,
						errorKey: errInfo.errorKey,
						errorCode: errInfo.errorCode,
						errorData: errInfo.data,
						retryable: errInfo.retryable,
					};
				}

				request.accepted = true;
				if (isCurrentRequest()) {
					setRequestAccepted(true);
					setStatus("waiting");
				}

				if (!response.body) {
					throw new Error(i18n.t("chat.unreadableResponse"));
				}

				const reader = response.body.getReader();
				const decoder = new TextDecoder();
				request.reader = reader;

				let buffer = "";

				while (true) {
					const { value, done } = await reader.read();

					if (request.manuallyStopped || !isCurrentRequest()) {
						return { success: false, accepted: request.accepted, stopped: true };
					}

					if (done) {
						const finalExtraction = extractSseEvents(buffer, undefined, decoder);
						const finalEvents = [...finalExtraction.events];
						if (finalExtraction.remaining) finalEvents.push(finalExtraction.remaining);

						const terminalEvent = processEvents(finalEvents);
						if (terminalEvent) return await finishFromTerminalEvent(terminalEvent);
						return await finishFromTerminalEvent({ type: "done" });
					}

					const extraction = extractSseEvents(buffer, value, decoder);
					buffer = extraction.remaining;

					const terminalEvent = processEvents(extraction.events);
					if (terminalEvent) return await finishFromTerminalEvent(terminalEvent);
				}
			} catch (error: unknown) {
				const wasStopped = request.manuallyStopped || isAbortError(error);
				if (wasStopped) {
					if (isCurrentRequest()) {
						setStatus("stopped");
						setStreamError(null);
					}
					return { success: false, accepted: request.accepted, stopped: true };
				}

				const message =
					error instanceof Error ? error.message : defaultStreamError();
				if (isCurrentRequest()) {
					setStatus("failed");
					setStreamError(message);
				}
				return {
					success: false,
					accepted: request.accepted,
					stopped: false,
					error: message,
				};
			} finally {
				if (isCurrentRequest()) activeRequestRef.current = null;
				request.reader = null;
			}
		},
		[id, refreshChatQueries, stopActiveRequest],
	);

	return {
		sendMessage,
		abort,
		resetStream,
		status,
		requestAccepted,
		isPending,
		isWaiting,
		isStreaming,
		isBusy,
		streamError,
		assistantStreamingText,
		jobs,
		resumeReady,
		liveInterviewState,
		liveResumeBuilderState,
	};
}

function createMessagesEndpoint(chatId: string): string {
	const baseUrl = String(import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
	return `${baseUrl}/api/chats/${encodeURIComponent(chatId)}/messages`;
}

function createRequestHeaders(idempotencyKey?: string): HeadersInit {
	const accessToken = getStorageItem("accessToken");
	return {
		...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
		...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}),
		"Content-Type": "application/json",
		Accept: "text/event-stream",
	};
}

async function readStructuredResponseError(response: Response): Promise<{
	message: string;
	errorKey?: string;
	errorCode?: number;
	data?: Record<string, unknown>;
	retryable?: boolean;
}> {
	const fallbackMessage = i18n.t("chat.sendFailedWithStatus", {
		status: response.status,
	});
	try {
		const responseText = await response.text();
		if (!responseText) return { message: fallbackMessage };
		try {
			const payload = JSON.parse(responseText) as unknown;
			const resolved = resolveApiError(payload);
			const data =
				isRecord(resolved.data) ? resolved.data : undefined;
			return {
				message: resolved.message || getErrorMessageFromUnknown(payload) || fallbackMessage,
				errorKey: resolved.errorKey,
				errorCode: resolved.errorCode,
				data,
				retryable: resolved.retryable,
			};
		} catch {
			return {
				message: responseText.length <= 300 ? responseText : fallbackMessage,
			};
		}
	} catch {
		return { message: fallbackMessage };
	}
}

function getStreamEventErrorMessage(data: unknown): string {
	return getErrorMessageFromUnknown(data) ?? defaultStreamError();
}

function getErrorMessageFromUnknown(value: unknown): string | null {
	if (typeof value === "string") {
		const message = value.trim();
		return message || null;
	}
	if (!isRecord(value)) return null;
	for (const candidate of [value.message, value.error, value.detail]) {
		if (typeof candidate === "string" && candidate.trim()) {
			return candidate.trim();
		}
	}
	return null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isAbortError(error: unknown): boolean {
	return error instanceof DOMException && error.name === "AbortError";
}
