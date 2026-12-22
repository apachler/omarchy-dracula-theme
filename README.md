# Dracula for Omarchy

![An editor, a terminal and usage bars in the Dracula palette, in front of a castle and a pink moon](docs/desktop.webp)

The [Dracula](https://draculatheme.com) palette as an [Omarchy](https://omarchy.org)
theme. Omarchy ships twenty-two first-party themes and Dracula is not among
them, so this is that.

The picture above is an illustration drawn from `colors.toml` and the default
wallpaper, not a screenshot of a running Omarchy.

## Install

```sh
omarchy theme install https://github.com/apachler/omarchy-dracula-theme.git
```

`omarchy-theme-install` derives the theme name from the repository name — it
strips the `omarchy-` prefix and the `-theme` suffix — so this installs as
**dracula** and is selectable from the theme switcher
(`SUPER + SHIFT + CTRL + SPACE`) or with `omarchy theme set dracula`.

## Wallpapers

| | |
| --- | --- |
| ![A castle on a crag in front of a pink moon](backgrounds/0-moonrise.webp) `0-moonrise` (default) | ![Nested rings opening onto light over still water](backgrounds/1-portal.webp) `1-portal` |
| ![Moon phases set around a graduated dial](backgrounds/2-phases.webp) `2-phases` | ![Purple and pink folds of heavy cloth](backgrounds/3-cape.webp) `3-cape` |
| ![A cloaked figure facing a castle](backgrounds/4-castle.webp) `4-castle` | ![The castle alone, above a dark river valley](backgrounds/5-keep.webp) `5-keep` |

## Palette

![Every colour in the theme with its colors.toml key](docs/palette.svg)

The names are Omarchy's keys, so Dracula's purple is `blue` and its pink is
`magenta`. [Editing it](#editing-it) says why.

## What is in here, and what deliberately is not

`colors.toml` is the whole theme.

Omarchy generates every per-application config from that palette when a theme
is set — the terminal, Neovim, Hyprland, btop, Chromium, Helix, VS Code, the
shell itself and Claude Code's colours are all rendered from
`default/themed/*.tpl` against the colorset. Shipping hand-written versions of
those would only give them a second place to drift from.

It also would not work. A theme installed from a git repository is held to
colour: `omarchy-theme-set` refuses to stage any file that runs code — every
`*.lua`, the terminal configs, `vscode.json` — because Hyprland and Neovim load
theirs at startup. That restriction is the right one, and this theme is built
to live inside it rather than around it.

`icons.theme` names the GTK icon set (`Yaru-purple`, for Dracula's accent).

`hyprland_active_border` and `hyprland_inactive_border` set the window borders.
They are read through the gradient helpers in
`default/themed/hyprland.lua.tpl` and `shell.toml.tpl`, which resolve bare
colour names out of this file — so `blue magenta 45deg` is Dracula's purple
running into its pink, without a second copy of either hex.

`backgrounds/` carries six wallpapers; the theme switcher cycles them and
`0-moonrise.webp` is the default. The first four are 3840x2160 and drawn by
`scripts/render-backgrounds.py`, which takes its accents from `colors.toml`.
**`4-castle.webp` and `5-keep.webp` are 1672x941**: fine at 1080p, soft on a
1440p or 4K display.
Your own wallpapers go in `~/.config/omarchy/backgrounds/dracula/`, which is
picked up without touching this repository. `docs/backgrounds.md` is the spec
for adding more.

Not included: `preview.png`. The theme switcher's previews are desktop
screenshots, which have to be taken on a running machine.

## Editing it

Two things about this file are constrained rather than chosen, and both produce
a plausible-looking but wrong Dracula if changed.

**There is no `purple` key, and there must not be one.**
`omarchy-theme-color` aliases `magenta` from `purple`, so a `purple` entry would
become ANSI 5. Dracula puts pink at 5 and purple at 4 — which is what `magenta`
and `blue` say instead. Reading the palette back, `{{ purple }}` correctly
resolves to pink, because that is Omarchy's convention rather than Dracula's
naming.

**`lighter_background` is not `selection`.** Dracula names one colour "Current
Line / Selection" and it is tempting to use `#44475a` for both. Don't: panels
are painted with `lighter_background`, so a selected row on a panel would then
be the same colour as the panel and disappear. `#363848` is the midpoint of
`background` and `selection`, which keeps the two distinguishable.

**ANSI 0 is `#282a36`, not the spec's `#21222c`.** `omarchy-theme-color`
assigns `color0` from `background` unconditionally, so the distinction Dracula
draws between its background and its ANSI black cannot survive the generator.
`dark_background` carries `#21222c` for anything wanting the darker chrome.

Check any change with Omarchy's own parser rather than by eye:

```sh
omarchy-theme-color --file colors.toml --all
```

## Credits

Palette by [Dracula](https://draculatheme.com), used under its MIT license.
This packaging is MIT too — see `LICENSE`.
