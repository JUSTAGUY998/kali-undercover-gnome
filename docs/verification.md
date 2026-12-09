# Skin-only revision

A new integration test seeds seven GNOME desktop preferences in an isolated real Gio backend, checks them while each of the five skins is active, then changes the wallpaper externally and verifies that restoring the skin preserves the edit. Both Shell modules pass JavaScript syntax checks. Rendering in a live Kali GNOME session remains unverified.

## Historical results for the earlier build

# Verification record

Test host on 8 December 2026: Debian 13, kernel 6.18.64, Python/Gio, GTK 3 introspection, real GNOME desktop settings schemas. The process had no GNOME Shell, display or graphical session, and the environment denied creation of Unix-domain sockets. The user's Kali computer was not connected. See build-environment.json for the read-only audit. A null package value means the package query could not establish an installed version.

## Results

| Acceptance check | Observed result |
|---|---|
| 1. Original state | Passed for all seven tracked user values in an isolated Gio backend. Live Kali baseline unavailable. |
| 2. Windows 10 activation | All seven planned values verified by readback. Live taskbar and session continuity unverified. |
| 3. Launch existing applications | Shell launcher source and JavaScript syntax checked. Live launch and app operation unverified. |
| 4. Terminal | Bash, Zsh and QTerminal fixture contents, permissions and modification times preserved. Interactive aliases, running terminal and live PATH unverified. |
| 5. Personal files | Desktop, Documents and Downloads fixtures retained contents, permissions and modification times across install, use and removal. |
| 6. System | Package installation and privileged operations absent from the engine. No live Kali system, SDDM, network or tool comparison available. |
| 7. Restore original | Passed. Fresh backend user values matched after each profile. Simulated custom values and inherited defaults restored. |
| 8. Windows 11 | GSettings activation and restoration passed. Centered launcher and window rendering require visual verification. |
| 9. BackTrack and Halloween | Both passed isolated activation and restoration. Profile artwork and Shell presentation still require live review. |
| 10. Repeat five times | Passed five two-profile switch/restore cycles, retaining ten independent journals. |
| 11. Failed activation | Passed injected write failure and failed renderer acknowledgement tests with rollback. |
| 12. Recovery | Passed interruption during activation and restoration, corrupt journal and missing journal tests. Verified recovery from a fresh CLI process through the persistent keyfile backend. Actual power-loss behavior was not exercised. |
| 13. Wayland and X11 | Blocked. Neither compositor/session combination was available. |
| 14. User modifications | Passed conflict detection, preserve-newer and restore-original choices, including conflicts during switching. |

12 automated tests passed. The suite uses an in-memory adapter for injected failures and a temporary-home Gio keyfile backend for installation and cross-process integration. JavaScript ES-module syntax and strict GSettings schema compilation passed. The test install uses the normal user installer with explicit extension opt-in, verifies collision refusal, and removes installed files while retaining the snapshot records. The suite does not emulate the Mutter compositor or establish end-to-end Shell compatibility.

## Live acceptance procedure

Use a separate test user on the intended Kali installation. Run diagnostics and retain the result outside the project installation. Record the user value and effective value of each listed GSettings key, extension state, monitor scaling and session type. Open the current terminal and file manager; record their desktop entries and shell environment. Record the running kernel, display manager and network settings.

Preview Windows 10, activate it and check Start search, app launching, pinning, running indicators, clock and Quick Settings. Verify the same terminal and file-manager functions, lock/unlock, workspace switching, fullscreen apps, hot plugging and fractional scaling. During one run manually change the wallpaper and try both conflict decisions in separate cycles. Repeat with Windows 11, BackTrack, Halloween and Custom. Restore after each run and compare the recorded baseline. Repeat on each available session type. Record each actual GNOME/Mutter version and any conflicting extensions before making a compatibility claim.

Windows 10 visual revision: the 12-test suite was rerun successfully, both Shell JavaScript modules passed syntax checks, and the wallpaper and bundled icons rendered with GdkPixbuf. The revised taskbar, panel visibility and launcher still need live GNOME verification.
