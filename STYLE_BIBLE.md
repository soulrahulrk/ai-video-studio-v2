# Style Bible: Chhota Bheem 2D Cartoon Style

Derived from frame-by-frame inspection of `refs/ref1.mp4` (`MNGAiJtanyI`) and `refs/ref2.mp4` (`_mkJ1M5Q9kc`) using `rea-video` and FFmpeg contact sheets (`refs/sheets/ref1_sheet.jpg`, `refs/sheets/ref2_sheet.jpg`).

## 1. Visual Medium & Linework
- **Medium:** Classic Indian 2D Flash/cel vector animation.
- **Outlines:** Crisp, uniform dark-brown/ink-black outlines (`#23140D`, 3–4 px equivalent at 1080p) on all characters and interactive props; softer background outlines (`#3D4E3A` / `#5B4229`) on painted scenery.
- **Shading:** Flat vibrant cel fills with at most **one** crisp cel-shadow band (no painterly gradients on characters, no neon glow or dark-void minimalism).

## 2. Colour Palette (Measured from Reference Sheets)
- **Dholakpur Sky:** Bright cheerful cyan-turquoise (`#7CD4E6` → `#B6EAF4`) for village scenes; misty slate-teal (`#2E4352`) for forest/bridge tension.
- **Village Ground:** Warm sandy ochre dirt (`#D6C6A4`) with dusty footprints and warm wooden stalls (`#754822`).
- **Foliage & Hills:** Lush rounded green trees (`#44A047` / `#2E7D32`) and distant blue-green hills (`#5A8B84`).
- **Signature Accent (Saffron / Laddoo Gold):**
  - Bheem's Dhoti: `#FF7A00` (deep fold `#D45500`)
  - Laddoo Mounds: `#FFA726` / `#FF8F00` with tiny sesame/boondi dots (`#FFE082`)
  - Festival Bunting: `#E53935`, `#00ACC1`, `#FDD835`
- **Character Palette:**
  - Bheem: Warm tan skin (`#E8B088`), dark chestnut hair (`#3E1F0D`), red forehead tilak (`#D32F2F`), gold pendant & cuffs (`#FFD54F`), saffron dhoti (`#FF7A00`).
  - Chutki: Fair-warm skin (`#F3C4A4`), twin dark braids (`#3B1E10`), lilac/purple sleeveless frock (`#9C6ADE`), red bindi.
  - Kalia: Larger burly silhouette, medium-brown skin (`#C88E65`), shaved head with top tuft, dark olive-green dhoti/shorts (`#4B644A`) with gold belt trim.

## 3. Character Proportions & Acting
- **Proportions:** Toy-like expressive proportions (~1:2.6 head-to-body ratio for kids; ~1:3.2 bulky pear-shape for Kalia). Large expressive oval eyes with prominent highlights and thick expressive eyebrows.
- **Animation Grammar:**
  - Anticipation squash before every jump, sprint, or punch (damping spring ~0.48 on position/scale, never on opacity).
  - Comic dust puffs and radial impact bursts (`BAM!`, `WHOOSH!`, speed lines) on sudden accelerations and hits.
  - 2D sprite swaps / pose layers (neutral, shocked, running, powering-up, punching, cheering) combined with squash-and-stretch + parallax background panning.

## 4. Shot Rhythm & Camera Grammar
- **Measured Pacing (`ref1.mp4`):** 15 shots over 45.04 s → **2.5–3.8 s average shot length**, dipping to **1.0–1.5 s** during reaction cuts and **4–6 s** during climax action.
- **Cuts:** **Hard cuts** between distinct camera framings (wide establishing → medium 2-shot → reaction close-up → lateral tracking chase → hero low-angle punch → group victory wide). Zero mushy cross-dissolves.
- **Camera Moves (`shot-director`):** Lateral truck/tracking during chases, whip-pan/crash-push on sudden reveals, slow push-in on the laddoo power-up, controlled screen shake (8–12 px damped) on the climax boulder smash.

## 5. Audio Grammar
- **Voice:** Energetic, kid-friendly narration + distinct character dialogue lines (`edge-tts` with distinct voice pitch/rate per character + crisp narrator).
- **Music Bed:** Upbeat playful rhythm (~104–112 BPM, matching `ref1.mp4`'s measured `103.4 BPM`), dipping quietly under dialogue (`~0.16`) and pausing briefly (**0.4 s silence hold**) right before Bheem catches and eats the power-up laddoo.
- **Foley / SFX:** Cartoony footsteps/scurry, gasp/boing, whoosh on leaps and boulder throw, crunchy bite on laddoo, punch impact + explosion thud, crowd cheer at the end.
