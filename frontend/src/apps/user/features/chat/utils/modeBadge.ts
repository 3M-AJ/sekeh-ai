import type { BadgeVariant } from "@/shared/components/ui/Badge";
import type { ChatMode } from "@/apps/user/features/chat/types";

export function modeBadgeVariant(mode: string | undefined): BadgeVariant {
	switch (mode) {
		case "resume_builder":
			return "info";
		case "job_search":
			return "success";
		case "interview":
			return "warning";
		case "general":
		default:
			return "accent";
	}
}

export const DISABLED_CHAT_MODES = new Set<ChatMode>(["interview"]);

export function isChatModeDisabled(mode: ChatMode): boolean {
	return DISABLED_CHAT_MODES.has(mode);
}
