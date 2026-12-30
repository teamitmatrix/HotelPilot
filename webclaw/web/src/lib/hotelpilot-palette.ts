/**
 * HotelPilot brand palette extracted from the logo artwork.
 *
 * Source of truth: SVG `fill` values in `public/hotelpilot-logo`.
 * The live UI tokens in globals.css follow this palette. Keep these values
 * aligned if the logo colors change.
 */

export const HOTELPILOT_CORE = {
  forest: {
    name: "Forest Green",
    hex: "#223A2B",
    rgb: [34, 58, 43] as const,
    hsl: [142, 26, 18] as const,
    role: "Primary brand color. Used for the H monogram, HOTELPILOT wordmark on light lockups, and dark icon backgrounds.",
  },
  goldOnLight: {
    name: "Antique Gold",
    hex: "#9A7126",
    rgb: [154, 113, 38] as const,
    hsl: [39, 60, 38] as const,
    role: "Accent on light backgrounds. Orbit, star, robot mark, and tagline on ivory lockups.",
  },
  goldOnDark: {
    name: "Bright Gold",
    hex: "#C9A254",
    rgb: [201, 162, 84] as const,
    hsl: [40, 52, 56] as const,
    role: "Accent on dark backgrounds. Same marks as antique gold, lightened for contrast on forest.",
  },
  ivory: {
    name: "Warm Ivory",
    hex: "#F3F3EE",
    rgb: [243, 243, 238] as const,
    hsl: [60, 17, 94] as const,
    role: "Light lockup background and type/monogram color on dark lockups.",
  },
} as const;

/** UI mapping applied to shared design tokens in globals.css. */
export const HOTELPILOT_UI_PALETTE = {
  primary: HOTELPILOT_CORE.forest.hex,
  primaryForeground: HOTELPILOT_CORE.ivory.hex,
  accent: HOTELPILOT_CORE.goldOnLight.hex,
  accentOnDark: HOTELPILOT_CORE.goldOnDark.hex,
  background: HOTELPILOT_CORE.ivory.hex,
  foreground: HOTELPILOT_CORE.forest.hex,
  card: "#E3DCCA",
  muted: "#808D83",
  border: "#CDD2CB",
  forest: {
    50: "#E6E8E2",
    100: "#DADDD7",
    700: "#506356",
    800: "#223A2B",
    900: "#1C3023",
    950: "#16261C",
  },
  gold: {
    100: "#E3DCCA",
    400: "#C9A254",
    600: "#9A7126",
    700: "#7E5D1F",
  },
} as const;
