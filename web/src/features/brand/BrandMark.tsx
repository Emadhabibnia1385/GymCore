import { tv } from "tailwind-variants";
import { t } from "@/strings";
import { DEFAULT_BRAND, iconUrl, logoUrl } from "./api";
import { SarmadWordmark } from "./SarmadWordmark";
import { useBrand } from "./useBrand";

const mark = tv({
	slots: { image: "w-auto object-contain", icon: "rounded-field object-contain", text: "font-bold text-accent", row: "flex items-center gap-2" },
	variants: {
		size: {
			menu: { image: "h-8 max-w-44", icon: "size-8", text: "text-lg" },
			hero: { image: "h-14 max-w-64", icon: "size-14", text: "text-3xl" },
		},
	},
});

/** The uploaded wide logo; else the uploaded square one beside the name; else the name the coach typed; else the coach's own wordmark. */
export function BrandMark({ size = "menu" }: { size?: "menu" | "hero" }) {
	const brand = useBrand();
	const slots = mark({ size });
	if (brand.wide) return <img src={logoUrl("wide", brand)} alt={brand.name} className={slots.image()} />;
	if (brand.icon) {
		return (
			<span className={slots.row()}>
				<img src={iconUrl("192", brand)} alt="" className={slots.icon()} />
				<span className={slots.text()}>{brand.name}</span>
			</span>
		);
	}
	if (brand.name !== DEFAULT_BRAND.name) return <span className={slots.text()}>{brand.name}</span>;
	return <SarmadWordmark size={size} name={t.contacts.brand} />;
}
