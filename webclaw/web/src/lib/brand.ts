/** HotelPilot logo and favicon assets from `public/hotelpilot-logo`. */

export const BRAND_ASSETS = {
  faviconSvg: "/hotelpilot-logo/hotelpilot-favicon.svg",
  faviconPng: "/hotelpilot-logo/hotelpilot-favicon.png",
  appIconLight: "/hotelpilot-logo/hotelpilot-app-icon-light.svg",
  appIconDark: "/hotelpilot-logo/hotelpilot-app-icon-dark.svg",
  horizontalLight: "/hotelpilot-logo/hotelpilot-horizontal-light-transparent.svg",
  horizontalDark: "/hotelpilot-logo/hotelpilot-horizontal-dark-transparent.svg",
  stackedLight: "/hotelpilot-logo/hotelpilot-stacked-light-transparent.svg",
  stackedDark: "/hotelpilot-logo/hotelpilot-stacked-dark-transparent.svg",
} as const;

export type BrandLogoVariant = "horizontal" | "stacked" | "mark";
export type BrandLogoTone = "light" | "dark" | "auto";

export function brandLogoSrc(
  variant: BrandLogoVariant,
  tone: "light" | "dark",
): string {
  if (variant === "mark") {
    return tone === "dark" ? BRAND_ASSETS.appIconDark : BRAND_ASSETS.appIconLight;
  }
  if (variant === "stacked") {
    return tone === "dark" ? BRAND_ASSETS.stackedDark : BRAND_ASSETS.stackedLight;
  }
  return tone === "dark" ? BRAND_ASSETS.horizontalDark : BRAND_ASSETS.horizontalLight;
}
