import type { BadgeVariant } from "@/shared/components/ui/Badge";

export type TicketStatus = "open" | "in_progress" | "answered" | "closed";
export type TicketPriority = "low" | "normal" | "high" | "urgent";
export type TicketCategory =
	| "general"
	| "technical"
	| "billing"
	| "account"
	| "bug"
	| "suggestion";

export function getTicketStatusVariant(status: string): BadgeVariant {
	switch (status) {
		case "open":
			return "warning";
		case "in_progress":
			return "info";
		case "answered":
			return "success";
		case "closed":
		default:
			return "muted";
	}
}

export function getTicketPriorityVariant(priority: string): BadgeVariant {
	switch (priority) {
		case "urgent":
			return "danger";
		case "high":
			return "warning";
		case "normal":
			return "accent";
		case "low":
		default:
			return "muted";
	}
}
