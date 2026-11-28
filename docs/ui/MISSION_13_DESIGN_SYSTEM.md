# ECHO INTELLIGENCE — MISSION 13
# VISUAL DESIGN SYSTEM & TERMINAL TOKENS

**Document ID:** `UI-13-DESIGN-002`  
**Classification:** Visual Identity, Design Tokens & UI Guidelines  
**Application:** ECHO Intelligence Institutional Trading Workstation  
**Status:** ESTABLISHED & IMPLEMENTED

---

## 1. Color Palette & Semantic Rules

The ECHO visual design system employs a **dark-first, high-contrast, technical financial palette**. Colors communicate market condition, direction, and structural state rather than decoration.

### 1.1 Foundation & Surface Tiers
| Token | Hex Value | Semantic Role | Usage |
| :--- | :--- | :--- | :--- |
| `bg-primary` | `#050811` | Root Background | Main canvas, application body, gutter |
| `bg-surface` | `#0a0f1d` | Base Workstation Surface | Panels, sidebars, headers, table headers |
| `bg-surface-elevated` | `#111827` | Elevated Workstation Card | Toolbars, stat cards, active selections |
| `bg-surface-highlight` | `#172033` | Interactive Hover Surface | Row hover states, dropdown menus, button hover |
| `border-subtle` | `#162032` | Standard Divider | Card borders, table cell dividers |
| `border-prominent` | `#23324c` | Structural Perimeter | Active panel outlines, window borders |

### 1.2 Accent & Focal Guides
| Token | Hex Value | Role | Usage |
| :--- | :--- | :--- | :--- |
| `accent-cyan` | `#38bdf8` | Primary Interactive Accent | Active tabs, focus rings, selected rows, crosshairs |
| `accent-cyan-subtle` | `rgba(56, 189, 248, 0.12)` | Selection Background | Active navigation item background, pill backdrop |
| `accent-blue` | `#2563eb` | Secondary Functional Accent | Action buttons, primary confirmation triggers |

### 1.3 Market Movement Semantics
| Token | Hex Value | Role | Usage |
| :--- | :--- | :--- | :--- |
| `market-up` | `#10b981` | Positive Gain / Bullish | Positive percentage changes, green candlesticks, bull stance |
| `market-up-glow` | `rgba(16, 185, 129, 0.15)` | Positive Highlight | Bullish signal pill backdrop |
| `market-down` | `#f43f5e` | Negative Loss / Bearish | Negative percentage changes, red candlesticks, bear stance |
| `market-down-glow` | `rgba(244, 63, 94, 0.15)` | Negative Highlight | Bearish signal pill backdrop |
| `market-neutral` | `#94a3b8` | Unchanged / Flat | 0.00% change, neutral stance, unclassified records |

---

## 2. Typography & Numerical Strictness

### 2.1 Font Families
- **Interface Sans:** `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`
  Used for navigation labels, section titles, explanatory summaries, and user inputs.
- **Financial Monospace:** `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace`
  Used for prices, changes, quantities, timestamps, order sizes, ratios, hashes, and technical identifiers.

### 2.2 Numerical Invariant: Tabular Alignment
All financial numbers must employ `font-variant-numeric: tabular-nums` (Tailwind `.tabular-nums`). This guarantees that digits (0–9), decimal points, and minus signs occupy identical widths, ensuring vertical column alignment across dense financial tables and watchlist rows.

```css
.tabular-nums {
  font-variant-numeric: tabular-nums;
}
```

---

## 3. Workstation Spacing & Grid Hierarchy

- **Density:** High density (Compact Mode). Standard table row height is 34px to 38px.
- **Layout Margins:** Screen margins 16px to 24px; inner panel padding 12px to 16px.
- **Borders & Radii:** Subtle, restrained radii (`rounded-md` / `rounded-lg` 6px–8px). Oversized rounded corners (`rounded-2xl` / `rounded-3xl`) are strictly avoided.
- **Glassmorphism:** Restrained to `backdrop-blur-md` on sticky header bars and floating command palettes. Solid contrast is prioritized over excessive translucency.

---

## 4. Reusable Component Specifications

1. **`TradingChart`:**
   Full-featured Lightweight Charts instance with candlestick, volume, SMA overlays, crosshair readout bar, and responsive `ResizeObserver`.
2. **`MarketTickerRibbon`:**
   Ultra-compact top-line ticker showing NIFTY 50, SENSEX, BANK NIFTY, NIFTY IT, and USD/INR with live change percentages.
3. **`StatCard`:**
   Technical financial scorecard displaying label, primary metric in tabular monospace, subtext, and directional trend pill.
4. **`CommandPalette` (`Ctrl+K`):**
   Full-keyboard search modal with fuzzy matching across all available symbols and direct page navigation shortcuts.
5. **`FinancialTable`:**
   Sortable columns, sticky headers, compact rows, left-aligned symbols, right-aligned metrics, and zero layout shift.
6. **`EmptyState` & `LoadingSkeleton`:**
   Low-contrast shimmer skeleton loaders matching exact table/card shapes, eliminating sudden layout shifts upon data arrival.
