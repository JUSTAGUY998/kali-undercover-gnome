# Kali Undercover Evolution

All profiles are GNOME Shell skins. The extension draws a temporary backdrop above your existing wallpaper, adds a taskbar and opens real apps. Default activation writes only the extension’s own profile key. It leaves GNOME’s wallpaper, GTK theme, app colors, cursor, global icon theme and window button layout alone. This development build has automated engine coverage. Live Kali GNOME acceptance is pending.

![Windows 10 profile preview](docs/windows10-profile-preview.png)

Illustrative render using the bundled wallpaper and fallback icons. Live GNOME verification is pending.

## Installation

Requires Linux, Python 3.9+, PyGObject, Gio, GTK 3 introspection, an SVG pixbuf loader, GNOME desktop schemas, Adwaita, GNOME Shell and glib-compile-schemas. The Shell integration targets GNOME 48–51. Package dependencies are installed separately by the user.

From the extracted project directory run:

    ./install.py --with-extension
    gnome-extensions enable evolution@kali-undercover.local
    ~/.local/bin/kali-undercover-gnome --diagnostics
    ~/.local/bin/kali-undercover-gnome --gui

If the extension is newly installed and Shell cannot discover it yet, log out and back in when convenient. The installer never restarts the session. The extension is idle on the original profile. Omitting the extension flag installs only the management application and CLI. Activation requires an active extension. No PATH or startup file edits are needed.

If upgrading from any earlier build that changed GNOME preferences, restore the original desktop, run the old uninstaller, and install this version. The Windows 10 profile uses a four-pane light-beam wallpaper, an icon Start button, taskbar search and pinned tiles. The Windows-style icons are scoped to the taskbar and Start menu. On Kali the backdrop can read the existing official Undercover wallpaper. Other machines use the bundled light-beam artwork. App windows and the file manager keep their own styling. The Windows 10 taskbar also provides Task View and the Start menu has a Files and Settings rail on wider screens.

## Profiles and recovery

    kali-undercover-gnome --dry-run --profile windows11
    kali-undercover-gnome --profile windows10
    kali-undercover-gnome --status
    kali-undercover-gnome --history
    kali-undercover-gnome --restore-original
    kali-undercover-gnome --recover

Use the full ~/.local/bin path when that directory is outside your PATH. Other profiles are backtrack, halloween and custom. The dashboard previews each wallpaper without activating it. Settings adjusts the taskbar height and custom profile color. Pin installed applications from Start. Use System for GNOME Quick Settings.

If you change a tracked setting while a profile is active, restore reports its original, applied and current values. It restores uncontested keys immediately. Repeat with --conflicts keep to retain the newer values or --conflicts original to restore the snapshot for all remaining conflicts. The journal keeps the result. Switching first restores the outgoing profile. A failed switch may leave the original desktop active.

## Removal

Run `./uninstall.sh` from the extracted source directory. Restoration runs first. Resolve any conflicts before retrying. The installer refuses to overwrite existing destinations. The uninstaller checks installed file hashes and preserves recovery history under the XDG state directory.

## Development

Run `/usr/bin/python3 -m unittest discover -s tests -v`. See [engineering notes](docs/engineering.md), [upstream analysis](docs/upstream.md) and [test results](docs/verification.md). Code and original artwork are GPL-3.0. This independent project has no affiliation with Kali, GNOME or Microsoft.

### Windows wallpaper and desktop folders

In the dashboard select Windows 10 or Windows 11 and click **Choose wallpaper**. Pick the original JPEG or PNG from your Windows installation (usually under `C:\Windows\Web\Wallpaper`). Each profile stores a private image copy. Activate the profile again after importing. Windows 10 otherwise uses Kali Undercover's installed wallpaper when available. Windows 11 otherwise uses the bundled interpretation. Turning the profile off removes the backdrop and reveals your current GNOME wallpaper.

Select **Temporarily use Windows icons for desktop items and folders** to apply Kali Undercover's installed Windows-10-Icons theme for either Windows profile. This option explicitly changes one shared GNOME appearance preference while active. GNOME Files and desktop icon providers that follow that preference use the theme. Apps with private artwork may differ. Switch off to restore your exact previous icon-theme value or resolve a manual change. The equivalent CLI option is `--profile windows10 --desktop-icons`. Preview with `--dry-run --profile windows10 --desktop-icons`. Without this option all desktop-wide settings remain untouched.
