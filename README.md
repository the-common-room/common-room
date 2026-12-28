# The Common Room 🏰

A cosy, free study app designed to be friendly to neurodivergent students. Notes, flashcards, study plans, tasks and a focus timer all live in one place, and it works offline.

### **[➜ Open The Common Room](https://the-common-room.github.io/common-room/)**

You can use it straight from your browser. Installing it is optional, and gives you an icon and its own window.

**Contents:** [Features](#features) · [Install it](#install-it) · [First time](#your-first-time) · [Move or back up your work](#move-or-back-up-your-work) · [Common problems](#common-problems) · [Run the code yourself](#run-the-code-yourself)

## Features

- **Notes** with a Docs-style toolbar, templates and folders
- **Flashcards** with spaced repetition
- **Study modes:** Learn, Match and practice tests
- **Study plans** with a drag-and-drop calendar
- **Mind maps** and **tasks**
- **Focus timer** with white, pink and brown noise
- **Comfort settings:** dyslexia-friendly fonts, a reading ruler, colour overlays, calm mode, and light or dark

## Install it

### Windows, Chromebook or Linux
1. Open the [download page](https://the-common-room.github.io/common-room/download.html) in **Chrome** or **Edge**.
2. Click the **Install** button and accept.
3. Open **The Common Room** from your Start menu or apps list.

If nothing pops up, click the install icon at the right end of the address bar.

### Mac
- **Chrome or Edge:** follow the steps above.
- **Safari** (macOS Sonoma or newer): open [the app](https://the-common-room.github.io/common-room/), then choose **File → Add to Dock…** and click **Add**.

### Android
1. Open [the app](https://the-common-room.github.io/common-room/) in **Chrome**.
2. Tap **📲 Install app**, or **⋮ → Install app**.

### iPhone or iPad
1. Open [the app](https://the-common-room.github.io/common-room/) in **Safari**.
2. Tap **Share**, then **Add to Home Screen**, then **Add**.

### No install: download one file
1. On the [download page](https://the-common-room.github.io/common-room/download.html), click **Download the file**.
2. Double-click `The-Common-Room.html` to open it.

Always open it with the same browser, because that's where your notes are saved. This version doesn't update itself.

## Your first time

1. Enter your email and name, and choose a password.
2. Tap **Create account**.

Your profile stays on that device, and your notes are encrypted with your password.

> ⚠️ **There is no password reset yet.** If you forget your password, your notes on that device can't be opened. Keep it somewhere safe and save a backup.

## Move or back up your work

Each device keeps its own copy, so use a backup file to move your work:

1. On your first device, go to **Settings → Backup & sync → Save backup**.
2. Send the file to your new device.
3. On the new device, choose **📦 Restore a backup** on the sign-in screen.

The app also keeps daily snapshots for the last 7 days, under **Settings → Backup & sync**.

## Common problems

| Problem | Try this |
|---|---|
| There's no install button | Use Chrome or Edge. Firefox on a computer can't install web apps. |
| It says it's already installed | Look for **The Common Room** in your apps list. |
| Your notes aren't there | Open the app in the same browser and profile you used before. |
| You're seeing an old version | Connect to the internet, close the app fully and open it again. |

## Run the code yourself

You need [Git](https://git-scm.com) and [Python 3](https://www.python.org). There's nothing else to install.

Download the code:
```bash
git clone https://github.com/the-common-room/common-room.git
```
```bash
cd common-room
```
Start it on your computer:
```bash
python3 -m http.server 8000
```
Then open **http://localhost:8000** in your browser. On Windows, type `python` instead of `python3` if that doesn't work.

### Change the app
Don't edit `index.html` directly, because the build replaces it. Change the scripts in [`build/`](build/) and rebuild:
```bash
python3 build/build.py
```
```bash
python3 build/build_android.py
```
[`build/README.md`](build/README.md) explains how the build works. To put your own copy online, see [ANDROID_SETUP.md](ANDROID_SETUP.md).

| File | What it is |
|---|---|
| `index.html` | The app itself, made by the build |
| `The-Common-Room.html` | The same app as one downloadable file |
| `download.html` | The laptop download page |
| `sw.js` and `manifest.webmanifest` | Make it installable and work offline |
| `build/` | The source scripts and fonts |
