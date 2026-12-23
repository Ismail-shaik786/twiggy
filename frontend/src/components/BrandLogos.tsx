import React from "react";
import { cn } from "@/lib/utils";

/**
 * Primary Twiggy brand mark — flat vermilion pin enclosing a negative-space serving cloche.
 * Designed as a clean geometric vector mark suitable for favicons, nav headers, and print.
 */
export function TwiggyMark({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("shrink-0", className)}
      aria-hidden="true"
    >
      <rect width="40" height="40" rx="10" fill="#EA521E" />
      <path
        d="M20 7C14.2 7 9.5 11.7 9.5 17.5C9.5 23.8 15.6 29.4 19.2 32.7a1.2 1.2 0 0 0 1.6 0C24.4 29.4 30.5 23.8 30.5 17.5C30.5 11.7 25.8 7 20 7Z"
        fill="#FFFFFF"
      />
      <circle cx="20" cy="12.1" r="1.15" fill="#EA521E" />
      <path d="M14.7 18.8a5.3 5.3 0 0 1 10.6 0H14.7Z" fill="#EA521E" />
      <rect x="13.5" y="19.9" width="13" height="1.8" rx="0.9" fill="#EA521E" />
    </svg>
  );
}

/**
 * Monochrome concierge service-bell icon for nav links, buttons, and inline labels.
 * Replaces generic sparkle/bot glyphs with a hospitality-grounded dining mark.
 */
export function GenieIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("shrink-0", className)}
      aria-hidden="true"
    >
      <path d="M10.2 5.4h3.6" />
      <path d="M12 5.4V7.2" />
      <path d="M4.6 15.8a7.4 7.4 0 0 1 14.8 0" />
      <path d="M2.6 15.8h18.8" />
      <path d="M6.2 18.9h11.6" />
    </svg>
  );
}

/**
 * Full-color Genie concierge avatar badge — deep espresso square with warm ivory bell
 * and vermilion finial accent.
 */
export function GenieMark({ className = "h-10 w-10" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("shrink-0", className)}
      aria-hidden="true"
    >
      <rect width="40" height="40" rx="10" fill="#1C1917" />
      <rect x="2.5" y="2.5" width="35" height="35" rx="8" stroke="#FAF6F0" strokeOpacity="0.14" strokeWidth="1" />
      <circle cx="20" cy="11.5" r="2.1" fill="#EA521E" />
      <path d="M10.2 24.2a9.8 9.8 0 0 1 19.6 0H10.2Z" fill="#FAF6F0" />
      <rect x="8.2" y="25.7" width="23.6" height="2.4" rx="1.2" fill="#FAF6F0" />
      <rect x="13" y="29.6" width="14" height="1.5" rx="0.75" fill="#EA521E" fillOpacity="0.9" />
    </svg>
  );
}

const RESTAURANT_PALETTES: Array<{ bg: string; accent: string; ink: string }> = [
  { bg: "#1E3A2F", accent: "#C99A4E", ink: "#FAF6F0" }, // Heritage Forest
  { bg: "#7A2E1A", accent: "#E3B478", ink: "#FAF6F0" }, // Roasted Terracotta
  { bg: "#222933", accent: "#D4844A", ink: "#FAF6F0" }, // Cast Iron Slate
  { bg: "#551E2E", accent: "#DFB889", ink: "#FAF6F0" }, // Oxblood Claret
  { bg: "#3A2820", accent: "#D79E5B", ink: "#FAF6F0" }, // Espresso Bean
  { bg: "#1E3348", accent: "#D69E56", ink: "#FAF6F0" }, // Coastal Indigo
  { bg: "#3C4626", accent: "#DEC078", ink: "#FAF6F0" }, // Cardamom Olive
  { bg: "#6E4416", accent: "#F0CFA0", ink: "#FAF6F0" }, // Saffron Brass
];

function hashString(input: string): number {
  let h = 0;
  for (let i = 0; i < input.length; i++) {
    h = (h * 31 + input.charCodeAt(i)) >>> 0;
  }
  return h;
}

function extractInitials(name: string): string {
  const cleaned = name
    .replace(/\b\d+\b/g, "")
    .replace(/[^a-zA-Z\s&]/g, " ")
    .trim();
  const words = cleaned.split(/\s+/).filter((w) => w && w !== "&" && w.toLowerCase() !== "the");
  if (words.length >= 2) {
    return `${words[0][0]}${words[1][0]}`.toUpperCase();
  }
  if (words.length === 1) {
    return words[0].slice(0, 2).toUpperCase();
  }
  return name.slice(0, 2).toUpperCase() || "TW";
}

/**
 * Editorial hospitality monogram badge for partner restaurants.
 * Uses deterministic muted dining palettes and serif initials so cards look like real brands.
 */
export function RestaurantLogo({
  id,
  name,
  size = "md",
  className,
}: {
  id: string;
  name: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const palette = RESTAURANT_PALETTES[hashString(id || name) % RESTAURANT_PALETTES.length];
  const initials = extractInitials(name);
  const dims =
    size === "lg"
      ? "h-14 w-14 rounded-2xl text-xl"
      : size === "sm"
        ? "h-9 w-9 rounded-lg text-xs"
        : "h-11 w-11 rounded-xl text-sm";

  return (
    <div
      className={cn(
        "relative flex shrink-0 flex-col items-center justify-center overflow-hidden shadow-sm select-none",
        dims,
        className
      )}
      style={{ backgroundColor: palette.bg, color: palette.ink }}
      aria-hidden="true"
    >
      <div
        className="pointer-events-none absolute inset-[3px] rounded-[inherit] border"
        style={{ borderColor: `${palette.accent}55` }}
      />
      <span
        className="leading-none tracking-wider font-normal"
        style={{ fontFamily: '"DM Serif Display", Georgia, Cambria, serif' }}
      >
        {initials}
      </span>
      <span
        className="mt-1 h-[1.5px] rounded-full"
        style={{
          backgroundColor: palette.accent,
          width: size === "lg" ? 20 : size === "sm" ? 11 : 14,
        }}
      />
    </div>
  );
}
