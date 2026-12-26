import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import BagIcon from "~icons/solar/bag-check-linear";
import AssistantIcon from "~icons/solar/chat-round-dots-linear";
import CalculatorIcon from "~icons/solar/calculator-linear";
import ChartIcon from "~icons/solar/graph-up-linear";
import ProgramsIcon from "~icons/solar/clipboard-list-linear";
import { studentStateQuery } from "@/features/assistant";
import { useSections } from "@/features/brand";
import { t } from "@/strings";

const h = t.home;
const LINKS = [
	{ section: "programs", to: "/programs", label: t.nav.programs, hint: h.quickPrograms, Icon: ProgramsIcon },
	{ section: "progress", to: "/progress", label: t.nav.progress, hint: h.quickProgress, Icon: ChartIcon },
	{ section: "order", to: "/order", label: t.nav.order, hint: h.quickOrder, Icon: BagIcon },
	{ section: "calories", to: "/calories", label: t.nav.calories, hint: h.quickCalories, Icon: CalculatorIcon },
] as const;

export function QuickLinks() {
	const isShown = useSections();
	const hasAssistant = useQuery(studentStateQuery).data?.open;
	const links = [
		...(hasAssistant ? [{ to: "/assistant", label: t.assistant.home, hint: t.assistant.homeHint, Icon: AssistantIcon } as const] : []),
		...LINKS.filter(({ section }) => isShown(section)),
	];
	if (links.length === 0) return null;
	return (
		<nav aria-label={h.quick}>
			<ul className={links.length > 4 ? "grid grid-cols-2 gap-3 lg:grid-cols-5" : "grid grid-cols-2 gap-3 lg:grid-cols-4"}>
				{links.map(({ to, label, hint, Icon }) => (
					<li key={to}>
						<Link to={to} className="flex h-full items-center gap-3 rounded-2xl border border-border bg-surface p-3 outline-none transition-colors hover:border-accent focus-visible:ring-2 focus-visible:ring-accent lg:p-4">
							<span aria-hidden className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-accent/15 text-accent lg:size-12"><Icon className="size-6" /></span>
							<span className="flex min-w-0 flex-col">
								<span className="font-bold leading-snug">{label}</span>
								<span className="hidden text-sm text-muted sm:block">{hint}</span>
							</span>
						</Link>
					</li>
				))}
			</ul>
		</nav>
	);
}
