import { tv } from "tailwind-variants";
import { iconUrl, logoUrl } from "./api";
import { ProductMark } from "./ProductMark";
import { useBrand } from "./useBrand";

const mark = tv({
	slots: { image: "w-auto object-contain", icon: "rounded-field object-contain", product: "w-auto shrink-0 text-accent", text: "font-bold text-accent", row: "flex items-center gap-2" },
	variants: {
		size: {
			menu: { image: "h-8 max-w-44", icon: "size-8", product: "h-4", text: "text-lg" },
			hero: { image: "h-14 max-w-64", icon: "size-14", product: "h-7", text: "text-3xl" },
		},
	},
});

/** The uploaded wide logo; else the name beside the uploaded square one, or beside the product's mark. */
export function BrandMark({ size = "menu" }: { size?: "menu" | "hero" }) {
	const brand = useBrand();
	const slots = mark({ size });
	if (brand.wide) return <img src={logoUrl("wide", brand)} alt={brand.name} className={slots.image()} />;
	return (
		<span className={slots.row()}>
			{brand.icon ? <img src={iconUrl("192", brand)} alt="" className={slots.icon()} /> : <ProductMark className={slots.product()} />}
			<span className={slots.text()}>{brand.name}</span>
		</span>
	);
}
