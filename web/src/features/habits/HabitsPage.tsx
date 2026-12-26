import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, EmptyState, ErrorState, LinkButton, PageHeader, PageSkeleton, SectionCard, StatCard, StatusChip, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import { tv } from "tailwind-variants";
import { myWaitingQuery } from "@/features/waiting";
import { isoDay } from "@/shared/DatePick";
import { formatNumber } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type Habits, habitsOfQuery, logHabit, myHabitsQuery, removeHabit } from "./api";
import { MyChallenges } from "./MyChallenges";
import { Failed, HabitCard } from "./HabitCard";
import { HabitForm } from "./HabitForm";

const h = t.habits;
type Day = "today" | "yesterday";

/** The athlete's day: each habit with its count, the chain of whole days, and the challenges. */
export function HabitsPage() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(myHabitsQuery);
	const [day, setDay] = useState<Day>("today");
	const [isAdding, setAdding] = useState(false);
	const took = (habits: Habits) => queryClient.setQueryData(myHabitsQuery.queryKey, habits);
	const log = useMutation({
		mutationFn: ({ id, amount }: { id: number; amount: number }) => logHabit(id, amount, day === "today" ? null : isoDay(-1)),
		scope: { id: "habit-log" }, // one at a time, so the last press is the last word
		onMutate: ({ id, amount }) => {
			void queryClient.cancelQueries({ queryKey: myHabitsQuery.queryKey });
			queryClient.setQueryData(myHabitsQuery.queryKey, (now) => now && { ...now, habits: now.habits.map((one) => (one.id === id ? { ...one, [day]: amount } : one)) });
		},
		onSuccess: (habits) => { if (queryClient.isMutating() === 1) took(habits); },
		onError: () => void refetch(),
		onSettled: () => void queryClient.invalidateQueries({ queryKey: ["me", "challenges"] }),
	});
	const remove = useMutation({ mutationFn: (id: number) => removeHabit(id), onSuccess: took });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	if (!data.on) return <div className="flex flex-col gap-4"><PageHeader title={h.nav} /><EmptyState title={h.off} description={h.offStudent} /></div>;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={h.title} description={h.hint} actions={data.habits.length ? <Button size="sm" onPress={() => setAdding(true)}>{h.add}</Button> : undefined} />
			<Failed error={log.error ?? remove.error} />
			{data.habits.length === 0 ? <EmptyState title={h.none} description={h.noneHint} action={{ label: h.add, onPress: () => setAdding(true) }} /> : (
				<>
					<ScrollChips label={h.day} value={day} onChange={(value) => setDay(value as Day)} options={[{ value: "today", label: h.today }, { value: "yesterday", label: h.yesterday }]} />
					<ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
						{data.habits.map((habit) => <HabitCard key={habit.id} habit={habit} amount={habit[day]} onLog={(amount) => log.mutate({ id: habit.id, amount })} onRemove={habit.by_coach ? undefined : () => remove.mutate(habit.id)} />)}
					</ul>
					<Chain habits={data} />
				</>
			)}
			<MyChallenges />
			{isAdding ? <HabitForm taken={data.habits} onClose={() => setAdding(false)} onSaved={(habits) => { took(habits); setAdding(false); }} /> : null}
		</div>
	);
}

const dot = tv({ base: "flex size-8 items-center justify-center rounded-lg border text-xs font-medium tabular-nums", variants: { state: { whole: "border-accent bg-accent text-accent-foreground", some: "border-accent/50 bg-accent/15 text-foreground", none: "border-border text-muted" } } });

function Chain({ habits }: { habits: Habits }) {
	return (
		<div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
			<StatCard label={h.streak} value={fill(h.streakOf, { n: formatNumber(habits.streak) })} hint={h.streakHint} footer={habits.best ? <span className="text-sm text-muted">{fill(h.best, { n: formatNumber(habits.best) })}</span> : undefined} />
			<SectionCard title={h.twoWeeks} className="lg:col-span-2">
				<ol className="flex flex-wrap gap-2">
					{habits.days.map((day) => (
						<li key={day.iso} className={dot({ state: day.total > 0 && day.done === day.total ? "whole" : day.done > 0 ? "some" : "none" })} title={fill(h.dayText, { date: day.date, done: formatNumber(day.done), total: formatNumber(day.total) })}>
							<span aria-hidden>{formatNumber(day.done)}</span>
							<span className="sr-only">{fill(h.dayText, { date: day.date, done: formatNumber(day.done), total: formatNumber(day.total) })}</span>
						</li>
					))}
				</ol>
				<ul aria-label={h.badges} className="mt-4 flex flex-wrap gap-2">
					{habits.badges.map((badge) => <li key={badge.days}><StatusChip size="sm" tone={badge.earned ? "success" : "neutral"} label={`${fill(h.badge, { n: formatNumber(badge.days) })} · ${badge.earned ? h.badgeEarned : h.badgeLeft}`} /></li>)}
				</ul>
			</SectionCard>
		</div>
	);
}

/** In the coach's page of an athlete. */
export function StudentHabits({ person }: { person: number }) {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(habitsOfQuery(person));
	const [isAdding, setAdding] = useState(false);
	const took = (habits: Habits) => queryClient.setQueryData(habitsOfQuery(person).queryKey, habits);
	const remove = useMutation({ mutationFn: (id: number) => removeHabit(id, person), onSuccess: took });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	if (!data.on) return <EmptyState title={h.off} description={h.offCoach} action={{ label: h.turnOn, href: "/challenges" }} />;
	return (
		<div className="flex flex-col gap-4">
			<div className="flex justify-end"><Button size="sm" onPress={() => setAdding(true)}>{h.give}</Button></div>
			<Failed error={remove.error} />
			{data.habits.length === 0 ? <EmptyState title={h.noneCoach} /> : (
				<>
					<ul className="grid grid-cols-1 gap-3 md:grid-cols-2">{data.habits.map((habit) => <HabitCard key={habit.id} habit={habit} amount={habit.today} onRemove={() => remove.mutate(habit.id)} />)}</ul>
					<Chain habits={data} />
				</>
			)}
			{isAdding ? <HabitForm person={person} taken={data.habits} onClose={() => setAdding(false)} onSaved={(habits) => { took(habits); setAdding(false); }} /> : null}
		</div>
	);
}

/** On the athlete's home, once they keep a habit. */
export function HabitsCard() {
	const isOn = useQuery(myWaitingQuery).data?.habits ?? false;
	const { data } = useQuery({ ...myHabitsQuery, enabled: isOn });
	if (!data?.habits.length) return null;
	const done = data.habits.filter((habit) => habit.today >= habit.target).length;
	const text = fill(h.homeText, { done: formatNumber(done), total: formatNumber(data.habits.length) });
	return (
		<SectionCard title={h.homeTitle} actions={<LinkButton size="sm" href="/habits">{h.homeAction}</LinkButton>}>
			<UsageBar warningAt={101} dangerAt={101} label={data.streak ? `${h.streak}: ${formatNumber(data.streak)}` : h.today} used={done} total={data.habits.length} valueText={text} />
		</SectionCard>
	);
}
