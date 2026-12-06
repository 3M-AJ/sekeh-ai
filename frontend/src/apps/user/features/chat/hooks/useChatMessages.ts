import { useEffect, useMemo, useState } from "react";

// Types
import type { MessageObject } from "@/apps/user/features/chat/types";

// Services
import { chatAPI } from "@/apps/user/features/chat/service/chatService";

// Hooks
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { useChatStream } from "./useChatStream";

// Utils
import {
	buildAssistantMessage,
	canDisplayAssistant,
	compareMessagesByCreatedAt,
	getUserMessageState,
	isMessageSynchronized,
	isTerminalStreamStatus,
	messagesHaveEquivalentContent,
	updateMessageById,
	upsertLocalMessage,
	type ActiveExchange,
} from "@/apps/user/features/chat/utils/chatMessageUtils";

const EMPTY_MESSAGES: MessageObject[] = [];

export function useChatMessages(chatId?: string) {
	const isChatReady = Boolean(chatId);
	const { data, isLoading, refetch } = useCustomQuery(
		() => chatAPI.allMessages(chatId ?? ""),
		{
			queryKey: ["chatMessages", chatId],
			enabled: isChatReady,
			suppressErrorToast: true,
		},
	);
	const chat = data?.data.chat ?? null;
	const draft = data?.data.draft ?? null;
	const interviewState = data?.data.interview_state ?? null;
	const interviewJob = data?.data.interview_job ?? null;
	const resumeBuilderState = data?.data.resume_builder_state ?? null;
	const serverMessages = data?.data.messages ?? EMPTY_MESSAGES;

	const [localMessages, setLocalMessages] = useState<MessageObject[]>([]);
	const [activeExchange, setActiveExchange] = useState<ActiveExchange | null>(
		null,
	);
	const [welcomeCreatedAt] = useState(() => new Date().toISOString());
	const stream = useChatStream(chatId ?? "");
	const {
		resetStream,
		status,
		requestAccepted,
		isBusy,
		assistantStreamingText,
		jobs,
		streamError,
		resumeReady,
		liveInterviewState,
		liveResumeBuilderState,
	} = stream;

	const activeUserMessageId = isBusy
		? (activeExchange?.userMessageId ?? null)
		: null;

	useEffect(() => {
		resetStream();
		(() => {
			setLocalMessages([]);
			setActiveExchange(null);
		})();
	}, [chatId, resetStream]);

	useEffect(() => {
		if (!activeExchange) return;
		const nextState = getUserMessageState({
			status,
			requestAccepted,
			streamError,
		});
		if (!nextState) return;
		(() =>
			setLocalMessages((current) =>
				updateMessageById(current, activeExchange.userMessageId, nextState),
			))();
	}, [activeExchange, status, requestAccepted, streamError]);

	const terminalAssistantMessage = useMemo<MessageObject | null>(() => {
		if (
			!activeExchange ||
			!requestAccepted ||
			!isTerminalStreamStatus(status)
		) {
			return null;
		}
		const msg = buildAssistantMessage({
			exchange: activeExchange,
			status,
			streamingText: assistantStreamingText,
			jobs,
			streamError,
		});
		if (msg && resumeReady) {
			msg.resume_card = resumeReady;
		}
		return msg;
	}, [
		activeExchange,
		requestAccepted,
		status,
		assistantStreamingText,
		jobs,
		streamError,
		resumeReady,
	]);

	useEffect(() => {
		if (!terminalAssistantMessage) return;
		(() =>
			setLocalMessages((current) =>
				upsertLocalMessage(current, terminalAssistantMessage),
			))();
	}, [terminalAssistantMessage]);

	useEffect(() => {
		if (serverMessages.length === 0) return;
		(() =>
			setLocalMessages((current) => {
				const next = current.filter(
					(localMessage) =>
						!isMessageSynchronized({
							localMessage,
							serverMessages,
							activeUserMessageId,
						}),
				);
				return next.length === current.length ? current : next;
			}))();
	}, [serverMessages, activeUserMessageId]);

	const visibleLocalMessages = useMemo(
		() =>
			localMessages.filter(
				(localMessage) =>
					!isMessageSynchronized({
						localMessage,
						serverMessages,
						activeUserMessageId,
					}),
			),
		[localMessages, serverMessages, activeUserMessageId],
	);

	const visibleMessages = useMemo(
		() =>
			[...serverMessages, ...visibleLocalMessages].sort(
				compareMessagesByCreatedAt,
			),
		[serverMessages, visibleLocalMessages],
	);

	const liveAssistantMessage = useMemo<MessageObject | null>(() => {
		if (!activeExchange || !requestAccepted || !canDisplayAssistant(status)) {
			return null;
		}
		if (
			localMessages.some(
				(message) => message.message_id === activeExchange.assistantMessageId,
			)
		) {
			return null;
		}
		const message = buildAssistantMessage({
			exchange: activeExchange,
			status,
			streamingText: assistantStreamingText,
			jobs,
			streamError,
		});
		if (!message) return null;
		if (resumeReady) message.resume_card = resumeReady;
		const existsOnServer = serverMessages.some((serverMessage) =>
			messagesHaveEquivalentContent(message, serverMessage),
		);
		return existsOnServer ? null : message;
	}, [
		activeExchange,
		requestAccepted,
		status,
		assistantStreamingText,
		jobs,
		streamError,
		resumeReady,
		localMessages,
		serverMessages,
	]);

	const showLoadingMessages =
		isLoading &&
		serverMessages.length === 0 &&
		visibleLocalMessages.length === 0;

	const showEmptyState =
		!showLoadingMessages &&
		visibleMessages.length === 0 &&
		!liveAssistantMessage &&
		(!chat || (chat.mode ?? "general") === "general");

	return {
		...stream,
		chat,
		draft,
		interviewState: liveInterviewState ?? interviewState,
		interviewJob,
		resumeBuilderState: liveResumeBuilderState ?? resumeBuilderState,
		refetchMessages: refetch,
		localMessages,
		setLocalMessages,
		activeExchange,
		setActiveExchange,
		terminalAssistantMessage,
		visibleMessages,
		liveAssistantMessage,
		showLoadingMessages,
		showEmptyState,
		welcomeCreatedAt,
	};
}

export type UseChatMessagesReturn = ReturnType<typeof useChatMessages>;
