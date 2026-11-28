# Nightfall

Dark theme for the DBeaver Community. In the theme list it shows up as Nightfall, beside Light and Dark.

It colours the SQL editor, the result grid, tabs, the navigator, the toolbar, dialogs, and ER diagrams. Fonts stay as they are. MIT license.

![SQL editor in DBeaver with the Nightfall theme](assets/screenshot.png)

## Install

In DBeaver open Help > Install New Software.

Paste this into Work with and press Enter:

    https://mathieukvogt.github.io/dbeaver-nightfall/

Tick Nightfall for DBeaver, then Next, then Finish. DBeaver may say the content is unsigned. Accept that and restart.

Installing the plugin does not select the theme. Open preferences, go to User Interface > Appearance > Theme, choose Nightfall, and restart again.

On macOS the preferences are under DBeaver > Settings. On Windows and Linux they are under Window > Preferences.

### From a zip, no update site

Same dialog: Add > Archive, and pick the zip. A local build writes it to `build/dbeaver-nightfall-1.0.0-p2.zip`. That file is not attached to a release.

### Remove

Switch the theme back to Dark or Light. Then Help > About DBeaver > Installation Details, select Nightfall for DBeaver, and choose Uninstall.

## Limits

DBeaver deletes installed extensions whenever it updates, so Nightfall has to be installed again afterwards. The report is [dbeaver/dbeaver#21667](https://github.com/dbeaver/dbeaver/issues/21667), closed as not planned.

A colour you set by hand under Colors and Fonts overrides the theme. Select that entry and use Restore Defaults.

On macOS the title bar, the scrollbars, and the border of some text fields are drawn by the system and stay as they are. The AI chat panel is one of those fields.

Tried on macOS (Apple Silicon) with DBeaver Community 26.2.5. The Windows and Linux stylesheets are in the plugin. They have not been tried.

## Colours

GitHub's dark palette, from [primer/github-vscode-theme](https://github.com/primer/github-vscode-theme).

| Where | Hex |
| --- | --- |
| Editor background | `#0d1117` |
| Tab strips, inputs | `#010409` |
| Tooltips, grid header | `#161b22` |
| Buttons | `#21262d` |
| Borders | `#30363d` |
| Text | `#e6edf3` |
| Comments, muted text | `#8b949e` |
| Line numbers | `#6e7681` |
| Links, cursor | `#2f81f7` |
| Active tab line | `#f78166` |
| Selection | `#264f78` |
| Keywords | `#ff7b72` |
| Strings | `#a5d6ff` |
| Numbers, data types | `#79c0ff` |
| Functions | `#d2a8ff` |
| Tables, parameters | `#ffa657` |
| Schemas | `#7ee787` |
| Errors | `#f85149` |

If you cannot install extensions, type the same values into User Interface > Appearance > Colors and Fonts. That reaches the SQL editor and the grid only. Tabs and panels stay on the built-in theme.

## Build

Python 3, and DBeaver installed. Nothing else.

`python3 src/build.py` builds the plugin and the update site in `docs/`. That folder is what GitHub Pages serves. It is not documentation.

`python3 src/build.py --no-p2` generates the stylesheets and checks them, and stops there.

`python3 src/build.py --rescan` refreshes `src/known_ids.txt` from the installed DBeaver.

If DBeaver is not in `/Applications`, set `DBEAVER_HOME` to the install folder.

Colours are in `src/palette.py`. Rules are in `src/theme.css.tmpl`.

Raise `VERSION` in `src/build.py` for every change you publish. DBeaver caches the plugin by that number.

## Credits

Colour values: [primer/github-vscode-theme](https://github.com/primer/github-vscode-theme), MIT, copyright 2020 Primer.

Build script and stylesheet structure, adapted from [jeremiealvin/dbeaver-catppuccin](https://github.com/jeremiealvin/dbeaver-catppuccin), MIT, copyright 2026 Jeremie Alvin.

Notices: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
