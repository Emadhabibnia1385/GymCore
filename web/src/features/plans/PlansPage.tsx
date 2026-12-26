import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Notice, PageHeader, SectionCard, SelectField, TextAreaField } from "@nyxon/nasim";
import { ScrollChips } from "@/shared/ScrollChips";
import { useState } from "react";
import { studentsQuery } from "@/features/students/api";
import { NutritionPicker } from "@/features/nutrition";
import { ExercisesTab, TemplatesTab, WorkoutsTab } from "@/features/workouts";
import { Appear } from "@/shared/Appear";
import { FilePick } from "@/shared/FilePick";
import { t } from "@/strings";
import { sendProgram, typesQuery } from "./api";
import { PackagesTab } from "./PackagesTab";
import { TypesTab } from "./TypesTab";

const p = t.plans;
export type PlansTab = "build" | "templates" | "nutrition" | "send" | "packages" | "bank" | "types";
export type PlansSearch = { tab?: PlansTab; person?: number; name?: string };

/** The tab lives in the address, so Back returns to it and a profile can open one for its student. */
export function PlansPage({ search, onSearch }: { search: PlansSearch; onSearch: (search: PlansSearch) => void }) {
	const tab = search.tab ?? "build";
	const person = search.person ? { id: search.person, name: search.name ?? "" } : null;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={p.title} description={p.hint} />
			<ScrollChips label={p.title} value={tab} onChange={(value) => onSearch({ tab: value as PlansTab })} options={[{ value: "build", label: t.workouts.tabBuild }, { value: "templates", label: t.templates.tab }, { value: "nutrition", label: t.nutrition.tab }, { value: "send", label: p.tabSend }, { value: "packages", label: p.tabPackages }, { value: "bank", label: t.workouts.tabBank }, { value: "types", label: p.tabTypes }]} />
			<Appear id={tab}>{tab === "build" ? <WorkoutsTab person={person} /> : tab === "templates" ? <TemplatesTab /> : tab === "nutrition" ? <NutritionPicker person={person} /> : tab === "bank" ? <ExercisesTab /> : tab === "send" ? <SendProgram person={person} /> : tab === "packages" ? <PackagesTab /> : <TypesTab />}</Appear>
		</div>
	);
}

function SendProgram({ person: opened }: { person: { id: number } | null }) {
	const queryClient = useQueryClient();
	const students = useQuery(studentsQuery(null, ""));
	const types = useQuery(typesQuery);
	const [person, setPerson] = useState<string | null>(opened ? String(opened.id) : null);
	const [kind, setKind] = useState<string | null>(null);
	const [note, setNote] = useState("");
	const [file, setFile] = useState<File | null>(null);
	const send = useMutation({
		mutationFn: () => sendProgram({ personId: Number(person), typeId: Number(kind), note, file }),
		onSuccess: async () => {
			setNote("");
			setFile(null);
			await queryClient.invalidateQueries({ queryKey: ["admin"] });
		},
	});
	return (
		<SectionCard title={p.tabSend} description={p.sendHint}>
			<div className="flex flex-col gap-4">
				{send.isSuccess ? <Notice tone="success" role="status">{p.sent}</Notice> : null}
				{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				<SelectField label={p.student} value={person} onChange={setPerson} options={(students.data?.rows ?? []).map((row) => ({ value: String(row.id), label: row.name }))} />
				<SelectField label={p.type} value={kind} onChange={setKind} options={(types.data ?? []).filter((x) => x.active).map((x) => ({ value: String(x.id), label: x.title }))} />
				<TextAreaField label={p.note} value={note} onChange={setNote} rows={4} maxLength={3500} />
				<FilePick label={p.file} file={file} onChange={setFile} />
				<Button size="lg" isDisabled={!person || !kind || (!note.trim() && !file)} isPending={send.isPending} onPress={() => send.mutate()}>{p.send}</Button>
			</div>
		</SectionCard>
	);
}
