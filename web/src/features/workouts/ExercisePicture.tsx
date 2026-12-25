import { tv } from "tailwind-variants";
import { t } from "@/strings";
import { exerciseImage, exerciseThumb, type Exercise } from "./api";

// The drawings are made on white, so the box stays white in both themes.
const box = tv({
	base: "shrink-0 overflow-hidden rounded-field border border-border bg-white object-contain",
	variants: { size: { sm: "h-12 w-16", md: "h-20 w-28", lg: "h-40 w-full" } },
});
const blank = tv({
	base: "flex shrink-0 items-center justify-center rounded-field border border-dashed border-border bg-surface-secondary text-center text-xs text-muted",
	variants: { size: { sm: "h-12 w-16", md: "h-20 w-28", lg: "h-24 w-full" } },
});

export function ExercisePicture({ exercise, size = "sm", src = size === "sm" ? exerciseThumb(exercise) : exerciseImage(exercise) }: { exercise: Pick<Exercise, "id" | "image" | "name">; size?: "sm" | "md" | "lg"; src?: string | null }) {
	if (!src) return <span aria-hidden className={blank({ size })}>{t.workouts.bank.noPicture}</span>;
	return <img src={src} alt="" loading="lazy" decoding="async" className={box({ size })} />;
}
