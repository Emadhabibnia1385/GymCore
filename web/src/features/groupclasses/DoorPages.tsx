import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, CodeField, ErrorState, Notice, PageHeader, PageSkeleton, ResultState } from "@nyxon/nasim";
import { useEffect, useRef, useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { arrive, doorQuery } from "./api";
import { digits } from "./ClassHead";

const g = t.groupClasses;
const LENGTH = 8;

/** The screen by the door: a QR that changes every half minute, so a photo of it is worth nothing. */
export function DoorScreen() {
	const query = useQuery(doorQuery);
	const box = useRef<HTMLDivElement>(null);
	const [now, setNow] = useState(() => Date.now());
	useEffect(() => {
		const timer = setInterval(() => setNow(Date.now()), 1000);
		return () => clearInterval(timer);
	}, []);
	if (query.isPending) return <PageSkeleton />;
	if (query.isError && !query.data) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	const { code, left, qr } = query.data;
	const seconds = Math.max(0, left - Math.floor((now - query.dataUpdatedAt) / 1000));
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={g.doorTitle} description={g.doorHint} backHref="/group-classes" actions={<Button size="sm" variant="secondary" onPress={() => void box.current?.requestFullscreen?.()}>{g.doorFull}</Button>} />
			<div ref={box} className="flex flex-col items-center justify-center gap-6 rounded-2xl border border-border bg-surface p-6 text-center">
				<h2 className="text-2xl font-bold">{g.doorScan}</h2>
				{/* Drawn by our own server from our own address; dark on white in both themes, as cameras need. */}
				<img alt={g.doorQr} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(qr)}`} className="size-72 max-w-full rounded-2xl border border-border bg-white sm:size-96" />
				<p className="text-muted">{g.doorType}</p>
				<p dir="ltr" className="text-4xl font-bold tracking-widest tabular-nums">{digits(`${code.slice(0, 4)} ${code.slice(4)}`)}</p>
				{query.isError ? <Notice tone="danger" role="alert">{t.errors.generic}</Notice> : <p className="text-sm text-muted tabular-nums">{fill(g.doorNext, { n: formatNumber(seconds) })}</p>}
			</div>
		</div>
	);
}

/** Where the QR leads: the athlete's own sessions of today are recorded at once. */
export function ArrivePage({ scanned }: { scanned?: string }) {
	const queryClient = useQueryClient();
	const [code, setCode] = useState(scanned ?? "");
	const come = useMutation({ mutationFn: arrive, onSuccess: () => queryClient.invalidateQueries({ queryKey: ["me"] }) });
	const isSent = useRef(false);
	const { mutate } = come;
	useEffect(() => {
		if (!scanned || isSent.current) return;
		isSent.current = true;
		mutate(scanned);
	}, [scanned, mutate]);
	if (come.isSuccess) {
		const all = come.data;
		return (
			<ResultState
				as="h1"
				status="success"
				title={all.every((one) => one.again) ? g.arriveAgain : g.arriveDone}
				details={all.map((one) => ({ label: one.title, value: one.note ?? (one.time ? fill(g.arriveAt, { time: digits(one.time) }) : "—") }))}
				action={{ label: g.arriveBack, href: "/" }}
			/>
		);
	}
	return (
		<div className="mx-auto flex w-full max-w-lg flex-col gap-4">
			<PageHeader title={g.arriveTitle} description={g.arriveHint} />
			{come.isError ? <Notice tone="danger" role="alert">{come.error.message}</Notice> : null}
			<CodeField label={g.arriveCode} length={LENGTH} value={code} onChange={setCode} />
			<Button size="lg" isDisabled={code.length !== LENGTH} isPending={come.isPending} onPress={() => come.mutate(code)}>{g.arrive}</Button>
		</div>
	);
}
