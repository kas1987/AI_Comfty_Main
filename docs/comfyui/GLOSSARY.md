# ComfyUI Runtime Glossary

- **Runtime profile**: a named ComfyUI operating mode—Art, Audio, or Studio—that selects where it listens, where it stores generated files and user data, and which custom-node packs and browser extensions it expects.
- **Profile readiness**: read-only evidence that one runtime profile responds with valid health and queue data and has its required node types and browser extensions registered. A ready profile may have queued work and is not a claim that the GPU is safe for another generation.
- **Withheld pack**: an installed custom-node pack intentionally left out of a runtime profile's allowlist until its behavior is reconciled with operating policy. `chromatic_guard` is currently withheld from Art.
