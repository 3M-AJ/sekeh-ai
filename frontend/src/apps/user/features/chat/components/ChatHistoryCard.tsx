import { Link } from "react-router";
import { useTranslation } from "react-i18next";

// Types
import type { ChatMode, ChatObject } from "@/apps/user/features/chat/types";
import {
	isChatModeDisabled,
	modeBadgeVariant,
} from "@/apps/user/features/chat/utils/modeBadge";

// Components
import Badge from "@/shared/components/ui/Badge";
import EditDialog from "@/apps/user/features/chat/components/EditChatDialog";
import DeleteDialog from "@/apps/user/features/chat/components/DeleteChatDialog";

// Utils
import { formatDate } from "@/shared/lib/date";
import { cn } from "@/shared/lib/cn";

export default function ChatHistoryCard({ card }: { card: ChatObject }) {
	const { t } = useTranslation("common");
	const mode = (card.mode ?? "general") as ChatMode;
	const isUnavailable = isChatModeDisabled(mode);

	const titleBlock = (
		<>
			<p className="truncate text-xl font-semibold text-primary-text">
				{card.title}
			</p>
			<div className="flex flex-wrap items-center gap-1.5">
				<Badge variant={modeBadgeVariant(mode)}>
					{t(`chat.modes.${mode}.title`, { defaultValue: mode })}
				</Badge>
				{isUnavailable ? (
					<Badge variant="warning">
						{t("chat.comingSoon", { defaultValue: "Coming Soon" })}
					</Badge>
				) : null}
			</div>
		</>
	);

	return (
		<div
			className={cn(
				"group relative h-70 w-full rounded-lg border border-border bg-background transition-colors duration-150",
				isUnavailable
					? "opacity-70"
					: "hover:border-accent-hover",
			)}>
			{!isUnavailable ? (
				<span className="pointer-events-none absolute inset-0 z-0 rounded-lg bg-linear-30 from-accent/20 to-primary-green/20 opacity-0 transition-opacity duration-150 group-hover:opacity-100" />
			) : null}
			<div className="relative z-1 flex size-full flex-col justify-between">
				{isUnavailable ? (
					<div className="flex size-full flex-col gap-3 p-3">{titleBlock}</div>
				) : (
					<Link
						to={`${card.chat_id}`}
						className="flex size-full flex-col gap-3 p-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent">
						{titleBlock}
					</Link>
				)}
				<div className="flex items-center justify-between p-3">
					<div className="flex items-center gap-2">
						{!isUnavailable ? <EditDialog id={card.chat_id} /> : null}
						<DeleteDialog id={card.chat_id} />
					</div>
					<p dir="ltr" className="text-xs font-medium text-text-muted">
						{formatDate(card.created_at)}
					</p>
				</div>
			</div>
		</div>
	);
}
