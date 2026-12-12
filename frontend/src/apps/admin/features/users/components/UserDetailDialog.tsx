import { useState } from "react";
import { Coins, Eye, Shield, UserCheck } from "lucide-react";
import { useTranslation } from "react-i18next";

import { usersAPI } from "@/apps/admin/features/users/service/usersService";
import type { AdminUser } from "@/apps/admin/features/users/types";
import useProfile from "@/apps/user/features/profile/store/profileStore";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Dialog from "@/shared/components/ui/Dialog";
import DialogIconTrigger from "@/shared/components/ui/DialogIconTrigger";
import Input from "@/shared/components/ui/Input";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { cn } from "@/shared/lib/cn";
import { toast } from "@/shared/lib/toast";

interface UserDetailDialogProps {
	user: AdminUser;
}

export default function UserDetailDialog({ user }: UserDetailDialogProps) {
	const { t } = useTranslation("common");
	const { profile: currentAdmin } = useProfile();
	const [shouldLoad, setShouldLoad] = useState(false);

	const [fullName, setFullName] = useState<string | null>(null);
	const [username, setUsername] = useState<string | null>(null);
	const [email, setEmail] = useState<string | null>(null);
	const [phoneNumber, setPhoneNumber] = useState<string | null>(null);
	const [coinDelta, setCoinDelta] = useState("");
	const [coinReason, setCoinReason] = useState("");

	const { data, isPending } = useCustomQuery(
		() => usersAPI.userDetail(user.user_id),
		{
			queryKey: ["adminUserDetail", user.user_id],
			enabled: shouldLoad,
			suppressErrorToast: true,
		},
	);

	const detail = data?.data;
	const activeUser = detail?.user ?? user;
	const isSelf = currentAdmin?.user_id === activeUser.user_id;

	const resolvedFullName = fullName ?? activeUser.full_name ?? "";
	const resolvedUsername = username ?? activeUser.username ?? "";
	const resolvedEmail = email ?? activeUser.email ?? "";
	const resolvedPhone = phoneNumber ?? activeUser.phone_number ?? "";

	const updateUserMutation = useCustomMutation(usersAPI.updateUser, {
		invalidateKeys: [
			["adminUsers"],
			["adminUserDetail", user.user_id],
		],
		onSuccess: () => {
			toast.success(t("toasts:admin.success.userUpdated"));
		},
	});

	const updateRoleMutation = useCustomMutation(usersAPI.updateUserRole, {
		invalidateKeys: [
			["adminUsers"],
			["adminUserDetail", user.user_id],
			["adminStats"],
		],
		onSuccess: () => {
			toast.success(t("toasts:admin.success.roleUpdated"));
		},
	});

	const walletMutation = useCustomMutation(usersAPI.adjustWallet, {
		invalidateKeys: [
			["adminUsers"],
			["adminUserDetail", user.user_id],
			["adminStats"],
			["adminBillingOverview"],
			["adminBillingLedger"],
		],
		onSuccess: () => {
			setCoinDelta("");
			setCoinReason("");
			toast.success(t("toasts:admin.success.walletAdjusted"));
		},
	});

	function handleSaveProfile(e: React.FormEvent) {
		e.preventDefault();
		updateUserMutation.mutate({
			user_id: activeUser.user_id,
			payload: {
				full_name: resolvedFullName,
				username: resolvedUsername,
				email: resolvedEmail,
				phone_number: resolvedPhone,
			},
		});
	}

	function handleAdjustCoins(e: React.FormEvent) {
		e.preventDefault();
		const parsed = Number.parseInt(coinDelta, 10);
		if (Number.isNaN(parsed) || parsed === 0) return;
		walletMutation.mutate({
			user_id: activeUser.user_id,
			payload: {
				amount_delta: parsed,
				reason: coinReason.trim() || "admin_adjustment",
			},
		});
	}

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<DialogIconTrigger
					label={t("admin.users.viewDetails")}
					icon={<Eye />}
					onClick={() => setShouldLoad(true)}
				/>
			}
			title={`${t("admin.users.detailTitle")} — ${activeUser.username}`}>
			<div className="flex flex-col gap-5">
				<div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface/40 p-4">
					<div className="flex flex-wrap items-center gap-2">
						<Badge variant={activeUser.role === "admin" ? "accent" : "muted"}>
							{activeUser.role === "admin"
								? t("admin.roleAdmin")
								: t("admin.roleUser")}
						</Badge>
						<Badge variant="info">
							{activeUser.auth_provider || "google"}
						</Badge>
						<Badge variant="warning">
							<Coins className="me-1 size-3" />
							{detail?.wallet_balance ?? activeUser.wallet_balance ?? 0}{" "}
							{t("admin.users.coinsUnit")}
						</Badge>
					</div>

					{!isSelf ? (
						<Button
							size="sm"
							variant={activeUser.role === "admin" ? "outline" : "default"}
							disabled={updateRoleMutation.isPending}
							onClick={() =>
								updateRoleMutation.mutate({
									user_id: activeUser.user_id,
									role: activeUser.role === "admin" ? "user" : "admin",
								})
							}>
							<Shield className="size-4" />
							<span>
								{activeUser.role === "admin"
									? t("admin.users.demoteToUser")
									: t("admin.users.promoteToAdmin")}
							</span>
						</Button>
					) : null}
				</div>

				{detail ? (
					<div className="grid grid-cols-5 gap-2 max-sm:grid-cols-2">
						{(
							[
								["chats", detail.counts.chats],
								["messages", detail.counts.messages],
								["resumes", detail.counts.resumes],
								["bookmarks", detail.counts.bookmarks],
								["tickets", detail.counts.tickets],
							] as const
						).map(([key, val]) => (
							<div
								key={key}
								className="rounded-md border border-border bg-surface/30 p-3 text-center">
								<p className="text-xs text-text-muted">
									{t(`admin.users.counts.${key}`)}
								</p>
								<p className="mt-1 text-lg font-bold text-primary-text">{val}</p>
							</div>
						))}
					</div>
				) : isPending ? (
					<LoadingBlock />
				) : null}

				<form
					onSubmit={handleSaveProfile}
					className="flex flex-col gap-3 rounded-lg border border-border p-4">
					<h4 className="flex items-center gap-2 text-sm font-semibold text-primary-text">
						<UserCheck className="size-4 text-accent" />
						<span>{t("admin.users.editProfileTitle")}</span>
					</h4>
					<div className="grid grid-cols-2 gap-3 max-sm:grid-cols-1">
						<Input
							label={t("admin.columnUsername")}
							value={resolvedUsername}
							onChange={(e) => setUsername(e.target.value)}
						/>
						<Input
							label={t("admin.users.fullName")}
							value={resolvedFullName}
							onChange={(e) => setFullName(e.target.value)}
						/>
						<Input
							label={t("admin.columnPhone")}
							value={resolvedPhone}
							onChange={(e) => setPhoneNumber(e.target.value)}
						/>
						<Input
							label={t("admin.columnEmail")}
							value={resolvedEmail}
							onChange={(e) => setEmail(e.target.value)}
						/>
					</div>
					<div className="flex justify-end">
						<Button
							type="submit"
							size="sm"
							disabled={updateUserMutation.isPending}>
							{t("actions.save")}
						</Button>
					</div>
				</form>

				<form
					onSubmit={handleAdjustCoins}
					className="flex flex-col gap-3 rounded-lg border border-border p-4">
					<h4 className="flex items-center gap-2 text-sm font-semibold text-primary-text">
						<Coins className="size-4 text-warning" />
						<span>{t("admin.users.walletAdjustTitle")}</span>
					</h4>
					<div className="grid grid-cols-2 gap-3 max-sm:grid-cols-1">
						<Input
							type="number"
							label={t("admin.users.coinDeltaLabel")}
							placeholder={t("admin.users.coinDeltaPlaceholder")}
							value={coinDelta}
							onChange={(e) => setCoinDelta(e.target.value)}
						/>
						<Input
							label={t("admin.users.coinReasonLabel")}
							placeholder={t("admin.users.coinReasonPlaceholder")}
							value={coinReason}
							onChange={(e) => setCoinReason(e.target.value)}
						/>
					</div>
					<div className="flex justify-end">
						<Button
							type="submit"
							size="sm"
							disabled={
								walletMutation.isPending ||
								!coinDelta ||
								Number.parseInt(coinDelta, 10) === 0
							}>
							{t("admin.users.applyCoinAdjustment")}
						</Button>
					</div>
				</form>

				{detail && detail.recent_ledger.length > 0 ? (
					<div className="flex flex-col gap-2">
						<h4 className="text-sm font-semibold text-primary-text">
							{t("admin.users.recentLedger")}
						</h4>
						<div className="flex flex-col gap-1.5">
							{detail.recent_ledger.map((item) => (
								<div
									key={item.ledger_id}
									className="flex items-center justify-between rounded-md border border-border bg-surface/20 px-3 py-2 text-xs">
									<span className="font-medium text-primary-text">
										{item.event_type}
									</span>
									<span
										className={cn(
											"font-bold",
											item.amount_delta >= 0
												? "text-match"
												: "text-primary-red",
										)}>
										{item.amount_delta >= 0
											? `+${item.amount_delta}`
											: item.amount_delta}
									</span>
									<span className="text-text-muted">
										{t("admin.billing.balanceAfter")}: {item.balance_after}
									</span>
									<span className="text-text-muted">
										{new Date(item.created_at).toLocaleString()}
									</span>
								</div>
							))}
						</div>
					</div>
				) : null}

				{detail && detail.recent_logs.length > 0 ? (
					<div className="flex flex-col gap-2">
						<h4 className="text-sm font-semibold text-primary-text">
							{t("admin.users.recentLogs")}
						</h4>
						<div className="flex flex-col gap-1.5">
							{detail.recent_logs.map((log) => (
								<div
									key={log.log_id}
									className="flex items-center justify-between gap-2 rounded-md border border-border bg-surface/20 px-3 py-2 text-xs">
									<span className="truncate font-mono text-primary-text">
										{log.action}
									</span>
									<span className="truncate text-text-muted">
										{log.message}
									</span>
									<span className="shrink-0 text-text-muted">
										{new Date(log.created_at).toLocaleString()}
									</span>
								</div>
							))}
						</div>
					</div>
				) : null}
			</div>
		</Dialog>
	);
}
