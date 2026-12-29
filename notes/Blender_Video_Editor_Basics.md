# Blender Video Editor Made Simple

**Labels:** Editing, Blender

**Source:** https://www.youtube.com/watch?v=XwdP4UjSpFw

---

## Key Techniques

- **Split clip:** `K` to cut at playhead, `X` to delete selection, `Backspace` to close the gap
- **Transitions:** Select both clips (hold Shift) with overlap at the cut → Add → Transitions → Wipe. Change type, direction, and angle in settings panel (e.g., 90° for side wipe)
- **Text:** Add → Text → position with `G`; edit content and font in the right-side settings panel
- **Text box:** Enable box background in text settings; adjust alpha for transparency
- **Text fade in/out:** With playhead at start, press `I` to keyframe opacity; go to last frame of text → set opacity to 0 → `I` to keyframe; repeat at the beginning to keyframe 0 → 1
- **Text slide animation:** Keyframe location (X value) at start position → move playhead forward → change X value → keyframe — text slides in
- **Speed ramp:** `K` to isolate clip section → Time → Show Retiming Keys → select beginning and end key → `G` to grab end key and compress/stretch to change speed
- **Undo:** Ctrl+C (note: Ctrl+Z in most other software)

## Tools & Software

- **Blender** (free, Video Editing workspace)
  - File → New → Video Editing
  - Import clips via Add → Movie
  - Font library: Add → Text → settings → Open → Windows font directory

## Workflow & Process

1. New → Video Editing workspace
2. Add clip → delete sound if unneeded (X)
3. Set end frame to match clip length
4. Cut with K, delete with X, close gap with Backspace
5. Add transitions between clips (Shift-select both + Add Transitions)
6. Add text overlays (Add → Text), position with G, edit font/size in settings
7. Keyframe opacity for fade in/fade out
8. Render: set end frame → Resolution 100% (1080p) or 200% (4K) → select output folder → Encoding → Perceptually Lossless → Render → Render Animation

## Key Takeaways

- Blender is a free, capable video editor — the keyboard-driven workflow (K/X/Backspace/G/I) is fast once learned
- Text fade uses keyframed opacity (I to insert keyframe); text motion uses keyframed location
- Set encoding to **Perceptually Lossless** for highest quality export output
