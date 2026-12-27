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
import IncomeIcon from "~icons/solar/money-bag-linear";
import CustomersIcon from "~icons/solar/user-id-linear";
import CoachesIcon from "~icons/solar/shop-2-linear";
import CheckInIcon from "~icons/solar/chat-round-check-linear";
import HomeIcon from "~icons/solar/home-2-linear";
import AssistantIcon from "~icons/solar/chat-round-dots-linear";
import ChartIcon from "~icons/solar/chart-2-linear";
import GraphIcon from "~icons/solar/graph-up-linear";
import UsersIcon from "~icons/solar/users-group-rounded-linear";
import TalkIcon from "~icons/solar/chat-line-linear";
import ClassIcon from "~icons/solar/users-group-two-rounded-linear";
import CupIcon from "~icons/solar/cup-star-linear";
import PapersIcon from "~icons/solar/document-text-linear";
import HabitIcon from "~icons/solar/leaf-linear";
import type { Me } from "@/features/auth";
import type { Section } from "@/features/brand";
import { t } from "@/strings";

export type NavItem = { to: string; label: string; Icon: ComponentType<SVGProps<SVGSVGElement>>; /** Left out of the phone's bottom bar. */ menuOnly?: boolean };

// A phone's bottom bar holds four; the full menu is in the drawer.
export const PHONE_TABS = 4;

const home: NavItem = { to: "/", label: t.nav.home, Icon: HomeIcon };

/** The pages an athlete has only while the coach keeps them open, or there is something in them. */
export type Extras = { chat: boolean; habits: boolean; classes: boolean };
const NO_EXTRAS: Extras = { chat: false, habits: false, classes: false };

export const platformOf = (me: Me) => (!me.runs_platform ? "none" : me.only_platform ? "only" : "beside");

// The menu tree, per role, in one place. A page is added here when it exists; the coach may take a
// student's page out (all but the first), and the assistant is there for students once he opens it.
export function navFor(role: Me["role"], isShown: (section: Section) => boolean, hasAssistant = false, platform: "none" | "beside" | "only" = "none", extras = NO_EXTRAS): NavItem[] {
	// A panel with no gym in it has four pages, which are the phone's bottom bar too.
	const income: NavItem = { to: platform === "only" ? "/" : "/income", label: t.platformIncome.nav, Icon: IncomeIcon };
	const selling: NavItem[] = [income, { to: "/customers", label: t.customers.nav, Icon: CustomersIcon }, { to: "/coaches", label: t.platform.nav, Icon: CoachesIcon }];
	const settings: NavItem = { to: "/settings", label: t.nav.settings, Icon: SettingsIcon };
	if (role === "admin" && platform === "only") return [...selling, settings];
	const assistant: NavItem = { to: "/assistant", label: t.nav.assistant, Icon: AssistantIcon };
	if (role === "admin") {
		return [
			home,
			// The daily four come first — they are the phone's bottom bar. Class types and messages
			// live inside settings, which keeps the menu short.
			{ to: "/attendance", label: t.nav.attendance, Icon: CheckIcon },
			{ to: "/students", label: t.nav.students, Icon: UsersIcon },
			{ to: "/plans", label: t.nav.plans, Icon: GiftIcon, menuOnly: true },
			{ to: "/timetable", label: t.nav.timetable, Icon: CalendarMarkIcon },
			{ to: "/finance", label: t.nav.finance, Icon: WalletIcon },
			{ to: "/chat", label: t.chat.nav, Icon: TalkIcon },
			{ to: "/group-classes", label: t.groupClasses.nav, Icon: ClassIcon },
			assistant,
			{ to: "/reports", label: t.nav.reports, Icon: ChartIcon },
			{ to: "/monitor", label: t.progress.nav, Icon: GraphIcon },
			{ to: "/followups", label: t.nav.followups, Icon: PhoneIcon },
			{ to: "/growth", label: t.nav.growth, Icon: GrowthIcon },
			{ to: "/check-ins", label: t.nav.checkins, Icon: CheckInIcon },
			{ to: "/challenges", label: t.habits.nav, Icon: CupIcon },
			{ to: "/papers", label: t.papers.nav, Icon: PapersIcon },
			{ to: "/registrations", label: t.nav.registrations, Icon: FormIcon },
			...(platform === "beside" ? selling : []),
			settings,
		];
	}
	const pages: [Section, NavItem["Icon"]][] = [
		["order", BagIcon], ["courses", CalendarIcon], ["programs", GiftIcon], ["payments", WalletIcon], ["progress", ChartIcon], ["calories", FireIcon],
	];
	return [
		home,
		...pages.filter(([section]) => isShown(section)).map(([section, Icon]) => ({ to: `/${section}`, label: t.nav[section], Icon })),
		...(extras.chat ? [{ to: "/chat", label: t.chat.nav, Icon: TalkIcon }] : []),
		...(extras.classes ? [{ to: "/group-classes", label: t.groupClasses.nav, Icon: ClassIcon }] : []),
		...(extras.habits ? [{ to: "/habits", label: t.habits.nav, Icon: HabitIcon }] : []),
		...(hasAssistant ? [assistant] : []),
		{ to: "/health", label: t.papers.nav, Icon: PapersIcon },
	];
}
