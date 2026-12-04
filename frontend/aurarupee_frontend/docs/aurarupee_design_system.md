---
name: "AuraRupee — The Aura Realm"
description: "AAA console RPG design system for AuraRupee, blending dark fantasy architecture, futuristic holographic HUDs, and personal finance gameplay."
---

## Overview

AuraRupee is a personal finance RPG set in **THE AURA REALM**—a mysterious, futuristic dark-fantasy universe where young financial adventurers battle spending monsters, complete daily and weekly quests, and unlock higher financial ranks. The visual language is inspired by modern PS5-generation console RPGs: atmospheric 3D environments, volumetric purple lighting, crisp holographic HUDs, legendary gold reward frames, and high-contrast monospace telemetry. It is never a flat white-card banking app; every screen feels like a living game menu or world hub.

## Colors

Purple anchors the world's architecture and depth, while high-chroma accents carry strict gameplay meaning: **Legendary Gold** (`#FFC857`) marks rewards, ranks, and achievements; **Cyan Holo** (`#57E7FF`) marks SpendSense AI intelligence and holographic telemetry; **Health Green** (`#4CE6A0`) marks savings, streaks, and victory states; and **Danger Red** (`#FF496C`) marks boss attacks and overspending alerts.

```yaml
colors:
  cosmic-black: "#080611"
  royal-purple: "#100A21"
  deep-violet: "#24103F"
  electric-purple: "#8B3DFF"
  neon-violet: "#B66AFF"
  lavender-glow: "#D6B5FF"
  legendary-gold: "#FFC857"
  cyan-holo: "#57E7FF"
  health-green: "#4CE6A0"
  danger-red: "#FF496C"
  primary: "#D4BBFF"
  on-primary: "#41008B"
  primary-container: "#8B3DFF"
  on-primary-container: "#FAF1FF"
  secondary: "#FFC857"
  on-secondary: "#261900"
  secondary-container: "#5D4200"
  on-secondary-container: "#FFDEA4"
  tertiary: "#57E7FF"
  on-tertiary: "#00363E"
  tertiary-container: "#004E59"
  on-tertiary-container: "#D3F7FF"
  success: "#4CE6A0"
  on-success: "#002918"
  error: "#FF496C"
  on-error: "#282828"
  error-container: "#690018"
  on-error-container: "#FFDAD6"
  background: "#080611"
  on-background: "#F5EEFF"
  surface: "#100A21"
  on-surface: "#F5EEFF"
  surface-container-lowest: "#080611"
  surface-container-low: "#160F2B"
  surface-container: "#1D1338"
  surface-container-high: "#24103F"
  surface-container-highest: "#321C54"
  on-surface-variant: "#D6B5FF"
  outline: "#7C7387"
  outline-variant: "#4B356E"
```

## Typography

Display and HUD titles use **Instrument Sans** for sharp, futuristic console-menu authority. Interface copy and quest descriptions use **Alata**, a geometric sans-serif with clean legibility over dark atmospheric backdrops. Numerical game statistics, XP counters, boss HP, and ₹ currency values use **Red Hat Mono** with `tabular-nums` so numbers align cleanly across HUDs.

```yaml
typography:
  display-lg:
    fontFamily: "Instrument Sans"
    fontSize: 56px
    fontWeight: 700
    lineHeight: 62px
    letterSpacing: -1px
  display-lg-mobile:
    fontFamily: "Instrument Sans"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.5px
  display-md:
    fontFamily: "Instrument Sans"
    fontSize: 40px
    fontWeight: 700
    lineHeight: 46px
    letterSpacing: -0.5px
  display-md-mobile:
    fontFamily: "Instrument Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Instrument Sans"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Instrument Sans"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: 0px
  headline-sm:
    fontFamily: "Instrument Sans"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0.25px
  body-lg:
    fontFamily: "Alata"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Alata"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Alata"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.5px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.6px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.7px
  stat-lg:
    fontFamily: "Red Hat Mono"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.5px
  stat-md:
    fontFamily: "Red Hat Mono"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  stat-sm:
    fontFamily: "Red Hat Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop screens target a **1440px** console-widescreen canvas with a compact left command rail (`80px`–`240px`), an expansive central 3D environment viewport, and a right-hand holographic HUD panel (`320px`–`360px`) where appropriate. On mobile (`390px`), multi-column HUDs collapse into a single vertical stack with a bottom navigation dock and `-mobile` display tokens. An 8px base grid (with 4px micro-steps) governs all spacing.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Depth is built through atmospheric layering rather than drop shadows alone:
- **World Backdrop:** Full-bleed generated 3D environment artwork with subtle radial vignettes and volumetric scrims so HUD text remains crisp.
- **Holographic HUD Panels:** Semi-translucent `surface-container` layers with `1px` `outline-variant` borders and subtle inner glow (`#8B3DFF` or `#57E7FF` at low opacity).
- **Legendary & Boss Frames:** Elevated `surface-container-high` panels accented with `legendary-gold` (`#FFC857`) or `danger-red` (`#FF496C`) rim lighting.

## Shapes

Console-grade geometric precision: crisp `8px`–`12px` corners for tactical HUD cards and quest panels, `16px` for hero environment viewports and boss frames, and `9999px` pills for rank badges, XP/HP bars, and rarity tags.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Interactions feel immediate and tactile, like a modern console menu: crisp `120ms` state snaps on buttons and nav items, `250ms` decelerating panel entrances, and smooth `500ms` transitions on XP and Boss HP bars. Respect `prefers-reduced-motion` and animate only `transform`, `opacity`, and color.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 250ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  bar-fill:
    duration: 500ms
    delay: 0ms
    timingFunction: cubic-bezier(0.22, 1, 0.36, 1)
```

## Voice & Content Strategy

Copy speaks like a seasoned RPG game master who respects real-world personal finance:
- **Tone:** Atmospheric, encouraging, and clear—never punitive for essential spending, never cluttered with banking jargon.
- **Capitalisation:** All-caps for console rank tags and major screen headers (`THE AURA REALM`, `DEFEAT THE BUDGET DESTROYER`); sentence case for quest descriptions and AI insights.
- **Terminology:** Always use **Flex Tokens** (not points/coins), **Spend Boss** (not budget alert), **Aura Realm** (not app/dashboard), and **₹** (Indian Rupee) with realistic student categories (Food & Dining, Hostel & Rent, Transit, Study Gear).
- **Disclaimers:** Demo AI insights and demo rewards are clearly framed as in-universe simulations without claiming real banking, UPI execution, or brand partnerships.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
