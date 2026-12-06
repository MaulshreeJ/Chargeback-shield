---
name: Chargeback Shield
description: Dispute Transit Map. A payment's life drawn as a metro network.
colors:
  signage-ground: "#F1F4F1"
  panel-white: "#FFFFFF"
  well: "#E2E8E5"
  navy-ink: "#14213D"
  slate-muted: "#4A5670"
  rule: "#C9D2D0"
  predict-vermilion: "#C03F16"
  respond-green: "#0A6E55"
  audit-blue: "#2751BD"
  review-amber: "#835500"
  risk-crimson: "#B3243B"
  night-ground: "#0B1430"
  night-panel: "#131F42"
  night-well: "#223260"
  night-ink: "#F2F5F7"
  night-muted: "#B4C0DA"
  night-rule: "#34467A"
  night-predict: "#FF7A45"
  night-respond: "#35D6A0"
  night-audit: "#7DA2FF"
  dark-ground: "#0D1528"
  dark-panel: "#141F38"
  dark-well: "#223154"
  dark-ink: "#EEF2F4"
  dark-muted: "#A9B5CC"
  dark-rule: "#31405F"
  dark-predict: "#FF8A5C"
  dark-respond: "#4FD1A5"
  dark-audit: "#8AACFF"
  dark-review: "#F0BC55"
  dark-risk: "#FF8C9C"
typography:
  display:
    fontFamily: "Overpass, 'Segoe UI', system-ui, sans-serif"
    fontSize: "clamp(2.3rem, 4.2vw, 3.6rem)"
    fontWeight: 800
    lineHeight: 1.04
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Overpass, 'Segoe UI', system-ui, sans-serif"
    fontSize: "clamp(1.5rem, 3vw, 2.1rem)"
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Overpass, 'Segoe UI', system-ui, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 800
    letterSpacing: "-0.02em"
  body:
    fontFamily: "Overpass, 'Segoe UI', system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Overpass, 'Segoe UI', system-ui, sans-serif"
    fontSize: "0.85rem"
    fontWeight: 400
  figure:
    fontFamily: "Overpass, 'Segoe UI', system-ui, sans-serif"
    fontSize: "1.7rem"
    fontWeight: 800
    fontFeature: "'tnum'"
  mono:
    fontFamily: "ui-monospace, 'Cascadia Code', Consolas, monospace"
    fontSize: "0.9em"
rounded:
  field: "8px"
  empty: "10px"
  panel: "14px"
  pill: "99px"
spacing:
  tight: "8px"
  field: "12px"
  split: "18px"
  panel: "24px"
  column: "40px"
  section: "80px"
components:
  button:
    textColor: "{colors.navy-ink}"
    rounded: "{rounded.pill}"
    padding: "11px 20px"
  button-hover:
    backgroundColor: "{colors.navy-ink}"
    textColor: "{colors.signage-ground}"
  button-primary:
    backgroundColor: "{colors.navy-ink}"
    textColor: "{colors.signage-ground}"
    rounded: "{rounded.pill}"
    padding: "11px 20px"
  button-primary-hover:
    backgroundColor: "{colors.audit-blue}"
  button-night-primary:
    backgroundColor: "{colors.night-predict}"
    textColor: "{colors.night-ground}"
    rounded: "{rounded.pill}"
  button-small:
    rounded: "{rounded.pill}"
    padding: "6px 13px"
  input:
    backgroundColor: "{colors.signage-ground}"
    textColor: "{colors.navy-ink}"
    rounded: "{rounded.field}"
    padding: "8px 11px"
  panel:
    backgroundColor: "{colors.panel-white}"
    rounded: "{rounded.panel}"
    padding: "24px"
  station-plate:
    backgroundColor: "{colors.navy-ink}"
    textColor: "{colors.signage-ground}"
    rounded: "{rounded.panel}"
    padding: "20px 26px"
  pill:
    rounded: "{rounded.pill}"
    padding: "2px 11px"
---

# Design System: Chargeback Shield

## Overview

**Creative North Star: "Dispute Transit Map"**

A payment's life is a metro line. Predict, Respond and Audit are coloured routes, steps are round stations, and outcomes are branches. The system reads like station signage: flat grounds, heavy navy rules, one grotesque in two loud and quiet weights, and thick rounded lines that carry meaning.

The story page opens on a navy night hero that holds the route map; the pages below and the tool workspace sit on a pale signage ground. A light and a dark theme share the same roles. The night hero stays navy in both. It is not a headline-plus-feature-cards fintech page.

**Key Characteristics:**
- Route lines and station markers are the recurring geometry, in the map, navigation, forks, chart and tool list.
- Line colour names a route; state is also carried by words, line pattern or border style.
- Flat surfaces. Structure comes from rules, tonal wells and the navy ground.
- Motion is travel: a marker moves along a line to the result it earned.
- Data is labelled synthetic wherever figures are introduced.

## Colors

A pale signage ground, navy ink and three saturated route colours. Light values are the base tokens; `night-*` apply inside the hero and `dark-*` under the dark theme. In the dark theme the hero ground and panel deepen to `#070C1C` and `#111A36`.

### Primary
- **Predict Vermilion** (`predict-vermilion`): the Predict route, brand roundel, navigation line, model bars, tradeoff curve, KPI stripes, hero primary button (night value).

### Secondary
- **Respond Green** (`respond-green`): the Respond route, Fight and low risk, evidence present, API online, the taken fork branch.

### Tertiary
- **Audit Blue** (`audit-blue`): the Audit route, focus ring, primary button hover, native control accent and caret.

### Neutral
- **Signage Ground** (`signage-ground`): page and input background.
- **Panel White** (`panel-white`): panels and station marker fill.
- **Well** (`well`): bar tracks and JSON block.
- **Navy Ink** (`navy-ink`): text, station rings, heavy rules, solid buttons, station plate.
- **Slate Muted** (`slate-muted`): ledes, labels, notes, baseline comparison bars, Concede.
- **Rule** (`rule`): hairlines, panel and input borders.

### State
- **Review Amber** (`review-amber`): medium risk and Review.
- **Risk Crimson** (`risk-crimson`): high risk, errors, missing evidence, factors that raise risk.

### Named Rules
**The Line Colour Rule.** Vermilion, green and blue belong to Predict, Respond and Audit. Give a new element the colour of the route it belongs to.

**The Two Signals Rule.** Never carry state by colour alone. Pills pair colour with a word and a border style: solid, dashed (Medium, Review), heavier (High), dotted (Concede).

## Typography

**Display and Body Font:** Overpass 400, 600, 800 (with Segoe UI, system-ui)
**Mono Font:** ui-monospace (with Cascadia Code, Consolas)

**Character:** A signage-lineage grotesque. Heavy, tight headings against plain regular text.

### Hierarchy
- **Display** (800, `display`; 2.1rem at 760px and below): hero headline, about 15ch.
- **Headline** (800, `headline`): section titles.
- **Title** (800, `title`): sub-blocks and legends. The station plate name is 1.35rem.
- **Body** (400, `body`): running text; ledes cap at 60ch, plate text at 68ch.
- **Label** (400, `label`): field labels, KPI captions, status.
- **Figure** (800, `figure`, tabular): KPIs. The single score result is 3.6rem.
- **Mono**: IDs, thresholds, file paths, JSON.

Buttons, navigation and station names use weight 600; the current item steps to 800.

### Named Rules
**The Tabular Figures Rule.** Numbers that are compared or that change use tabular numerals.

## Layout

A centred 1180px container with 24px side padding (16px in the phone nav). Story sections are a 4:7 two-column split, heading and lede left, evidence right, 40px gap and 80px above each section. The tool workspace is a 200px vertical line navigation beside the content; forms and results split 1.1:0.9 with an 18px gap. Fields auto-fit at a 150px minimum.

At 900px the splits stack and the tool navigation becomes wrapped pills outlined in their route colour. At 760px the SVG map is replaced by a vertical station list with the station plate placed under the selected stop, rules stack, and the status text is visually hidden.

## Elevation & Depth

Flat. There are no box shadows. Depth comes from ground changes (navy hero, white panel, tinted well), 1px rule borders and heavy ink rules. The sticky nav is separated by a 3px ink bottom border.

### Named Rules
**The No-Shadow Rule.** Separate with a rule or a tonal step.

## Shapes

Everything on the network is round: station markers, the train marker, pill buttons and bar ends. Containers use 14px, fields and error boxes 8px, empty placeholders 10px with a dashed 2px border. Route lines are 12 units wide with round caps and joins (Audit 7), turning at 45-degree-style diagonals or square drops. Section stripes are heavy: 6px route colour above a KPI row, 3px ink above tables and rule lists.

## Components

### Buttons
Pill with a 2px ink border, weight 600. Outline by default and fills ink on hover; primary is solid ink and turns audit blue on hover; inside the hero primary is night vermilion with night-ground text. Press scales to 0.97. Busy buttons show a spinning ring and 0.6 opacity. Small variant for presets and record links.

### Pills
Outlined in the current colour, weight 800, 0.8rem; border style follows the Two Signals Rule.

### Cards / Containers
Panel: white, 1px rule border, 14px radius, 24px padding, no shadow. Used for forms, results and lookups, not for marketing feature grids.

### Inputs / Fields
Label above in muted small text. 1.5px rule border, 8px radius, ground fill; border turns ink on hover. Focus is the shared 3px audit-blue outline with 2px offset. Errors are crimson text in a 2px crimson box.

### Navigation
Top nav: two views drawn as stations on a 5px vermilion line; the current station fills and its label goes 800. Tool nav: a vertical route with a station per tool, each segment in that tool's line colour.

### Route Map
The signature. Thick coloured routes, stations with 4px ink rings (interchange 6px and larger). Selected stations fill with their line colour and grow; each is keyboard operable. The guided ride moves a two-ring train marker stop to stop (650ms ease-out, 1.7s dwell) using live results.

### Station Plate
An inverted ink block under the map with the station name, one explanation and an outline action. It announces changes politely.

### Decision Fork
A three-way branch diagram. Untaken paths are dotted muted; the taken path is solid green, drawn in 0.9s while a marker runs to its end.

### Data Displays
KPI row between route-colour stripes; labelled horizontal bars on a well track; tradeoff line chart with round station points and a filled "shipped" point, backed by a table with the exact values. Evidence and factor lists use drawn SVG check, cross and arrow marks with accessible names.

### Motion
Easing is `cubic-bezier(.16,1,.3,1)`. All animation and transitions stop under reduced motion, and the ride marker jumps between stops.

## Do's and Don'ts

### Do:
- **Do** express sequence and branching with lines and stations.
- **Do** keep each route in its line colour and pair every state colour with a word or pattern.
- **Do** use the theme variables so light, dark and night all resolve.
- **Do** put exact values in a table beside any chart.
- **Do** label figures as synthetic.
- **Do** provide a non-SVG list form of a diagram on narrow screens.

### Don't:
- **Don't** build headline-plus-feature-card marketing rows.
- **Don't** add box shadows.
- **Don't** use a route colour as ornament unrelated to its route.
- **Don't** use text glyphs as icons; draw them in SVG.
- **Don't** add motion that does not show travel, a result or a state change.
