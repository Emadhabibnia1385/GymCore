import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/shared/api";
import { deleteSet, type Live, liveQuery, putSet } from "./api";
import { type Op, readOps, shownSets, withOp, writeOps } from "./queue";

const RETRY = 5_000;

/** Sets go to the server one by one, in order. A gym's basement has no signal, so each waits on the
 * phone until it is accepted, also over a closed tab. */
export function useLog(live: Live) {
	const queryClient = useQueryClient();
	const [ops, setOps] = useState<Op[]>(() => readOps(live.id));
	const [isOffline, setOffline] = useState(false);
	const [error, setError] = useState<string | null>(null);
	const [turn, setTurn] = useState(0);
	const busy = useRef(false);
	const { id, sets } = live;
	const workout = live.workout.id;

	useEffect(() => writeOps(id, ops), [id, ops]);
	useEffect(() => {
		const again = () => setTurn((n) => n + 1);
		window.addEventListener("online", again);
		return () => window.removeEventListener("online", again);
	}, []);
	// biome-ignore lint/correctness/useExhaustiveDependencies: `turn` only asks for another try
	useEffect(() => {
		const op = ops[0];
		if (!op || busy.current) return;
		busy.current = true;
		const done = () => setOps((now) => now.filter((one) => one !== op));
		const found = sets.find((set) => set.item_id === op.item && set.exercise_id === op.exercise && set.set_no === op.no);
		const asked = op.value ? putSet(id, { item_id: op.item, exercise_id: op.exercise, set_no: op.no, ...op.value }) : found ? deleteSet(id, found.id) : Promise.resolve(null);
		asked
			.then((progress) => {
				if (progress) queryClient.setQueryData(liveQuery(workout).queryKey, (now) => now && { ...now, ...progress });
				setOffline(false);
				done();
			})
			.catch((reason: unknown) => {
				if (reason instanceof ApiError && reason.status < 500) { // refused: asking again changes nothing
					setError(reason.message);
					done();
				} else {
					setOffline(true);
					setTimeout(() => setTurn((n) => n + 1), RETRY);
				}
			})
			.finally(() => {
				busy.current = false;
				setTurn((n) => n + (ops.length > 1 ? 1 : 0));
			});
	}, [ops, turn, id, sets, workout, queryClient]);

	return {
		shown: shownSets(sets, ops),
		waiting: ops.length,
		isOffline,
		error,
		log: (op: Op) => { setError(null); setOps((now) => withOp(now, op)); },
	};
}
