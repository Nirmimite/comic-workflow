# Batch-04: Codex (GPT-image) prompts, 6 sheets + 4 two-shots

Targets what run A1 gets wrong (rear views, pure profiles, yawning, pouring), the anatomy errors seen in the
Hunyuan cells (hands, one tail, one-screen props) and two-shots with fixed left/right. None repeats an eval scene.

For each job: start a fresh image request, attach the listed reference images from `data/refs/`, paste the prompt
exactly, generate ONE image and save it under the given name in `data/incoming/codex/`. Sheets: square, as large
as Codex allows (2048 ideal). Two-shots: landscape 4:3. Then tell Claude; `scripts/intake_cells.py` cuts and queues them.

## c04-dragon-rear  (sheet, 2x2, square)

Attach: `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`, `data/refs/dragon-002-r1-armscrossed-3q.png`

Save as: `data/incoming/codex/c04-dragon-rear.png`

```
Using the attached reference images only for character identity and art style, draw ONE character sheet: a 2x2 grid of four separate drawings of the SAME character, each in its own cell, separated by wide plain ivory gutters. No grid lines, no borders, no labels, no captions. Each drawing centred in its cell at a similar scale on a plain warm-paper background, with at most a light hint of props or furniture where stated.
Character: Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Cells, left-to-right, top-to-bottom: (1) full rear view from behind, seated at a desk typing on a blank laptop, head facing away, dorsal mane and one tail visible. (2) rear three-quarter view, standing at a tall window looking out, hands clasped behind his back. (3) full rear view, walking away, relaxed stride, exactly one tail trailing behind. (4) rear three-quarter view, seated on a stool reading a blank sheet of paper held in both hands.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
```

## c04-dragon-profiles-pour  (sheet, 2x2, square)

Attach: `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`, `data/refs/dragon-002-r1-armscrossed-3q.png`

Save as: `data/incoming/codex/c04-dragon-profiles-pour.png`

```
Using the attached reference images only for character identity and art style, draw ONE character sheet: a 2x2 grid of four separate drawings of the SAME character, each in its own cell, separated by wide plain ivory gutters. No grid lines, no borders, no labels, no captions. Each drawing centred in its cell at a similar scale on a plain warm-paper background, with at most a light hint of props or furniture where stated.
Character: Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Cells, left-to-right, top-to-bottom: (1) pure right-facing profile, standing, pouring water from a plain jug into a blank mug held in the other hand. (2) pure left-facing profile, seated, sipping from a blank mug held in both hands, eyes closed, content. (3) pure left-facing profile, standing, pointing forward with one clawed finger, explaining, calm. (4) front view, standing, pouring coffee from a plain carafe into a blank mug on a desk, focused.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
```

## c04-dragon-yawn-hands  (sheet, 2x2, square)

Attach: `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`, `data/refs/dragon-002-r1-armscrossed-3q.png`

Save as: `data/incoming/codex/c04-dragon-yawn-hands.png`

```
Using the attached reference images only for character identity and art style, draw ONE character sheet: a 2x2 grid of four separate drawings of the SAME character, each in its own cell, separated by wide plain ivory gutters. No grid lines, no borders, no labels, no captions. Each drawing centred in its cell at a similar scale on a plain warm-paper background, with at most a light hint of props or furniture where stated.
Character: Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Cells, left-to-right, top-to-bottom: (1) front view, medium close-up, yawning widely, eyes squeezed shut, one clawed hand raised near the mouth. (2) three-quarter view facing left, stretching both arms overhead, sleepy, eyes half closed. (3) front view, typing with both hands on a blank keyboard, all four fingers of each claw visible, focused. (4) three-quarter view facing right, counting on the fingers of one raised claw, thoughtful.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
```

## c04-panda-profiles  (sheet, 2x2, square)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/panda-002-r2-listening-profile.png`

Save as: `data/incoming/codex/c04-panda-profiles.png`

```
Using the attached reference images only for character identity and art style, draw ONE character sheet: a 2x2 grid of four separate drawings of the SAME character, each in its own cell, separated by wide plain ivory gutters. No grid lines, no borders, no labels, no captions. Each drawing centred in its cell at a similar scale on a plain warm-paper background, with at most a light hint of props or furniture where stated.
Character: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive.
Cells, left-to-right, top-to-bottom: (1) pure left-facing profile, seated at a desk typing on a blank laptop, focused; spectacles visible in profile. (2) pure left-facing profile, walking, carrying a closed laptop under one arm, hurried. (3) pure right-facing profile, standing, drinking from a blank mug, eyes closed, relieved. (4) pure left-facing profile, standing with arms crossed, sulking; spectacles visible in profile.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
```

## c04-panda-yawn-sleepy  (sheet, 2x2, square)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/panda-002-r2-listening-profile.png`

Save as: `data/incoming/codex/c04-panda-yawn-sleepy.png`

```
Using the attached reference images only for character identity and art style, draw ONE character sheet: a 2x2 grid of four separate drawings of the SAME character, each in its own cell, separated by wide plain ivory gutters. No grid lines, no borders, no labels, no captions. Each drawing centred in its cell at a similar scale on a plain warm-paper background, with at most a light hint of props or furniture where stated.
Character: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive.
Cells, left-to-right, top-to-bottom: (1) three-quarter view facing right, standing, yawning widely with both arms stretched overhead, spectacles on. (2) pure right-facing profile, seated, yawning, covering the mouth with one paw. (3) front view, seated, very sleepy, half-closed eyes, chin propped on one paw, spectacles slipping down the nose. (4) three-quarter view facing left, standing, rubbing one eye under the spectacles with a paw, just woke up.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
```

## c04-panda-rear  (sheet, 2x2, square)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/panda-002-r2-listening-profile.png`

Save as: `data/incoming/codex/c04-panda-rear.png`

```
Using the attached reference images only for character identity and art style, draw ONE character sheet: a 2x2 grid of four separate drawings of the SAME character, each in its own cell, separated by wide plain ivory gutters. No grid lines, no borders, no labels, no captions. Each drawing centred in its cell at a similar scale on a plain warm-paper background, with at most a light hint of props or furniture where stated.
Character: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive.
Cells, left-to-right, top-to-bottom: (1) full rear view from behind, seated at a desk facing a blank monitor, hood visible, head facing away. (2) rear three-quarter view, standing at a bookshelf reaching for a plain book. (3) full rear view, walking away carrying a plain backpack on both shoulders. (4) rear three-quarter view, seated, glancing back over his right shoulder at the viewer, surprised; spectacles visible.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
```

## c04-duo-panda-left-hands-mug  (two-shot, landscape 4:3)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`

Save as: `data/incoming/codex/c04-duo-panda-left-hands-mug.png`

```
Using the attached reference images only for character identity and art style, draw ONE new single-panel illustration with exactly two characters (not a copy of any reference).
Characters: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive. Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Scene: Medium shot. Dev Panda standing on the LEFT handing a blank mug to Vibe Dragon standing on the RIGHT, who takes it with one clawed hand; Panda proud, Dragon pleasantly surprised.
Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
Landscape 4:3 image.
```

## c04-duo-dragon-left-flipchart  (two-shot, landscape 4:3)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`

Save as: `data/incoming/codex/c04-duo-dragon-left-flipchart.png`

```
Using the attached reference images only for character identity and art style, draw ONE new single-panel illustration with exactly two characters (not a copy of any reference).
Characters: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive. Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Scene: Medium wide shot. Vibe Dragon standing on the LEFT explaining at a blank flipchart; Dev Panda seated on the RIGHT taking notes on a blank notepad; Dragon patient, Panda attentive.
Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
Landscape 4:3 image.
```

## c04-duo-rear-screen  (two-shot, landscape 4:3)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`

Save as: `data/incoming/codex/c04-duo-rear-screen.png`

```
Using the attached reference images only for character identity and art style, draw ONE new single-panel illustration with exactly two characters (not a copy of any reference).
Characters: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive. Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Scene: Medium wide shot from behind. Dev Panda on the LEFT and Vibe Dragon on the RIGHT, both seen from the rear, standing side by side looking up at one large blank wall screen; Dragon's single tail visible.
Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
Landscape 4:3 image.
```

## c04-duo-fist-bump  (two-shot, landscape 4:3)

Attach: `data/refs/panda-004-p1-excited-3q.png`, `data/refs/panda-002-r1-worried-3q.png`, `data/refs/dragon-004-p2-sipping-profile.png`, `data/refs/dragon-004-p4-pointing-3q.png`

Save as: `data/incoming/codex/c04-duo-fist-bump.png`

```
Using the attached reference images only for character identity and art style, draw ONE new single-panel illustration with exactly two characters (not a copy of any reference).
Characters: Dev Panda: an adult giant panda drawn as a young developer. Round black-and-white face, black ear patches and eye patches, small black nose. Always wears complete dark round-rim spectacles with two lenses and a bridge, visible in every view including profile. Wears a plain dark charcoal hoodie with white drawstrings and no lettering. Black paws. Curious, capable, expressive. Vibe Dragon: an adult Eastern-style dragon who is an experienced principal engineer. Long angular snout, several defined swept-back horns, a spiky dorsal mane, two long thin whiskers, fully scaled body with pale ribbed belly scales, clawed hands with four fingers, mature focused half-lidded eyes. Upright, human-like seated or standing posture. No clothing, no robe, no glasses. Not baby-like, not elderly, no grey beard, no wrinkles. Calm, dry, kind.
Scene: Medium shot. Dev Panda on the LEFT and Vibe Dragon on the RIGHT facing each other in profile, bumping fists in the middle of the frame; both smiling, Panda excited, Dragon warm.
Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.
Style: Detailed graphite pencil shading with confident black ink contours on warm ivory paper texture. Monochrome greys only. Same rendering, line weight and paper tone as the attached references.
Strict: No text, letters, numbers or symbols anywhere. No speech bubbles, captions, panel borders, signature or watermark. Mugs, laptops, books and screens must be blank.
Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one tail; each prop appears once (one laptop with one screen, one mug).
Landscape 4:3 image.
```
