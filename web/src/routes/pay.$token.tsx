import { createFileRoute } from "@tanstack/react-router";
import { PayResultPage } from "@/features/selling";

// Outside `_app`: the bank may send people back to another browser, where nobody is signed in.
export const Route = createFileRoute("/pay/$token")({ component: Result });

function Result() {
	return <PayResultPage token={Route.useParams().token} />;
}
