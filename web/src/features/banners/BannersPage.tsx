import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, ConfirmDialog, Cover, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import PictureIcon from "~icons/solar/gallery-wide-linear";
import { fill, t } from "@/strings";
import { type Banner, bannersQuery, deleteBanner, draftImage, moveBanner, type Place } from "./api";
import { BannerForm } from "./BannerForm";

const b = t.banners;

/** The coach's advertising slides, for the student's first page, the order page and the sign-in page. */
export function BannersPage() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(bannersQuery);
	const [editing, setEditing] = useState<{ place: Place; row: Banner | null } | null>(null);
	const [removing, setRemoving] = useState<Banner | null>(null);
	const store = (rows: Banner[]) => {
		queryClient.setQueryData(bannersQuery.queryKey, rows);
		void queryClient.invalidateQueries({ queryKey: ["banners"] });
	};
	const move = useMutation({ mutationFn: ({ id, by }: { id: number; by: -1 | 1 }) => moveBanner(id, by), onSuccess: store });
	const remove = useMutation({ mutationFn: deleteBanner, onSuccess: store, onSettled: () => setRemoving(null) });
	const done = () => {
		setEditing(null);
		void queryClient.invalidateQueries({ queryKey: bannersQuery.queryKey });
		void queryClient.invalidateQueries({ queryKey: ["banners"] });
	};
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const error = move.error ?? remove.error;

	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={b.title} description={b.hint} backHref="/settings" />
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{(["HOME", "ORDER", "LOGIN"] as const).map((place) => {
				const rows = data.filter((row) => row.place === place);
				return (
					<SectionCard key={place} title={b.places[place]} description={b.placeHints[place]} actions={<Button size="sm" onPress={() => setEditing({ place, row: null })}>{b.add}</Button>}>
						{rows.length === 0 ? <EmptyState title={b.none} /> : (
							<ul className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
								{rows.map((row, index) => (
									<li key={row.id} className="flex flex-col gap-3 rounded-2xl border border-border p-3">
										<Cover src={draftImage(row) ?? undefined} icon={<PictureIcon />} />
										<div className="flex items-start justify-between gap-2">
											<span className="flex min-w-0 flex-col">
												<span className="truncate font-medium">{row.title}</span>
												<span className="line-clamp-2 text-sm text-muted">{row.text}</span>
											</span>
											{row.active ? null : <StatusChip size="sm" tone="neutral" label={b.off} />}
										</div>
										<div className="mt-auto flex flex-wrap gap-2">
											<Button size="sm" variant="secondary" aria-label={`${t.common.edit} ${row.title}`} onPress={() => setEditing({ place, row })}>{t.common.edit}</Button>
											<Button size="sm" variant="secondary" isDisabled={index === 0} aria-label={`${b.up} ${row.title}`} onPress={() => move.mutate({ id: row.id, by: -1 })}>{b.up}</Button>
											<Button size="sm" variant="secondary" isDisabled={index === rows.length - 1} aria-label={`${b.down} ${row.title}`} onPress={() => move.mutate({ id: row.id, by: 1 })}>{b.down}</Button>
											<Button size="sm" variant="danger-soft" aria-label={`${t.common.delete} ${row.title}`} onPress={() => setRemoving(row)}>{t.common.delete}</Button>
										</div>
									</li>
								))}
							</ul>
						)}
					</SectionCard>
				);
			})}
			<BottomSheet isOpen={editing !== null} onOpenChange={(open) => !open && setEditing(null)} title={editing?.row ? b.edit : b.add}>
				{editing ? <BannerForm key={editing.row?.id ?? editing.place} row={editing.row} place={editing.place} onDone={done} /> : null}
			</BottomSheet>
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(open) => !open && setRemoving(null)} tone="danger" title={fill(b.deleteTitle, { name: removing?.title ?? "" })} description={b.deleteBody} confirmLabel={t.common.delete} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing.id); }} />
		</div>
	);
}
