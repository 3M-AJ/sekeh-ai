import { FileText } from "lucide-react";
import { useTranslation } from "react-i18next";

import ResumeDetailDialog from "@/apps/admin/features/resumes/components/ResumeDetailDialog";
import { useResumesPage } from "@/apps/admin/features/resumes/hooks/useResumesPage";
import EmptyState from "@/shared/components/feedback/EmptyState";
import AdminTable from "@/shared/components/layout/AdminTable";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import Input from "@/shared/components/ui/Input";
import Pagination from "@/shared/components/ui/Pagination";

export default function AdminResumesPage() {
	const { t } = useTranslation("common");
	const { search, setSearch, setPage, data, resumes, isPending } =
		useResumesPage();

	return (
		<Section
			className="overflow-hidden"
			title={
				<PageTitle
					icon={FileText}
					title={t("admin.resumes.title")}
					desc={t("admin.resumes.description")}
				/>
			}
			header={
				<Input
					value={search}
					onChange={(e) => setSearch(e.target.value)}
					placeholder={t("admin.resumes.searchPlaceholder")}
					className="w-72 max-md:w-full"
				/>
			}>
			<AdminTable
				isPending={isPending}
				columns={5}
				hideOnMobile={[2, 3]}
				headers={
					<>
						<th className="p-3 text-end font-semibold">
							{t("admin.columnTitle")}
						</th>
						<th className="p-3 text-end font-semibold">
							{t("admin.tickets.columnUser")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.resumes.columnLength")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.tickets.columnUpdated")}
						</th>
						<th className="p-3 text-end font-semibold" />
					</>
				}
				empty={
					!isPending && resumes.length === 0 ? (
						<tr>
							<td colSpan={5}>
								<EmptyState
									message={t("admin.resumes.empty")}
									icon={FileText}
									className="py-12"
								/>
							</td>
						</tr>
					) : null
				}>
				{resumes.map((r) => (
					<tr key={r.id} className="border-t border-border hover:bg-surface/50">
						<td className="p-3">
							<div className="flex flex-col">
								<span className="font-medium text-primary-text">{r.title}</span>
								<span className="line-clamp-1 text-xs text-text-muted">
									{r.content_preview}
								</span>
							</div>
						</td>
						<td className="p-3 text-xs text-text-muted">{r.user.username}</td>
						<td className="p-3 text-xs text-text-muted max-md:hidden">
							{r.content_length} {t("admin.resumes.chars")}
						</td>
						<td className="p-3 text-xs text-text-muted max-md:hidden">
							{new Date(r.updated_at).toLocaleString()}
						</td>
						<td className="p-3">
							<ResumeDetailDialog resume={r} />
						</td>
					</tr>
				))}
			</AdminTable>

			{data && (
				<Pagination page={data.page} pages={data.pages} onChange={setPage} />
			)}
		</Section>
	);
}
