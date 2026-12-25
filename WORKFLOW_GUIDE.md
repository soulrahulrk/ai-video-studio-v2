# CA Hinglish Reels Production Workflow (`insta-v7`)

Saved on 2026-12-14 after completing and verifying [`insta_remake_v7.mp4`](file:///c:/Users/rahul/Videos/gta/insta_remake_v7.mp4) (`33.50s`, `1080×1920`, `30 fps`, `36.3 MB`).
A global reusable Agent Skill matching this playbook has also been saved at:
`C:\Users\rahul\.agents\skills\ca-hinglish-reels-studio\SKILL.md`

---

## 1. What We Built in `insta-v7`

* **Reframed Story (< 40s):** Shifted from a 66.5s SaaS explainer to a punchy 33.50s problem-switch hook (*"₹85,000/month salary — skilled CA or bill chaser?"*), paired with a 0.50s silence beat drop (`12.05s–12.55s`) into the one-link Zoho + WhatsApp solution.
* **Fresh Nano Banana 9:16 Assets:**
  * `v7_hook_burn.jpg` (dusk desk + chai + ₹85K note + top 45% negative space)
  * `v7_one_link_hand.jpg` (client hand + `"UPLOAD READY"` phone)
  * `v7_calm_ca_desk.jpg` (golden-hour calm desk finale)
  * Resized cleanly to `1080×1920` with `sharp` (`mozjpeg` q90).
* **Compressed 3D Showcase:** Shrunk `iphone.glb` (`1.06 MB → 266 KB`) and `macbook.glb` (`2.49 MB → 478 KB`) via `npx gltf-transform draco` (preserving `front-glass`, `rear-window`, `display` mesh names) + local `assets/vendor/draco/` decoding.
* **Naturalized `Divya F5` Voiceover (`gen_v7_vo.py`):** Simplified Hindi/Hinglish wording across 5 clips (`28.95s` speech), synthesized on RTX 3050 in one `5m 29s` pass (`float16`, `temperature=0.78`, no `top_p`), mastered with the F5 EQ/de-esser/loudnorm (`-14.0 LUFS`) chain, and mixed under dual-act `ffmpeg sidechaincompress` BGM (`bgm_v7_ducked.wav`).
* **De-Congested Layouts & Fast Capture:** Removed CSS `backdrop-filter: blur`, enforced 3–7 words per card and `>= 28px` text floor, aligned captions cleanly (`top: 1225px`), and rendered at `30 fps` (`1,005` frames) in **`5m 59.4s`** (`0.2s` `h264_nvenc` encode).

---

## 2. Exact Commands to Reproduce / Iterate

```powershell
# 1. Generate 5 clean Divya F5 voice clips (~5.5 min on RTX 3050)
& "c:\Users\rahul\.venvs\indic_parler\Scripts\python.exe" "c:\Users\rahul\Videos\gta\insta-v7\scripts\gen_v7_vo.py"

# 2. Check safe-zone, contrast, craft, runtime & audio
Set-Location "c:\Users\rahul\Videos\gta\insta-v7"
hyperframes check --safe-zone reels --json

# 3. Inspect visual beats & transition seams before full render
hyperframes snapshot --review --out "review.jpg"

# 4. Fast 30 fps GPU render (~6 min total, 0.2s NVENC encode)
hyperframes render --fps 30 --browser-gpu --gpu --page-motion-blur off --workers 4 --output "c:\Users\rahul\Videos\gta\insta_remake_v7.mp4"

# 5. Verify final MP4 streams & loudness
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,width,height,r_frame_rate,sample_rate,channels -of default=nw=1 "c:\Users\rahul\Videos\gta\insta_remake_v7.mp4"
ffmpeg -i "c:\Users\rahul\Videos\gta\insta_remake_v7.mp4" -af ebur128 -f null -
```
