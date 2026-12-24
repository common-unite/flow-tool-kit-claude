# Common sections and common forms

The trained shapes of the forms we build, generated from the Flow Tool Kit form catalog (50 common forms) by the
repository's `tools/gen_common_patterns.py`. Never edit these files by hand.

| File | What it holds |
| :- | :- |
| `common-sections.json` | 14 common section shapes: id, title words, the parts in order (field, control, variant, widths, required, `condition` and `required_when`: the rule a part never goes without, and `maps_to`: the Contact, Account or Lead field it stands for), repeat limits, variants (a parent or guardian, a participant someone fills it in for, a second address) and the common forms that use each |
| `common-forms.json` | 50 common forms: id, generic title, card group, form type, tags and pages, each section as its pattern ids plus its own fields |

## The rule

- **A reference, never a copy.** The catalog is what we learned from building forms. A design learns from it and is
  made for the person's actual request and source; a catalog form is never pasted in.
- **The source or the request decides content**: which questions exist, their wording and their order.
- **A common section decides shape.** When the source or the request has a section a pattern names (signature,
  address, parent or guardian, consents, emergency contact, references and the rest), the pattern supplies its parts,
  controls and widths. A part of a common section is never a content difference: a signature is always Printed Name,
  Date and the pad, in that order, in both looks.
- **A common form only suggests.** The nearest common forms offer sections the person may want; each is offered as a
  suggestion and added only when the person says yes, never silently.
- **The pattern is the section definition; a component page is the control definition.** Read both: the component page
  says how one control behaves, the pattern says which controls a common section holds.

## Matching

The form-design skill's `patterns.py` (from the plugin's shared library) matches a section, by its title and question
labels, to the common sections, and a short description to the nearest common forms. It returns candidates with what
each suggests and a confidence, never a finished form.
