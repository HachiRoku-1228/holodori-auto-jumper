# USER_REQUIREMENTS.md

- **Language:** Communicate with user in Traditional Chinese (繁體中文); keep code identifiers/terms in English.
- **Token/Log Discipline:** Never dump raw `diagnostics.json` or multi-thousand-line traces; use lightweight summary scripts; single-variable hypotheses per iteration.
- **Character Focus (Confirmed by User):**
  - Primary 999-cap candidate: **Otonose Kanade (音乃瀨奏 / 小雞)** — clean silhouette, top baseline (288).
  - Anti-occlusion / dark-hair control: **Roboco-san (蘿蔔子)** — validates dark-appearance & GOD-tier VFX robustness.
  - Deprioritized for live runs: **Usada Pekora (兔田佩克拉)** — tall rabbit ears near yellow player marker (`06_auto_pekora139_two round.mp4`: R1=152, R2=139); keep as offline stress reference only.
- **Execution Safety:**
  - Never send synthetic/real keyboard or mouse inputs to a live game window during autonomous work; pause and provide a Phase B checklist when live testing is required.
  - Preserve `Holodori-auto-reference/` read-only; no memory/DLL/packet/anti-cheat tampering.
