import { useMutation } from "@tanstack/react-query";
import { Button, FileField, Notice } from "@nyxon/nasim";
import { t } from "@/strings";
import { clearExerciseEnd, type End, endImage, ENDS, type Exercise, setExerciseEnd } from "./api";
import { MAX_SIZE, PICTURES } from "./pictureRules";

const b = t.workouts.bank;

/** The two pictures the PDF prints: cut from the GIF, or the coach's own. Each is stored at once. */
export function EndPictures({ exercise, onChange }: { exercise: Exercise; onChange: (exercise: Exercise) => void }) {
	return (
		<fieldset className="flex flex-col gap-3">
			<legend className="mb-1 font-medium">{b.ends}</legend>
			<p className="text-sm text-muted">{b.endsHint}</p>
			<div className="grid grid-cols-2 gap-3">
				{ENDS.map((end) => <EndPicture key={end} end={end} exercise={exercise} onChange={onChange} />)}
			</div>
		</fieldset>
	);
}

function EndPicture({ end, exercise, onChange }: { end: End; exercise: Exercise; onChange: (exercise: Exercise) => void }) {
	const own = exercise[end === "start" ? "own_start" : "own_peak"] > 0;
	const upload = useMutation({ mutationFn: (file: File) => setExerciseEnd(exercise.id, end, file), onSuccess: onChange });
	const clear = useMutation({ mutationFn: () => clearExerciseEnd(exercise.id, end), onSuccess: onChange });
	const error = upload.error ?? clear.error;
	const shown = own || exercise.moving || (end === "start" && exercise.image > 0);
	return (
		<div className="flex min-w-0 flex-col gap-2">
			<span className="text-sm">{b.endNames[end]}{own ? <span className="text-muted"> · {b.endOwn}</span> : null}</span>
			{shown ? <img src={endImage(exercise, end)} alt={b.endNames[end]} className="h-32 w-full rounded-field border border-border bg-white object-contain" /> : <span className="flex h-32 items-center justify-center rounded-field border border-dashed border-border text-xs text-muted">{b.noPicture}</span>}
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<FileField label={b.endUpload} acceptedTypes={PICTURES} maxSize={MAX_SIZE} value={[]} onChange={([file]) => file && upload.mutate(file)} isDisabled={upload.isPending || clear.isPending} />
			{own ? <div><Button size="sm" variant="ghost" isPending={clear.isPending} onPress={() => clear.mutate()}>{b.endAuto}</Button></div> : null}
		</div>
	);
}
