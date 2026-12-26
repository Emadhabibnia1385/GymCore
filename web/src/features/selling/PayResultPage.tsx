import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard } from "@nyxon/nasim";
import { ApiError } from "@/shared/api";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { payResultQuery } from "./api";

const r = t.gateway.result;
const TONE = { STARTED: "info", VERIFIED: "info", PAID: "success", FAILED: "danger", UNKNOWN: "warning" } as const;

/** Where the bank sends people back: what became of this one payment. */
export function PayResultPage({ token }: { token: string }) {
	const { data, isPending, isError, error, refetch } = useQuery(payResultQuery(token));
	return (
		<main className="mx-auto flex min-h-dvh w-full max-w-md flex-col justify-center gap-4 p-4">
			{isPending ? <PageSkeleton /> : isError ? (error instanceof ApiError && error.status === 404 ? <EmptyState as="h1" title={error.message} /> : <ErrorState as="h1" onRetry={() => void refetch()} />) : (
				<>
					<PageHeader title={r.title} />
					<SectionCard title={r.about}>
						<div className="flex flex-col gap-4">
							<Notice tone={TONE[data.status]} role="status">{r.say[data.status]}</Notice>
							<p className="text-lg font-bold tabular-nums">{formatToman(data.amount)}</p>
							<p className="text-sm text-muted">{data.gateway}{data.reference ? ` · ${fill(t.gateway.reference, { ref: `\u2066${data.reference}\u2069` })}` : ""}</p>
							<Link to="/payments" className="text-accent underline">{r.back}</Link>
						</div>
					</SectionCard>
				</>
			)}
		</main>
	);
}
