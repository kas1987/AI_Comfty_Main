# Camera framing and angle

Camera language can steer composition, but ordinary prompt phrases do not operate a literal camera rig. A tag can be weak, ambiguous, overlearned, or conflict with another phrase. Separate the dimensions and test them on the chosen checkpoint.

| Dimension | What it changes | Example vocabulary |
|---|---|---|
| Framing / distance | How much of the subject is included | close-up, portrait, upper body, waist-up, cowboy shot, full body, wide shot |
| View angle | Camera position relative to subject | eye-level, from above, high angle, from below, low angle, overhead |
| Subject view | Which side is visible | front, three-quarter, profile, from behind, looking back |
| Lens / perspective | Apparent spatial distortion or field of view | wide-angle, 35 mm, 50 mm, 85 mm, fisheye |

A close crop is not an angle; profile is not low angle; a wide lens is not a wide shot.

## Reduce conflicts

Pick one framing and one primary angle first. Remove incompatible cues: `close-up` competes with `full body`; `from above` with `from below`; `from behind` with `looking at viewer` may need an explicit looking-back pose. Action and pose can imply a camera distance or view that overrides the camera phrase.

Use lens vocabulary as a secondary cue. Strong terms such as fisheye or worm's-eye view can distort anatomy or faces, so test them separately.

## Test instead of trusting a keyword list

Hold subject, pose, seed, sampler, and dimensions steady. Compare framing first, then angle, then lens. Score `framing_ok`, `angle_ok`, subject/pose readability, and anatomy separately. Record weak and conflicting cases too. A long online vocabulary list is not evidence that every phrase works in your checkpoint.

The supplied guides provide candidate vocabulary and examples tied to particular models/interfaces. The Medium page was blocked to direct retrieval during this review; no specific result is attributed to it here.

## Local evidence

The local SDXL/Pony research note treats angle × framing × lens as separate axes and warns pose/action can win conflicts. The body cookbook marks camera claims provisional and points to its calibration board. Read those as local experiments, not universal behavior.

## Sources

- [Weird Wonderful AI: SDXL camera framing and angle](https://weirdwonderfulai.art/resources/sdxl-guide-to-camera-framing-and-angle/)
- [AnimeGenius: Ultimate camera-angle prompts guide](https://animegenius.live3d.io/tutorial/the-ultimate-stable-diffusion-camera-angle-prompts-guide)
- [Medium: camera distance and angles using prompts](https://medium.com/stablediffusion/stable-diffusion-enables-the-control-of-camera-distance-and-angles-using-prompts-53ca4d1c9981) — retained for follow-up; retrieval was blocked.
- Local [SDXL/Pony camera research](../../agents/research/2026-10-03-camera-angles-sdxl-pony.md), [body camera recipe](../../manual_analysis/cookbooks/body/CAMERA.md), and [body cookbook index](../../manual_analysis/cookbooks/body/INDEX.md).

