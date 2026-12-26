import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, EmptyState, Notice, ErrorState, KeyValueList, PageHeader, PageSkeleton, SectionCard, StatCard, StaticTable, StatusChip, Tabs } from "@nyxon/nasim";
import { CourseSummaryCard, termLeft } from "@/features/courses";
import { CourseFormSheet, deleteStudent, StudentFormSheet, TermFormSheet, type CourseDraft, type StudentDraft, type TermDraft } from "@/features/manage";
import { PaymentSheet, type PaymentTarget } from "@/features/money";
import { AvatarEditor } from "@/features/avatar";
import { BodyTab } from "@/features/body";
import { StudentCheckIns } from "@/features/checkins";
import { NutritionTab } from "@/features/nutrition";
import { StudentHabits } from "@/features/habits";
import { StudentPapers } from "@/features/papers";
import { StudentProgress } from "@/features/progress";
import { StudentTrainings } from "@/features/training";
import { TalkButton } from "@/features/chat";
import { RecordsTab } from "@/features/workouts";
import { PersonAvatar } from "@/shared/PersonAvatar";
import { ActivityList } from "./ActivityList";
import { NotesCard } from "./NotesCard";
import { WebAccessCard } from "./WebAccessCard";
import { useState } from "react";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { studentQuery } from "./api";

const p = t.profile;

export function StudentProfilePage({ id, tab = "overview" }: { id: number; tab?: string }) {
	const { data, isPending, isError, refetch } = useQuery(studentQuery(id));
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const [editing, setEditing] = useState<StudentDraft | null>(null);
	const [course, setCourse] = useState<CourseDraft | null>(null);
	const [term, setTerm] = useState<TermDraft | null>(null);
	const [payment, setPayment] = useState<PaymentTarget | null>(null);
	const [confirmDelete, setConfirmDelete] = useState(false);
	const remove = useMutation({
		mutationFn: () => deleteStudent(id),
		onSuccess: async () => {
			await queryClient.invalidateQueries({ queryKey: ["admin"] });
			await navigate({ to: "/students" });
		},
	});
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;

	const accounts = [data.on_telegram ? p.telegram : "", data.on_bale ? p.bale : "", data.username ? p.webPanel : ""].filter(Boolean);
	const active = data.courses.filter((course) => course.status === "ACTIVE");
	const others = data.courses.filter((course) => course.status !== "ACTIVE");
	const remaining = active.reduce((sum, course) => sum + course.remaining, 0);
	const stats = data.stats;
	const absences = stats.absent_allowed + stats.absent_unauthorized;
	const remote = data.kind === "ONLINE";
	const newCourse = () => remote ? setTerm({ courseId: null, clientId: data.id, end: null, tuition: 0 }) : setCourse({ courseId: null, clientId: data.id, classTypeId: null, sessions: 12, tuition: 0, gymFee: 0, allowed: 2, weekdays: [], times: {} });
	const pay = () => {
		const latest = active[0] ?? data.courses[0];
		setPayment({ personId: data.id, courseId: latest?.id ?? null, name: data.name, course: latest?.class_title ?? t.money.noCourse });
	};
	const courseList = (list: typeof data.courses) => (
		<ul className="grid grid-cols-1 gap-4 *:only:col-span-full xl:grid-cols-2">
			{list.map((item) => (
				<li key={item.id} className="flex flex-col gap-2">
					<CourseSummaryCard course={item} level={3} />
					<Link to="/courses/$id" params={{ id: String(item.id) }} className="text-sm text-accent underline">
						{item.term ? t.course.manageTerm : t.course.manage}
					</Link>
				</li>
			))}
		</ul>
	);

	return (
		<div className="flex flex-col gap-4">
			<PageHeader
				title={data.name}
				backHref="/students"
				description={data.phone ?? undefined}
				meta={
					<span className="flex flex-wrap items-center gap-2">
						<PersonAvatar id={data.id} name={data.name} size={40} src={data.avatar ? `/api/admin/students/${data.id}/avatar?v=${data.avatar}` : null} character={data.character} />
						<StatusChip size="sm" tone="neutral" label={data.kind === "ONLINE" ? t.students.online : t.students.inPerson} />
						{accounts.map((label) => <StatusChip key={label} size="sm" tone="info" label={label} />)}
					</span>
				}
				actions={
					<div className="flex flex-wrap gap-2">
						{data.phone ? <a href={`tel:${data.phone}`} className="inline-flex min-h-9 items-center rounded-field border border-border px-3 text-sm hover:bg-surface-secondary">{p.call}</a> : null}
						<TalkButton person={data.id} />
						<Button size="sm" onPress={newCourse}>{t.manage.addCourse}</Button>
						<Button size="sm" variant="secondary" onPress={pay}>{t.money.recordPayment}</Button>
						<Link to="/plans" search={{ tab: "build", person: data.id, name: data.name }} className="inline-flex min-h-9 items-center rounded-field border border-border px-3 text-sm hover:bg-surface-secondary">{p.buildProgram}</Link>
						<Link to="/plans" search={{ tab: "send", person: data.id, name: data.name }} className="inline-flex min-h-9 items-center rounded-field border border-border px-3 text-sm hover:bg-surface-secondary">{p.sendProgram}</Link>
						<Button size="sm" variant="secondary" onPress={() => setEditing({ id: data.id, name: data.name, phone: data.phone ?? "", phone2: data.phone2 ?? "", kind: data.kind, gender: data.gender })}>{t.manage.editStudent}</Button>
					</div>
				}
			/>

			<div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2 xl:grid-cols-4">
				{remote ? (
					<>
						<StatCard label={t.course.termLeft} value={active[0]?.term ? termLeft(active[0]) : "—"} hint={active[0]?.term ? `${t.course.end}: ${active[0].end}` : p.noActive} />
						<StatCard label={p.programs} value={formatNumber(data.programs.length + data.packages.length)} />
					</>
				) : (
					<>
						<StatCard label={p.remaining} value={formatNumber(remaining)} hint={active.length > 0 ? active.map((course) => course.class_title).join("، ") : p.noActive} />
						<StatCard label={p.rate} value={stats.rate === null ? "—" : `${formatNumber(stats.rate)}٪`} hint={fill(p.rateHint, { p: formatNumber(stats.present), a: formatNumber(absences) })} />
					</>
				)}
				<StatCard label={p.paid} value={formatToman(data.paid)} hint={data.owing > 0 ? fill(p.owesHint, { amount: formatToman(data.owing) }) : p.settled} />
				<StatCard label={p.since} value={stats.since ?? "—"} hint={fill(p.coursesCount, { n: formatNumber(stats.courses) })} />
			</div>

			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
				<div className="min-w-0 lg:col-span-2">
					<Tabs
						label={data.name}
						defaultSelectedKey={tab}
						items={[
							{
								id: "overview",
								label: p.tabOverview,
								content: (
									<div className="flex flex-col gap-4 pt-4">
										{remote && stats.present + absences === 0 ? null : <SectionCard title={p.sessionsTitle}>
											<KeyValueList
												layout="grid"
												items={[
													{ label: p.nextSession, value: stats.next_session ?? "—", numeric: true },
													{ label: p.lastSession, value: stats.last_session ?? "—", numeric: true },
													{ label: p.present, value: formatNumber(stats.present), numeric: true },
													{ label: p.absentAllowed, value: formatNumber(stats.absent_allowed), numeric: true },
													{ label: p.absentUnauthorized, value: formatNumber(stats.absent_unauthorized), numeric: true },
													{ label: p.cancelled, value: formatNumber(stats.cancelled), numeric: true },
												]}
											/>
										</SectionCard>}
										{active.length > 0 ? courseList(active.slice(0, 1)) : null}
										<SectionCard title={p.activity}>
											<ActivityList rows={data.activity} />
										</SectionCard>
									</div>
								),
							},
							{
								id: "courses",
								label: `${p.courses} (${formatNumber(data.courses.length)})`,
								content: (
									<div className="flex flex-col gap-4 pt-4">
										{data.courses.length === 0 ? <EmptyState title={p.noCourses} /> : null}
										{active.length > 0 ? courseList(active) : null}
										{others.length > 0 ? (
											<section className="flex flex-col gap-3">
												<h2 className="text-sm font-semibold text-muted">{p.past}</h2>
												{courseList(others)}
											</section>
										) : null}
									</div>
								),
							},
							{
								id: "money",
								label: p.tabMoney,
								content: (
									<div className="flex flex-col gap-4 pt-4">
										<KeyValueList
											layout="grid"
											items={[
												{ label: p.paid, value: formatToman(data.paid), numeric: true },
												{ label: p.owing, value: data.owing > 0 ? formatToman(data.owing) : p.settled, numeric: true },
												{ label: p.paymentCount, value: formatNumber(stats.payment_count), numeric: true },
												{ label: p.averagePayment, value: formatToman(stats.average_payment), numeric: true },
											]}
										/>
										{data.payments.length === 0 ? (
											<EmptyState title={p.noPayments} />
										) : (
											<StaticTable
												caption={p.payments}
												columns={[p.date, p.amount]}
												rows={data.payments.map((payment) => ({ id: String(payment.id), cells: [payment.date, formatToman(payment.amount)] }))}
											/>
										)}
									</div>
								),
							},
							{
								id: "programs",
								label: p.tabPrograms,
								content: (
									<div className="pt-4">
										{data.programs.length === 0 && data.packages.length === 0 ? (
											<EmptyState title={p.noPrograms} />
										) : (
											<ul className="grid grid-cols-1 gap-2 md:grid-cols-2">
												{data.packages.map((pkg) => (
													<li key={`pkg-${pkg.id}`} className="flex items-center justify-between rounded-field border border-border p-3">
														<span>📦 {pkg.title}</span>
														<span className="text-xs text-muted">{fill(t.programs.items, { n: formatNumber(pkg.items) })}</span>
													</li>
												))}
												{data.programs.map((program) => (
													<li key={program.id} className="flex items-center justify-between gap-3 rounded-field border border-border p-3">
														{program.workout_id ? <Link to="/plans/workout/$id" params={{ id: String(program.workout_id) }} className="text-accent underline">🏋️ {program.title}</Link> : <span>{program.title}</span>}
														<span className="text-xs text-muted">{program.date}</span>
													</li>
												))}
											</ul>
										)}
									</div>
								),
							},
							{ id: "body", label: t.progress.tab, content: <div className="flex flex-col gap-4 pt-4"><StudentProgress id={data.id} name={data.name} /><BodyTab id={data.id} /></div> },
							{ id: "checkins", label: t.checkin.studentTab, content: <div className="pt-4"><StudentCheckIns id={data.id} /></div> },
							{ id: "training", label: t.training.tab, content: <div className="pt-4"><StudentTrainings person={data.id} /></div> },
							{ id: "records", label: t.workouts.record.tab, content: <div className="pt-4"><RecordsTab person={data.id} /></div> },
							{ id: "nutrition", label: t.nutrition.tab, content: <div className="pt-4"><NutritionTab person={data.id} name={data.name} /></div> },
							{ id: "habits", label: t.habits.tab, content: <div className="pt-4"><StudentHabits person={data.id} /></div> },
							{ id: "papers", label: t.papers.tab, content: <div className="pt-4"><StudentPapers person={data.id} name={data.name} /></div> },
							{
								id: "notes",
								label: `${p.tabNotes} (${formatNumber(data.notes)})`,
								content: (
									<div className="pt-4">
										<NotesCard id={data.id} name={data.name} />
									</div>
								),
							},
						]}
					/>
				</div>

				<div className="flex flex-col gap-4">
					<SectionCard title={p.contact}>
						<KeyValueList
							items={[
								{ label: p.phone, value: data.phone ?? "—", ltr: true },
								!!data.phone2 && { label: p.phone2, value: data.phone2, ltr: true },
								{ label: p.accounts, value: accounts.join("، ") || p.noAccounts },
							]}
						/>
					</SectionCard>
					<SectionCard title={t.avatar.studentTitle}>
						<AvatarEditor base={`/api/admin/students/${data.id}/avatar`} version={data.avatar} character={data.character} id={data.id} name={data.name} onChange={() => void queryClient.invalidateQueries({ queryKey: ["admin"] })} />
					</SectionCard>
					<WebAccessCard id={data.id} username={data.username} />
					{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
					<Button variant="danger-soft" onPress={() => setConfirmDelete(true)}>{t.manage.deleteStudent}</Button>
				</div>
			</div>

			<ConfirmDialog isOpen={confirmDelete} onOpenChange={setConfirmDelete} tone="danger" title={t.manage.deleteStudentTitle} description={t.manage.deleteStudentBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
			<StudentFormSheet draft={editing} onClose={() => setEditing(null)} />
			<CourseFormSheet draft={course} onClose={() => setCourse(null)} onSaved={(courseId) => courseId && void navigate({ to: "/courses/$id", params: { id: String(courseId) } })} />
			<TermFormSheet draft={term} onClose={() => setTerm(null)} onSaved={(courseId) => void navigate({ to: "/courses/$id", params: { id: String(courseId) } })} />
			<PaymentSheet target={payment} onClose={() => setPayment(null)} />
		</div>
	);
}
