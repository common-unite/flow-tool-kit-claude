# Matching the form's look, and the Flow Tool Kit style variables

A custom section component looks like the rest of the form through two mechanisms the package already has. Importing Flow Tool Kit's style sheets is not one of them: its style modules are internal to the package, so a component in your org cannot import them.

## 1. Wrap the inputs in the package's own form

Render the admin's form inside the component with `<FlowToolKit-flow-form is-extension ...>` ([house-pattern.md](house-pattern.md)). On connect, that form asks the nearest Flow Tool Kit style owner for its styles with a composed event that crosses shadow boundaries, and the Form Template answers (on a Form Component section, the surrounding form does). Every input, label, section and button inside then follows the template's Form Style settings and theme. Nothing to write.

## 2. Use the style variables for anything else you draw

The Form Template sets its resolved Form Style settings, its theme's Brand color and its border color as CSS custom properties on its container. Custom properties inherit through shadow DOM, so your CSS reads them directly:

```css
.fee-card {
    padding: var(--ftk-section-padding, calc(0.75rem * var(--ftk-layout-spacing-scale, 1)));
    border: var(--ftk-section-border-width, var(--ftk-border-width, calc(1px * var(--ftk-border-scale, 1)))) solid var(--ftk-section-border-color, var(--ftk-color-border, var(--borderColor, #dddbda)));
    border-radius: var(--ftk-section-radius, var(--ftk-radius-medium, calc(5px * var(--ftk-radius-scale, 1))));
    background: var(--ftk-section-surface, var(--ftk-color-surface, #ffffff));
}
.fee-card__amount { color: var(--ftk-color-primary, #0176d3); }
.fee-card__note { color: var(--ftk-help-color, var(--ftk-color-text-muted, #5c5c5c)); font-size: var(--ftk-help-font-size, 0.8125rem); }
```

When the admin changes the brand color, a border or a corner radius in Form Style settings, the card follows with no deploy.

Rules, all checked by `scripts/check_lwc.py`:

- **Only the Form Style settings** listed in [Flow Tool Kit style variables](#flow-tool-kit-style-variables) below, plus the theme's `--borderColor` and a section theme's `--labelColor`. Never `--_ftk-` names, never other `--ftk-` names you find in the inspector.
- **Always a fallback.** A variable exists only where an admin or a theme set it. Fall back the way the package does: the specific setting, then the general one, then a plain value (`--ftk-section-radius`, then `--ftk-radius-medium`, then `5px`).
- **Scale settings are multipliers**: `calc(1rem * var(--ftk-font-scale, 1))`.

Common choices:

| You are drawing | Use |
|---|---|
| A brand accent, a highlighted amount | `--ftk-color-primary` (text on it: `--ftk-color-on-primary`) |
| A card or panel | `--ftk-section-padding`, `--ftk-section-radius`, `--ftk-section-border-width`, `--ftk-section-border-color`, `--ftk-section-surface`, `--ftk-section-shadow` |
| Body text | `--ftk-color-text`, `--ftk-font-family`, `--ftk-font-size` |
| A label | `--ftk-color-label`, `--ftk-font-size-label`, `--ftk-font-weight-label` |
| A heading inside the card | `--ftk-font-family-heading`, `--ftk-font-size-heading`, `--ftk-font-weight-heading` |
| Help or a note | `--ftk-help-color`, `--ftk-help-font-size` |
| An error | `--ftk-color-danger` |
| A divider line | `--ftk-color-border-muted`, `--ftk-border-width` |

## 3. Let Lightning's own components take the brand

A brand theme also sets Lightning's styling hooks for buttons, inputs, checkboxes and toggles on the template. A `lightning-button` with `variant="brand"` inside your component is the brand color without any CSS. Prefer base components to hand-styled buttons.

## Check it

Look at the section in the template's Preview Form twice: once with the org's default look, once after changing the Brand color and the section corner radius in the template's Style Overrides. The card must follow both changes, and must still look right with no Form Style settings at all (the fallbacks). On an Experience Cloud site, check an Aura and an LWR site if the form is on both; an LWR site shows a change only after it is published.

## Flow Tool Kit style variables

Every Form Style setting an admin can set in Flow Tool Kit, as the CSS custom property a custom component reads. The list is read from the package's style runtime (release 5.3): the settings editor and the runtime list the same 157 names. `scripts/check_lwc.py` checks every `var(--ftk-...)` in a component against `scripts/style_tokens.json`, the same list.

### How the values get there

- **Org Form Style defaults** (Form Builder, Global Styles) and the **template's Style Overrides** are written onto the Form Template's outer container as custom properties. The template's value wins over the org's.
- **The template's theme** sets `--ftk-color-primary` from its Brand color, and `--borderColor` from its border color. A brand theme also sets Lightning's own button, input, checkbox and toggle styling hooks, so a `lightning-button` with `variant="brand"` inside your component follows the brand with no CSS at all.
- **A section theme** sets `--borderColor` and `--labelColor` for that one section.
- **A form on a flow screen with no template** carries the org's Form Style defaults on its own container, once the org has any.
- Custom properties inherit through shadow DOM, so a component inside a page section or a Form Component section reads them directly.

A variable exists only where one of those set it. An org with no Form Style settings sets none of them, and a component placed outside any form (on a record page, say) sees none. **So every `var()` has a fallback**, and the safest fallback is the chain the package itself uses: a specific setting, then the general one, then a plain value.

```css
.fee-card {
    border: var(--ftk-section-border-width, var(--ftk-border-width, 1px)) solid var(--ftk-section-border-color, var(--ftk-color-border, #dddbda));
    border-radius: var(--ftk-section-radius, var(--ftk-radius-medium, 5px));
    padding: var(--ftk-section-padding, 0.75rem);
}
.fee-card__total { color: var(--ftk-color-primary, #0176d3); }
```

**Scale settings** (kind `scale`) are plain multipliers with no unit, 1 by default. Multiply a length by them: `calc(1rem * var(--ftk-font-scale, 1))`.

### Never use

- Anything starting `--_ftk-`: private to the package, renamed without notice.
- Any other `--ftk-` name you see in the browser's inspector (banner, hero, site, survey card, frame and header internals). They belong to one package component and are not settings an admin controls; build only on the names below.
- Flow Tool Kit's style modules themselves (`formStyles` and its relatives). They are internal to the package, so a component in your org cannot import them.

### Theme variables

| Variable | Set by |
|---|---|
| `--borderColor` | Border color of the template's theme, or of the section's own theme inside a themed section. |
| `--labelColor` | Label color of a section theme, inside that section only. |

The settings, by group, with what each one styles: [style-settings.md](style-settings.md).
