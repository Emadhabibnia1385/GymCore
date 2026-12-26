import { NavTabs } from "@nyxon/nasim";
import { t } from "@/strings";

const s = t.insights.tabs;

/** The pages under «مالی». */
export function MoneyTabs({ current }: { current: "books" | "analysis" | "pricing" }) {
	return (
		<NavTabs
			label={s.label}
			items={[
				{ href: "/finance", label: s.books, isCurrent: current === "books" },
				{ href: "/finance/analysis", label: s.analysis, isCurrent: current === "analysis" },
				{ href: "/finance/pricing", label: s.pricing, isCurrent: current === "pricing" },
			]}
		/>
	);
}
