import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { NasimProvider, type NasimNavigateOptions } from "@nyxon/nasim";
import { palette } from "@/theme/palette";
import { BrandHead, useBrand } from "@/features/brand";
import { queryClient, router } from "./router";

// Defined once so React Aria doesn't rebuild every link.
function navigate(href: string, options?: NasimNavigateOptions) {
	void router.navigate({ to: href, replace: options?.replace });
}

export function AppProviders() {
	return (
		<QueryClientProvider client={queryClient}>
			<Themed />
		</QueryClientProvider>
	);
}

/** The gym's own accent, fitted by Nasim to both themes; without one, the palette's. */
function Themed() {
	const { accent } = useBrand();
	return (
		<NasimProvider navigate={navigate} palette={palette} accent={accent || undefined} defaultMode="dark">
			<BrandHead />
			<RouterProvider router={router} />
		</NasimProvider>
	);
}
