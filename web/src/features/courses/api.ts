import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";

export type CourseSummary = {
	id: number;
	client_id: number;
	client_name: string;
	class_title: string;
	class_type_id: number;
	weekdays: number[];
	class_times: Record<string, string>;
	status: "ACTIVE" | "FINISHED" | "PAUSED";
	status_label: string;
	start: string;
	schedule: string;
	/** A remote student's course: days from `start` to `end`, no sessions. */
	term: boolean;
	end: string | null;
	end_iso: string | null;
	days_left: number | null;
	/** The whole length of such a course, in days. */
	days_total: number | null;
	total: number;
	consumed: number;
	remaining: number;
	allowed_absence: number;
	absent_allowed: number;
	absent_unauthorized: number;
};

export type Slot = {
	iso: string;
	date: string;
	weekday: string;
	status: string | null;
	label: string;
	session_no: number | null;
	note: string | null;
};

export type CoursePayment = { id: number; amount: number; date: string; kind: string; note: string | null };
export type CourseDetail = CourseSummary & {
	slots: Slot[];
	tuition?: number;
	gym_fee?: number;
	paid?: number;
	outstanding?: number;
	next_tuition?: number | null;
	next_gym_fee?: number | null;
	payments?: CoursePayment[];
	notes?: number;
};

export const myCoursesQuery = queryOptions({
	queryKey: ["me", "courses"],
	queryFn: () => apiFetch<CourseSummary[]>("/api/me/courses"),
});

/** The student reads their own course; the coach reads any course by id. */
export const courseQuery = (role: "admin" | "student", id: number) =>
	queryOptions({
		queryKey: [role, "course", id],
		queryFn: () => apiFetch<CourseDetail>(role === "admin" ? `/api/admin/courses/${id}` : `/api/me/courses/${id}`),
	});

/** «۱۲ روز مانده», «امروز آخرین روز» or «تمام شده», for a term. */
export function termLeft(course: Pick<CourseSummary, "status" | "days_left">): string {
	const left = course.days_left ?? 0;
	if (course.status === "FINISHED" || left < 0) return t.course.termOver;
	return left === 0 ? t.course.termToday : fill(t.course.daysLeft, { n: formatNumber(left) });
}
