import { useMutation } from "@tanstack/react-query";
import { Button, Notice, SelectField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { FilePick } from "@/shared/FilePick";
import { t } from "@/strings";
import { type Banner, type BannerBody, draftImage, type Place, saveBanner, setImage } from "./api";

const b = t.banners;
const PAGES = Object.keys(b.targets).filter((key) => key.startsWith("/"));
const targetOf = (link: string | null) => (!link ? "none" : PAGES.includes(link) ? link : "other");

export function BannerForm({ row, place, onDone }: { row: Banner | null; place: Place; onDone: () => void }) {
	const [draft, setDraft] = useState<BannerBody>(row ?? { place, title: "", text: null, button: null, link: null, active: true });
	const [target, setTarget] = useState(targetOf(draft.link));
	const [file, setFile] = useState<File | null>(null);
	// Kept when the picture is refused after the texts were stored, so trying again makes no second slide.
	const [savedId, setSavedId] = useState(row?.id ?? null);
	const set = (patch: Partial<BannerBody>) => setDraft((now) => ({ ...now, ...patch }));
	const canLink = draft.place !== "LOGIN";
	const linked = canLink && target !== "none";
	const save = useMutation({
		mutationFn: async () => {
			const body = { place: draft.place, title: draft.title, text: draft.text, active: draft.active, link: linked ? draft.link : null, button: linked ? draft.button : null };
			const saved = await saveBanner(savedId, body);
			setSavedId(saved.id);
			if (file) await setImage(saved.id, file);
		},
		onSuccess: onDone,
	});
	const choose = (value: string) => {
		setTarget(value);
		set({ link: PAGES.includes(value) ? value : null, button: draft.button ?? (PAGES.includes(value) ? b.targets[value as keyof typeof b.targets] : null) });
	};
	const old = row ? draftImage(row) : null;
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<p className="text-sm text-muted">{b.placeHints[draft.place]}</p>
			<TextField label={b.name} value={draft.title} onChange={(title) => set({ title })} maxLength={80} />
			<TextField label={b.text} value={draft.text ?? ""} onChange={(text) => set({ text })} maxLength={200} />
			{old && !file ? <img src={old} alt="" className="max-h-40 self-start rounded-field border border-border object-contain" /> : null}
			<FilePick label={b.picture} file={file} onChange={setFile} accept="image/png,image/jpeg,image/webp" />
			<p className="text-sm text-muted">{draft.place === "ORDER" ? b.orderPictureHint : b.pictureHint}</p>
			{canLink ? <SelectField label={b.target} value={target} onChange={(value) => choose(String(value ?? "none"))} options={Object.entries(b.targets).map(([value, label]) => ({ value, label }))} /> : null}
			{canLink && target === "other" ? <TextField label={b.link} value={draft.link ?? ""} onChange={(link) => set({ link })} dir="ltr" maxLength={500} /> : null}
			{linked ? <TextField label={b.button} value={draft.button ?? ""} onChange={(button) => set({ button })} maxLength={30} /> : null}
			<SelectField label={b.active} value={draft.active ? "1" : "0"} onChange={(value) => set({ active: value === "1" })} options={[{ value: "1", label: b.on }, { value: "0", label: b.off }]} />
			<Button size="lg" isDisabled={!draft.title.trim() || (linked && !(draft.link?.trim() && draft.button?.trim()))} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
