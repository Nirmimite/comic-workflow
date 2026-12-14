# Local, Specialized Comic Generation for *Devpanda and Vibe Dragon*: What Actually Works on a 24 GB M5 Pro (December 2026)

You can drop the subscriptions, but a sub-1B custom model is the wrong way to do it. As of December 2026, the smallest reliable, commercially clean setup is **FLUX.2 [klein] 4B (Apache 2.0)** with one character-and-style LoRA trained on your Mac, inside a **deterministic comic pipeline** that renders panels, speech bubbles and lettering in code. The image model is called only for poses and scenes your asset library doesn't already have.

## TL;DR

- **Use FLUX.2 [klein] 4B as the base and train your LoRA on its Base checkpoint.** It is the newest open model that is fully permissive (Apache 2.0), small enough to train on 24 GB, and does text-to-image plus multi-reference editing in one checkpoint. FLUX 3 Image Klein (5.6B, 15 Oct 2026) is better at reference conditioning and layout (10 references, bounding boxes). Its catches: the FLUX Kommunity License allows commercial use only under US$5M revenue and requires output filtering or review; it has no Mac training path; and BFL's Hugging Face model card says "Always run a prompt upsampler… The prompt upsampler adds about 28 GB on an 80 GB GPU" (the upsampler is a 9B Qwen3.5 fine-tune with 18.8 GB of weights).
- **The idea that a 300M–1B specialist beats a 10–30B generalist mostly fails.** A small model can match identity consistency for two or three fixed characters. It will lose on what topical AI satire needs every week: new props, new situations and composition from text. Diffusion models trained on small datasets memorize rather than generalize. And the "small" generator still needs a text encoder about as big as itself (FLUX.2 klein 4B ships with a Qwen3-4B encoder).\[1\]\[2\]
- **Consistency comes more from the system than from the model.** Keep approved character renders and expressions in an asset library. Use reference-conditioned editing for new poses. Validate identity automatically. Render bubbles and typography deterministically. Regenerating whole strips with any model, local or cloud, is the least reliable option.

> **Limitation:** I could not inspect your comics. The fetch tool rejected https://devpandaandvibedragon.substack.com/ and search did not index it. A search did turn up a related public repo, `asadani/dev-panda-and-vibe-dragon`, which describes itself as a "Codex-assisted comic production framework with independent review gates, consistent characters, editable layouts, and platform export packages".\[3\] I could not open it to see any art. Style-specific advice below therefore assumes flat-colour cartoon mascots (a panda and a dragon) with recurring office and dev settings. Check that assumption against your actual art before training.

---

## Key Findings

1. **Open weights have gone small and unified in 2026.** The models that matter at your memory budget are all 4–9B:
   - FLUX.2 [klein] 4B and 9B (Jan 2026)\[4\]
   - Z-Image (6B, Nov 2025 / Jan 2026)\[4\]
   - ERNIE-Image (8B, Apr 2026)\[4\]
   - HiDream-O1-Image (8B, May 2026)\[4\]
   - Ideogram 4.0 (9.3B, Jun 2026)\[5\]
   - Qwen-Image-2.1 (7B + 8B encoder, Sep 2026)\[4\]
   - FLUX 3 Image Klein (5.6B, Oct 2026)\[6\]

   Licences now vary more than quality does. Several of the best are non-commercial (Ideogram 4.0, Qwen-Image-2.1, FLUX.2 klein 9B) or revenue-capped (FLUX 3 Klein, Krea 2).\[4\]
2. **Local LoRA training on 24 GB is borderline but real for FLUX.2 klein Base 4B at 512².** The one published measurement with named hardware, on an M5 Max with 48 GB, shows stock mflux BF16 LoRA training peaking at **19.9 GB** at 512² (500 steps in 434 s). At 1024² it peaked at **42.2 GB**, which does not fit on your machine.\[7\]\[8\]
3. **Inference is easy at this size.** On an M1 Max, mflux generates a 4-step 1024² FLUX.2 klein 4B image in 31.7 s wall time. The M5 generation's Neural Accelerators speed up Draw Things substantially: Draw Things' 10 Nov 2025 release post (v1.20251107.1) says Metal FlashAttention v2.5 "delivers up to 4.6× performance improvements on M5 over M4", with 3.3× to 4.6× end-to-end gains measured on an M5 iPad.
4. **Character consistency without fine-tuning is close but not solved.** Multi-reference editing in FLUX.2 klein and FLUX 3 Klein, plus research such as StoryBooth, CharCom, TaleDiffusion and DiffSensei, has made reference-only workflows viable. Identity leakage between characters in shared scenes is still an open problem, documented in StoryBooth's analysis of StoryDiffusion and ConsiStory.\[9\]\[10\]\[11\]\[12\]
5. **Commercial-model outputs are a contaminated training source.** OpenAI's Terms of Use list, under "What you cannot do": "Use Output to develop models that compete with OpenAI." Google's Gemini API Additional Terms of Service (effective 23 Mar 2026) say: "You may not use the Services to develop models that compete with the Services (e.g., Gemini API or Google AI Studio)." Build training data from open-model outputs, your own drawings and human edits instead.

---

## A. Model comparison (verified where stated; blanks mean no reliable evidence found)

| Model | Released | Architecture | Backbone / total params | Weights & memory | Apple Silicon inference | Local LoRA on 24 GB Mac | References / editing | Layout control | Typography | Licence |
|---|---|---|---|---|---|---|---|---|---|---|
| **FLUX.2 [klein] 4B** (distilled + Base) | 15 Jan 2026 | Rectified-flow DiT; Qwen3-4B text encoder | 4B DiT; about 8B with encoder | About 16 GB BF16 total (DiT + encoder + VAE); mflux 4-bit DiT about 4 GB; Q8 training weights about 8.6 GB | Yes: mflux (MLX), Draw Things, flux-2-swift-mlx, ComfyUI (MPS), stable-diffusion.cpp | **Yes at 512²** (19.9 GB peak measured on M5 Max); not at 1024² | Text-to-image plus single and multi-reference editing; 6th among open editors on GEditBench v2 | References only; no dedicated ControlNet | Moderate | **Apache 2.0**\[4\]\[8\]\[13\]\[14\]\[15\] |
| FLUX.2 [klein] 9B | Jan 2026 | Same family | 9B DiT + encoder | 9.43 GB FP8 DiT; one test reports about 29 GB needed | Yes, slow | mflux-lora suggests 48 GB+ | Editing Elo 1,166 (Artificial Analysis open board) | References | Moderate | FLUX Non-Commercial\[4\]\[8\]\[15\] |
| **FLUX 3 Image Klein** (+ Base) | 15 Oct 2026 | Flow DiT; prompt upsampler recommended | 5.6B DiT (+ about 4B encoder per mflux) | 11.2 GB BF16 DiT; B200 peak at 1024² 31 GB BF16 / 26 GB NVFP4 without upsampler; upsampler adds about 28 GB; mflux 8-bit package 9.9 GB, BF16 18.5 GB; Draw Things builds 5.74 / 3.43 GB | Yes: mflux (converted 19 Oct 2026), Draw Things | **No** (mflux lists training "No"); cloud LoRA about 13 GB (Unsloth, NVIDIA) or 24 GB GPU (BFL guide) | Up to 10 reference images; editing | **Bounding boxes** | Strong (vendor claim) | FLUX Kommunity v1.0: commercial only under US$5M revenue incl. affiliates; output filter/review and disclosure duties; LoRAs count as Derivatives\[6\]\[16\]\[17\]\[18\]\[19\]\[20\]\[21\]\[22\] |
| Z-Image-Turbo / Z-Image (base) | 26 Nov 2025 / 27 Jan 2026 | Single-stream DiT; Qwen3-4B encoder | 6B + 4B | 20.52 GB BF16 total; fits 16 GB GPUs | Yes: mflux, Draw Things, ComfyUI | Supported by mflux-lora (attention-only targets); no Mac measurement found; Draw Things training crashes (issue #114) | No official editor: Z-Image-Edit and Omni-Base still "to be released" as of 2 Nov 2026 | Union ControlNet (mflux) | English and Chinese text | **Apache 2.0**\[23\]\[24\] |
| Qwen-Image-2512 | Dec 2025 | 20B MMDiT | 20B + VL encoder | 40.86 GB BF16 / 20.43 GB FP8 | Draw Things: 47 s on M5 iPad at 768×1152 with 4-step Lightning LoRA; full BF16 needs a 96 GB Mac | No (32–48 GB GPUs) | Via Qwen-Image-Edit-2511, tuned for multi-person consistency | InstantX ControlNets | Strong | **Apache 2.0**\[25\] |
| Qwen-Image-Layered | 19 Dec 2025 | 20B, RGBA-VAE | 20B | Large | Not verified | No | Splits an image into 3–10 RGBA layers; weak at text-to-layers | — | — | **Apache 2.0**\[26\]\[27\] |
| Qwen-Image-2.1 / Turbo | Sep / Oct 2026 | 7B image model + Qwen3-VL 8B encoder | About 15B total | 14.23 + 17.53 GB BF16 | mflux | — | Up to 10 references; native RGBA output | Union ControlNet (mflux) | Strong | Qwen Research License (non-commercial)\[4\] |
| HiDream-O1-Image | May 2026 | Pixel-level unified transformer, no VAE or separate encoder | 8B | 16.37 GB BF16 / 8.07 GB FP8 | Not verified | Not verified | Editing Elo 1,191 (2nd open) | — | — | **MIT**\[4\]\[15\] |
| ERNIE-Image / Turbo | Apr 2026 | DiT | 8B | Runs on 24 GB GPUs | mflux | mflux-lora supported; no Mac measurement | — | — | — | **Apache 2.0**\[8\] |
| GLM-Image | Jan 2026 | Autoregressive 9B + 7B diffusion decoder | 16B | About 23 GB with CPU offload | Not verified | No | — | — | CVTG-2K 0.9116 (self-reported) | MIT (VDF) vs Apache 2.0 (EFFOMA): sources conflict\[4\]\[15\] |
| LongCat-Image (+ -Dev) | Dec 2025 | DiT | 6B | About 17 GB with offload | Not verified | -Dev checkpoint intended for fine-tuning | — | — | Strong Chinese text | **Apache 2.0** |
| Ideogram 4.0 | 3 Jun 2026 | Single-stream flow DiT; Qwen3-VL-8B encoder; JSON-only prompts | 9.3B | Two 9.29 GB FP8 transformers + 8.78 GB encoder | mflux | — | — | JSON layout | Best open typography | Non-commercial; commercial licence from US$300/month\[15\] |
| Krea 2 Raw / Turbo | Jun 2026 | DiT | 12B | 26.28 GB BF16 / 13.14 GB FP8 | mflux | mflux-lora: 64 GB+ | — | Depth ControlNet | — | Community licence, US$1M cap\[4\]\[8\] |
| SDXL (baseline) | Jul 2023 | UNet | — | 5.14 GB FP16 UNet | Yes | Yes: Draw Things trains it on Mac | Via adapters | Full ControlNet set | Weak | CreativeML Open RAIL++-M |
| **Sub-1B research** | | | | | | | | | | |
| SnapGen++ | arXiv Jan 2026 | Efficient DiT with elastic sub-networks | 0.3B / 0.4B / 1.6B | 1K image in 1.8 s on a phone (0.4B) | — | — | — | — | — | Weights not verified as released\[28\]\[29\] |
| DreamLite | arXiv Mar 2026 | Unified on-device generation and editing | Under 1B generator; encoder over 1B | — | — | — | Text-guided editing (ImgEdit 4.11) | — | — | Weights not verified\[30\] |
| SANA-0.6B / 1.6B, Sana-Sprint 1.6B | 2024–2025 | Linear-attention DiT | 0.6–1.6B | 8 GB at 4-bit | — | — | — | — | — | NVIDIA licence, research only (repo tag says Apache, LICENSE file says otherwise)\[15\] |
| DiffSensei | CVPR 2025 | Diffusion + MLLM identity adapter, masked cross-attention | — | Checkpoint on HF | — | — | Multi-character manga with layout and dialogue | Character boxes | Dialogue embedding | Check repo\[12\]\[31\]\[32\] |
| DreamO / UNO / USO / UMO (ByteDance) | 2025–2026 | Adapters on FLUX / OmniGen2 | — | — | — | — | Multi-subject, style/subject separation | — | — | Apache 2.0 (base-model licence still applies) |

**How to read this table.** Two things are routinely mixed up and are kept apart here:

- **Inference support versus training support.** FLUX 3 Klein runs on a Mac but cannot be trained there today.
- **"Open weights" versus "commercially permissive".** Only FLUX.2 klein 4B, Z-Image, ERNIE-Image, LongCat, HiDream-O1, GLM-Image and the Qwen-Image 20B line are permissive in the sense you need.

Also note that Ollama is not an image runtime: it removed experimental image generation in v0.32.6 on 4 August 2026.\[4\]

---

## B. Ranked shortlists

1. **Best overall comic generation quality (local):**
   1. FLUX 3 Image Klein: references, bounding boxes and text in one model.
   2. Qwen-Image-2.1 (non-commercial).
   3. FLUX.2 klein 9B (non-commercial).
   4. FLUX.2 klein 4B.
   5. Z-Image-Turbo.

   No benchmark measures comics specifically. This ranking is inferred from editing and typography leaderboards and feature sets.
2. **Best recurring-character consistency:**
   1. FLUX.2 klein 4B with a joint character LoRA plus reference images at inference.
   2. FLUX 3 Klein Base LoRA (trained in the cloud) plus up to 10 references.
   3. Qwen-Image-Edit-2511. It is strong on multi-person consistency, but at 20B it is impractical on 24 GB.
3. **Best for local fine-tuning on a 24 GB Mac:**
   1. FLUX.2 klein Base 4B via mflux / mflux-lora at 512².
   2. Z-Image base via mflux-lora (supported, unmeasured).
   3. SDXL via Draw Things, the proven fallback.
4. **Best sub-1B research candidate:** a SnapGen++-style 0.4B DiT, distilled from FLUX.2 klein 4B. Its Apache licence permits distillation, unlike the commercial APIs. SANA-0.6B is useful as an architecture reference but is research-licensed.
5. **Best reference-based generation without training:**
   1. FLUX 3 Image Klein.
   2. FLUX.2 klein 4B multi-reference.
   3. Qwen-Image-Edit-2511.
6. **Best commercially viable:**
   1. FLUX.2 klein 4B (Apache 2.0).
   2. Z-Image (Apache 2.0).
   3. FLUX 3 Klein, if you accept the US$5M cap and the review and disclosure duties.
7. **Best balance of quality, speed, memory and maintainability:** FLUX.2 klein 4B, run through mflux or Draw Things, inside a deterministic composition pipeline.

---

## Details

### 1. Does extreme specialization (100M–1B) beat a general model? Mostly no.

**Arguments for the hypothesis:**
- Efficient small DiTs are real. SnapGen++'s 0.4B model "surpasses models up to 8B parameters (20×) on multiple benchmarks" and generates a 1K image in 1.8 s on a phone.\[29\]
- Your universe really is low-entropy: two or three characters and one house style.

**Arguments against, which carry more weight:**
- **Small models reached that quality through scale, not narrow data.** SnapGen used "cross-architecture knowledge distillation from a much larger model… to guide the training of our model from scratch" over large datasets.\[33\] That is the result of a big training effort, not of a 500-image comic corpus.
- **Small data leads to memorization.** Kadkhodaie et al. (ICLR 2024) show that "diffusion models memorize samples when trained on small sets" and only transition to generalization as the dataset grows. Training on CelebA subsets, they report that "for our examples, roughly 10^5 images suffices" for strong generalization, with N=1,000 still in the transitional regime. A from-scratch 300M model trained on 1,000 comic images would mostly reproduce and recombine its training panels. That is fine for "Panda at desk, expression 3" and useless for "Dragon tangled in a rogue agent's YAML".
- **The text encoder is the hidden parameter budget.** FLUX.2 klein 4B and Z-Image both use Qwen3-4B (8.04 GB BF16).\[4\]\[34\] DreamLite's sub-1B generator still depends on an encoder over 1B, which its authors are trying to replace.\[2\]\[30\] A 300M generator driven by a 4B encoder is not a 300M system.
- **Your bottleneck is novelty, not identity.** Topical AI satire needs new props, logos, metaphors and compositions every issue. A 4B model with a 4B language encoder learned that world knowledge from billions of images. A specialist would have to get it back from a teacher, which is distillation.

**Distillation versus synthetic data.** Real knowledge distillation trains the student on the teacher's internal signals: noise and velocity predictions, intermediate features, or score and distribution matching (as in SnapGen's multi-level KD and DMD-style few-step distillation). That needs **white-box access to the teacher**, which only open-weight teachers such as FLUX.2 klein 4B provide. Training on images a teacher produced is ordinary supervised training on synthetic data. It transfers far less and inherits the teacher's licence and terms. Using ChatGPT or Nano Banana images this way runs into their anti-competition clauses.

**Verdict.** A specialized 0.3–1B generator *can plausibly match* a 10–30B general model on identity consistency for your fixed characters. It is *very unlikely* to match it on prompt-following, novel scenes or text. The approach only works if you replace free-text conditioning with a **closed, structured vocabulary**: character ID, expression ID, pose skeleton, bounding boxes, prop IDs. That narrows the task and removes the large text encoder. It is a research project (section E), not a production plan.

### 2. Character consistency: where the research stands

- **Leakage between characters is the core unsolved issue.** StoryBooth finds that cross-frame self-attention sharing (StoryDiffusion, ConsiStory) "exacerbates the self-attention leakage across different characters", producing, in their example, a dog with a cat's features. Their training-free fix combines region-based layout with *bounded* self-attention.\[9\]\[35\]
- **Composable per-character adapters work.** CharCom represents "each character with an independently trained rank-4 identity adapter" and composes them using structured, localized prompts. TaleDiffusion pairs identity-consistent self-attention and region-aware cross-attention with **dialogue rendering**, assigning bubbles to speakers with CLIPSeg.\[10\]\[11\]\[36\]
- **Comic-specific systems exist but target SD-era backbones.** DiffSensei (CVPR 2025) uses an MLLM as a text-compatible identity adapter with masked cross-attention for character boxes. It was trained on MangaZero (43,264 pages, 427,147 panels) and its checkpoint is on Hugging Face. Newer work continues the trend: LCG (long-context sparse relational attention, 2026), and identity memory plus automatic reranking (arXiv 2611.32383, Nov 2026, on SDXL).\[12\]\[31\]\[32\]\[37\]\[38\]
- **Native reference conditioning has largely replaced adapters.** FLUX.2 klein advertises character, object and style reference with no fine-tuning. FLUX 3 Klein adds 10 references and bounding boxes. Local editors also preserve untouched regions better than closed ones: GPT Image 1.5 leads GEditBench v2 on instruction-following but scores 846 on consistency, "below every open model in its own top eight".\[15\]

**Has this removed the need for fine-tuning?** For one character per panel, mostly yes. For two characters interacting at once, with your exact line weight and palette, no. A small joint LoRA still gives the most reliable identity *and* house style, and references then handle pose and scene. Budget for automatic validation and reranking whichever route you take.

### 3. Apple Silicon: what is verified and what is extrapolated

| Item | Value | Status |
|---|---|---|
| FLUX.2 klein Base 4B LoRA, mflux BF16, 512², rank 16, 500 steps | 434 s (≈0.87 s/step), **19.9 GB peak** | **Verified** (TinyTune repo, M5 Max 48 GB, course project, not independently checked)\[7\] |
| Same at 1024² | 1,820 s (≈3.6 s/step), **42.2 GB peak** | **Verified**: does not fit in 24 GB\[7\] |
| TinyTune int8 LoRA method, 512² | 242 s, 13.2 GB | Verified, but needs M5 Metal 4 support; experimental\[7\] |
| flux-2-swift-mlx Klein 4B LoRA, 512² | About 60 GB without / about 42 GB with gradient checkpointing; cat-toy 250 steps about 75 min | Repo docs; conflicts with an "~8 GB" row in the same guide; treat as unreliable for 24 GB\[39\]\[40\] |
| mflux-lora guidance | "32 GB unified memory minimum (48 GB recommended)"; 32 GB → 4B at 512 px | Vendor guidance, conservative\[8\] |
| Draw Things LoRA training on FLUX.2 klein / Z-Image | Crashes at step 0 (MPS SwiGLU backward assertion), M5 Max, CLI 1.20260716.0 | **Verified bug** (issue #114); SDXL trains fine\[41\] |
| FLUX.2 klein 4B inference, mflux, 1024², 4 steps | 31.7 s wall / 21.4 s pure | Verified on M1 Max 64 GB\[42\] |
| FLUX.2 klein 4B, mflux 4-bit, 512², 4 steps | About 9 s | Model card, unspecified M-series chip\[13\] |
| FLUX.2 klein 4B, 1024², warm | 36 s (MacBook Pro 64 GB), 90 s (MacBook Air 16 GB) | Verified (3DWRKSHP; chip not named)\[43\] |
| M5 Pro 24 GB: LoRA at 512² | About 1.3–1.8 s/step; 2,000 steps ≈ 45–60 min | **Extrapolated** from M5 Max (fewer GPU cores) |
| M5 Pro 24 GB: inference | About 3–6 s at 512², about 10–20 s at 1024² (4-step, Draw Things or mflux 8-bit) | **Extrapolated** from M1 Max/M4 data and Draw Things' reported M5 uplift (up to 4.6× over M4, per its 10 Nov 2025 release post) |

**Practical constraints on 24 GB:**
- macOS lets the GPU use only part of unified memory. Planning guides use about 75–80% (about 18–19 GB). The measured 19.9 GB peak therefore sits right at the edge.
- To get under it: use Q8 base weights (mflux-lora's default), `--low-ram`, `--cache-limit-gb 12`, 512², rank 8–16, and close other GPU apps.\[8\] Raising the GPU wired-memory limit with the `iogpu.wired_limit_mb` sysctl is a common community workaround; verify it on your macOS version.
- Format constraints: FP8 and FP4 files will not run on MPS, and PyTorch int4 matmul on MPS is buggy.\[43\]\[44\] Use MLX quantization (mflux) or Draw Things' own formats.
- Full fine-tuning of any 4B+ model on 24 GB is not practical. The weights, gradients and optimizer state alone exceed the budget.

### 4. Dataset strategy

**Decompose your published comics; don't train on them as-is.** Whole strips teach the model bubbles, gutters and garbled lettering. For each published comic:
1. Crop each panel.
2. Remove or inpaint the speech bubbles. Qwen-Image-Layered (Apache 2.0) can split flat art into RGBA layers, and an editor can clean the rest.\[45\]
3. Extract single-character crops, two-character interaction crops and empty backgrounds.

Keep text out of every training image. Typography is rendered deterministically anyway.

**Size guidance (joint model, 2–3 characters plus style):**

| Images | What it supports |
|---|---|
| 10 | One character, close-ups only; high memorization risk; good for a reference-only workflow seed set |
| 25 | Minimum per character for a usable identity LoRA (mflux-lora recommends 20–60 for identity)\[8\] |
| **50–100 total** | **Sweet spot**: about 20–30 per character + 15–25 two-shot interactions + 10–15 style/background images |
| 500 | Joint character + style + recurring environments LoRA (rank 16–32); needs disciplined captioning |
| 1,000 | Only worthwhile for the experimental distillation student or a full style model; diminishing returns for a LoRA |

**Composition of the set:**
- **Views per character:** front, three-quarter, side and back. Follow mflux-lora's suggested angle split: 25% front, 40% three-quarter, 20% profile, 15% other.\[8\]
- **Expressions:** 8–12 canonical ones (smug, panicked, deadpan, eye-roll and so on).
- **Poses, props and backgrounds:** full-body poses; signature props; varied backgrounds so the model does not tie identity to one desk.

**Captions:**
- Use one rare trigger token per character (e.g., `dvpnda`, `vbdrgn`) and a style token (e.g., `dpvdstyle`).
- Caption the *variable* attributes (view, expression, pose, action, background), not the fixed ones (fur pattern, horn shape). Fixed traits should bind to the token.

**Joint versus separate adapters:** Train **one joint LoRA** with all characters and some two-shot images. Separate LoRAs stacked at inference are the main cause of identity leakage. CharCom-style composition is the research alternative.

**Splits and contamination:**
- Hold out 10–15% of *scenarios*, not just images: a pose or prop combination the model has never seen.
- Run deduplication with perceptual hashing.
- If you use synthetic augmentation, generate it with an **open** model (FLUX.2 klein 4B reference editing) and have a human curate it.
- Pick checkpoints from fixed-seed evaluation grids, not from loss. mflux-lora warns that late checkpoints that ignore the prompt are "a known overfitting/strength failure mode".\[8\]

### 5. Alternative architectures: why a hybrid wins

A comic is about 70% deterministic: panel grid, bubbles, lettering, logo, recurring backgrounds and the characters' canonical poses. Only the novel visual gag needs generation. The hybrid design:

- **Storyboard as data.** A local LLM via Ollama, which is still fine for text, writes JSON or YAML: panels, characters, expressions, poses, props, dialogue and bubble anchors.
- **Asset library with retrieval and caching.** Approved character renders are stored as transparent PNGs, keyed by (character, expression, view) and a prompt or scene hash. Anything already approved is never regenerated.
- **Generate only what is missing.**
  - New pose or interaction: FLUX.2 klein 4B (+ LoRA) with the character's reference images.
  - Layout-critical panels: FLUX 3 Klein bounding boxes, if its licence is acceptable.
  - Isolate the result with RGBA decomposition or matting.
- **Deterministic composition.** Assemble panels as SVG (or Skia/Pillow), with your brand font, tail geometry and bubble placement in code. Small edits then mean changing one panel, one layer or one string, not regenerating the strip.
- **Automatic validation.** Score each generated character against its reference sheet with image-embedding similarity (DINOv2/CLIP crops). Check palette distance in Lab space. Optionally have a local VLM confirm "exactly one panda, one dragon". Generate N candidates and rerank, as in arXiv 2611.32383.\[38\]

**Vector rigs: when they make sense.** Fully vector or procedural rigs (SVG parts, configurable expressions) give perfect consistency at zero inference cost, but only for flat, simple designs. If your characters have painterly shading, use **raster** sprite libraries plus generation. Either way, the rig or library is your strongest defence against drift.

### 6. Commercial and operational considerations

- **Base licences.**
  - Apache 2.0 (FLUX.2 klein 4B, Z-Image, Qwen-Image-2512/Layered) and MIT (HiDream-O1) put no limits on outputs or adapters beyond notices.\[15\]\[26\]
  - FLUX Kommunity (FLUX 3 Klein) allows commercial output use only under US$5M gross annualized revenue including affiliates. It requires output filtering or review and AI disclosure where law requires, and it treats LoRAs as Derivatives.\[18\]\[22\]\[46\]
  - Avoid the non-commercial models (FLUX.2 klein 9B, Qwen-Image-2.1, Ideogram 4) for a monetized magazine. They stay fine for private experiments.
- **Adapters.** A LoRA trained on an Apache base is yours. On FLUX 3 Klein it inherits the Kommunity terms.
- **Synthetic data and distillation from commercial models.**
  - OpenAI's Terms of Use: "Use Output to develop models that compete with OpenAI."\[47\]
  - Gemini API Additional Terms of Service (effective 23 Mar 2026): "You may not use the Services to develop models that compete with the Services (e.g., Gemini API or Google AI Studio)."
  - A private character LoRA arguably does not "compete", but a distributed or monetized model or tool might. Don't build your training set from ChatGPT or Nano Banana generations. Treat your already-published comics as a grey zone. You own OpenAI outputs under its terms, but the anti-competition clause is separate.\[48\]\[49\] Use them for the decomposed reference set, not as large-scale distillation data.
- **Copyright in outputs.** The US Copyright Office (Part 2 report, 29 Jan 2025) holds that prompt-only outputs are not copyrightable, stating that "prompts do not alone provide sufficient control". The *Zarya of the Dawn* registration decision (VAu001480196, 21 Feb 2023), for an AI-illustrated comic, protected "the selection, coordination, and arrangement of the Work's written and visual elements". Human-written dialogue, deterministic human-designed layout and human-drawn character sheets used as inputs all strengthen your protection. This is another argument for the hybrid design.
- **Costs.**
  - LoRA on a rented RTX 4090/5090: "under three dollars of GPU time" per run, according to EFFOMA's 2026 survey of local open-weight models. BFL's own Hugging Face guide says a klein 4B LoRA "takes about an hour on an RTX 4090, and costs roughly $0.50". A used-3090-class rental costs about $0.07–$0.50/hour depending on the provider.
  - Recurring inference: electricity only.
  - Storage: about 9–16 GB per base model; LoRAs of 80–160 MB (a rank-32 FLUX 3 LoRA is about 161 MB); plus an asset library of a few GB.\[50\]
- **Maintainability.**
  - Pin model hashes and tool versions; mflux, Draw Things and ComfyUI move monthly.
  - Keep LoRA training configs and datasets in git or LFS so you can retrain when you switch base models.
  - Ollama dropping image generation shows why the pipeline should not depend on one runtime.

---

## C. Recommended architectures

### Pragmatic: FLUX.2 klein 4B + joint character/style LoRA

```
storyboard.md ─► prompt templates ─► mflux (FLUX.2 klein 4B distilled, q8)
                                        + joint LoRA (dvpnda, vbdrgn, dpvdstyle)
                                     ─► 4–8 candidates/panel ─► human pick
                                     ─► Pillow/SVG panel grid + bubbles ─► export
```
- **Hardware:** an M5 Pro 24 GB is enough for inference, with about 6–10 GB free headroom at q8. Training at 512² is borderline locally; 1024² needs a cloud 24 GB+ GPU.
- **Complexity:** low (days).
- **Expected quality:** good single-character identity. Two-character panels need rerolls. Novel props come from base-model knowledge.
- **Risk:** identity leakage in two-shots, and style drift at LoRA scales below about 0.7.

### Advanced (recommended): reference-conditioned generation + deterministic composition

```
Local LLM (Ollama) ─► storyboard.json ──► Asset resolver ──hit──► cached RGBA sprite
                                              │miss
                                              ▼
                     FLUX.2 klein 4B (+LoRA) multi-reference edit  [or FLUX 3 Klein w/ bboxes]
                                              ▼
                     Matting / Qwen-Image-Layered ─► Validator (embedding sim, palette, VLM count)
                                              ▼ pass                      ▼ fail → regenerate/rerank
                     Approve → asset library ─► SVG compositor (panels, bubbles, fonts) ─► PNG/PDF
```
- **Hardware:** same Mac. Each panel is a small, cacheable job, so latency per strip is dominated by human review, not generation.
- **Complexity:** medium (2–4 weeks).
- **Expected quality:** the highest *reliability*. Typography is perfect and recurring panels cost nothing. Edits are local.
- **Trade-off:** more engineering, and the design is better suited to restrained compositions than to dynamic full-bleed art.

### Experimental: domain-specialized 0.3–0.6B generator

```
FLUX.2 klein 4B teacher (+LoRA) ─► 50k–200k curated synthetic panels + teacher velocity targets
                                   ─► student DiT (SnapGen++/SANA-style, 0.3–0.6B)
                                      conditioned on STRUCTURED tokens (char-ID, expr-ID, pose, bbox, prop-ID)
                                      + small text encoder or none
                                   ─► MLX/Core ML inference (<1–2 s/panel expected)
```
- **Hardware:** training needs cloud GPUs. *Estimated* tens to low hundreds of GPU-hours, roughly $100–$1,000; this is not a measured figure. Inference would be trivial on the Mac.
- **Complexity:** high (months).
- **Expected quality:** excellent consistency inside the closed vocabulary and poor outside it. It is a research artifact, not a replacement for the 4B model.
- **Licence:** distilling FLUX.2 klein 4B is allowed under Apache 2.0. Distilling FLUX 3 Klein, or a commercial API, is not clean.

---

## D. Proof-of-concept plan

**1. Install**

```bash
uv tool install --python 3.13 mflux --with "pillow<13"
uvx mflux-lora doctor          # checks machine, memory, swap
uvx mflux-lora models          # confirm flux2-klein-base-4b is listed
```
Install Draw Things from the App Store as a fast GUI inference fallback (Metal FlashAttention v2.5 with M5 Neural Accelerators). Use ComfyUI only if you need its node ecosystem; it runs through PyTorch MPS, not MLX.

**2. Dataset layout**

```
dpvd-data/
  characters/dvpnda/{front,threequarter,side,back}/*.png + .txt
  characters/vbdrgn/...
  interactions/*.png + .txt        # two-shots, no text
  style_backgrounds/*.png + .txt
  holdout/scenarios.yaml           # unseen pose/prop combos
  assets/approved/{char}/{expr}_{view}.png   # RGBA cache, keyed + hashed
  storyboards/2026-12-xx.json
```
Example caption: `dvpnda, vbdrgn, dpvdstyle, three-quarter view, dvpnda smug arms crossed, vbdrgn panicked pointing at laptop, open-plan office`.

**3. Train (local attempt)**

```bash
uvx mflux-lora train ./dpvd-data/train \
  --model flux2-klein-base-4b --weights q8 \
  --trigger dpvdstyle --preset balanced \
  --resolution 512 --rank 16 --epochs 20 \
  --low-ram --cache-limit-gb 12 --output ./runs/joint-v1
```
For the cloud fallback (1024², rank 32), use ostris AI-Toolkit or the diffusers DreamBooth scripts on a rented 24 GB GPU. Use the settings in BFL's own klein guidance: LoRA learning rate 8e-5 to 1e-4, 1,500–3,000 steps for characters, gradient checkpointing, cached latents and text embeddings.\[51\]\[52\] Expect roughly $0.50–$3 per run; BFL's Hugging Face guide puts a klein 4B LoRA at about an hour on an RTX 4090 for roughly $0.50.

**4. Inference**

```bash
uvx mflux-lora sample --lora ./runs/joint-v1/adapter.safetensors \
  --prompt "dvpnda, vbdrgn, dpvdstyle, ..." --scale 0.9 --size 768x768 --seed 42
# or mflux-generate-flux2 with --lora-paths/--lora-scales (check flags with --help for your version)
```
Generate at 768–1024² with the distilled 4-step model. A LoRA trained on Base loads into the distilled checkpoint; BFL documents this for FLUX 3 Klein at scale about 0.75, so verify the scale for klein 4B with grids.\[21\]

**5. Evaluation**
- Fixed prompt × seed × LoRA-scale grids: `mflux-lora eval --include-base`.\[8\]
- **Identity:** cosine similarity of DINOv2 embeddings between generated crops and the reference sheet. Set an acceptance threshold from your own approved art.
- **Leakage:** a cross-character similarity matrix. The panda crop should be *less* similar to the dragon references than to its own.
- **Style:** Lab palette histogram distance.
- **Prompt adherence:** a local VLM yes/no checklist.
- **Human:** blind A/B comparison against your current ChatGPT or Nano Banana panels on 20 held-out scenarios.

**6. Benchmarking:** record wall time, peak memory (MLX peak plus `vm.swapusage`) and acceptance rate (approved ÷ generated) per configuration. Acceptance rate is the metric that actually measures cost.

**7. Fallbacks, in order:**
1. If local 512² training swaps, train in the cloud once and run inference locally.
2. If identity in two-shots is weak, generate characters separately and composite them deterministically.
3. If LoRA training is blocked entirely, use a reference-only workflow (FLUX.2 klein 4B multi-reference) plus the asset library.

---

## E. Research opportunities

1. **Structured conditioning instead of a large text encoder.** Replace the 4B language encoder with learned embeddings over a closed comic vocabulary (character, expression, pose, bounding box, prop). This tests directly whether narrow domains let the *whole system*, not just the DiT, shrink below 1B.
2. **Distillation scaling for narrow domains.** Measure identity consistency, prompt adherence and novelty as functions of student size (0.1–1B), distillation data volume and conditioning type, with FLUX.2 klein 4B as an Apache-licensed teacher. Kadkhodaie-style memorization-to-generalization curves, applied to *character* domains, would be new.
3. **Leakage-free multi-character LoRA composition on rectified-flow DiTs.** StoryBooth and CharCom target UNet or SDXL-era models. Bounded attention for MMDiT or single-stream DiTs is an open problem.
4. **A benchmark for recurring-character comic production.** Identity, leakage, style and bubble placement, scored with acceptance-rate-per-compute. No such benchmark exists for 2026 open models.
5. **Apple Silicon training efficiency.** The TinyTune result (1.8× faster, 34% less memory on M5) suggests that int8 or Neural-Accelerator-aware LoRA training could bring 1024² training under 24 GB.\[7\]
6. **An open-source "comic compiler".** Storyboard JSON → asset cache → reference-edit → validator → SVG. Your existing Codex-assisted framework repository could become this.

---

## Caveats

- **Your comics are unseen.** The Substack was inaccessible, so the style-dependent advice (vector rigs versus raster, dataset composition) rests on assumptions.
- **Training benchmarks are thin.** The key 24 GB-feasibility number (19.9 GB at 512²) comes from one small course-project repo on an M5 Max. flux-2-swift-mlx's documentation contradicts itself. mflux-lora conservatively recommends 32 GB.\[8\] Treat local training as *likely feasible at 512² with care*, not guaranteed.
- **All M5 Pro timings are extrapolated.** No M5 Pro diffusion benchmark was found.
- **Leaderboard figures are mostly self-reported or from aggregators** (Artificial Analysis Elo via EFFOMA; vendor typography claims). FLUX 3 Klein's "leading" quality is a vendor claim.
- **Some sources conflict.** GLM-Image's licence is listed as MIT (VDF) or Apache 2.0 (EFFOMA). SANA's repository metadata disagrees with its LICENSE file.\[4\]\[15\]
- **Unverified weights.** I did not confirm that SnapGen++ and DreamLite weights are publicly released. Z-Image-Edit remained unreleased as of 2 Nov 2026.\[24\]
- **Licence summaries are not legal advice.** Read the LICENSE files themselves before monetizing, especially FLUX Kommunity's affiliate-revenue and output-review clauses.

## Sources

1. [Generalization in diffusion models arises from geometry-adaptive harmonic representations](https://arxiv.org/html/2310.02557v2)
2. [prism-ml/bonsai-image-binary-4B-mlx-1bit · Hugging Face](https://huggingface.co/prism-ml/bonsai-image-binary-4B-mlx-1bit)
3. [GitHub - asadani/dev-panda-and-vibe-dragon: Codex-assisted comic production framework with independent review gates, consistent characters, editable layouts, and platform export packages · GitHub](https://github.com/asadani/dev-panda-and-vibe-dragon)
4. [Best Local Image Generation Models 2026: VRAM and Mac](https://vdf.ai/blog/best-local-image-generation-models/)
5. [Ideogram 4.0: Best Open-Weight Image Model of 2026?](https://www.buildfastwithai.com/blogs/ideogram-4-open-weight-image-model)
6. [FLUX 3 Image Klein: open weights, 5.6B parameters](https://bfl.ai/blog/flux-3-image-klein)
7. [GitHub - Radioheading/TinyTune: Private: low-precision diffusion LoRA training on M5 (course project)](https://github.com/Radioheading/TinyTune)
8. [mflux-lora](https://pypi.org/project/mflux-lora/)
9. [Storybooth: Training-free Multi-Subject Consistency for Improved Visual Storytelling](https://arxiv.org/pdf/2504.05800)
10. [CharCom: Composable Identity Control for Multi-Character Story Illustration](https://arxiv.org/pdf/2510.10135)
11. [TaleDiffusion: Multi-Character Story Generation with Dialogue Rendering](https://arxiv.org/pdf/2509.04123)
12. [DiffSensei - CVPR 2025 Open Access Repository](https://openaccess.thecvf.com/content/CVPR2025/html/Wu_DiffSensei_Bridging_Multi-Modal_LLMs_and_Diffusion_Models_for_Customized_Manga_CVPR_2025_paper.html)
13. [ar9av/FLUX.2-klein-4B-mflux-4bit · Hugging Face](https://huggingface.co/ar9av/FLUX.2-klein-4B-mflux-4bit)
14. [Flux.2 \[Klein\] Complete Guide: Free Local AI Art Generator (2026 Setup)](https://aicybr.com/blog/flux-2-klein-complete-guide)
15. [A Survey of Open Weights Image Generation Models Running Locally in 2026](https://effoma.com/blog/open-weights-image-generation-licenses-2026/)
16. [GitHub - mflux-community/mflux: Apple MLX native implementations of state-of-the-art generative image & video models · GitHub](https://github.com/filipstrand/mflux)
17. [GitHub - black-forest-labs/flux-3-image-klein: FLUX 3 Image Klein: reference inference code · GitHub](https://github.com/black-forest-labs/flux-3-image-klein)
18. [FLUX 3 Image Klein FAQ: Release, License, Hardware, Price](https://flux3klein.org/faq/)
19. [FLUX.3 Klein: Open-Weights Image Model Specs, Pricing, License - Mervin Praison](https://mer.vin/news/flux-3-klein-open-weights-image-model/)
20. [README.md · drawthingsai/flux-3-image-klein-base at main](https://huggingface.co/drawthingsai/flux-3-image-klein-base/blob/main/README.md)
21. [FLUX 3 Image Klein - Black Forest Labs](https://docs.bfl.ml/flux_3/flux3_image_klein)
22. [FLUX 3 Image Klein: ComfyUI, 8 GB VRAM and Licence](https://vdf.ai/blog/flux-3-image-klein-local/)
23. [Z-Image Turbo Guide: What Z-Image Is and How to Run It](https://www.fanscreator.ai/blog/z-image-turbo-guide)
24. [Z-Image Base & Z-Image-Edit: What Exists Beyond Turbo](https://localaimaster.com/blog/z-image-base-edit-guide)
25. [Draw Things on X: "🆚 A simple comparison test at size 2：3 (768×1152). 💻 Running Qwen Image 2512 locally with the 2512 4-step Lightning LoRA in Draw Things. 🕐 The iPad Pro (13-inch) with M5 took only 47 seconds, while the MacBook Pro (16-inch) with M4 Pro took 70 seconds. 🚀 Draw Things’" / X](https://x.com/drawthingsapp/status/2006697869982707735)
26. [GitHub - QwenLM/Qwen-Image-Layered: Qwen-Image-Layered: Layered Decomposition for Inherent Editablity · GitHub](https://github.com/QwenLM/Qwen-Image-Layered)
27. [Qwen Releases Image-Layered Model for RGBA Decomposition](https://aihola.com/article/qwen-image-layered-release)
28. [SnapGen++: Unleashing Diffusion Transformers for Efficient High-Fidelity Image Generation on Edge Devices](https://arxiv.org/html/2601.08303v1)
29. [SnapGen++: Unleashing Diffusion Transformers for Efficient High-Fidelity Image Generation on Edge Devices](https://arxiv.org/html/2601.08303)
30. [: A Lightweight On-Device Unified Model for Image Generation and Editing](https://arxiv.org/html/2603.28713v1)
31. [DiffSensei: Bridging Multi-Modal LLMs and Diffusion Models for Customized Manga Generation](https://www.computer.org/csdl/proceedings-article/cvpr/2025/436400ad684/299c2SBIsg0)
32. [jianzongwu/DiffSensei · Hugging Face](https://huggingface.co/jianzongwu/DiffSensei)
33. [\[PDF\] SnapGen: Taming High-Resolution Text-To-Image Models for Mobile Devices with Efficient Architectures and Training](https://www.semanticscholar.org/paper/SnapGen:-Taming-High-Resolution-Text-To-Image-for-Hu-Chen/59cecbffaa3b37e56d400816a4c2f53577fec197)
34. [Flux.2 Swift MLX](https://raw.githubusercontent.com/VincentGourbin/flux-2-swift-mlx/HEAD/README.md)
35. [Storybooth: Training-free multi-subject consistency for improved visual storytelling](https://arxiv.org/html/2504.05800)
36. [TaleDiffusion: Multi-Character Story Generation with Dialogue Rendering](https://arxiv.org/html/2509.04123)
37. [LCG: Long-Context Consistent Image Generation with Sparse Relational Attention](https://arxiv.org/html/2606.26171)
38. [Improving Character Identity Consistency in Diffusion-Based Visual Story Generation through Identity Memory and Automatic Reranking · ArXivSignals](https://arxivsignals.io/papers/2611.32383)
39. [flux-2-swift-mlx/docs/examples/TRAINING\_GUIDE.md at main · VincentGourbin/flux-2-swift-mlx](https://github.com/VincentGourbin/flux-2-swift-mlx/blob/main/docs/examples/TRAINING_GUIDE.md)
40. <https://raw.githubusercontent.com/VincentGourbin/flux-2-swift-mlx/HEAD/SKILL.md>
41. [Bug: LoRA training crashes at step 0 for FLUX.2 klein and Z-Image on Apple Silicon (ccv\_nnc\_swish\_mul\_mps assertion) · Issue #114 · drawthingsai/draw-things-community · GitHub](https://github.com/drawthingsai/draw-things-community/issues/114)
42. [FLUX.2 Klein 4B on M1 Max: 1024px in 30 to 40 seconds with mflux and iris.c, no H100 required](https://lilting.ch/en/articles/flux2-klein-4b-mflux-iris-m1-max)
43. [Flux.2 — Klein: Setup and Parameters — 3DWRKSHP](https://3dwrkshp.com/ai-flux2-klein.html)
44. [README.md · aydin99/FLUX.2-klein-4B-int8 at main](https://huggingface.co/aydin99/FLUX.2-klein-4B-int8/blob/main/README.md)
45. [Qwen-Image-Layered: What It Does + a No-Install Option](https://kenerateai.com/qwen-image-layered)
46. [FLUX 3 Klein explained: price, hardware, license, and verdict](https://www.eesel.ai/blog/flux-3-klein)
47. [OpenAI Terms of Use, as read on 2026-12-09](https://ai.info/policies/openai/terms-of-use/2026-12-09)
48. [EU terms of use - December 11, 2024](https://openai.com/policies/dec-2024-eu-terms/)
49. [Can you train on AI outputs? What provider terms say](https://infro.io/blog/distillation-terms-of-service-model-outputs)
50. [Train a FLUX 3 Klein Style LoRA: BFL's Official Guide](https://artrealmai.com/article/bfl-flux-3-klein-lora-guide-ai-toolkit-style-lora)
51. [diffusers/examples/dreambooth/README\_flux2.md at main · huggingface/diffusers · GitHub](https://github.com/huggingface/diffusers/blob/main/examples/dreambooth/README_flux2.md)
52. [FLUX.2 \[klein\] Training - Black Forest Labs](https://docs.bfl.ml/flux_2/flux2_klein_training)
