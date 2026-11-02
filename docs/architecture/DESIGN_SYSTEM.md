# XERON Design System

Status: draft v0.1. These are design rules, not implemented components yet.
Rule: usability and accessibility come before visual effects.

## 1. Principles

1. Dark-first, with an optional light theme.
2. Premium and futuristic, but never at the cost of readability.
3. One consistent system: every screen uses the same tokens, not custom values.
4. Motion is subtle and purposeful. It must respect "reduce motion" settings.
5. Every button must perform a real function. A mockup is never presented as a working feature.

## 2. Color tokens (dark theme, first draft)

| Token | Purpose | Value |
|---|---|---|
| bg-base | Page background | #07090F |
| bg-raised | Cards and panels | #0D111C |
| bg-glass | Glass surfaces | rgba(255, 255, 255, 0.05) |
| border-subtle | Dividers and glass borders | rgba(255, 255, 255, 0.10) |
| text-primary | Main text | #E8ECF5 |
| text-secondary | Supporting text | #9AA4B8 |
| accent | Primary action, focus | #4CC9F0 |
| accent-strong | Hover and active | #7AD8F5 |
| success | Healthy, connected | #3DDC97 |
| warning | Needs attention | #FFB547 |
| danger | Errors, destructive actions | #FF5C6C |

Values are a starting point and will be checked for contrast when real screens exist.

## 3. Accessibility rules

- Normal text must meet at least 4.5:1 contrast. Large text at least 3:1.
- Never use color alone to show state. Pair it with an icon or label.
- Every interactive element has a visible focus ring.
- Full keyboard navigation.
- Respect the "prefers-reduced-motion" setting.

## 4. Typography

- Start with the system font stack, so nothing needs to be downloaded: system-ui, Segoe UI, Roboto, sans-serif.
- Monospace for logs, IDs and code: ui-monospace, Consolas, monospace.
- A custom web font can be added later through an ADR, because it costs data and load time.
- Scale: 12, 14, 16, 20, 24, 32, 48 px. Body text is 16 px.

## 5. Spacing, radius and depth

- Spacing uses a 4 px grid: 4, 8, 12, 16, 24, 32, 48, 64.
- Radius: small 8 px, medium 12 px, large 20 px.
- Depth comes from soft shadows and subtle borders, not heavy outlines.

## 6. Glassmorphism rules (refined, not overdone)

- Use glass only for layered surfaces such as the top bar, side panels and modals.
- Blur between 12 and 20 px, background opacity 4 to 8 percent, a 1 px subtle border.
- Never put small body text directly on a busy or bright blurred background.
- Provide a solid fallback when blur is unavailable or performance is low.
- Low-power mode turns blur and heavy effects off.

## 7. Motion

- Durations: 120 ms for micro-interactions, 200 to 300 ms for panels.
- Ease-out for entering, ease-in for leaving.
- No looping decorative animation on the main work screens.
- Three.js or GSAP effects are optional, on dedicated screens only, and must not slow the app on an 8 GB RAM laptop.

## 8. Planned screens

Home dashboard, AI Core and model status, Devices (Windows and Android), Memory, Automation center, Notification center, Voice and companion settings, Security center, System diagnostics, Settings.

## 9. Status labels

Every feature shown in the UI carries a truthful state: Working, Planned, or Disabled. Nothing shows as Working until it is built and tested.