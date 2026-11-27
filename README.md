# Copilot Skills

Personal GitHub Copilot CLI skills maintained for Windows.

## Install or sync

Clone this repository, then copy the skill folder into your personal Copilot skills directory:

```powershell
git clone https://github.com/SSSxCCC/copilot-skills.git
$destination = Join-Path $HOME ".copilot\skills\subtitle-translator"
New-Item -ItemType Directory -Force (Split-Path $destination) | Out-Null
Copy-Item ".\copilot-skills\skills\subtitle-translator" $destination -Recurse -Force
```

To update on another device, pull the repository and repeat the copy command. Install the dependencies and local model by following the skill's `SKILL.md`.

## Included skills

- [`subtitle-translator`](skills/subtitle-translator/SKILL.md) — subtitle OCR, local translation, bilingual output, and QA.

The local Python environments, downloaded model weights, media, and subtitle files are intentionally excluded.
