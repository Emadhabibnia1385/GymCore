import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, SectionCard, StatusChip } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { hideSetup, type Setup, setupQuery } from "./api";

const s = t.setup;

/** A new gym's first morning: what is left before its first student can use the panel, next step first. */
export function SetupCard({ setup }: { setup: Setup }) {
	const queryClient = useQueryClient();
	const hide = useMutation({ mutationFn: hideSetup, onSuccess: () => queryClient.invalidateQueries({ queryKey: setupQuery.queryKey }) });
	const done = setup.steps.filter((step) => step.done).length;
	const next = setup.steps.find((step) => !step.done);
	return (
		<SectionCard
			title={s.title}
			description={`${s.hint} ${fill(s.progress, { done: formatNumber(done), total: formatNumber(setup.steps.length) })}`}
			actions={<Button size="sm" variant="secondary" isPending={hide.isPending} onPress={() => hide.mutate()}>{s.hide}</Button>}
		>
			<ol className="flex flex-col gap-2">
				{setup.steps.map((step, index) => (
					<li key={step.key}>
						{step.done ? (
							<span className="flex min-h-12 items-center justify-between gap-3 rounded-field border border-border px-4 text-muted">
								<span>{step.title}</span>
								<StatusChip size="sm" tone="success" label={s.done} />
							</span>
						) : (
							<Link to={step.to} className={`flex items-center gap-4 rounded-field border p-4 outline-none hover:bg-surface-secondary focus-visible:ring-2 focus-visible:ring-accent ${step === next ? "border-accent bg-accent/10" : "border-border"}`}>
								<span className="w-4 shrink-0 text-center font-bold tabular-nums" aria-hidden>{formatNumber(index + 1)}</span>
								<span className="flex min-w-0 flex-1 flex-col gap-1">
									<span className="font-medium">{step.title}</span>
									<span className="text-sm text-muted">{step.hint}</span>
								</span>
								{step === next ? <span className="shrink-0 rounded-field bg-accent px-3 py-1.5 text-sm font-medium text-accent-foreground">{s.start}</span> : null}
							</Link>
						)}
					</li>
				))}
			</ol>
		</SectionCard>
	);
}
