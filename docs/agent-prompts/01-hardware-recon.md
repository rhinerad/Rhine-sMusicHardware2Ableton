# Hardware Recon: agent prompt

Run this in an agent on **the computer where your Digitakt II, RC-505, RC-600 and Ableton live**,
such as Claude Code (desktop app or CLI) opened in a local folder. A cloud agent can't see USB devices.

Copy everything below the line into the agent.

---

You are doing a **read-only reconnaissance** job on my computer for a project called
**Hardware2Ableton**. The project will be a program that pulls named projects off my music hardware
(Elektron **Digitakt II**, Boss **RC-505** and Boss **RC-600**), copies the audio, and builds an
Ableton Live Set with one track per sample. Each track is named after the device it came from.

Another engineer is writing that program somewhere else and **can't see my machine or my devices**.
Your job is to collect the facts they need and write them up in a report. Don't build the program.

## Ground rules (important)

1. **Never write to, rename, delete, format or "repair" anything on the hardware.** Only read and copy.
   - On Windows, if it offers to "Scan and fix" a drive, choose **No**.
   - On macOS, don't browse the device in Finder (it writes `.DS_Store` files onto it). Use the terminal,
     and run `diskutil eject` when you're done.
   - Don't send any SysEx or MIDI messages to the Digitakt except read or list commands
     (no uploads, deletes, or factory resets).
2. **Don't install software without asking me first.** Say what it is, why you need it, and where it
   comes from, then wait for my yes.
3. I'll have to do anything physical, like plugging in cables, pressing buttons, switching USB modes or
   saving a file in Ableton. Tell me exactly what to do, one step at a time, and wait for me to confirm.
4. Put everything you collect in one output folder: `hw2live_recon/` in the current working directory.
   **Don't copy full audio libraries.** Small metadata files are fine. Audio is described by its
   headers only (see Step 2).
5. If something fails or doesn't apply, write down what you tried and what happened, then move on.
   An honest "couldn't do X because Y" is more useful than a guess.

## Step 1: The computer

Record:
- OS name, version and CPU architecture.
- **Ableton Live:** every installed version and edition (Intro/Standard/Suite) with its install path.
  Common locations are `C:\ProgramData\Ableton\` and `C:\Program Files\Ableton\` on Windows, and
  `/Applications/Ableton Live*.app` on Mac. Also record:
  - Whether Max for Live is available (it's included with Suite).
  - The User Library location, and anything inside its `Remote Scripts` folder (for example AbletonOSC).
  - The default Live Set template, if there is one (`Template.als` or the `Templates` folder in the User Library).
- **Elektron software:** whether **Overbridge** and **Elektron Transfer** are installed, and their versions.
  Look for Overbridge plugin files whose names contain "Digitakt" in the VST3 / AU folders and list their paths.
- **Elektroid** (an open-source Elektron transfer tool): is `elektroid` or `elektroid-cli` installed? Version?
- **Python:** is it installed (`python --version` / `python3 --version`) and where?
- Is `git` installed?

## Step 2: Boss RC-505 and RC-600 (do each device separately)

For each looper:

1. Ask me which model it is: **RC-505 original or RC-505 MKII**, and RC-600. Ask me to read the
   firmware version off the device if I can find it.
2. Ask me for **ground truth** on **2 memories** I've actually used. Get me to read these off the device:
   memory number, memory name as displayed, tempo (BPM), and which tracks have audio in them.
   You'll use these to check that the files match.
3. Ask me to connect it over USB and switch it to **USB storage mode** (it's in the device's menu; tell me
   to check the manual if I can't find it). Wait until a new drive appears, then record its
   **volume label, mount point/drive letter and total/used size**.
4. Save a **full recursive listing** of the drive to `hw2live_recon/<device>/tree.txt`. Include every
   folder and file with its size and modified date. Use a terminal command, not a file browser.
5. Copy the whole **settings/data folder** (on these units it's usually something like `ROLAND/DATA/`,
   with files like `MEMORY1.RC0`, `MEMORY2.RC0` and `SYSTEM*.RC0`; copy whatever the real equivalent is)
   to `hw2live_recon/<device>/DATA/`. These files are small. Also copy any other small non-audio files
   you find (under 2 MB each).
6. **WAV headers:** write a small dependency-free Python script (keep it at
   `hw2live_recon/tools/wav_headers.py`) that walks the drive and reads each `.wav` file's RIFF header
   with `struct`. **Don't** use the `wave` module, because it can't read 32-bit float files. Handle
   `WAVE_FORMAT_PCM` (1), `WAVE_FORMAT_IEEE_FLOAT` (3) and `WAVE_FORMAT_EXTENSIBLE` (0xFFFE).
   Write `hw2live_recon/<device>/wav_headers.csv` with these columns:
   `relative_path, file_size_bytes, format_tag, channels, sample_rate, bits_per_sample, frames, duration_sec, other_chunk_ids`.
   (`other_chunk_ids` lists any chunks besides `fmt `/`data`, such as `LIST`, `smpl` or `acid`. Those can hold loop or tempo info.)
7. **Check against the ground truth:** open the data file(s) as text and find where my 2 memories' names
   and tempos are stored. The names may be stored as character codes, one per tag, not as plain text,
   so work out the encoding. Quote the relevant raw lines in the report and explain how you decoded them.
   Do the WAV folders for those memories line up with the tracks I said have audio? Do the WAV durations
   fit the tempo? A loop should be close to a whole number of bars, where 1 bar = 4 × 60 / BPM seconds.
8. Eject the drive properly, then tell me it's safe to switch the device out of storage mode.

## Step 3: Elektron Digitakt II

1. Ask me for ground truth:
   - The OS / firmware version (shown in the device's settings or system info).
   - The current **USB config** setting (in the device's system settings, e.g. Overbridge vs USB MIDI vs audio mode).
   - One project's name, its BPM, and for **one pattern** in it: which tracks are used and roughly
     which sample is on each.
2. Ask me to connect it over USB. Record how the OS sees it:
   - Windows: `Get-PnpDevice -PresentOnly | Where-Object FriendlyName -match 'Elektron|Digitakt'`
   - macOS: `system_profiler SPUSBDataType` and the MIDI devices list.
   - Does it appear as a **MIDI device** (list the port names)? As an **audio device**? As a drive? (It probably doesn't.)
3. **If `elektroid-cli` is available** (or I approve installing it), use only *list/read* commands. Run its
   help first so you use the right syntax for the installed version. Then:
   - Detect the device and record what it reports.
   - List the file systems it supports for this device (samples, projects, etc.).
   - Save a recursive listing of the sample storage to `hw2live_recon/digitakt2/samples_tree.txt`.
   - List projects if supported → `projects_tree.txt`.
   - Download **one** small sample and **one** project (the ground-truth project) if downloads are
     supported. Note the file extensions, sizes and the first 64 bytes as hex. Put them in
     `hw2live_recon/digitakt2/downloads/`.
   - If Elektroid doesn't support the Digitakt II, or a command fails, record the exact error.
4. **If Elektron Transfer is installed**, ask me to try exporting or backing up the ground-truth project
   and one sample with it. Record what files come out (extension, size, first 64 bytes as hex) and copy
   them into `hw2live_recon/digitakt2/transfer_export/`.
5. **Overbridge:** with Ableton open, ask me to add the Digitakt II Overbridge plugin to a track and tell
   you whether it connects. Ask how many separate audio outputs it offers (individual tracks? a main mix?)
   and how they're named. Record what I report.
6. **MIDI control:** check whether the Digitakt's MIDI port is visible to Python. If `mido` isn't
   installed, just list ports with OS tools; don't install anything without asking. Don't send any messages.

## Step 4: Ableton template probe

1. Ask me to open Ableton and create a new, empty Live Set. Then, step by step:
   - Set the tempo to **123 BPM** (an unusual number, so it's easy to find in the file).
   - Create **2 audio tracks** named **`PROBE-SESSION`** and **`PROBE-ARRANGE`**, and give them **two different colors**.
   - In **Session view**, drag any short WAV into the first slot of `PROBE-SESSION` and turn **Loop** on for that clip.
   - In **Arrangement view**, drag a WAV onto `PROBE-ARRANGE` at bar 5.
   - Put both tracks in a **Group** named **`PROBE-GROUP`**.
   - **Save** the set as `template_probe.als` (choose "Collect All and Save" if it asks).
2. Copy `template_probe.als` to `hw2live_recon/ableton/`. It's a gzip-compressed XML file. Decompress
   a copy to `template_probe.xml`. Then find and quote in the report the XML sections for:
   - The tempo (search for 123).
   - The track names and colors.
   - The group track.
   - The Session clip slot clip and its loop settings.
   - The Arrangement clip and its start position.
   - How the WAV file path is stored (absolute/relative path elements).
   - The Live version string at the top of the file (`Creator` / `MajorVersion` / `MinorVersion` attributes).

## Step 5: My preferences (ask me and write down the answers)

1. When the program builds the Live Set, should the samples go in **Session view** (clip grid),
   **Arrangement view** (timeline), or **both**?
2. For the Digitakt II, do I want **(a)** the raw samples the project uses, **(b)** a recording of each
   track playing the pattern/song (via Overbridge), or **(c)** both?
3. How do I want to pick projects? For example by typing names on the command line, picking from a list,
   or a simple window.
4. Preferred track naming and colors per device. Suggest: `DT2 · <track/sample>`, `RC-505 · T<n>`,
   `RC-600 · T<n>`, with a different color for each device.
5. Where should built Live Sets and copied samples be saved?

## Deliverable

1. Write `hw2live_recon/REPORT.md` with these sections: **Summary**, **Computer**, **RC-505**, **RC-600**,
   **Digitakt II**, **Ableton template probe**, **Preferences**, **Problems & unknowns**. Make it
   self-contained: put the key facts in the report itself and quote the important raw snippets
   (data file excerpts, XML excerpts, hex headers), not just "see file X". Keep the long raw listings in
   their own files and summarize them in the report.
2. Zip the whole folder as `hw2live_recon.zip`. It shouldn't contain full audio, apart from the single
   Digitakt sample download and any Transfer export.
3. If this folder is a clone of the GitHub repo `rhinerad/Rhine-sMusicHardware2Ableton`, ask me before
   committing. If I say yes, commit `hw2live_recon/` under `recon/` on branch `claude/adoring-keller-hpruut`
   and push. Don't commit the WAV or project downloads unless I say so.
4. End your final message with the full contents of `REPORT.md` so I can copy and paste it.
