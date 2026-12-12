import {
	Activity,
	Briefcase,
	Coins,
	FileText,
	LayoutDashboard,
	LifeBuoy,
	MessageCircle,
	MessageSquareText,
	Users,
} from "lucide-react";
import type { NavItem } from "@/shared/components/layout";

export const adminMenuItems: NavItem[] = [
	{
		labelKey: "nav.dashboard",
		path: "dashboard",
		icon: LayoutDashboard,
		to: "/admin/dashboard",
	},
	{
		labelKey: "nav.users",
		path: "users",
		icon: Users,
		to: "/admin/users",
	},
	{
		labelKey: "nav.tickets",
		path: "tickets",
		icon: LifeBuoy,
		to: "/admin/tickets",
	},
	{
		labelKey: "nav.jobs",
		path: "jobs",
		icon: Briefcase,
		to: "/admin/jobs",
	},
	{
		labelKey: "nav.chats",
		path: "chats",
		icon: MessageSquareText,
		to: "/admin/chats",
	},
	{
		labelKey: "nav.resumes",
		path: "resumes",
		icon: FileText,
		to: "/admin/resumes",
	},
	{
		labelKey: "nav.billing",
		path: "billing",
		icon: Coins,
		to: "/admin/billing",
	},
	{
		labelKey: "nav.logs",
		path: "logs",
		icon: Activity,
		to: "/admin/logs",
	},
	{
		labelKey: "nav.backToApp",
		path: "chats",
		icon: MessageCircle,
		to: "/chats",
	},
];
