# RunPod GPU 6-Category Vehicle Counter — CI/CD + Yellow/Black/White Next.js UI

Production GPU traffic survey platform engineered to run on **RunPod GPU Pods** via **GitHub Actions CI/CD** with:

- **Signature Yellow, Black & White Next.js 15 Frontend (`frontend/`)** — High-contrast `#FFD600` Yellow, `#070707` Black, and `#FFFFFF` White UI (with OLED Black and Crisp White/Black/Yellow contrast modes).
- **Add Video URLs Directly in the Frontend (No Video Secret Required)** — Only `RUNPOD_API_KEY` and `MODEL_LINK` are stored in GitHub Secrets. Paste Google Drive file/folder links or direct video URLs anytime in the Next.js UI.
- **Per-Video Direction Mode (`Inbound Only`, `Outbound Only`, or `Both`)** — Selectable per video when adding URLs, directly on each camera card, or inside the Yellow Line Editor.
- **Automatic Yellow Counting Line Boundary + Drag-and-Drop Manual Positioning** — Every added video URL automatically analyzes road vehicle motion tracks to place the **Yellow Counting Line Boundary** across traffic flow, and lets you drag yellow anchor handles or redraw multi-point boundaries manually.
- **Trip-Based Inbound / Outbound Counting (`backend/counting.py`)** — Follows each vehicle through the whole junction, re-joins paths broken by other vehicles or trees, ignores parked vehicles, and counts every vehicle that really drove through. Its O-D gates (or the yellow line) only decide the direction, so a vehicle that passes beside the end of a gate, or disappears just before it, is still counted.
- **Junction Turning Movements by Two Lines (J1, J2, J5, J12)** — Each camera view counts only the movements that the survey PDF marks in its picture (`JUNCTION_SURVEYS` in `backend/survey_presets.py`). Every movement has two lines of one colour, and a vehicle is counted for it when that same vehicle drives over line 1 and then over line 2. **Movement lines** on a camera card opens the editor for them.
- **Fast by Default** — Uses every 2nd frame (`FRAME_STRIDE=2`) at 960 px (`WORK_WIDTH=960`), detects in batches of 32 and runs at `Max` speed. Set `SMOOTH_LIVE=true` to start videos at `1×` playback instead. Counting runs 15 s of video behind detection, so live counts and picture appear a moment after a video starts.
- **Zero-Delay Smooth Video Playback & Full Transport Controls** — Live binary WebSocket frame+count packets (`0ms` desync between video frame and count) and full HTTP `206 Partial Content` Range MP4 streaming with **Play, Pause, Stop, Seek, and Speed Up (`0.5×` to `4×` / `Max`)**.
- **Persistent History Archive, Final Count Summary & Moment-by-Moment Replay** — Completed runs are archived to History with full annotated MP4 video, **Video Final Count Summary**, **Delete** support, and a **60fps Synchronized Replay Studio** that shows exact live counts at the exact playback millisecond alongside the final summary.
- **Full Real-Time Process Logs in CI/CD** — Streams 100% of Pod logs, GPU stats, interval tables, and summaries live into GitHub Actions, uploads all CSVs/summaries as GitHub Artifacts, and automatically cleans up the RunPod GPU Pod.

---

## 1. GitHub Repository Secrets (`Settings → Secrets and variables → Actions`)

### Required Secrets (Only 2!)

| Secret Name | Example / Format | Description |
| :--- | :--- | :--- |
| `RUNPOD_API_KEY` | `rpa_XXXXXXXXXXXXXXXXXXXX` | Your RunPod API key (RunPod Console → Settings → API Keys). |
| `MODEL_LINK` | `https://drive.google.com/file/d/.../view?usp=sharing` | Google Drive file/folder link or direct HTTPS URL to your trained 6-class `.pt` model. |

*(Video URLs are added directly inside the Next.js Frontend UI — not needed in GitHub Secrets!)*

### Optional Secrets

| Secret Name | Default if Omitted | Description |
| :--- | :--- | :--- |
| `MODEL_FILE` | `best_yolo26n_camera.pt` | Specific `.pt` filename when `MODEL_LINK` is a Google Drive folder. |
| `HF_TOKEN` | *(empty)* | Hugging Face token for faster `openai/clip-vit-base-patch16` van check model loading. |
| `GDRIVE_COOKIES_B64` | *(empty)* | Base64-encoded `cookies.txt` for private/rate-limited Google Drive downloads. |
| `DASHBOARD_PIN` | *(empty = open)* | Optional PIN/token protecting UI mutations (Add Video, Line Edit, Delete History, Controls). |
| `RUNPOD_GPU_TYPES` | `NVIDIA L4,NVIDIA GeForce RTX 4090,NVIDIA RTX A5000,...` | Comma-separated preferred RunPod GPU types tried in order of availability. |
| `RUNPOD_POD_ID` | *(empty = auto-create Pod)* | Optional existing RunPod Pod ID if you want to reuse a persistent Pod. |

---

## 2. Running via GitHub Actions CI/CD

1. Push this repository to GitHub (`main` branch).
2. Go to **Actions → RunPod GPU Vehicle Counter & Live Next.js UI → Run workflow**.
3. Open the running job log — at the top you will see your live **Next.js Frontend URL**:
   - `https://<pod_id>-3000.proxy.runpod.net`
4. Open the Next.js UI:
   - **Add Video URL(s)**: Paste one or more Google Drive / MP4 video links and choose **Both Directions**, **Inbound Only**, or **Outbound Only**.
   - **Verify / Adjust Yellow Line**: Inspect the auto-detected yellow boundary line or click **Yellow Line** to drag handles / redraw manually.
   - **Watch Zero-Delay Live Counting**: Use **Play**, **Pause**, **Stop**, and **Speed (`1×`, `2×`, `4×`, `MAX`)** with `0ms` frame-synced counts.
   - **History & Replay**: Switch to **History & Replay** to inspect each video's **Final Count Summary**, delete old runs, or click **Play & Watch Moment Count** to scrub/speed-play (`0.5×`–`4×`) and watch counts update instantaneously at every crossing moment.
5. Click **Finish CI** in the top bar when finished — CI/CD exports all History CSVs, summaries, and logs to **GitHub Actions Artifacts** and terminates/stops the RunPod Pod.

### One branch for each GPU

| Branch | Pod | Places | Workflow |
| :--- | :--- | :--- | :--- |
| `junctions-corridors` | `remaining_brown_slug` | Corridors S4 and S5, junctions J2 and J5, cordon points C5, C9 and C3 (Tuesday) | `runpod-s4-s5-pod.yml` |
| `cordon` | `other_gold_trout` | Cordon points C3 (Saturday), C6 and C7, junctions J1 and J12 | `runpod-cordon-pod.yml`, on that branch |
| `main` | none | The code that both share | |

- A push to one of the two branches restarts its own Pod with the new code, then loads and starts its videos. The other Pod is
  not touched. Put `[skip ci]` in the commit message to push without a deploy, for example while the Pod is counting.
- A change that both GPUs need goes to `main` first. Then merge `main` into each of the two branches.

### Cordon points

The cordon points C3 of Saturday, C6 and C7 run on a Pod of their own, `other_gold_trout`, together with the junctions J1 and J12. A push to the branch `cordon` deploys to it
(`.github/workflows/runpod-cordon-pod.yml`); a push to any other branch does not. The Pod is found by its name, and the deploy stops when
no Pod has that name: no Pod is created, and no other Pod is changed.

| Point | Date | Cameras | Counted |
| :--- | :--- | :--- | :--- |
| C3 Bastian Mawatha / Olcott Mawatha | Saturday 2026-12-19 | C16 Lens 1 | Inbound traffic (M2 + M3 + M7), by one line across Bastian Mawatha |
| C3 Bastian Mawatha / Olcott Mawatha | Tuesday 2026-12-15 | C12 Lens 2 (view 4) | The same, by one line across Bastian Mawatha |
| C5 Old Moor Street / Dam Street | Thursday 2026-12-17 | C1 Lens 1 (view 3) | Inbound (M9 + M10) and outbound (M2 + M4 + M12, and M7), by one line on each side of Dam Street east |
| C5 Old Moor Street / Dam Street | Thursday 2026-12-17 | C1 Lens 2 (view 4) | Inbound out of Saunders Place north (M4 + M5), by one line |
| C6 New Moor Street / Saunders Place | Thursday 2026-12-17 | C21 Lens 2 | Outbound traffic (M1 + M3 + M6), by one line across New Moor Street east |
| C7 Central Road / Saunders Place | Thursday 2026-12-17 | C18 Lens 2 | Inbound traffic (M1 + M2), by one line across Central Road east |
| C9 / S6 Sir Ratnajothi Saravanamuttu Mawatha | Thursday 2026-12-17 | C36 Lens 2 | Outbound traffic (M1 + M3), by one line across Sir Ratnajothi Mawatha east. The same number is the corridor count S6 |

C5, C9 and C3 of Tuesday are on `remaining_brown_slug`. Only the lines that the survey documents draw are counted. For C5 this means:

- The inbound total is without M6 and M8, the traffic out of Old Moor Street: no line is drawn for it.
- View 4 counts one direction only, as inbound. It is a tab of its own and is not added to the inbound total of view 3: the workbook
  does not have M4 and M5 in that total, and M4 drives over the outbound line of view 3 as well.

- The sheets, for example `C3_Cordon_Weekday.csv` and `C3_Cordon_Weekend.csv`, have the tabs of the THRIVE "Cordon" workbook, one below the
  other. The date of a video decides which of them it goes to.
- The lines give the inbound and the outbound total. The tabs of the single movements stay empty.
