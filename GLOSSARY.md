# ComfyUI Runtime Hub

The local runtime hub that owns shared model weights, the shared ComfyUI runtime, and declared launch profiles for local and tailnet-published image generation.

## Language

**Runtime Hub**:
The central local workspace that owns shared **Weight** assets, the shared ComfyUI installation, and **Profile** definitions for image generation.
_Avoid_: Model repo, AI folder, hub server

**Image Host**:
A running ComfyUI process launched from a **Profile** on a dedicated local endpoint.
_Avoid_: Worker, Comfy instance, generation server

**Weight**:
A model artifact—such as a diffusion checkpoint, LoRA, VAE, text encoder, or face model—stored once in the **Runtime Hub** and shared across **Profile** configurations.
_Avoid_: Model file, checkpoint, safetensors, asset

**Sidecar**:
An auxiliary service or viewer—such as a GPU turn coordinator or metadata viewer—that runs alongside an **Image Host** without owning **Weight** storage.
_Avoid_: Helper app, companion service, daemon

**Secret Store**:
The local credential and token store used to authenticate **Weight** downloads and remote access without embedding secrets in **Profile** definitions or source files.
_Avoid_: Token file, auth config, env secrets

**Profile**:
A named runtime configuration—such as art, audio, or studio—defining which extensions, output destinations, and expectations an **Image Host** must satisfy.
_Avoid_: Preset, mode, launch config

**Startup Lease**:
A time-bounded admission token granted before launching an **Image Host** so concurrent GPU workloads do not contend during initialization.
_Avoid_: Boot lock, GPU permit, launch mutex
