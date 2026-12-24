import { createFileRoute } from "@tanstack/react-router";
import { SharedWorkoutPage } from "@/features/workouts";

// Outside `_app`: the link on a program's PDF opens without signing in.
export const Route = createFileRoute("/p/$code")({ component: Shared });

function Shared() {
	return <SharedWorkoutPage code={Route.useParams().code} />;
}
