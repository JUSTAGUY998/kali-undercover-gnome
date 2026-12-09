# Architecture, preservation and troubleshooting

The CLI and GTK dashboard share app/engine.py and app/desktop.py. The Shell extension runs in the user's Shell process. Its mode setting connects the manager and taskbar. Activation checks the live extension state and waits for a rendered-profile acknowledgement. The extension stays enabled and idle on the original desktop. Installation and manual enablement are separate decisions.

Default activation writes only the private Evolution schema. Explicit desktop icon integration additionally journals and restores org.gnome.desktop.interface icon-theme. A profile switch journals its profile key. The renderer acknowledges it through the private rendered key. Pins, taskbar heights and custom color live in this same schema. The taskbar reads GNOME favorites. The extension places a non-interactive per-monitor actor between the existing background group and windows. It draws icons from its own files and falls back to the app icon. Disabling the skin removes those actors. The overview or a third-party desktop compositor may show the original background. GNOME Shell internals are version-sensitive. Profile activation fails closed when the background group is unavailable. Use the previous build to restore any outstanding previous-version transaction before upgrading.

## Transaction sequence

1. Lock the user-owned state directory and validate every proposed GSettings write before touching the desktop.
2. Restore any prior activation, including conflict checks. Snapshot explicit user values for the new activation. JSON null records an inherited/default value, which restores with a per-key reset.
3. Write versioned JSON using a temporary file, fsync, atomic rename and directory fsync. A SHA-256 envelope detects accidental corruption. Each activation retains its own UUID journal and recovery mirror.
4. Before each write, persist intent. Sync Gio and read back the exact user value. Persist progress. Record active state once Shell acknowledges the profile. On a normal exception, restore owned keys.
5. Recovery compares current values even when a crash occurred between a write and recording its completion. A third value is a conflict. Restoration can itself be resumed. A damaged journal can be recovered from its validated mirror. Both copies share the same disk and user identity. They cannot protect against disk loss or malicious edits by that user.

There is no cross-key operating-system transaction. GNOME can render intermediate changes. Another process can race the final read/write of an individual key because GSettings lacks compare-and-swap. Restore re-establishes inheritance when the original value was unset. If an administrator changes the underlying default in the meantime, the inherited effective value follows it.

## Desktop behavior and limits

The taskbar uses logical coordinates and one actor per monitor, subscribes to monitor and application changes and reserves a work area. Running applications use real app icons. Windows 10 uses a 40-pixel bottom bar and a Start-anchored, searchable app list with pinned tiles. It hides the GNOME top panel on the desktop and reveals it for the overview and Quick Settings. Other profiles use a Start dialog that includes name search, pinned and frequent applications and two category filters. The System button opens native Quick Settings for audio, network and session controls. The standard GNOME top panel and overview remain accessible. GNOME owns notification delivery and workspaces. Third-party tray icons depend on the user's existing extensions. The build has no independent legacy tray host, GTK4/libadwaita recoloring engine, or per-application decoration override.

Shell UI modules and objects including Main.layoutManager, Main.panel.statusArea and ModalDialog are version-sensitive. The declared major versions are development targets. The application does not force Shell reloads or use X11 window commands on Wayland. Profile previews show bundled artwork, not photographs of a verified live desktop. Use the original snapshot to return to the actual desktop. BackTrack and Halloween are original interpretations of the upstream palettes.

## Troubleshooting

- If Shell cannot find a newly installed extension, check the installation directory and GNOME version. Log out at a convenient time if discovery requires it. The application never schedules logout.
- If the taskbar does not acknowledge activation, inspect GNOME Extensions for errors. The engine attempts rollback. Check --status and --recover before retrying.
- From a TTY, log in as the same user. With the graphical user bus running at /run/user/UID/bus, use its session bus address and the same XDG directories and dconf profile as the desktop. A missing user bus or different settings backend prevents reliable recovery. Re-enter that user's session if necessary.
- If a journal checksum fails, use --recover. It retains the damaged copy and verifies its recovery mirror. If both are unreadable, keep the files for manual inspection. Do not reset dconf.
- An existing launcher, extension directory or project directory blocks installation. Inspect that path. Removal checks the manifest and stops at locally modified installed files.
- If overlapping panels appear, inspect your enabled panel extensions. The engine leaves other extensions alone.
