import { Button } from "@nyxon/nasim";
import { t } from "@/strings";
import { clock } from "./figures";
import type { useRest } from "./useRest";

const r = t.training;
const STEP = 15;

/** The countdown, above the phone's menu: big enough to read from the bench. */
export function RestBar({ rest }: { rest: ReturnType<typeof useRest> }) {
	if (!rest.isOn) return null;
	return (
		<div className="fixed inset-x-3 bottom-[calc(var(--nasim-bottom-bar,0px)+0.75rem)] z-20 mx-auto flex max-w-xl items-center justify-between gap-3 rounded-2xl border border-accent bg-surface p-3 shadow-lg">
			<div className="flex min-w-0 flex-col">
				<span className="text-xs text-muted" aria-live="polite">{rest.isOver ? r.restOver : r.rest}</span>
				<span role="timer" dir="ltr" className="text-end text-3xl font-bold tabular-nums">{clock(rest.left)}</span>
			</div>
			<div className="flex gap-2">
				{rest.isOver ? null : <Button isIconOnly variant="secondary" className="size-11" aria-label={r.less} isDisabled={rest.left <= STEP} onPress={() => rest.add(-STEP)}><Plus n={-STEP} /></Button>}
				<Button isIconOnly variant="secondary" className="size-11" aria-label={r.more} onPress={() => rest.add(STEP)}><Plus n={STEP} /></Button>
				<Button variant={rest.isOver ? "primary" : "ghost"} className="min-h-11" onPress={rest.stop}>{rest.isOver ? t.common.close : r.skip}</Button>
			</div>
		</div>
	);
}

const signed = new Intl.NumberFormat("fa-IR", { signDisplay: "always" });
const Plus = ({ n }: { n: number }) => <bdi dir="ltr" aria-hidden>{signed.format(n)}</bdi>;
