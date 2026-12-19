import { Users } from "lucide-react";
import { useTranslation } from "react-i18next";

// Components
import DeleteUserDialog from "@/apps/admin/features/users/components/DeleteUserDialog";
import UserDetailDialog from "@/apps/admin/features/users/components/UserDetailDialog";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import AdminTable from "@/shared/components/layout/AdminTable";
import Badge from "@/shared/components/ui/Badge";
import Pagination from "@/shared/components/ui/Pagination";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import EmptyState from "@/shared/components/feedback/EmptyState";

// Hooks
import { useUsersPage } from "@/apps/admin/features/users/hooks/useUsersPage";
import { cn } from "@/shared/lib/cn";

export default function AdminUsersPage() {
	const { t } = useTranslation("common");
	const {
		search,
		roleFilter,
		providerFilter,
		setPage,
		handleSearchChange,
		handleRoleFilterChange,
		handleProviderFilterChange,
		handleDeleted,
		data,
		users,
		isPending,
	} = useUsersPage();

	return (
		<Section
			className="overflow-hidden"
			title={
				<PageTitle
					icon={Users}
					title={t("admin.usersTitle")}
					desc={t("admin.usersDescription")}
				/>
			}
			header={
				<>
					<Input
						value={search}
						onChange={(e) => handleSearchChange(e.target.value)}
						placeholder={t("admin.usersSearchPlaceholder")}
						className="w-60 max-md:w-full"
						aria-label={t("admin.usersSearchPlaceholder")}
					/>
					<select
						value={roleFilter}
						onChange={(e) => handleRoleFilterChange(e.target.value)}
						aria-label={t("admin.columnRole")}
						className={cn(fieldClassName, "w-32 border-border max-md:w-full")}>
						<option value="">{t("admin.users.allRoles")}</option>
						<option value="admin">{t("admin.roleAdmin")}</option>
						<option value="user">{t("admin.roleUser")}</option>
					</select>
					<select
						value={providerFilter}
						onChange={(e) => handleProviderFilterChange(e.target.value)}
						aria-label={t("admin.users.provider")}
						className={cn(fieldClassName, "w-36 border-border max-md:w-full")}>
						<option value="">{t("admin.users.allProviders")}</option>
						<option value="phone_otp">phone_otp</option>
						<option value="google">google</option>
					</select>
				</>
			}>
			<AdminTable
				isPending={isPending}
				columns={7}
				hideOnMobile={[1, 2, 4, 5]}
				headers={
					<>
						<th className="p-3 text-end font-semibold">
							{t("admin.columnUsername")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.columnPhone")} / {t("admin.columnEmail")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.users.provider")}
						</th>
						<th className="p-3 text-end font-semibold">
							{t("admin.columnRole")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.users.wallet")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.columnCreatedAt")}
						</th>
						<th className="p-3 text-end font-semibold" />
					</>
				}
				empty={
					!isPending && users.length === 0 ? (
						<tr>
							<td colSpan={7}>
								<EmptyState
									message={t("admin.usersEmpty")}
									icon={Users}
									className="py-12"
								/>
							</td>
						</tr>
					) : null
				}>
				{users.map((u) => (
					<tr
						key={u.user_id}
						className="border-t border-border transition-colors duration-150 hover:bg-surface/50">
						<td className="p-3">
							<div className="flex flex-col">
								<span className="font-medium text-primary-text">
									{u.username}
								</span>
								{u.full_name ? (
									<span className="text-xs text-text-muted">{u.full_name}</span>
								) : null}
							</div>
						</td>
						<td className="p-3 text-text-muted max-md:hidden">
							<div className="flex flex-col text-xs">
								<span>{u.phone_number ?? t("jobs.emptyValue")}</span>
								<span>{u.email ?? t("jobs.emptyValue")}</span>
							</div>
						</td>
						<td className="p-3 max-md:hidden">
							<Badge variant="info">{u.auth_provider ?? "google"}</Badge>
						</td>
						<td className="p-3">
							<Badge variant={u.role === "admin" ? "accent" : "muted"}>
								{u.role === "admin"
									? t("admin.roleAdmin")
									: t("admin.roleUser")}
							</Badge>
						</td>
						<td className="p-3 text-xs text-primary-text max-md:hidden">
							{u.wallet_balance ?? 0} {t("admin.users.coinsUnit")}
						</td>
						<td className="p-3 text-xs text-text-muted max-md:hidden">
							{new Date(u.created_at).toLocaleDateString()}
						</td>
						<td className="flex items-center gap-2 p-3">
							<UserDetailDialog user={u} />
							<DeleteUserDialog
								id={u.user_id}
								username={u.username}
								onDeleted={handleDeleted}
							/>
						</td>
					</tr>
				))}
			</AdminTable>

			{data?.data && (
				<Pagination
					page={data.data.page}
					pages={data.data.pages}
					onChange={setPage}
				/>
			)}
		</Section>
	);
}
