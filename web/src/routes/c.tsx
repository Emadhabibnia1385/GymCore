import { createFileRoute } from "@tanstack/react-router";
import { PublicPage } from "@/features/selling";

// Outside `_app`: the address a coach puts in their bio opens without signing in.
export const Route = createFileRoute("/c")({ component: PublicPage });
