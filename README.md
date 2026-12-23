# Rooznegar

Rooznegar is a native Qt 6 activity journal for KDE Plasma. Click the tray icon to start tracking the foreground window, then review your day or week in a Persian, right-to-left desktop dashboard. The app runs locally without a browser, web server or cloud account.

![Daily report with fictional activity](desktop.png)

## Install on KDE Plasma

1. Download the `.deb` file from [Releases](https://github.com/Pars-K/rooznegar/releases/latest).
2. Open it in Discover or your distribution's graphical package installer. Install the package and any dependencies it requests.
3. Search for **Rooznegar** or **روزنگار** in the application launcher. The app starts with recording off.

The package is intended for recent Debian and Ubuntu systems with KDE Plasma, including Kubuntu. It uses the system Python and Qt libraries. On Ubuntu, you may need the Universe repository enabled to install the dependencies. Live recording requires a running KWin session and access to the session D-Bus. The KWin script handles the Plasma 5 and 6 scripting interfaces on Wayland and X11.

## Tray controls

| Action | Result |
| --- | --- |
| Left-click the icon | Start or stop recording. Green means on, gray means off. |
| Right-click the icon | Open the report, toggle recording, change login startup or quit. |
| Middle-click the icon | Show the report on panels that support middle-click. |
| Close the report | Keep the app running when a system tray is available. |
| Open Rooznegar again | Bring the existing window to the front. |

The settings menu in the window offers the same actions as the tray menu. Login startup is optional and launches the app in the tray with recording off. If the tray is unavailable, the window remains accessible and closing it exits the app. To stop tracking and close everything, choose **توقف و خروج**. If Plasma hides the icon, look in the tray overflow menu and set Rooznegar to always show.

## Review and export

- Pick a date from the Persian calendar or switch between daily and weekly reports. Weeks run from Saturday through Friday. Click a day in the weekly chart to open its timeline.
- Search for an app or title and use the checkboxes to include individual tabs, documents or whole apps. The sidebar shows available durations. The total, chart, table and export reflect the current selection.
- Switch between time intervals, totals by window title and totals by application. Click a column heading to sort.
- Export the filtered report as a three-sheet Excel workbook. Each sheet has its own filters and subtotal. Durations are numeric and support totals over 24 hours. Workbook dates use the Gregorian calendar.
- The window follows the desktop's light or dark Qt palette.

![Weekly report with fictional activity](week.png)

## What is recorded

Rooznegar stores the application identifier or name, window caption, start time and end time. A temporary KWin script reports changes in focus and caption and sends a one-second heartbeat while recording. Switching browser tabs changes the entry when the window caption changes. A document viewer may expose the PDF title instead of its filename. Two identical captions within an app are grouped together. The app does not request browser history, URLs, file contents, screenshots or keystrokes.

Foreground time can include time away from the keyboard. A screen-lock signal pauses attribution when available. Gaps longer than five seconds between observations are excluded. A lost KWin connection stops recording. Intervals crossing midnight are split at local date boundaries. Changes shorter than one second may be missed.

**Privacy:** Window titles can contain private messages, commands, document names or private browsing titles. Pause recording before sensitive work. Filtering affects reports only. The SQLite database is local and unencrypted, at `$XDG_DATA_HOME/rooznegar/activity.sqlite3` or `~/.local/share/rooznegar/activity.sqlite3`. The earlier browser version used this same path. Quit the previous version before starting the desktop client.

To remove all history, quit the app and delete its database. Exported workbooks are separate files. Before uninstalling, turn off login startup in Settings to remove the per-user autostart entry.

## Development

The GUI uses Qt Widgets through PySide6, with PyQt6 as a fallback on distributions without PySide6. Dependencies are listed in [packaging/control](packaging/control). Build the Debian package on Linux with `dpkg-deb` and ordinary shell utilities.

```sh
sh packaging/build.sh
```

The installer is written to `dist/`. For development, run `python3 main.py` in a Plasma session or `python3 main.py --demo` to view synthetic data without connecting to KWin.

### Checks

```sh
python3 -B -m unittest test_journal test_desktop
node test_focus.cjs
dbus-run-session -- env ROOZNEGAR_TEST_BUS=1 python3 -B test_session.py
```

The desktop tests use Qt's offscreen platform. The session test uses a private D-Bus and simulated KWin objects. To check integration on a real desktop, start recording from the tray, switch Firefox tabs, open a PDF, lock and unlock the screen, and stop recording from the tray. Review the titles and time intervals before exporting a filtered workbook.
