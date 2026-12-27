import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { EmptyState, ErrorState, PageSkeleton } from "@nyxon/nasim";
import { BrandMark, Contacts, NyxonCredit } from "@/features/brand";
import { ApiError } from "@/shared/api";
import { formatToman } from "@/shared/format";
import { t } from "@/strings";
import { coachPageQuery, pictureUrl } from "./api";
import { SampleCard } from "./SampleCard";

const c = t.coachPage;
const BUY = "inline-flex min-h-11 items-center justify-center rounded-full bg-accent px-6 font-medium text-accent-foreground outline-none hover:opacity-90 focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2";

/** What a stranger with the coach's link reads: who they are, results, reviews, and what they sell. */
export function PublicPage() {
	const { data, isPending, isError, error, refetch } = useQuery(coachPageQuery);
	return (
		<div className="flex min-h-dvh flex-col">
			<header className="flex items-center justify-between gap-4 border-b border-border bg-surface px-page py-4"><BrandMark /><Link to="/login" className="text-sm text-accent">{t.login.signIn}</Link></header>
			<main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-12 px-page pt-8 pb-6">
				{isPending ? <PageSkeleton /> : isError ? (
					error instanceof ApiError && error.status === 404 ? <EmptyState as="h1" title={error.message} /> : <ErrorState as="h1" onRetry={() => void refetch()} />
				) : (
					<>
						<section className={`grid items-center gap-8 ${data.picture ? "md:grid-cols-[2fr_1fr]" : ""}`}>
							<div className="flex flex-col items-start gap-5">
								<h1 className="text-3xl font-black leading-snug md:text-4xl">{data.headline}</h1>
								<p className="whitespace-pre-line leading-relaxed">{data.about}</p>
								{data.points.length ? <ul className="flex list-disc flex-col gap-2 ps-5">{data.points.map((point) => <li key={point}>{point}</li>)}</ul> : null}
								{data.products.length ? <a href="#buy" className={BUY}>{c.seeCourses}</a> : null}
							</div>
							{data.picture ? <img src={pictureUrl("/api/coach-page", data.picture)} alt={c.coachPhoto} className="max-h-112 w-full rounded-2xl object-cover" /> : null}
						</section>
						{data.samples.length ? (
							<section className="flex flex-col gap-4">
								<h2 className="text-2xl font-bold">{c.results}</h2>
								<ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{data.samples.map((one) => <li key={one.id}><SampleCard sample={one} base="/api/coach-page" /></li>)}</ul>
								<p className="text-sm text-muted">{c.resultsNote}</p>
							</section>
						) : null}
						{data.reviews.length ? (
							<section className="flex flex-col gap-4">
								<h2 className="text-2xl font-bold">{c.reviews}</h2>
								<ul className="grid items-start gap-4 sm:grid-cols-2">{data.reviews.map((one) => <li key={`${one.name}-${one.text}`} className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-5"><p className="whitespace-pre-line">{one.text}</p><span className="text-sm text-muted">{one.name}</span></li>)}</ul>
							</section>
						) : null}
						{data.products.length ? (
							<section id="buy" className="flex scroll-mt-4 flex-col gap-4">
								<h2 className="text-2xl font-bold">{c.courses}</h2>
								<ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
									{data.products.map((one) => (
										<li key={one.id} className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-5">
											<h3 className="text-lg font-semibold">{one.title}</h3>
											{one.description ? <p className="whitespace-pre-line text-sm text-muted">{one.description}</p> : null}
											<p className="mt-auto text-xl font-bold tabular-nums">{formatToman(one.price)}</p>
											<Link to="/login" search={{ order: true, product: one.id }} className={BUY}>{c.buy}</Link>
										</li>
									))}
								</ul>
							</section>
						) : null}
					</>
				)}
				<Contacts className="justify-center text-muted" />
				<NyxonCredit />
			</main>
		</div>
	);
}
