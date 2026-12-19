# Local, Specialized AI Image Generation for Recurring Comic Characters

## Executive conclusion and visual-access limitation

This report follows the detailed research brief in the attached file. fileciteturn0file0 Research was conducted against sources available on **12 December 2026**.

I could reach the public **Dev Panda and Vibe Dragon** Substack landing page, which identifies the publication as *Dev Panda and Vibe Dragon* by Anuj Sadani, but Substack exposed no readable page lines or comic-media metadata to the browsing tool. citeturn255184view0 I also searched specifically for indexed posts and public illustrations. The text search returned no indexed Dev Panda/Vibe Dragon posts, and image search instead surfaced unrelated *Big Panda and Tiny Dragon* artwork. I therefore **could not responsibly inspect the actual comic illustrations** and have not inferred their visual style from those unrelated images. Any recommendation below that depends on the exact linework, colouring, body proportions or character complexity should therefore be validated against a small sample of the real artwork before committing to a model.

The strongest answer to the central question is: **do not train a 100M–1B generator from scratch as the production system.** On an M5 Pro MacBook Pro with 24 GB unified memory, the best current production route is a **4–6B open-weight base model plus small character/style LoRAs, reference-conditioned editing, deterministic panel layout and deterministic typography**. The best starting point is **FLUX.2 [klein] 4B Base** if unrestricted commercial use is important: its image transformer is 4B, the weights are Apache-2.0, the base checkpoint is explicitly intended for fine-tuning, generation/editing are unified, and the distilled 4B sibling is exceptionally practical for local inference. citeturn520693search0turn520693search1turn520693search3turn520693search4

A second, technically more capable production candidate is **FLUX 3 Image Klein Base**, released 15 October 2026. It has a 5.6B image transformer, supports generation, editing, up to ten references and bounding-box layout control, and has released base/distilled weights and LoRA recipes. Its commercial licence is less clean: the FLUX Kommunity License permits free commercial use only below a stated US$5 million annual-revenue threshold. citeturn245022search0turn245022search2turn245022search3 For a publication whose future business model is not yet known, Apache-2.0 FLUX.2 4B is therefore the safer default.

A genuinely sub-billion model is now technically plausible. **DreamLite/DreamLite2 at 0.39B** and **Sana at 0.6B** demonstrate that modern compression, latent downsampling, distillation and compact backbones can generate credible 1024-pixel images. DreamLite reports 0.39B parameters, unified generation/editing and roughly three-second 1024² mobile generation; Sana 0.6B combines a 32× autoencoder with a linear DiT and was designed explicitly for laptop-class deployment. citeturn850854search4turn850854search6turn928722academia11turn149140academia8 But that does **not** establish that a 300M–1B model trained on 50–1,000 Devpanda images will exceed a 4–10B foundation model on publication quality. The small models work because they inherit massive broad priors through pretraining, pruning and/or distillation. A narrow comic dataset can teach identity and style; it cannot cheaply recreate anatomy, perspective, object interaction, lighting, compositional knowledge and text-image alignment that required enormous upstream datasets.

The practical minimum I would target is therefore **approximately 4B backbone parameters for production today**, potentially shrinking towards **0.4–1B as an experimental student** after the 4B system has become the teacher and data generator. The small student may eventually beat larger general models on a carefully scoped **identity-consistency metric**, but it is unlikely to beat them simultaneously on unusual poses, novel props, interactions, perspective, backgrounds and semantic prompt following without teacher assistance.

## Model landscape and comprehensive comparison

Parameter counts below distinguish the **image backbone** from auxiliary components wherever primary sources make that distinction. “Runtime” means realistic working memory, not simply checkpoint size. Quantised memory figures vary with framework, activation lifetime, text-encoder unloading and VAE strategy. Where a number is not published for the exact M5 Pro, I label it as an estimate rather than converting an NVIDIA figure into a false Apple benchmark.

| Model | Release / image backbone | Architecture and total footprint | Local adaptation | References, layout, editing, text | Apple Silicon / expected 24 GB fit | Commercial status | Assessment for this comic |
|---|---|---|---|---|---|---|---|
| **FLUX.2 [klein] 4B Base / distilled** | 15 Jan 2026; **4B** rectified-flow transformer. citeturn520693search0turn520693search2 | 4B image model plus Qwen3-4B-class text encoder in BFL's implementation. Upstream download is about **15 GB** in MFLUX; BFL reports 9.2 GB VRAM for Base and 8.4 GB for distilled on its reference setup. citeturn520693search3turn680060view0 | Base explicitly released for fine-tuning; BFL documents LoRA via AI Toolkit/Diffusers; MFLUX trains FLUX.2 LoRAs. citeturn520693search4turn335155view0 | Unified T2I/editing; multi-reference. Distilled model is four steps. No native bounding boxes comparable with FLUX 3. citeturn520693search1turn520693search7 | **Excellent inference fit**. MFLUX supports q3–q8; on M4 Pro 64 GB, a small-encoder path measured 3.6 GB loaded weights at q4 and 3.7 GB 512² peak. Exact M5 Pro latency is unverified. citeturn680060view0turn680060view1 | **Apache-2.0**, including commercial use. citeturn520693search1turn520693search4 | **Best production base**. |
| **FLUX.2 [klein] 9B** | 15 Jan 2026; **9B**. citeturn520693search1 | 9B transformer plus Qwen3-8B text encoder; MFLUX upstream download about 32 GB. citeturn520693search6turn680060view0 | Base trainable; local LoRA possible, but memory substantially higher. citeturn520693search4 | Same unified generation/edit/reference strengths; 9B-KV variant accelerates reference editing. citeturn680060view0 | Quantised inference feasible; local training on 24 GB is a poor fit. BFL cites ~22 GB NVIDIA VRAM for 9B training. citeturn520693search4 | **Non-commercial weights** without separate licence. citeturn520693search1turn520693search9 | Quality benchmark, not preferred production base. |
| **FLUX 3 Image Klein Base / distilled** | 15 Oct 2026; **5.6B** image transformer. citeturn245022search0 | Qwen3-VL-4B-Instruct is separate; full unquantised ecosystem is large because the prompt upsampler and auxiliaries are substantial. Reference repo says fast model + prompt upsampler download is ~52 GB. citeturn245022search3turn245022search6 | Base checkpoint and LoRA recipes released. citeturn245022search0turn245022search1 | **Up to ten reference images**, generation/editing in one model, bounding-box layouts, up to 4K. Distilled = 16 steps. citeturn245022search0turn245022search2 | MFLUX implements it; quantised variants exist. A 24 GB Mac should run quantised inference, but I found no authoritative M5 Pro 24 GB benchmark. citeturn651921search0 | FLUX Kommunity: free commercial use under **US$5m annual revenue**, larger deployments need licensing. citeturn245022search0 | **Best feature set**, especially spatial composition. |
| **Iris-3B / Iris-3B Turbo** | Oct 2026; **3B**. citeturn214380search3turn214380search5 | Pixel-space rectified-flow transformer, no VAE; frozen **Qwen3-VL-4B** text encoder, so roughly 7B parameters resident if both are kept. Base checkpoint ~12 GB; Turbo ~6 GB. citeturn214380search3turn214380search5 | Full training/fine-tuning code released; community rank-64 Turbo LoRA exists. citeturn214380search3 | T2I only in core release; no unified reference editing. Pixel-space may preserve graphic edges better but flat areas can show grain. citeturn214380search3 | Official code says CUDA is required; MFLUX has subsequently ported Iris inference/training support, but this is community Apple support rather than upstream. citeturn214380search5turn651921search0 | **Apache-2.0** for code and weights; Qwen text encoder also identified as Apache-2.0. citeturn214380search4 | Excellent research candidate; weaker production tooling for reference consistency. |
| **MOSS-Image Base/SFT** | 16 Oct 2026; **5B** DiT. citeturn272001search0turn272001search4 | 5B generator; long-prompt architecture. Exact all-component total is not cleanly stated in the primary model card I found. | Full/LoRA/LyCORIS training implementation exists; KohakuMossTrainer advertises CPU offload and adapter training down to 6 GB NVIDIA/Intel VRAM. citeturn272001search0 | **JSON layout with bounding boxes**, strong text placement, long prompts. Current public checkpoints are primarily T2I/layout, not a full reference-ID editor. citeturn272001search0turn272001search4 | MFLUX support exists. Quantised 24 GB inference should be viable; exact M5 Pro performance unverified. citeturn651921search0 | **Apache-2.0** weights/code. citeturn272001search2turn272001search4 | Very attractive for **panel/layout/typography**, less complete for character references. |
| **LLaDA-Image / Turbo** | 4 Sep 2026; **6B** unified image model. citeturn272001search5turn272001search6 | Unified diffusion family; BF16 and FP8 checkpoints; Turbo uses Twin-DMD in 2–4 steps. citeturn272001search5 | Training recipes are publicly described/released, unusually valuable for research. citeturn272001search5turn272001search6 | T2I, VQ-conditioned generation, reference editing and bilingual text. citeturn272001search5 | No mature first-party Apple path found; likely PyTorch/MPS experimentation rather than a production MLX stack today. | Licence needs checking at deployment time; repo describes it as fully open but I did not obtain a sufficiently explicit primary licence passage in this search to classify commercial status safely. | Strong academic baseline, not first production choice. |
| **Z-Image Base / Turbo** | Turbo 26 Nov 2025; Base weights 27 Jan 2026; **6B**. citeturn850854search1 | Single-stream S3-DiT. Base is 28–50 steps; Turbo 8 steps. citeturn850854search0turn850854search1 | Base is explicitly described as easy to fine-tune; Turbo not recommended for fine-tuning. citeturn850854search0 | Strong T2I, prompt following and text; Omni-Base/Edit were still listed as “to be released” on the official repo excerpt, so do not count those unreleased variants as available. citeturn850854search1 | Mature MFLUX support, quantisation and LoRA; good Mac candidate. citeturn651921search0turn680060view1 | **Apache-2.0**. citeturn850854search2 | Good alternative to FLUX.2 if its aesthetics suit the comic. |
| **Qwen-Image-2.1** | 20 Sep 2026; **7B visual generator**. citeturn891208search0turn891208search3 | 32-layer single-stream DiT plus Qwen3-VL-class encoder; total working footprint materially exceeds 7B. | LoRA supported in community Apple tooling including MFLUX/Draw Things. citeturn651921search0turn651921search4 | Up to **ten references**, local/masked editing, identity preservation, RGBA/transparent generation, improved typography. citeturn891208search0 | MLX implementation exists; third-party 4-bit setup reports about 14 GB free memory requirement. citeturn928722search3turn928722search4 | **Non-commercial research licence unless separately licensed**; licence also imposes attribution for downstream AI models trained from outputs/materials. citeturn891208search1 | Technically superb, **not default for monetisation**. |
| **Ideogram 4.6 dev** | 9 Dec 2026; **9.3B** generator. citeturn891208search4 | 9.3B single-stream flow DiT plus Qwen3-VL-8B; downloads: BF16 38 GB, FP8 21 GB, NF4 14 GB including auxiliaries/magic-prompt LoRA. citeturn891208search4turn891208search5 | Open weights and code, but this release is mainly an inference/editing proposition; not my first local-fine-tune target. | Strong generation, reference editing and typography. citeturn891208search4 | FP8 may fit 24 GB, but M5 execution is not as cleanly documented as FLUX/MFLUX. | Weight licence permits commercial use only while total annual revenue including affiliates is **under US$1m**; hosted API provision is excluded. citeturn891208search4turn891208search6 | Useful reference/edit quality baseline; licence ceiling is awkward. |
| **Anima** | 2026; **2B** generator. citeturn214380search1 | Derived from NVIDIA Cosmos-Predict2-2B T2I; focused on anime/non-photorealistic illustration. Base, Aesthetic and Turbo variants. citeturn214380search1 | Base is explicitly the recommended LoRA target; MFLUX lists training support. citeturn214380search1turn651921search0 | T2I, strong stylised illustration bias; not a unified identity-reference editor. | **Very good fit** in memory; MFLUX-native. | Current weights use a **CircleStone non-commercial licence**. citeturn214380search1 | Potentially excellent stylistically, blocked for commercial production. |
| **Sana 0.6B / 1.6B / Sana 1.5** | Original paper Oct 2024; later checkpoints through 2025; **0.6B, 1.6B, 4.8B**. citeturn149140academia8turn149140search0 | 32× compressed latent space + linear DiT + small decoder-only language model. citeturn149140academia8 | Official repo and Diffusers LoRA support; published training requirement around **32 GB** for their reference tests. citeturn149140search0turn149140search3 | Primarily T2I; weaker reference/edit tooling than newer unified models. | 0.6B/1.6B inference easily within 24 GB; official guide quotes 9/12 GB inference on tested A100 configuration, <8 GB with 4-bit. citeturn149140search3 | Model card identifies Apache-2.0, while its Gemma encoder brings additional terms. citeturn149140search4 | **Best proven sub-billion foundation** for experimentation. |
| **Sana-Sprint 0.6B** | 2025; **0.6B**. | Continuous-time consistency distillation / one-step-family model; same small Sana backbone. citeturn149140search5 | Teacher/base exists, but distilled checkpoints are less ideal than undistilled weights for identity LoRA training. | T2I only. | Excellent inference footprint. | Apache-2.0 model card with Gemma encoder terms. citeturn149140search5 | Useful speed baseline, not primary training target. |
| **DreamLite / DreamLite Mobile** | Announced Mar 2026; code Apr, later weights; **0.39B** U-Net. citeturn850854search4turn850854search6 | Pruned mobile U-Net, latent spatial concatenation, Qwen3-VL encoder; Base 28 steps, Mobile 4. citeturn850854search6turn850854search7 | Project now documents LoRA fine-tuning, although its initial release plan lagged inference. citeturn850854search5turn850854search6 | Unified T2I and instruction editing; no evidence of mature multi-character identity-reference conditioning comparable to FLUX 3/Qwen 2.1. | Very small; community low-VRAM path runs Base 1024² on 4 GB GPUs. MFLUX lists inference but not training. citeturn850854search4turn651921search0 | **CC BY-NC 4.0 weights / research-only**. citeturn850854search5turn850854search6 | Best 0.39B proof that tiny works; **not commercially usable**. |
| **DreamLite2** | Paper 8 Dec 2026; **0.39B hybrid DiT**. citeturn928722academia11 | 32× effective downsampling, hybrid linear/full attention, multi-teacher on-policy distillation; reports 1.93 s generation / 2.78 s single-image edit at 1024² on iPhone 17 Pro. citeturn850854search8 | **No released training implementation/weights were verified in this research as of 12 Dec 2026.** | Paper claims unified generation plus single/multi-image editing. citeturn928722academia11 | Architecture is highly relevant to future Apple deployment, but paper claims are not equivalent to deployable weights. | Unknown until weights/licence release. | Watch closely; **announced research, not a POC dependency**. |
| **SeFi-Image 1B** | 21 Jun 2026; **1B** variant plus 2B/5B family. citeturn928722academia10 | “Semantic-first diffusion”; released base/turbo/RL variants according to official model card. citeturn928722search1 | Base checkpoints intended for fine-tuning. citeturn928722search1 | T2I with bilingual text rendering; less mature identity/reference ecosystem. | Should fit 24 GB easily; no robust MLX benchmark found. | Licence requires model-card review before commercial deployment; I found gated access but insufficient primary licence text to call it permissive. | Interesting **1B research target**, behind Sana in ecosystem maturity. |
| **PixArt-Σ** | 2024; **0.6B** DiT. | 0.6B generator but **T5 + SDXL VAE listed at ~4.5B**, illustrating why “backbone parameters” alone can mislead. citeturn149140search6 | Training source exists in the repo; established research baseline. | T2I only; older control stack. | Inference fits easily; not a state-of-the-art Mac production choice. | Repo Apache-2.0. citeturn149140search7 | Useful small-model baseline, not final system. |

The central comparison is not simply “0.6B versus 4B”. Several nominally small models depend on surprisingly large text encoders. Iris is a 3B image model plus a 4B Qwen3-VL encoder; FLUX 3 Klein is 5.6B plus Qwen3-VL-4B; Ideogram 4.6 is 9.3B plus Qwen3-VL-8B. citeturn214380search4turn245022search6turn891208search4 For a 24 GB unified-memory machine, the operational architecture—encoder lifetime, caching, quantisation, VAE design and whether references are cached—matters at least as much as the headline image-backbone count.

A particularly useful FLUX.2 optimisation for this machine is MFLUX's experimental **small text encoder**: it can substitute a Qwen3-0.6B encoder plus 220M adapter for the normal 4B encoder. On an M4 Pro test, loaded weights fell from 16.0 to 10.0 GB in BF16, 8.6 to 5.8 GB at q8 and 4.6 to 3.6 GB at q4; 1024² four-step generation improved from about 27 to 20 seconds in that specific test. The trade-off is shorter prompt capacity and some semantic/style drift. citeturn680060view0 That is exactly the kind of optimisation appropriate for a constrained comic vocabulary once prompts have been converted to a controlled storyboard schema.

## Character identity, multi-character leakage and the small-model hypothesis

Current research strongly supports the proposition that **identity consistency is not solved merely by increasing generator size**. A 2026 stress-test benchmark on multi-subject personalisation reports “catastrophic identity collapse”: visual attributes bleed between subjects, or one identity dominates and gets cloned when multiple personalised subjects interact. citeturn529566search2 DisenID similarly describes background–subject leakage, attribute leakage and identity loss as persistent multi-concept problems. citeturn529566search5 This matters directly for Devpanda and Vibe Dragon: two stylised recurring characters in the same panel are harder than one character generated independently, especially when they touch, overlap, exchange props or cross screen positions.

Recent work is moving from a single global “identity embedding” toward **explicit assignment and routing**. ByteDance's UMO formulates multi-identity preservation as a global multi-to-multi matching problem and applies reinforcement learning to reduce identity confusion; the authors released checkpoints, inference/evaluation code and ComfyUI workflows for UMO variants. citeturn529566search1 Concept-to-Appearance Guidance similarly separates conceptual identity from low-level appearance and masks attention so text tokens attend only to corresponding reference regions, explicitly attacking incorrect subject/reference binding. citeturn529566academia10 These approaches are more relevant to a two-character comic than generic “high image quality” benchmarks.

Sequential consistency also remains an active problem rather than a solved property of modern foundation models. A November 2026 visual-story study combines LoRA, ControlNet, IP-Adapter-style conditioning, identity memory and Best-of-K reranking because individual diffusion generations still drift in facial traits, clothing and proportions across frames. citeturn529566academia9 IdentityStory uses iterative identity discovery and a second re-denoising pass to re-inject identity into sequential images, including multi-character combinations. citeturn529566search4turn529566academia11 The engineering implication is important: **generate → validate → repair** is currently more reliable than expecting one pass to preserve every identity.

For cartoon characters, face-recognition-based methods are also less applicable than they are for human portraits. The useful signals become silhouette, colour regions, clothing, ears/horns/tail geometry, accessory placement and learned DINO/CLIP-like visual embeddings. That strengthens the case for **character-specific LoRAs plus reference images and spatial masks**, rather than relying only on face-ID adapters.

### Can a 300M–1B specialised model beat a 10–30B general model?

On a carefully bounded metric, **yes, plausibly**. If “better” means “Devpanda's face, body markings and clothes are correct in 95% of familiar poses,” a specialised small model can allocate nearly all of its effective capacity to one visual manifold, while a 20B generalist must represent every object/style/domain it was trained on. DreamLite at 0.39B and Sana at 0.6B demonstrate that surprisingly small visual backbones can preserve broad generative capability when their upstream priors are strong. citeturn850854search6turn149140academia8

But the stronger claim—**better publication-quality comic generation overall**—is unsupported. Novel scenes require knowledge outside the comic training set: a server rack, a Kubernetes dashboard, a courtroom, a dragon plugging a GPU into a power strip, accurate hand-object interaction, unusual camera angles, an office cafeteria and hundreds of other semantic combinations. A 500-image comic dataset cannot teach all of that. DreamBooth's success with 3–5 images works precisely because it binds a new identifier into a pretrained model that already possesses those world priors. citeturn223437academia8turn223437search0

There is also an important distinction between **genuine distillation** and **synthetic-data training**. Training a small model on a million images generated by a teacher is synthetic-data imitation. Distillation additionally transfers a teacher's distribution, score, trajectories, logits or intermediate behaviour through an explicit teacher-student objective. Iris Turbo's TDM process, Sana-Sprint's consistency distillation and DreamLite2's on-policy multi-teacher distillation are actual examples of distillation rather than merely using teacher-generated pictures. citeturn214380search3turn149140search5turn928722academia11 For an experimental tiny Devpanda model, a proper distillation objective is much more scientifically interesting than “make 10,000 teacher comics and train on them”.

The most credible compression path is therefore:

```text
large/open general teacher
        │
        ├── semantic/world knowledge
        ├── pose / interaction diversity
        └── hard-scene synthetic examples
        ▼
4–6B comic-specialised teacher
(character LoRAs + style + refs + layouts)
        │
        ├── accepted generations only
        ├── real comic panels
        ├── identity metrics
        └── teacher trajectory / feature targets
        ▼
0.4–1B student
        │
        ├── narrow comic renderer
        └── falls back to 4–6B teacher on OOD scenes
```

That hybrid hypothesis is much stronger than attempting full training of a 300M generator from 100–1,000 comics.

For **LoRA versus full tuning**, LoRA is the clear first experiment. LoRA changes a small fraction of weights and produces adapters typically measured in tens or hundreds of megabytes rather than multi-gigabyte checkpoints; Diffusers explicitly recommends it for personalised DreamBooth-style adaptation. citeturn223437search1turn223437search3 Full tuning becomes interesting only if the target style diverges radically from the base model and sufficient training data exists. QLoRA-style quantised-base training can reduce memory, but image-generation support is model/framework-specific; one should not infer trainability from a quantised inference build.

**Textual inversion / learned embeddings** are attractive for storage but generally too weak as the sole mechanism when two characters must maintain complex non-human geometry. They are useful as stable semantic identifiers in combination with LoRA. DreamBooth-style full tuning is more expressive but easier to overfit, and it makes separate characters harder to compose. The best initial arrangement is **one style LoRA + one LoRA per character**, tested both separately and jointly. Separate adapters allow independent weighting and make it easier to diagnose identity leakage; a joint two-character adapter can later capture interactions that separate adapters fail to learn.

## Apple Silicon feasibility and toolchain

**Inference is comfortably feasible on the M5 Pro 24 GB. Local training is model-dependent and considerably harder.** Apple reports that a 24 GB M5 MacBook Pro can run a 12B FLUX-dev model at 4-bit, and that its 1024² MLX image generation was more than 3.8× faster on M5 than on the corresponding M4 test configuration. That is not a FLUX.2 benchmark, but it establishes that the M5's Neural Accelerator-enhanced GPU can handle large quantised image models efficiently. citeturn996163search1

### Framework choice

**MFLUX / MLX** is the best engineering fit for this project. MFLUX is a native MLX implementation rather than a thin MPS wrapper and currently supports FLUX.2, FLUX 3 Image Klein, Iris-3B, Z-Image, Qwen-Image 2.1, Anima and MOSS-Image, along with quantisation, LoRAs, reference editing and model-specific controls. citeturn651921search0 Its training command now supports FLUX.2 and several other families; gradient checkpointing was added specifically to lower training peak memory, although the maintainers state that FLUX.2 Klein **edit-mode** training with checkpointing fits roughly **32–36 GB Macs**, still above this 24 GB machine. citeturn651921search1turn651921search3 This is a good example of why “it runs in 4-bit” does not imply “it fine-tunes in 24 GB”.

MFLUX quantisation supports q3/q4/q5/q6/q8, and its current automatic policy chooses q6 at 24 GB. It also supports `--low-ram`, a controllable MLX cache ceiling, runtime LoRA layers or baked LoRAs, and step caching for selected long-step models. citeturn680060view1 For the comic production service, I would benchmark **q6 and q8** rather than jump immediately to q4; flat graphic line art can expose quantisation-induced detail changes more readily than photographic texture.

**Draw Things** is the strongest GUI/native alternative. Its April 2026 releases added LoRA training for FLUX.2 Klein 4B/9B, Z-Image and Qwen Image, and its later builds use Apple Neural Engine / Neural Accelerator paths on M4/M5. citeturn651921search4turn996163search7 It is attractive for rapid visual experimentation and local LoRA training without maintaining Python environments. Its community documentation also makes the correct practical point that a carefully selected small dataset can outperform a large noisy one for LoRA personalisation. citeturn651921search5

**PyTorch MPS** should be the compatibility fallback, not the primary fast path. It lets Diffusers training scripts run with many models before native MLX ports exist, but model-specific kernels, quantisation and training paths tend to lag CUDA. **ComfyUI** remains excellent as the orchestration layer: FLUX 3, MOSS, Anima and many consistency/control workflows have day-one or community nodes, while Draw Things/MFLUX can remain the execution backend. FLUX 3 and MOSS explicitly shipped ComfyUI support. citeturn245022search0turn272001search0

**Core ML / Swift / Core AI** become relevant once the model is frozen for deployment. Apple's 2026 Core AI framework is explicitly designed for on-device model loading, specialisation, stateful execution and fine-grained inference-memory control. citeturn651921search10 It is less attractive for the exploratory training stage because the open-source image-model ecosystem, LoRA adapters and reference-conditioning research currently move much faster in MLX/Diffusers/ComfyUI.

### Memory and latency expectations

There is no sufficiently trustworthy published benchmark I found for **exactly an M5 Pro 24 GB MacBook Pro running the shortlisted 2026 models**, so the following is an engineering expectation, not measured truth:

| Model / path | 24 GB feasibility | Expected 1024² production behaviour |
|---|---|---|
| FLUX.2 Klein 4B distilled q6/q8 | Very comfortable | Likely the best latency/quality production point. BFL's distilled checkpoint is four steps; MFLUX's measured M4-Pro experiments show four-step 1024² jobs in the tens-of-seconds range, while M5 should materially improve compute-bound stages. citeturn520693search3turn680060view0turn996163search1 |
| FLUX.2 Klein 4B Base | Comfortable inference; training tight | 50-step inference is much slower; use it for LoRA training then apply adapters to distilled checkpoint only after compatibility testing. BFL reports ~17 seconds for Base on an RTX 5090 versus ~1.2 seconds for distilled, illustrating the step-count cost. citeturn520693search3 |
| FLUX 3 Klein 5.6B quantised | Fits | Distilled 16 steps; more expensive than FLUX.2 but much stronger layout/reference feature set. citeturn245022search1 |
| Iris Turbo 3B + 4B text encoder | Fits with careful loading | Four-step transformer but pixel-space compute is substantial; no authoritative Mac number. |
| Anima 2B | Easy | Particularly attractive if actual comic style is anime/cartoon-like, licence aside. |
| Sana 0.6B/1.6B | Easy | Excellent research/latency baseline; official reference reports 9–12 GB inference before aggressive quantisation. citeturn149140search3 |
| DreamLite 0.39B | Extremely easy | Community implementation runs Base at 1024² on 4 GB GPUs; model itself reports mobile-class latency. citeturn850854search4turn850854search6 |
| Qwen-Image-2.1 q4 | Fits but comparatively heavy | Third-party MLX deployment recommends ~14 GB free memory. citeturn928722search4 |
| Ideogram 4.6 FP8 | Marginal but plausible | 21 GB download including components leaves little room for activations in a naïve implementation; aggressive component unloading is required. citeturn891208search5 |

For **training**, the 24 GB machine is suitable for small-model LoRA experiments and possibly tightly optimised 4B FLUX.2 **text-to-image** LoRA work, but it should not be treated as a guaranteed 4B edit-training workstation. MFLUX itself says its gradient-checkpointed FLUX.2 Klein edit training fits around 32–36 GB and runs roughly 30% slower with checkpointing. citeturn335155view0 BFL's CUDA guidance says Klein 4B can LoRA train with 12 GB VRAM plus 32 GB system RAM, but unified Apple memory and MLX training graphs behave differently, so that NVIDIA result cannot simply be mapped to “12 GB on Mac”. citeturn520693search4

A sensible local-training hierarchy is therefore: **Sana/DreamLite/Anima-scale experiments locally → FLUX.2 4B LoRA locally if it fits → one-time 24–48 GB CUDA cloud training if it does not → all inference local.**

## Dataset design and comic-specific training strategy

The most valuable training-data operation is **not increasing image count; it is decomposing the existing publication into clean visual concepts**. Published comic panels should be retained as provenance/reference material, but a training corpus should ideally contain **text-free character crops, whole-character poses, clean panel art, backgrounds and interaction pairs separately**. Speech bubbles and captions should be stripped from the generative target wherever possible because reliable typography is better handled deterministically. If the model sees dialogue text embedded in every training image it can learn spurious correlations between character poses and noisy pseudo-letterforms.

DreamBooth originally demonstrated subject binding with only a few images, and the released DreamBooth dataset typically uses 4–6 varied views per subject. citeturn223437academia8turn223437search2 That is sufficient to teach *recognisability*, not a robust comic production distribution. A recurring illustrated character needs deliberate coverage across pose, expression, viewpoint, scale, occlusion and interaction.

| Usable images | What it can realistically achieve | Recommended use |
|---|---|---|
| **10** | Proof that a base model can learn the character token; severe overfit risk. DreamBooth/LoRA literature supports few-shot identity learning, but diversity will be poor. citeturn223437search0turn223437search3 | 6–8 clean solo references + 2 held-out validation images. Train separate character LoRAs only. |
| **25** | Enough for a competent character LoRA if poses and views are deliberately varied. | ~15 solo full-body/half-body, 5 expression close-ups, 5 unusual views/props. Hold out 4–5. |
| **50** | Good practical minimum for publication experiments. | ~30 individual character frames, 10 high-expression/foreshortened frames, 10 interactions/background variants. |
| **100** | Strong character adapter with enough variation to reduce memorisation. | 50–60 solo identity images, 20 pose/extreme-angle images, 20 multi-character or environmental scenes. |
| **500** | Enough to train a joint character+style adapter seriously and to begin tiny-model/domain-adaptation experiments. | Stratify by character, angle, expression, environment and interaction; reserve ~10–15% validation/test. |
| **1,000** | Useful for full domain adaptation of a small backbone or teacher-student distillation experiments, but still tiny for training a broad T2I foundation model from scratch. | Combine real approved art with carefully audited synthetic pose/interactions and hard negatives. |

The key is **coverage rather than duplication**. For each recurring character I would create a canonical reference sheet with front, rear, left/right profile, front three-quarter, rear three-quarter, standing, sitting, walking, pointing, typing, holding common props and at least 12 expressions. The reference sheet should record invariant attributes—head shape, ear/horn geometry, limb proportions, tail, colour values, clothing, logo/accessories—and explicitly identify which attributes are allowed to vary.

For two-character scenes, deliberately include a **balanced interaction matrix**:

```text
             Panda left   Panda right   overlap   touching   occluded
Dragon left      ✓             —           ✓         ✓          ✓
Dragon right     —             ✓           ✓         ✓          ✓
front/back       ✓             ✓           ✓         ✓          ✓
size changes     ✓             ✓           ✓         ✓          ✓
prop transfer    ✓             ✓           ✓         ✓          ✓
```

This is important because multi-subject research shows that identity failures become much more severe under interaction and occlusion. citeturn529566search2turn529566search1 A dataset containing only two characters standing side-by-side will give deceptively good validation results.

Captions should be **structured and identity-explicit**, for example:

```text
<devpanda> on the left, three-quarter view, seated at a laptop,
annoyed expression, right paw pointing at screen.
<vibedragon> on the right, standing, laughing, wings folded.
office desk, medium shot, flat comic illustration, clean outlines.
```

Do not replace every caption with generic `"a panda and dragon"`. The rare identifiers are precisely what LoRA/DreamBooth-style personalisation binds to visual identity. citeturn223437academia8 Keep pose, expression, camera and environmental attributes in ordinary language so they remain compositional.

For **augmentation**, avoid transformations that redefine identity. Horizontal flips are safe only if the design is left/right symmetric; asymmetric badges, scars, horns or clothing should not be flipped blindly. Colour jitter should be very mild if palette is part of brand identity. Crop/scale augmentation is useful, but do not cut off recurrent identity features. Synthetic augmentation should target **missing coverage**, not merely inflate the file count.

Use at least three data partitions: training, **identity validation**, and **story-composition test**. The last set should contain prompts never represented directly in training—crossed positions, unusual expressions, rare props and interacting poses. Pure CLIP similarity is inadequate. Evaluate at minimum: character embedding similarity, silhouette/key-colour similarity, human pass/fail identity judgement, prompt adherence, pose adherence, pairwise identity leakage and panel-to-panel consistency. The November 2026 story-consistency work's use of CLIP and DINO-like similarity plus reranking is a good starting pattern. citeturn529566academia9

Separate adapters should be the first experiment:

```text
Base model
 ├─ LoRA: devpanda_identity
 ├─ LoRA: vibedragon_identity
 └─ LoRA: publication_style
```

Then compare that with:

```text
Base model
 └─ LoRA: devpanda_vibedragon_joint
       ├─ both identities
       ├─ interaction patterns
       └─ house style
```

The separate configuration is easier to maintain and reweight. The joint adapter may reduce leakage when the two characters frequently co-occur, but it can also entangle them. The experiment should be decided empirically on held-out interaction prompts, not by intuition.

## Ranked shortlists and competing system architectures

### Rankings

**Best overall comic generation quality:** **FLUX 3 Image Klein** → Qwen-Image-2.1 → Ideogram 4.6 dev → FLUX.2 Klein 9B/4B → MOSS-Image. FLUX 3 combines high-quality generation, unified editing, ten references and explicit bounding-box control in a 5.6B generator; its own evaluation claims leading open-weight quality, though those comparative Elo claims are vendor-reported rather than independent. citeturn245022search0turn245022search2

**Best recurring-character consistency:** **FLUX 3 Image Klein + reference images + per-character LoRAs** → Qwen-Image-2.1 reference/edit pipeline → UMO-enhanced multi-ID research workflow → FLUX.2 Klein multi-reference + LoRAs → IdentityStory-style repair pipeline. Qwen 2.1 and FLUX 3 support up to ten references, while UMO is specifically designed around multi-identity confusion. citeturn891208search0turn245022search0turn529566search1

**Best for local fine-tuning on 24 GB Apple Silicon:** **FLUX.2 Klein 4B Base** → Anima 2B Base → Sana 0.6/1.6B → Z-Image Base → FLUX 3 Klein Base. FLUX.2 has the strongest combination of first-party fine-tuning intent, MFLUX training support, quantisation and permissive commercial terms; nevertheless, 24 GB remains tight enough that cloud fallback should be part of the design. citeturn520693search4turn335155view0

**Best sub-billion candidate:** **Sana 0.6B** → DreamLite 0.39B → SeFi-Image 1B → PixArt-Σ 0.6B. Sana wins because the weights, training ecosystem and LoRA path are mature; DreamLite is more modern and can edit, but its weights are non-commercial. citeturn149140search0turn149140search3turn850854search6 DreamLite2 may become the best research candidate once weights and training code are actually released. citeturn928722academia11

**Best reference-based generation without training:** **FLUX 3 Image Klein** → Qwen-Image-2.1 → FLUX.2 Klein → Ideogram 4.6 dev. The first two allow numerous reference images and unified editing; FLUX 3 adds bounding-box layout. citeturn245022search2turn891208search0

**Best commercially viable:** **FLUX.2 Klein 4B** → Z-Image → MOSS-Image → Sana. FLUX.2 4B, Z-Image and MOSS are Apache-2.0 at the weights level according to their respective official sources. citeturn520693search4turn850854search2turn272001search4 FLUX 3 is commercially attractive but has a revenue threshold; Qwen-Image-2.1, Anima and DreamLite are not acceptable defaults for a monetised publication under their current public licences. citeturn245022search0turn891208search1turn214380search1turn850854search6

**Best balance of quality, speed, memory and maintainability:** **FLUX.2 Klein 4B Base for training + FLUX.2 Klein 4B distilled for production**, augmented with deterministic composition. This combination is smaller and more licence-stable than most frontier alternatives, has a native Apple implementation, four-step production inference, multi-reference editing and active LoRA tooling. citeturn520693search1turn651921search0

### Pragmatic architecture: character LoRAs on FLUX.2

```text
local LLM
   │
   ▼
Storyboard JSON
   │
   ├── prompt
   ├── pose / expression
   ├── character IDs
   └── panel geometry
   ▼
FLUX.2 Klein 4B
   ├── Devpanda LoRA
   ├── VibeDragon LoRA
   └── Style LoRA
   │
   ▼
2–4 candidate images
   │
   ▼
identity / layout validator
   │
   ├── accept
   └── regenerate / edit
   ▼
deterministic bubbles + type
```

**Complexity:** low–medium. **Hardware:** 24 GB Mac is strong for inference; LoRA training may fit depending on resolution/configuration, with cheap CUDA cloud fallback. **Expected quality:** high. **Main weakness:** spatial binding between two characters is still probabilistic. This architecture has the best chance of becoming useful quickly.

### Advanced architecture: reference conditioning plus deterministic composition

```text
story LLM
   │
   ▼
structured storyboard
   │
   ├── panel rectangles
   ├── character bounding boxes
   ├── poses
   ├── refs
   ├── props
   └── dialogue
   ▼
FLUX 3 Klein / FLUX.2 editor
   │
   ├── reference sheet: Devpanda
   ├── reference sheet: VibeDragon
   ├── optional pose maps / masks
   └── background plate
   ▼
layer-separated render
   │
   ├── background
   ├── character A
   ├── character B
   ├── foreground props
   └── shadows/effects
   ▼
SVG/Canvas compositor
   │
   ├── exact bubbles
   ├── fonts
   ├── panel gutters
   └── branding
   ▼
identity validator + cache
```

**Complexity:** medium–high. **Hardware:** 24 GB is adequate for inference; FLUX 3 quantised or FLUX.2 4B. **Expected quality/reliability:** highest. This deliberately avoids asking the image generator to do tasks it is bad at—typography, exact panel geometry and unchanged repeated objects. FLUX 3's released bounding-box interface makes this design particularly natural. citeturn245022search2turn245022search3

This architecture should also maintain an **approved-asset cache**. A canonical “Devpanda at laptop, side view” need not be regenerated every time. Retrieve and transform a clean asset whenever the requested pose already exists; generate only novel poses or environments. For a comic with recurring environments, deterministic reuse is a feature, not a compromise.

### Experimental architecture: tiny specialised renderer

```text
           4–6B comic teacher
              /         \
     real comic art    accepted synthetic scenes
              \         /
               curated 5k–100k examples
                      │
           trajectory / feature /
            image distillation
                      │
                      ▼
             0.4–1B student
                      │
       ┌──────────────┴───────────────┐
       │                              │
 familiar scene                 OOD confidence low
       │                              │
 local tiny render             fallback to teacher
```

Start with **Sana 0.6B** or, once commercial licensing permits, a DreamLite-like 0.39B architecture rather than designing the network from scratch. Sana's 32× compressed latent architecture is particularly attractive for this experiment because low spatial-token counts reduce both memory and compute. citeturn149140academia8

The training set should eventually be much larger than the original comics—not because the characters need thousands of images, but because the student needs adequate coverage of **scene transformations**. The 500–1,000 real/approved images can seed the identity manifold; the 4–6B teacher can create tens of thousands of controlled pose, prop and background combinations. Genuine trajectory/feature distillation should then be compared against ordinary synthetic supervised training. The research question is whether the former preserves compositional competence at lower parameter counts.

## Reproducible proof of concept, costs, licensing and research opportunities

### Proof of concept

Use **FLUX.2 Klein 4B Base** as the first training checkpoint and the distilled **FLUX.2 Klein 4B** as the local production checkpoint. Both 4B variants are Apache-2.0, and BFL explicitly recommends Base for fine-tuning. citeturn520693search1turn520693search4

Install an isolated MLX stack:

```bash
brew install uv
uv venv --python 3.12
source .venv/bin/activate
uv pip install -U mflux
```

MFLUX documents installation through `uv` and exposes `mflux-train`, FLUX.2 generation/editing and quantisation commands. citeturn651921search0turn335155view0

Prepare:

```text
comic-ai/
├── data/
│   ├── devpanda/
│   │   ├── 0001.png
│   │   ├── 0001.txt
│   │   └── ...
│   ├── vibedragon/
│   ├── style/
│   └── joint/
├── refs/
│   ├── devpanda_reference.png
│   └── vibedragon_reference.png
├── eval/
│   ├── identity_prompts.jsonl
│   ├── interaction_prompts.jsonl
│   └── sequence_prompts.jsonl
├── configs/
├── adapters/
├── generations/
└── benchmarks/
```

MFLUX expects paired `01.png` / `01.txt`-style files for normal training. Its edit-training format instead uses `_in.txt`, `_in.png` and `_out.png` triplets. citeturn335155view0

A conservative **initial** training configuration should use the undistilled 4B base, 512–768-pixel crops, gradient checkpointing and a modest LoRA rank. MFLUX's precise config schema is version-sensitive, so begin from its shipped `training/_example/train.json` rather than treating a blog example as canonical. The supported launch command is:

```bash
uv run mflux-train \
  --config configs/devpanda-flux2-4b.json
```

and interrupted runs resume from:

```bash
uv run mflux-train \
  --resume path/to/checkpoints/0000300_checkpoint.zip
```

Those commands and the checkpoint behaviour are documented directly in MFLUX. citeturn335155view0 Enable `"gradient_checkpointing": true`; MFLUX states that it cuts peak activation memory substantially but costs around 30% step speed. citeturn335155view0

Train in this order:

1. Devpanda identity LoRA, ~25–50 best images.
2. Vibe Dragon identity LoRA, ~25–50 best images.
3. Style LoRA, 50–100 text-free panels.
4. Joint-interaction LoRA only if the separate adapters fail on two-character scenes.
5. Repeat the best run with 100+ images after the evaluation harness exists.

For baseline inference:

```bash
mflux-generate-flux2 \
  --model flux2-klein-4b \
  --prompt "Devpanda at a laptop, Vibe Dragon standing to the right, clean comic illustration" \
  --steps 4 \
  --width 1024 \
  --height 1024 \
  --seed 42 \
  --quantize 6
```

MFLUX's FLUX.2 implementation uses four steps for the distilled checkpoint and supports LoRA paths/scales and quantisation. citeturn680060view0turn680060view1 A production run with trained adapters would add:

```bash
--lora-paths \
  adapters/devpanda.safetensors \
  adapters/vibedragon.safetensors \
  adapters/style.safetensors \
--lora-scales 0.9 0.9 0.6
```

MFLUX supports multiple LoRA paths/scales and either baked or runtime adapters. citeturn335155view0 For reference-conditioned repair:

```bash
mflux-generate-flux2-edit \
  --model flux2-klein-4b \
  --image-paths refs/devpanda_reference.png refs/vibedragon_reference.png draft.png \
  --prompt "Preserve both character designs; keep Devpanda on the left and Vibe Dragon on the right; correct character identity only" \
  --steps 4 \
  --seed 42
```

FLUX.2's MFLUX editor accepts multiple image references. citeturn680060view0

Benchmark every candidate at **512² and 1024²**, reporting: cold-load time, prompt-encoding time, denoising seconds/step, VAE decode time, peak unified memory, swap used, total wall-clock latency and image hash. Test q4/q6/q8 independently. MFLUX can cap its cache with `--mlx-cache-limit-gb` and exposes low-RAM operation; these should be recorded as benchmark dimensions rather than silently enabled. citeturn680060view1

For sequence evaluation, create ~50 fixed story prompts: ten solo Devpanda, ten solo Dragon, ten side-by-side, ten overlapping/interacting, ten difficult scenes. Generate four seeds each. Score character similarity, cross-identity confusion, prompt adherence and human publication accept/reject. Select the same fixed seed set for every model version. This will give a comic-specific benchmark far more predictive than generic GenEval.

### Cloud fallback and cost

If 4B LoRA training is unstable or swaps heavily on 24 GB, rent a 24–48 GB NVIDIA GPU for a one-off run. As of 1 December 2026, Runpod listed community pricing around **US$0.50/h for RTX 3090, US$0.89/h for RTX 4090, US$0.69/h for RTX A6000, and US$1.09/h for RTX 6000 Ada**; pricing changes, so these are point-in-time figures rather than a permanent budget. citeturn223437search5 BFL describes a typical Klein LoRA as roughly 1–3 hours on a consumer NVIDIA GPU. citeturn520693search4 Even allowing for repeated experiments, cloud LoRA training is therefore likely to be **tens of dollars rather than hundreds**. Full-model distillation is a different class of experiment and can cost orders of magnitude more.

Local storage should budget substantially more than final runtime memory. FLUX.2 4B upstream weights are about 15 GB in MFLUX; keeping Base, distilled, several quantisations, caches, training checkpoints, datasets and LoRAs can easily justify **100–200 GB** of dedicated SSD space. citeturn680060view0 FLUX 3's full unquantised model ecosystem can exceed 100 GB by itself if both checkpoints and auxiliaries are retained. citeturn245022search3

### Commercial licensing rules that materially change the ranking

For a monetised comic, model-weight licensing matters more than whether a GitHub repository calls itself “open source”. **FLUX.2 Klein 4B** is Apache-2.0 and BFL explicitly says it can be used commercially without fees or approvals. citeturn520693search4 **Z-Image** and **MOSS-Image** likewise publish Apache-2.0 weight licences. citeturn850854search2turn272001search4 These are the safest foundations in the shortlist.

By contrast, **FLUX.2 9B** is non-commercial, **Qwen-Image-2.1** grants only non-commercial rights absent a separate licence, **DreamLite** weights are CC BY-NC/research-only, and **Anima** uses a non-commercial licence. citeturn520693search1turn891208search1turn850854search6turn214380search1 Ideogram 4.6 allows limited commercial use under its sub-US$1m-revenue condition; FLUX 3 Klein's Kommunity licence raises that free-use ceiling to US$5m. citeturn891208search6turn245022search0 Those are usable for some independent publications but create future migration risk.

A LoRA trained on top of a restricted model does **not** magically escape the base-model licence. Likewise, synthetic training images may carry contractual restrictions imposed by the service that generated them. Qwen's 2026 research licence is unusually explicit: if Qwen materials or outputs are used to create or improve a distributed AI model, product documentation must carry “Built with Qwen” or “Improved using Qwen”. citeturn891208search1 Before using ChatGPT-, Gemini/Nano Banana- or other proprietary-model outputs as a teacher corpus for a commercial distilled model, their current terms should be reviewed specifically for model-training/distillation rights; those terms are service-specific and can change. I did not find enough primary evidence in this research to declare all such commercial-teacher distillation permissible.

### Research and open-source opportunities

The strongest publishable research problem is **“How much foundation-model capacity is needed after visual-domain entropy collapses?”** Devpanda and Vibe Dragon provide an unusually controlled test bed: two or three identities, fixed art direction, recurring backgrounds and measurable publication standards. Existing small-model papers demonstrate efficient broad generation, while multi-subject papers demonstrate that identity composition remains difficult. citeturn149140academia8turn850854search8turn529566search2 What is missing is a controlled scaling study holding the comic domain constant.

A useful benchmark could train or adapt 0.39B, 0.6B, 1B, 2–3B, 4B and 5–6B systems on exactly the same character corpus and evaluate **identity fidelity, identity leakage, pose generalisation, environment generalisation, interaction fidelity, sequence drift, latency and energy per accepted panel**. That last metric—**cost per accepted panel**, not cost per generated image—is especially important. A tiny model that produces an image in three seconds but needs eight retries is operationally worse than a 4B model that takes fifteen seconds and succeeds on the first attempt.

A second research direction is **adapter compositionality for non-human illustrated characters**. Most identity-preservation research remains human-centric; UMO and related methods attack multi-person identity confusion, while cartoon characters may require explicit routing of non-face features such as horns, ears, tails and clothing. citeturn529566search1turn529566search8 A mask-routed LoRA system that assigns adapter updates to spatial regions could materially reduce “Panda gets Dragon's horns” failures.

A third opportunity is **identity-aware comic reranking**. Generate four cheap candidates with FLUX.2 4B, detect/segment characters, compare each crop with canonical reference embeddings and automatically select the candidate with the least cross-identity leakage. The 2026 identity-memory/reranking paper provides evidence that Best-of-K plus persistent identity memory improves sequential coherence. citeturn529566academia9 This can probably deliver more production value than another percentage point of model quality.

A fourth is **structured generative comics**: JSON storyboard → box-constrained generation → layers → deterministic SVG text. MOSS-Image already demonstrates JSON-based object/text layout, and FLUX 3 exposes bounding-box generation/edit control. citeturn272001search0turn245022search2 An open specification for character boxes, pose references, dialogue anchors, layer dependencies and revision history could make AI comic production reproducible rather than prompt-centric.

The final recommendation is therefore not a single “tiny comic model”. It is a **small reliable comic system**: **FLUX.2 Klein 4B Base + separate character/style LoRAs for training; distilled 4B for local inference; explicit reference images and edit repair; JSON/YAML storyboard; deterministic layout, speech bubbles and typography; character-consistency reranking; and an asset cache**. This stays commercially clean under Apache-2.0, fits the M5 Pro's inference budget comfortably, keeps recurring costs effectively zero, and leaves a well-defined path toward a 0.4–1B distilled student once the production pipeline itself has created the high-quality, fully labelled dataset that such a student would actually need. citeturn520693search1turn520693search4turn651921search0