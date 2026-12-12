import { NavLink, useLocation } from "react-router";
import { useTranslation } from "react-i18next";
import type { NavItem } from "./types";
import type { ReactNode } from "react";
import { cn } from "@/shared/lib/cn";

interface SidebarProps {
	items: NavItem[];
	footer?: ReactNode;
}

function isActivePath(pathname: string, path: string, href: string) {
	if (pathname === href) return true;
	if (href === "/chats") {
		return pathname === "/chats" || pathname.startsWith("/chats/");
	}
	if (pathname === `/${path}` && !href.startsWith("/admin/")) return true;
	return pathname.startsWith(`${href}/`);
}

export default function Sidebar({ items, footer }: SidebarProps) {
	const location = useLocation();
	const { t } = useTranslation("common");

	return (
		<nav className="flex h-full w-full flex-col items-start gap-2.5 overflow-y-auto bg-background p-2.5 scrollbar-gray">
			{items.map(({ icon: Icon, path, labelKey, to }) => {
				const href = to ?? `/${path}`;
				const isThisPage = isActivePath(location.pathname, path, href);

				return (
					<NavLink
						to={href}
						aria-current={isThisPage ? "page" : undefined}
						className={cn(
							"flex w-full cursor-pointer items-center gap-3 rounded-lg px-3 py-2 transition-colors duration-150",
							"focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
							isThisPage ? "bg-accent" : "hover:bg-accent-soft",
						)}
						key={`${path}-icon`}
						id={`${path}-icon`}>
						<Icon
							className={cn(
								"shrink-0 max-md:size-5 md:size-5",
								isThisPage ? "text-on-accent" : "text-primary-action",
							)}
						/>
						<span
							className={cn(
								"truncate text-sm font-semibold",
								isThisPage ? "text-on-accent" : "text-primary-text",
							)}>
							{t(labelKey)}
						</span>
					</NavLink>
				);
			})}
			{footer}
		</nav>
	);
}
