import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Outlet, useNavigate, useRouterState } from "@tanstack/react-router";
import { useEffect } from "react";
import { AccountMenu, AppShell, OfflineBanner, ThemeToggle } from "@nyxon/nasim";
import DownloadIcon from "~icons/solar/download-minimalistic-linear";
import UserIcon from "~icons/solar/user-circle-linear";
import LogoutIcon from "~icons/solar/logout-2-linear";
import { studentStateQuery } from "@/features/assistant";
import { logout, type Me } from "@/features/auth";
import { BrandMark, NyxonCredit, useSections } from "@/features/brand";
import { depositsQuery } from "@/features/payments";
import { platformWaitingQuery, SubscriptionBanner } from "@/features/platform";
import { coachWaitingQuery, myWaitingQuery } from "@/features/waiting";
import { useInstall } from "@/features/pwa";
import { Appear } from "@/shared/Appear";
import { t } from "@/strings";
import { navFor, platformOf } from "./nav";
import { PhoneTabBar } from "./PhoneTabBar";

export function AppFrame({ me }: { me: Me }) {
	const pathname = useRouterState({ select: (state) => state.location.pathname });
	// The page on screen, not the address: that one changes while the next page is still loading.
	const shown = useRouterState({ select: (state) => state.matches.at(-1)?.pathname ?? "" });
	const isCoach = me.role === "admin" && platformOf(me) !== "only";
	const waiting = useQuery({ ...depositsQuery, enabled: isCoach, refetchInterval: 60_000 }).data?.length;
	const hasAssistant = useQuery({ ...studentStateQuery, enabled: me.role === "student" }).data?.open ?? false;
	const coach = useQuery({ ...coachWaitingQuery, enabled: isCoach }).data;
	const mine = useQuery({ ...myWaitingQuery, enabled: me.role === "student" }).data;
	const selling = useQuery({ ...platformWaitingQuery, enabled: me.runs_platform, refetchInterval: 60_000 }).data;
	const badges: Record<string, number | undefined> = {
		"/finance": waiting,
		"/customers": selling?.leads,
		"/coaches": selling?.payments,
		"/chat": coach ? coach.unread + coach.forms : mine?.unread,
		"/papers": coach?.health,
		"/health": mine && Number(mine.health) + mine.contracts.length,
	};
	const navigate = useNavigate();
	const queryClient = useQueryClient();
	const install = useInstall();
	const isShown = useSections();

	async function signOut() {
		await logout();
		queryClient.clear();
		await navigate({ to: "/login" });
	}

	// The phone's menu drawer closes whenever the page changes, whatever in it was chosen (a page link, the
	// account menu, ...): the shell only closed it for its own links.
	useEffect(() => {
		const drawer = document.querySelector(`[role="dialog"][aria-label="${t.nav.label}"]`);
		if (drawer) document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
	}, [pathname]);

	const items = [
		{ id: "account", label: t.account.menu, href: "/account", icon: <UserIcon /> },
		...(install ? [{ id: "install", label: t.role.install, icon: <DownloadIcon /> }] : []),
		{ id: "logout", label: t.role.logout, icon: <LogoutIcon />, tone: "danger" as const },
	];

	return (
		<>
			<AppShell
				brand={<BrandMark />}
				// On a phone the logo sits in the middle of the top bar; from lg up it lives atop the sidebar.
				header={<div className="flex w-full justify-center lg:hidden"><BrandMark /></div>}
				navLabel={t.nav.label}
				nav={navFor(me.role, isShown, hasAssistant, platformOf(me), mine).map(({ to, label, Icon }) => ({
					href: to,
					label,
					icon: <Icon className="size-6" />,
					badge: badges[to],
					isCurrent: to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`),
				}))}
				// Below lg only: on a desktop the bar would hold this one button, so it is gone (index.css).
				topbar={<ThemeToggle lightLabel={t.theme.light} darkLabel={t.theme.dark} />}
				navDensity="comfortable"
				sidebarFooter={
					<div className="flex items-center gap-2">
					<div className="min-w-0 flex-1">
					<AccountMenu
						name={me.name}
						avatarSrc={me.avatar ? `/api/me/avatar?v=${me.avatar}` : (me.character ?? undefined)}
						description={platformOf(me) === "only" ? t.platform.ownerRole : me.role === "admin" ? t.role.coach : t.role.student}
						items={items}
						onAction={(id) => (id === "logout" ? void signOut() : void install?.())}
					/>
					</div>
					<ThemeToggle className="max-lg:hidden" lightLabel={t.theme.light} darkLabel={t.theme.dark} />
					</div>
				}
				banner={<><OfflineBanner /><SubscriptionBanner panel={me.role === "admin" ? me.panel : null} /></>}
				contentWidth="full"
			>
				<Appear id={shown}>
					<Outlet />
				</Appear>
				<NyxonCredit className="pt-8" />
			</AppShell>
			<PhoneTabBar me={me} isShown={isShown} />
		</>
	);
}
