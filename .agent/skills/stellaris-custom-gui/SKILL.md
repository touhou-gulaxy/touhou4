---
name: stellaris-custom-gui
description: Trace, create, and debug Stellaris 4.6.2 event custom_gui windows in the Touhou mod, including custom_gui_option entries and button effects. Use for event interface windows rather than ordinary empire, planet, or starbase UI overrides.
---

# Stellaris Custom GUI

Use this skill when an event, or one of its options, points to `custom_gui` or
`custom_gui_option`, or when diagnosing a custom event window that renders but
loses its title, text, picture, options, buttons, or click behavior.

## Mental Model

`custom_gui` is not a filename. It is a global lookup by the `name` of a
top-level `containerWindowType` inside any loaded `interface/**/*.gui` file.

```text
event custom_gui = "spth_example_window"
    -> containerWindowType.name = "spth_example_window"
    -> child controls named heading, alien_message, portrait, option_list, ...
```

The event controller supplies data; the GUI supplies layout and named binding
points. Nested control names such as `option_button`, `alien_message`, and
`option_list` are contracts inside the selected window, not independent
`custom_gui` targets.

There is no registry entry in the event. Files under `interface/` are loaded
automatically, and `guiTypes = { ... }` contains the GUI definitions. A new GUI
can live in a new file as long as its top-level window name is unique and
loaded.

## Current Project Templates

Prefer extending an established template over inventing a new event-window
contract:

| Entry | Window | Option entry | Typical use |
| --- | --- | --- | --- |
| `spth_event_large_window` | `interface/spth_event_ui_l.gui` | `spth_event_large_ui_option` | Tall, illustrated event window |
| `spth_special_diplomacy_window` | `interface/spth_special_diplomacy_ui.gui` | `spth_special_diplomacy_option` | Wide diplomacy-like event |
| `spth_leader_function_ui` | `interface/spth_leader_function.gui` | `spth_leader_function_button` | Leader and management menus |
| `spth_decode_data_ui` | `interface/spth_decode_data_ui.gui` | `spth_decode_data_button` | Puzzle or interactive custom controls |

For established event windows, follow the local convention:

```txt
country_event = {
    id = spth_example.1
    title = spth_example.1.name
    desc = spth_example.1.desc
    diplomatic = yes
    custom_gui = spth_event_large_window
    custom_gui_option = spth_event_large_ui_option
    picture_event_data = { room = spth_example_room }
    option = { name = spth_example.1.a }
}
```

Keep `diplomatic = yes` before `custom_gui`. The project templates are built for
the diplomatic event controller; without it, the controller expects the regular
`EventWindow` names (`Title`, `description`, `event_window_option_entry`) and
the custom layout will not bind as intended.

## Binding Contract

For the project's diplomatic-style custom windows, preserve these names:

| Event data | Required GUI node |
| --- | --- |
| `title` | `heading` |
| `desc` | `alien_message` |
| `picture_event_data` | `portrait` and, when used, `event_picture` |
| Option list | `EVENT_DIPLO` containing a `listboxType` named `option_list` |
| Shared option template | A top-level container selected by `custom_gui_option` |
| Option/action text | `action_title`, `action_desc` where the template uses them |
| Close, focus, confirmation | `close`, `focus_button`, `confirm_button` |

Do not delete engine-expected nodes merely because a design does not use them.
Move them off-screen with the project's hidden-position variable or give them a
zero size. The current templates do this for text-to-speech, portrait,
confirmation, and other reserved controls. Removing them can produce runtime
warnings or silently disable expected behavior.

`picture_event_data.portrait` selects a portrait; `room` controls the event room
image. Both still require portrait nodes in the GUI. If the window has no
picture area, omit the data rather than assuming the engine will create it.

## Option Templates

An option template is a top-level container whose name is passed through
`custom_gui_option`. It normally needs:

```txt
containerWindowType = {
    name = "spth_example_option"
    buttonType = {
        name = "option_button"
        text = "OPTION_TEXT"
    }
    OverlappingElementsBoxType = {
        name = "trigger_icons"
    }
    OverlappingElementsBoxType = {
        name = "effect_icons"
    }
}
```

The engine writes each event option's text and availability into this template.
The surrounding window still needs `option_list`; styling the option entries
alone does not create the list.

Use event-level `custom_gui_option` when every option shares a skin. Use
`option = { custom_gui = ... }` when only one option needs a special control,
such as a compact icon button.

## Interactive Controls and Button Effects

A GUI control can invoke script without putting effects inside the `.gui` file:

```txt
effectButtonType = {
    name = "confirm_button"
    effect = "touhou_example_confirm"
}
```

`touhou_example_confirm` resolves under `common/button_effects/*.txt`:

```txt
touhou_example_confirm = {
    potential = { always = yes }
    allow = { always = yes }
    effect = {
        from = { country_event = { id = spth_example.2 } }
    }
}
```

The button effect's `potential` and `allow` drive visibility/availability, and
`effect` executes the action. In current event-window patterns, `from` is often
the event/window owner, but do not assume that across scopes. Copy the nearest
working custom GUI and verify the button effect's actual scope before changing
country, planet, fleet, or event-target access.

Use `effectButtonType` for controls whose state should be recalculated from a
button effect. Use plain styling nodes for decorative surfaces; attaching a
button effect to a full-screen decoration can create an unintended click target.

To refresh a custom window after changing variables or flags, follow the
existing event/VOP/button-effect pattern for that window. A `.gui` file cannot
itself poll script state or rerun a layout.

## Change Workflow

1. Find every event reference before editing:

   ```bash
   rg -n 'custom_gui|custom_gui_option' events common
   rg -n 'name = "spth_example_window"|name = "spth_example_option"' interface
   ```

2. Read the nearest project template and one vanilla 4.6.2 example from
   `interface/eventwindow.gui`, `interface/diplomacy_event_view.gui`, or an
   `interface/diplomacy_*_event_view.gui`.
3. Give the root window and option entry unique names. Check for accidental
   duplicate roots across all `.gui` files.
4. Preserve reserved child names and the expected parent path. `option_list`
   must remain inside `EVENT_DIPLO` for the diplomatic-style controller.
5. Add or update the event wiring, option template, picture data, and button
   effects together.
6. Add all displayed text to the appropriate localisation files with UTF-8 BOM.
   Register every sprite used by `spriteType` or `quadTextureSprite`.
7. Use `if_scaled_resolution` when the established window adapts at 1440p or
   above; test at the same resolution as the reference layout.

## Debugging

Use these checks from symptom to likely cause:

| Symptom | Check |
| --- | --- |
| Event uses default or missing window | Exact case-sensitive root `name`, file under `interface/`, `guiTypes`, and success/failure of `diplomatic = yes` |
| Title, body, or options missing | Reserved node name or nesting is wrong |
| Options render but cannot be clicked | Option entry lacks `option_button`, or `option_list` is outside the expected event option container |
| Option styling not applied | `custom_gui_option` points to the wrong top-level container |
| Picture is blank | Missing `portrait`/`event_picture`, invalid `picture_event_data`, or unregistered room/GFX |
| Custom button does nothing | Effect key typo, false `potential`/`allow`, wrong `effectButtonType`, or wrong scope |
| Window logs a missing expected button | A reserved control was deleted instead of hidden |
| Layout breaks only at high resolution | Missing or incorrect `if_scaled_resolution` dimensions and positions |

Validate in layers:

1. CWTools or the Stellaris Language Server for `.gui`, event, and button-effect
   syntax.
2. Launch Stellaris 4.6.2 and open the exact event.
3. Exercise every custom control, close/confirm path, and dynamic refresh.
4. Inspect `error.log` for missing windows, unknown button types, bad sprite
   keys, localisation misses, and scope errors tied to the button effects.

Do not treat successful parsing or reaching the main menu as proof that the
window binds or that its interactions work.
