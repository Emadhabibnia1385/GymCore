import { t } from "@/strings";

export type GrowthTab = keyof typeof t.growth.tabs;
export const GROWTH_TABS = Object.keys(t.growth.tabs) as GrowthTab[];
