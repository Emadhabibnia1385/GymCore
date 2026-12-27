import { useQuery } from "@tanstack/react-query";
import { EmptyState, ErrorState, ImageViewer, PageHeader, PageSkeleton, SectionCard } from "@nyxon/nasim";
import { useState } from "react";
import { BrandMark, Contacts, NyxonCredit } from "@/features/brand";
import { ApiError } from "@/shared/api";
import { t } from "@/strings";
import { type Exercise, SECTIONS, sharedImage, sharedWorkoutQuery } from "./api";
import { Item } from "./WorkoutItemCard";

const v = t.workouts.view;

/** The program behind the code on its PDF: pictures moving, nothing to sign in to, nothing to change. */
export function SharedWorkoutPage({ code }: { code: string }) {
	const query = useQuery(sharedWorkoutQuery(code));
	const [zoomed, setZoomed] = useState<Exercise | null>(null);
	const picture = (exercise: Exercise) => sharedImage(code, exercise);
	const src = zoomed ? picture(zoomed) : null;
	const workout = query.data;
	return (
		<div className="flex min-h-dvh flex-col">
			<header className="flex justify-center border-b border-border bg-surface py-4"><BrandMark /></header>
			<main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-4 px-page py-6">
				{query.isPending ? <PageSkeleton /> : query.isError ? (
					query.error instanceof ApiError && query.error.status === 404 ? <EmptyState as="h1" title={v.gone} description={v.goneHint} /> : <ErrorState as="h1" onRetry={() => void query.refetch()} />
				) : null}
				{workout ? (
					<>
						<PageHeader title={workout.title} description={workout.date} />
						{SECTIONS.map((section) => {
							const items = workout.item_list.filter((item) => item.section === section);
							return items.length === 0 ? null : (
								<section key={section} className="flex flex-col gap-3">
									<h2 className="text-lg font-semibold">{t.workouts.build.sections[section]}</h2>
									<ol className="grid grid-cols-1 gap-3 lg:grid-cols-2">
										{items.map((item) => <Item key={item.id} item={item} picture={picture} onZoom={setZoomed} />)}
									</ol>
								</section>
							);
						})}
						{workout.rest_between ? <p className="text-sm"><span className="text-muted">{v.rest}: </span><bdi>{workout.rest_between}</bdi></p> : null}
						{workout.note ? <SectionCard title={v.coachNote}><p className="whitespace-pre-line">{workout.note}</p></SectionCard> : null}
					</>
				) : null}
				<Contacts className="justify-center pt-4 text-muted" />
				<NyxonCredit />
			</main>
			{zoomed && src ? <ImageViewer isOpen onOpenChange={(isOpen) => !isOpen && setZoomed(null)} src={src} title={zoomed.name} /> : null}
		</div>
	);
}
