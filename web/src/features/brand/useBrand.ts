import { useQuery } from "@tanstack/react-query";
import { brandQuery, DEFAULT_BRAND, type Brand, type Section } from "./api";

export function useBrand(): Brand {
	return useQuery(brandQuery).data ?? DEFAULT_BRAND;
}

/** Whether a page of the student's panel is on; links to one that is off are not drawn. */
export function useSections(): (section: Section) => boolean {
	const { hidden } = useBrand();
	return (section) => !hidden.includes(section);
}
