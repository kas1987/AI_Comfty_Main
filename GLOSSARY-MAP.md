# Glossary Map

## Contexts

- [ComfyUI runtime profiles](docs/comfyui/GLOSSARY.md): named Art, Audio, or Studio configurations for one ComfyUI checkout, including saved graphs, queue execution, Studio phases, and pack allowlists.
- [Checkpoint calibration](docs/retired/2026-12-01_lab-split.md) (moved to `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\GLOSSARY.md`): measurements of generated stills for one checkpoint, kept apart from persona records and from published body statistics
- [Krea 2 boards](docs/retired/2026-12-01_lab-split.md) (moved to `D:\.102_Chromatic_Tele\.75_Manual_Analysis\cookbooks\checkpoints\krea2_turbo\GLOSSARY.md`): photoreal stills of one character in one place, read in narrative order

## Relationships

- **Checkpoint calibration → Persona gallery**: no shared still and no shared audit. A calibration still is not an `image_file`, a calibration audit is not an `image_observation`, and a persona slug is not a checkpoint cohort.
- **Krea 2 boards → Checkpoint calibration**: a shot is not a calibration still, and a board character is not a checkpoint cohort. Drop, texture, and a calibration audit do not decide whether a shot landed. Conduct is not a character profile.
- **Checkpoint calibration → Published anthropometry**: a medical prior enters only as a transcribed study measure. Scorer names are not study names.
- **Checkpoint calibration → Character profile**: the character profile prose may repeat the cup letter and body type in `CHARACTER_PROFILE.json`. The projection only locates that file.
