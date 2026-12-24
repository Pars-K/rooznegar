# Rooznegar

Rooznegar is a native Qt 6 activity journal for Windows and KDE Plasma. Click the tray icon to start tracking the foreground window, then review your day, week or a custom date range in Persian or English. The app runs locally without a browser, web server or cloud account.

![Daily report with fictional activity](desktop.png)

## Run on Windows x64

1. Download the Windows x64 `.exe` from [Releases](https://github.com/Pars-K/rooznegar/releases/latest). This portable build includes Python, Qt and the fonts. It is unsigned.
2. Put it in a permanent folder and double-click it. Recording starts off. The tray icon may be in the hidden icons menu next to the clock.
3. To upgrade, quit the old copy from the tray and replace the executable. If the path changes, switch login startup off and on again to register the new location.

Windows stores the local, unencrypted database and preferences under `%LOCALAPPDATA%\Rooznegar` in `activity.sqlite3` and `settings.json`. The optional **Launch at login** setting registers the current executable with `--tray` for this Windows user. Recording remains off until you start it. Disable this option before removing the app.

## Install on KDE Plasma

1. Download the `.deb` file from [Releases](https://github.com/Pars-K/rooznegar/releases/latest).
2. Open it in Discover or your distribution's graphical package installer. Install the package and any dependencies it requests.
3. Search for **Rooznegar** or **روزنگار** in the application launcher. The app starts with recording off.

The package is intended for recent Debian and Ubuntu systems with KDE Plasma, including Kubuntu. It uses the system Python and Qt libraries. On Ubuntu, you may need the Universe repository enabled to install the dependencies. Live recording requires a running KWin session and access to the session D-Bus. The KWin script handles the Plasma 5 and 6 scripting interfaces on Wayland and X11.

To upgrade, quit the previous version from the tray before installing the new package. The database schema and location are unchanged.

## Settings

Open **تنظیمات / Settings** from the main window or the tray.

- **Appearance** includes 15 palettes, translucent panels, font size and compact rows. The default follows your desktop colors. High Contrast uses opaque panels. The glass effect is drawn over an in-app gradient and does not require compositor blur.
- **Font size** can be adjusted from 13 to 19 pixels. Click or hold the minus and plus buttons, or edit the number directly. The preview updates immediately. Choose **Save settings** to apply the size.
- **Language & tracking** switches between Persian (RTL, Persian dates) and English (LTR, Gregorian dates). Choose the first day of the week, chart visibility, refresh interval and login startup here.
- **Minimum interval** is measured in seconds and defaults to 1. Changes apply from the next interval. With 60 seconds selected, a 10-second visit never reaches SQLite. A continuous visit of 60 seconds or longer counts from its original start. Separate visits are evaluated independently. An interval in memory can be lost on a crash. The minimum does not modify old history.
- **Manage data** offers permanent deletion. See the deletion rules below.

![Appearance settings and theme swatches](themes.png)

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

- The default is a daily report. Choose Week or Date range to include all records from the start date through the end date, inclusive. Weeks start on Saturday by default. Previous and next move by a full reporting period. Click a day in the weekly chart for its timeline. Long ranges group adjacent days in the chart. The table and totals retain full detail.
- Search for an app or title and use the checkboxes to include individual tabs, documents or whole apps. The sidebar shows available durations. The total, chart, table and export reflect the current selection.
- Switch between time intervals, totals by window title and totals by application. Click a column heading to sort.
- Select one completed row in **Intervals** and click **Delete row** or press **Delete**. Confirm the title and time to remove that interval permanently. If an activity continued across midnight, this removes only the displayed day segment. Stop recording before deleting the live interval. Summary rows cannot be deleted.
- Export the filtered report as a three-sheet Excel workbook. Each sheet has its own filters and subtotal. Durations are numeric and support totals over 24 hours. Workbook dates use the Gregorian calendar.
- Excel headings and sheet direction follow the selected language.

![Weekly report with fictional activity](week.png)

![Custom date range in Black and Gold](range.png)

## What is recorded

Rooznegar stores the application identifier or name, window caption, start time and end time. On Windows, it samples the foreground window every 350 ms while recording and skips unavailable captions and secure desktops. On KDE Plasma, a temporary KWin script reports changes in focus and caption and sends a one-second heartbeat while recording. Switching browser tabs changes the entry when the window caption changes. A document viewer may expose the PDF title instead of its filename. Two identical captions within an app are grouped together. The app does not request browser history, URLs, file contents, screenshots or keystrokes.

Foreground time can include time away from the keyboard. A screen-lock signal pauses attribution when available. Gaps longer than five seconds between observations are excluded. A lost KWin connection stops recording. Intervals crossing midnight are split at local date boundaries. Changes shorter than one second may be missed.

**Privacy:** Window titles can contain private messages, commands, document names or private browsing titles. Pause recording before sensitive work. Filtering affects reports only. On Linux, the SQLite database is local and unencrypted, at `$XDG_DATA_HOME/rooznegar/activity.sqlite3` or `~/.local/share/rooznegar/activity.sqlite3`. The earlier browser version used this same path. Quit the previous version before starting the desktop client.

Linux preferences are stored separately in `$XDG_CONFIG_HOME/rooznegar/settings.json` or `~/.config/rooznegar/settings.json`.

### Permanent deletion

For bulk deletion from **Manage data**, stop recording first. Bulk deletion applies to all applications, regardless of active report filters. It takes effect immediately after confirmation, even if you later cancel the settings dialog.

- **Permanently delete range** uses local dates and times, inclusive of the last selected second. Check the affected record count before confirming. Fully covered rows are deleted. A partially covered interval is trimmed or split to preserve time outside the selection.
- **Delete entire database** requires typing `DELETE` in English or `حذف` in Persian. The app removes the database file and creates an empty one. There is no in-app trash or undo. These actions do not erase separately exported workbooks, backups, snapshots or settings. They do not guarantee forensic erasure of storage media. Before uninstalling, turn off login startup in Settings to remove the per-user autostart entry.

## Development

For Windows, use 64-bit Python and run these commands from the project directory. The build produces `dist/Rooznegar.exe`.

```powershell
python -m pip install PySide6-Essentials XlsxWriter PyInstaller
python packaging/build_windows.py
```

The GUI uses Qt Widgets through PySide6, with PyQt6 as a fallback on distributions without PySide6. Dependencies are listed in [packaging/control](packaging/control). Build the Debian package on Linux with `dpkg-deb` and ordinary shell utilities.

```sh
sh packaging/build.sh
```

The installer is written to `dist/`. For development, run `python3 main.py` in a Plasma session or `python3 main.py --demo` to view synthetic data without connecting to KWin.

### Checks

```sh
python3 -B -m unittest test_journal test_desktop test_preferences test_row test_windows
node test_focus.cjs
dbus-run-session -- env ROOZNEGAR_TEST_BUS=1 python3 -B test_session.py
```

The desktop tests use Qt's offscreen platform. The session test uses a private D-Bus and simulated KWin objects. To check integration on a real desktop, start recording from the tray, switch Firefox tabs, open a PDF, lock and unlock the screen, and stop recording from the tray. Review the titles and time intervals before exporting a filtered workbook.

## Typeface

[Vazirmatn v33.003](https://github.com/rastikerdar/vazirmatn/tree/v33.003) is bundled in Regular, Medium and Bold under the [SIL Open Font License 1.1](fonts/OFL.txt).
