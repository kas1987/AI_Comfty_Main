# Photoreal NSFW checkpoints, 2026-11-22

Sources pulled this session: Civitai `api/v1/models` with `types=Checkpoint`, `nsfw=true`, `sort=Most Downloaded`, and the Reddit threads linked below. Download counts are model totals, so a card that also has an SDXL version inflates the Krea number.

## What the current threads say

r/StableDiffusion, 2026-08-30 through 2026-10-16:

- [Ultra photorealism with erotic poses](https://www.reddit.com/r/StableDiffusion/comments/1w2br2f/ultra_photorealism_with_erotic_poses/): Krea 2 over an older model. Z-Image Turbo is the other realism option. Prompt "photo of", not "photorealism".
- [Krea 2 vs Z-Image Turbo](https://www.reddit.com/r/StableDiffusion/comments/1wqf9pc/beginner_needs_help_choosing_between_krea_2_and_z/): testers who ran both without LoRAs preferred Krea for adherence and a less painted look. Z-Image was called picky and warmer.
- [Krea 2 uncensored stack](https://www.reddit.com/r/StableDiffusion/comments/1wru25s/krea2_what_combination_of_uncensored_components/): amateur-photo setup from a long test pass. Turbo, `er_sde` or euler with `simple`, 8–10 steps, 2–2.5 MP. SNOFS for adherence, Realism Engine for texture, both about 0.4–0.6. One text-fusion refusal LoRA. An abliterated text encoder did nothing in that test.
- [Krea 2 checkpoints](https://www.reddit.com/r/StableDiffusion/comments/1x2smkv/krea_2_is_a_bit_too_help_me_please/): the popular Krea checkpoints are mostly the same LoRAs merged in. Names that came up as usable: Kroma 0.3.1, Center, Center Semi Raw, Soliloquy, Amazing Reality, Serendipity, UltraKrea2 Uncensored, Krealism.
- [Krea2 Realism checkpoint](https://www.reddit.com/r/StableDiffusion/comments/1x76buu/krea2_realism_is_back_this_time_as_a_full/): rynaleopard's full checkpoint, natural skin, euler / simple, 4–8 steps, 2 MP.

## Civitai checkpoint counts, this pull

Krea 2: Moody Krea 2 Mix 128,505. Muse By Stable Yogi 98,000. FinePorn 80,481 (the live card is v7). Lustify 448,837, and that total includes the older SDXL versions of the same card. Realism by Stable Yogi 52,091.

Z-Image Turbo: Moody Pro Mix 206,340. Official Z Image Turbo 100,369. DarkBeast 179,543. PornMaster 82,924. Zenith photoreal 80,264, current file `Zenith_14.0_FP8.safetensors` at 5.73 GB, updated 2026-11-19, 12 steps, CFG 1, `dpmpp_sde` / simple. CyberRealistic Z-Image Turbo is the other named photo finetune; its v10 fp8 file is 6.41 GB.

Flux.2 Klein 9B: SNOFS merged 73,918. PornMaster 49,095. Moody Desire 23,029. DarkBeast is cross-listed. Klein is not the photo pick in the Reddit threads above.

SDXL, historical volume: Juggernaut XL 1,696,495. epiCRealism XL 630,582. CyberRealistic XL 249,190. The August thread treats that generation as behind Krea and Z-Image for a new photo.

Pony and Illustrious lead anime downloads (Pony V6 XL 1,141,851, WAI Illustrious 1,609,696). They are not the photo lane.

## Already on this machine

Krea: Lusty, FinePorn v6.1, Muse, Moody mix, SickRealism, official turbo. LoRAs: SNOFS v1.5, Realism Engine, TextFusion. Z-Image: official int8 plus the fp8 Qwen encoder and `ae.safetensors`. Klein 9B Q5 is the angle model. Zenith, CyberRealistic Z-Image, Kroma, and Krea2 Realism are not local.
