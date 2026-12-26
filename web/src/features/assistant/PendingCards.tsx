import { Button, KeyValueList, SectionCard } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Card } from "./api";

const a = t.assistant;

/** What waits for a press, with every value of it: the server runs exactly this. */
export function PendingCards({ cards, onDecide }: { cards: Card[]; onDecide: (approve: boolean) => void }) {
	return (
		<SectionCard title={a.waiting}>
			<div className="flex max-h-[40dvh] flex-col gap-4 overflow-y-auto">
				{cards.map((card, i) => (
					// biome-ignore lint/suspicious/noArrayIndexKey: a fixed list, two may read the same
					<div key={i} className="flex flex-col gap-2">
						<h3 className="font-semibold">{card.title}</h3>
						{card.details.length ? <KeyValueList layout="stacked" items={card.details.map(([label, value]) => ({ label, value }))} /> : null}
					</div>
				))}
			</div>
			<div className="mt-4 flex flex-wrap gap-2">
				<Button onPress={() => onDecide(true)}>{cards.length > 1 ? fill(a.approveMany, { n: formatNumber(cards.length) }) : a.approve}</Button>
				<Button variant="secondary" onPress={() => onDecide(false)}>{a.decline}</Button>
			</div>
		</SectionCard>
	);
}
