import { useQuery } from "@tanstack/react-query";
import { LinkButton, Notice } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { myWaitingQuery } from "./api";

/** On the athlete's home: only what the coach is waiting for, or has said. */
export function HomeNotices() {
	const { data } = useQuery(myWaitingQuery);
	if (!data) return null;
	const rows = [
		...(data.unread ? [{ key: "chat", text: fill(t.chat.homeTitle, { n: formatNumber(data.unread) }), href: "/chat", action: t.chat.homeAction }] : []),
		...(data.health ? [{ key: "health", text: t.papers.homeHealth, href: "/health", action: t.papers.homeHealthAction }] : []),
		...data.contracts.map(({ id, title }) => ({ key: `contract-${id}`, text: fill(t.papers.homeContract, { title }), href: `/contracts/${id}`, action: t.papers.homeContractAction })),
	];
	return rows.map((row) => (
		<Notice key={row.key} tone="info">
			<span className="flex flex-wrap items-center justify-between gap-3">
				<span>{row.text}</span>
				<LinkButton size="sm" href={row.href}>{row.action}</LinkButton>
			</span>
		</Notice>
	));
}
