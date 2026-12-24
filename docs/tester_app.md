# Walk2World Single-Screen Tester App

`tools/tester_app.py` lets you and your friends test Walk2World from **one browser screen**:
upload a room video -> automatic background run -> interactive 3D preview (`realistic`,
`stylized`, `greybox`), keyframes/overlays, error logs, downloadable ZIP, and saved bug notes.

It keeps `scene_manifest.json` and the core `src/` pipeline unchanged.

## Option A — Free 24/7 Permanent Link (Hugging Face Spaces + ZeroGPU)

No credit card required (requires a verified HF account older than 30 days).

1. Create a new **Gradio** Space on Hugging Face and select **ZeroGPU** hardware (if offered on your account).
2. Add the Space files from this repo and set the Space `README.md` YAML header to:
   ```yaml
   ---
   title: Walk2World Tester
   sdk: gradio
   app_file: tools/tester_app.py
   suggested_hardware: zero-a10g
   ---
   ```
3. Copy `requirements-tester.txt` to `requirements.txt` at the Space root (ZeroGPU keeps PyTorch managed by the Space runtime).
4. In **Space Settings -> Variables and secrets**:
   - **Secret:** `HF_TOKEN` (account that has accepted `facebook/VGGT-1B-Commercial` license)
   - **Variable:** `W2W_ALLOW_DOWNLOADS=1`
   - **Variable:** `W2W_FRAME_PRESET=light` (8 views keeps each run inside the free daily quota)
   - **Variable (recommended):** `W2W_TESTER_PASSCODE=<your-shared-pin>`
   - **Variable (optional):** `W2W_KEEP_RUNS=5`
5. Share the permanent Space URL. Free HF visitors get more daily ZeroGPU quota when logged into a free HF account than logged out.

## Option B — Free Live Group Session (Colab / Kaggle Backup)

Open `notebooks/Walk2World_Tester.ipynb` in Google Colab (T4 GPU) and run all 3 cells.
Share the printed `gradio.live` link with friends. Your Drive `weights/` folder is mounted
**read-only** so startup stays fast, while uploaded test videos stay in temporary `/content/`
storage and are pruned automatically (`W2W_KEEP_RUNS`).

## Option C — Local CPU Check (No GPU Required)

To inspect saved rooms or check video quality/blur/keyframes without any GPU:

```powershell
python -m pip install gradio
python -m tools.tester_app
```

Open `http://127.0.0.1:7860`.

## Future Paid / Launch Upgrade (Modal)

Because `tools/tester_app.py` calls the real `src/` modules cleanly, upgrading to a paid
auto-scaling backend (e.g., Modal T4/L4 with a persistent weight volume) later only replaces
the launcher/host — no rewrite of the UI, manifest contract, or room pipeline.

## Safety & Privacy Reminders

- Never commit `HF_TOKEN`, passcodes, or friends' videos to GitHub.
- Set `W2W_TESTER_PASSCODE` before sharing any public link.
- Keep `W2W_ALLOW_DOWNLOADS=0` (default) locally so nothing downloads weights unexpectedly.
- Remind friends not to upload sensitive personal videos to shared test links; raw uploaded copies
  are deleted immediately after each run finishes and old run folders are pruned automatically.
