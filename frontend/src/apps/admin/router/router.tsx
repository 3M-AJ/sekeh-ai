import { lazy } from "react";
import { Navigate, Route } from "react-router";
import AdminLayout from "@/apps/admin/layouts/AdminLayout";

const DashboardPage = lazy(
	() => import("@/apps/admin/features/dashboard/pages/DashboardPage"),
);
const UsersPage = lazy(
	() => import("@/apps/admin/features/users/pages/UsersPage"),
);
const TicketsPage = lazy(
	() => import("@/apps/admin/features/tickets/pages/TicketsPage"),
);
const JobsPage = lazy(
	() => import("@/apps/admin/features/jobs/pages/JobsPage"),
);
const ChatsPage = lazy(
	() => import("@/apps/admin/features/chats/pages/ChatsPage"),
);
const ResumesPage = lazy(
	() => import("@/apps/admin/features/resumes/pages/ResumesPage"),
);
const BillingPage = lazy(
	() => import("@/apps/admin/features/billing/pages/BillingPage"),
);
const LogsPage = lazy(
	() => import("@/apps/admin/features/logs/pages/LogsPage"),
);

export const adminRouteElements = (
	<Route path="admin" element={<AdminLayout />}>
		<Route index element={<Navigate to="dashboard" replace />} />
		<Route path="dashboard" element={<DashboardPage />} />
		<Route path="users" element={<UsersPage />} />
		<Route path="tickets" element={<TicketsPage />} />
		<Route path="jobs" element={<JobsPage />} />
		<Route path="chats" element={<ChatsPage />} />
		<Route path="resumes" element={<ResumesPage />} />
		<Route path="billing" element={<BillingPage />} />
		<Route path="logs" element={<LogsPage />} />
	</Route>
);
