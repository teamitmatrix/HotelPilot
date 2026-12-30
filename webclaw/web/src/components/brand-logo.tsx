import { cn } from "@/lib/utils";
import {
  brandLogoSrc,
  type BrandLogoTone,
  type BrandLogoVariant,
} from "@/lib/brand";

type BrandLogoProps = {
  variant?: BrandLogoVariant;
  /** `light` = for light backgrounds, `dark` = for dark backgrounds. */
  tone?: BrandLogoTone;
  className?: string;
  alt?: string;
};

export function BrandLogo({
  variant = "horizontal",
  tone = "auto",
  className,
  alt = "HotelPilot",
}: BrandLogoProps) {
  const imgClass = cn(
    "h-auto w-auto object-contain",
    variant === "mark" ? "rounded-[22%]" : undefined,
    className,
  );

  if (tone === "light" || tone === "dark") {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img src={brandLogoSrc(variant, tone)} alt={alt} className={imgClass} />
    );
  }

  return (
    <>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={brandLogoSrc(variant, "light")}
        alt={alt}
        className={cn(imgClass, "dark:hidden")}
      />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={brandLogoSrc(variant, "dark")}
        alt=""
        className={cn(imgClass, "hidden dark:block")}
        aria-hidden
      />
    </>
  );
}
