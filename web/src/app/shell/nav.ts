import type { ComponentType, SVGProps } from "react";
import CalendarIcon from "~icons/solar/calendar-linear";
import CalendarMarkIcon from "~icons/solar/calendar-mark-linear";
import PhoneIcon from "~icons/solar/phone-calling-linear";
import SettingsIcon from "~icons/solar/settings-linear";
import CheckIcon from "~icons/solar/check-circle-linear";
import WalletIcon from "~icons/solar/wallet-linear";
import FireIcon from "~icons/solar/fire-linear";
import BagIcon from "~icons/solar/bag-check-linear";
import FormIcon from "~icons/solar/clipboard-list-linear";
import GiftIcon from "~icons/solar/gift-linear";
import GrowthIcon from "~icons/solar/megaphone-linear";
import CoachesIcon from "~icons/solar/shop-2-linear";
import CheckInIcon from "~icons/solar/chat-round-check-linear";
import HomeIcon from "~icons/solar/home-2-linear";
import AssistantIcon from "~icons/solar/chat-round-dots-linear";
import ChartIcon from "~icons/solar/chart-2-linear";
import GraphIcon from "~icons/solar/graph-up-linear";
import UsersIcon from "~icons/solar/users-group-rounded-linear";
import type { Me } from "@/features/auth";
import type { Section } from "@/features/brand";
import { t } from "@/strings";

export type NavItem = { to: string; label: string; Icon: ComponentType<SVGProps<SVGSVGElement>> };

// A phone's bottom bar holds four; the full menu is in the drawer.
export const PHONE_TABS = 4;

const home: NavItem = { to: "/", label: t.nav.home, Icon: HomeIcon };

// The menu tree, per role, in one place. A page is added here when it exists; the coach may take a
// student's page out (all but the first), and the assistant is there for students once he opens it.
export function navFor(role: Me["role"], isShown: (section: Section) => boolean, hasAssistant = false, runsPlatform = false): NavItem[] {
	const assistant: NavItem = { to: "/assistant", label: t.nav.assistant, Icon: AssistantIcon };
	if (role === "admin") {
		return [
			home,
			// The daily four come first — they are the phone's bottom bar. Class types and messages
			// live inside settings, which keeps the menu short.
			{ to: "/attendance", label: t.nav.attendance, Icon: CheckIcon },
			{ to: "/students", label: t.nav.students, Icon: UsersIcon },
			{ to: "/timetable", label: t.nav.timetable, Icon: CalendarMarkIcon },
			{ to: "/finance", label: t.nav.finance, Icon: WalletIcon },
			assistant,
			{ to: "/reports", label: t.nav.reports, Icon: ChartIcon },
			{ to: "/monitor", label: t.progress.nav, Icon: GraphIcon },
			{ to: "/followups", label: t.nav.followups, Icon: PhoneIcon },
			{ to: "/growth", label: t.nav.growth, Icon: GrowthIcon },
			{ to: "/check-ins", label: t.nav.checkins, Icon: CheckInIcon },
			{ to: "/registrations", label: t.nav.registrations, Icon: FormIcon },
			{ to: "/plans", label: t.nav.plans, Icon: GiftIcon },
			...(runsPlatform ? [{ to: "/coaches", label: t.platform.nav, Icon: CoachesIcon }] : []),
			{ to: "/settings", label: t.nav.settings, Icon: SettingsIcon },
		];
	}
	const pages: [Section, NavItem["Icon"]][] = [
		["order", BagIcon], ["courses", CalendarIcon], ["programs", GiftIcon], ["payments", WalletIcon], ["progress", ChartIcon], ["calories", FireIcon],
	];
	return [home, ...pages.filter(([section]) => isShown(section)).map(([section, Icon]) => ({ to: `/${section}`, label: t.nav[section], Icon })), ...(hasAssistant ? [assistant] : [])];
}
