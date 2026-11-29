// Services
import { chatAPI } from "@/apps/user/features/chat/service/chatService";

// Hooks
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useChatHistoryPage() {
	const { data, isPending } = useCustomQuery(chatAPI.chatHistory, {
		queryKey: ["chatHistory"],
	});

	const chats = data?.data?.chats ?? [];
	const hasChats = chats.length > 0;

	return {
		chats,
		hasChats,
		isPending,
	};
}
