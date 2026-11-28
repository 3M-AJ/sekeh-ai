import { useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import {
	BriefcaseBusiness,
	FilePlus2,
	LoaderCircle,
	MessageSquare,
	Mic,
	PenBox,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Services
import {
	chatAPI,
	createIdempotencyKey,
} from "@/apps/user/features/chat/service/chatService";
import type { ChatMode } from "@/apps/user/features/chat/types";
import { isChatModeDisabled } from "@/apps/user/features/chat/utils/modeBadge";

// Components
import Badge from "@/shared/components/ui/Badge";
import Dialog from "@/shared/components/ui/Dialog";
import GrowableButton from "@/shared/components/ui/GrowableButton";

// Hooks
import { useDialogContext } from "@/app/contexts/useDialogContext";
import { toast } from "@/shared/lib/toast";
import { cn } from "@/shared/lib/cn";

const MODE_OPTIONS: Array<{
	mode: ChatMode;
	icon: typeof MessageSquare;
	titleKey: string;
	descKey: string;
}> = [
	{
		mode: "general",
		icon: MessageSquare,
		titleKey: "chat.modes.general.title",
		descKey: "chat.modes.general.desc",
	},
	{
		mode: "resume_builder",
		icon: FilePlus2,
		titleKey: "chat.modes.resume_builder.title",
		descKey: "chat.modes.resume_builder.desc",
	},
	{
		mode: "job_search",
		icon: BriefcaseBusiness,
		titleKey: "chat.modes.job_search.title",
		descKey: "chat.modes.job_search.desc",
	},
	{
		mode: "interview",
		icon: Mic,
		titleKey: "chat.modes.interview.title",
		descKey: "chat.modes.interview.desc",
	},
];

export default function NewChatDialog() {
	const { t } = useTranslation("common");
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const dialog = useDialogContext();

	const [creatingMode, setCreatingMode] = useState<ChatMode | null>(null);
	// Reuse Idempotency-Key across retries of the same mode selection so double-clicks never duplicate
	const keyByModeRef = useRef<Partial<Record<ChatMode, string>>>({});

	async function handleSelectMode(mode: ChatMode) {
		if (creatingMode || isChatModeDisabled(mode)) return;
		setCreatingMode(mode);

		const idemKey =
			keyByModeRef.current[mode] ?? createIdempotencyKey(`create-${mode}`);
		keyByModeRef.current[mode] = idemKey;

		try {
			const res = await chatAPI.newChat({ mode }, idemKey);
			delete keyByModeRef.current[mode];
			const { chat } = res.data;
			await queryClient.invalidateQueries({ queryKey: ["chatHistory"] });
			dialog.closeDialog();
			navigate(`/chats/${chat.chat_id}`);
		} catch {
			toast.error(
				t("chat.createFailed", {
					defaultValue: "ایجاد چت جدید با خطا مواجه شد.",
				}),
			);
		} finally {
			setCreatingMode(null);
		}
	}

	return (
		<Dialog
			title={t("chat.selectModeTitle", {
				defaultValue: "انتخاب حالت گفتگوی جدید",
			})}
			trigger={
				<GrowableButton
					label={t("chat.newChat")}
					icon={
						<PenBox
							strokeWidth={1.5}
							className="size-5 text-primary-action transition-colors duration-200 group-hover:text-on-accent group-focus-visible:text-on-accent"
						/>
					}
				/>
			}>
			<div dir="rtl" className="grid grid-cols-1 gap-3 sm:grid-cols-2">
				{MODE_OPTIONS.map(({ mode, icon: Icon, titleKey, descKey }) => {
					const isLoading = creatingMode === mode;
					const isDisabledMode = isChatModeDisabled(mode);
					const isBlocked =
						isDisabledMode || (Boolean(creatingMode) && !isLoading);

					return (
						<button
							key={mode}
							type="button"
							aria-disabled={isBlocked || isLoading}
							aria-busy={isLoading}
							onClick={() => {
								if (isBlocked || isLoading) return;
								void handleSelectMode(mode);
							}}
							className={cn(
								"flex cursor-pointer flex-col items-start gap-2 rounded-xl border border-border bg-surface p-4 text-right transition-all duration-150",
								!creatingMode &&
									!isDisabledMode &&
									"hover:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
								isBlocked && "pointer-events-none opacity-60",
								isLoading && "pointer-events-none",
								isDisabledMode && "opacity-60",
							)}>
							<div className="flex w-full items-center justify-between gap-2">
								<span className="flex size-9 items-center justify-center rounded-lg bg-accent/10 text-accent">
									{isLoading ? (
										<LoaderCircle className="size-5 animate-spin" />
									) : (
										<Icon className="size-5" />
									)}
								</span>
								<div className="flex flex-col items-end gap-1">
									<span className="text-base font-bold text-primary-text">
										{t(titleKey)}
									</span>
									{isDisabledMode ? (
										<Badge variant="warning">
											{t("chat.comingSoon", {
												defaultValue: "Coming Soon",
											})}
										</Badge>
									) : null}
								</div>
							</div>
							<p className="text-xs leading-relaxed text-text-muted">
								{t(descKey)}
							</p>
						</button>
					);
				})}
			</div>
		</Dialog>
	);
}
