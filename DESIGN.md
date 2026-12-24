---
name: Antlia
description: Steam playtime and cloud files, in the glass and lamplight shared with Vela and Lyra
colors:
  copper: "#b45c0d"
  copper-edge: "#ec9a50"
  copper-down: "#8f4708"
  copper-live: "#ffcf9e"
  focus: "#ffc488"
  text: "#f8f3ee"
  body: "#ebe4dc"
  quiet: "#c8bcb0"
  off: "#9d9186"
  surface: "#221a15"
  danger: "#b8383d"
  error: "#ffa3a3"
typography:
  dialog-title:
    fontFamily: "Noto Sans"
    fontSize: "18px"
    fontWeight: 600
  title:
    fontFamily: "Noto Sans"
    fontSize: "16px"
    fontWeight: 600
  name:
    fontFamily: "Noto Sans"
    fontSize: "15px"
    fontWeight: 600
  body:
    fontFamily: "Noto Sans"
    fontSize: "13px"
    fontWeight: 400
  label:
    fontFamily: "Noto Sans"
    fontSize: "12px"
    fontWeight: 600
  meta:
    fontFamily: "Noto Sans"
    fontSize: "12px"
    fontWeight: 400
rounded:
  control: "9px"
  row: "10px"
  panel: "16px"
  dialog: "18px"
  dock: "27px"
spacing:
  control-gap: "8px"
  panel-stack: "12px"
  column-gap: "18px"
  window: "20px"
components:
  button-primary:
    backgroundColor: "{colors.copper}"
    textColor: "#ffffff"
    rounded: "{rounded.control}"
    height: "36px"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "#ffffff"
    rounded: "{rounded.control}"
    height: "36px"
  input:
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    height: "36px"
  side-panel:
    rounded: "{rounded.panel}"
    width: "268px"
  dock:
    rounded: "{rounded.dock}"
    height: "54px"
---

# Design System: Antlia

## Overview

**Creative North Star: "The Boiler Is the Only Lamp in the Room"**

Antlia belongs to one family with Vela and Lyra. All three are a dark room lit by one object, seen through panes of matte glass. In Antlia the object is a boiler fire under the game list: cool slate steam at the top of the window, copper fire at the bottom.

The light carries the state of the app. The fire is banked while nothing runs and stoked while Antlia idles a game, so a running session is visible from across the room. Everything else stays quiet: one typeface, thin line icons, neutral fills that take their color from the light behind them.

**Key Characteristics:**

- Three columns of glass around one light, with a pill dock below the list
- One accent, copper, used only for what is primary, on, selected or running
- The fire itself as the signature: it flares while a game idles
- Buttons that say what they will do, in minutes

## Colors

Warm neutrals over a nearly black brown, one copper accent, and red only for deletion and errors.

### Primary

- **Copper** (#b45c0d): fill of primary buttons and, at low alpha, the selected row. White on it is 4.69:1.
- **Copper Edge** (#ec9a50): borders of copper controls and the progress bar.
- **Copper Live** (#ffcf9e): minutes being added right now, achievements about to change, links.
- **Copper Down** (#8f4708): a pressed primary button.

### Neutral

- **Text** (#f8f3ee): titles, names, values.
- **Body** (#ebe4dc): running text and playtimes.
- **Quiet** (#c8bcb0): labels and secondary lines. 4.69:1 on the brightest glass, the lit dock.
- **Off** (#9d9186): disabled text and games never played. Not for use on the dock.
- **Surface** (#221a15): opaque tooltips and menus.

### Status

- **Danger** (#b8383d): the Delete button only.
- **Error** (#ffa3a3): error text and the border of a wrong field.

### Named Rules

**The Own Accent Rule.** Vela is blue, Lyra is violet, Antlia is copper. The rest of the material is shared, so the accent is what tells them apart.

**The Alpha Fill Rule.** Neutral fills are white or black at low alpha, never a solid grey, so every control takes the light behind its pane.

## Typography

**Font:** Noto Sans, one family throughout, as in Vela and Lyra. Hierarchy comes from weight and color more than from size.

### Hierarchy

- **Dialog title** (600, 18px): the heading of a dialog.
- **Title** (600, 16px): the name of a panel.
- **Name** (600, 15px): the selected game and the title of an empty state.
- **Body** (400, 13px): everything else; names in the list are 13px at 600.
- **Label** (600, 12px): section and column headings, in Quiet.
- **Meta** (400, 12px): AppIDs, summaries and hints.

## Layout

The window opens at 1400×780 and goes down to 900×600. The left panel is 320px wide, the right column 268px, and the list takes the rest. Below 1160px the left panel folds into a trophy button in the dock and, when opened, takes the place of the right column. Outer margins are 20px, gaps between columns 18px, stacked panels sit 12px apart. The dock is centered under the list and stops growing at 720px.

Rows are 54px. Below 420px of list width the cover art goes. The right column scrolls when the window is too low, and content dissolves into the glass at an edge that hides more. The search field and Refresh sit above the list.

## Elevation & Depth

Depth comes from light. Panels have no drop shadow; their border is brighter where it faces the lamp. Only a dialog floats: the window behind it is dimmed and blurred, and a soft shadow lies under the pane.

## Shapes

Radii grow with the size of the object: controls 9px, rows 10px, panels 16px, dialogs 18px, the dock a full pill at 27px. Icons are 1.5px lines without fills. Cover art keeps the proportions of Steam's header pictures.

## Components

### Buttons

36px high, 9px corners. Primary is copper with white text. The default is raised glass. Danger is red and appears only after a cloud preview. Hover and press lay a faint white film over the button; a disabled button loses its accent. An icon button always has a tooltip and an accessible name.

### Inputs

Dark wells, 36px high. Focus gives them a light copper border, a wrong value a red one with the reason written below.

### Game list

Cover, name and AppID, playtime. While a game idles, the minutes added stand under its playtime in Copper Live. The selected row is a copper glaze with a border; the running row is lighter glass. Keyboard focus is a ring around the whole list, drawn only after Tab.

### Achievements

A checklist with rows of 54px: picture, name, description, share of players, box. What Steam has is neutral, both box and bar; copper marks only what is about to change. Marking a row lights its picture before anything is saved. The buttons below appear with the first mark and name the numbers ("Unlock 2, lock 1").

With no game selected: three facts, a wall of the 15 rarest pictures, and the games closest to completion with neutral bars.

### Dock

A pill with Activity, Settings, in a narrow window Achievements, one line of status, a 3px progress bar and Stop. Stop exists only while something can be stopped.

### Dialogs

A pane that rises in 400ms and leaves in 260ms. Escape, Cancel and a click outside dismiss it. Deleting cloud files requires typing YES.

### Motion

Hover 200ms, press 110ms; the panels rise once when the window opens. All of it is skipped when the desktop asks for reduced motion.

## Do's and Don'ts

### Do:

- **Do** name the minutes on the button that adds them ("Idle for 3 min").
- **Do** keep Quiet or brighter for text on the dock, where the glass is brightest.
- **Do** keep copper off achievements that are merely unlocked.
- **Do** draw new icons as 1.5px lines in `icons.py`.
- **Do** show what Steam confirmed separately from what is still waiting.

### Don't:

- **Don't** use Vela's blue or Lyra's violet as an accent.
- **Don't** add a second light or a colored panel; the fire is the only source.
- **Don't** offer Delete before a preview of the same AppID.
- **Don't** show keyboard focus after a mouse click.
- **Don't** let a focus ring touch text; a focusable control keeps at least 10px of padding at its sides.
