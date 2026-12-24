import { queryOptions } from "@tanstack/react-query";
import type { CourseSummary } from "@/features/courses";
import { apiFetch } from "@/shared/api";

export type HomeProgram = { id: number; title: string; type_title: string; date: string; workout_id: number | null; nutrition_id: number | null };
export type WeekDay = { iso: string; weekday: string; trained: boolean; planned: boolean; today: boolean };
export type Weight = { latest: number; date: string; change: number | null; points: number[] };
export type Home = {
	today: string;
	name: string;
	avatar: number | null;
	character: string | null;
	active_course: CourseSummary | null;
	programs: number;
	packages: number;
	rate: number | null;
	renew: boolean;
	upcoming: { iso: string; date: string; weekday: string; time: string }[];
	recent: { iso: string; date: string; weekday: string; status: string; label: string; session_no: number | null }[];
	latest_programs: HomeProgram[];
	training: { workout_id: number; title: string; done: number; total: number } | null;
	week: WeekDay[];
	weight: Weight | null;
};

// Read again on every visit: the student comes back here from ticking exercises.
export const homeQuery = queryOptions({ queryKey: ["me", "home"], queryFn: () => apiFetch<Home>("/api/me/home"), refetchOnMount: "always" });
