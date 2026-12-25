import { useQueryClient } from "@tanstack/react-query";
import { bestMatches } from "@/shared/search";
import { type Exercise, exerciseThumb, exercisesQuery } from "./api";

/** What an exercise picker asks: the best few of the bank. It waits for the bank, so a word typed early still finds. */
export function useExerciseSearch(fits: (exercise: Exercise) => boolean = () => true) {
	const queryClient = useQueryClient();
	return async (text: string) => {
		const bank = await queryClient.ensureQueryData(exercisesQuery);
		const rows = bank.filter((one) => one.active && fits(one));
		return bestMatches(rows, text, (one) => one.name).map((one) => ({ id: String(one.id), label: one.name, image: exerciseThumb(one) ?? "" }));
	};
}
