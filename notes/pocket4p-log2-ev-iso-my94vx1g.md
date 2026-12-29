# pocket4p log2, ev, iso

**Labels:** Shooting, Photography, DJI

**Source:** https://www.youtube.com/watch?v=6Q91shklLZE&t=27s

---
Set core camera parameters: Shoot in 4K 24 or 4K 30 (0:38), switch exposure to Manual (M), and set shutter speed to 1/50 for 24 fps (0:52-1:05). 
Set daytime white balance to 5600K (tint 0), focus breathing compensation on, and texture and noise reduction to -2 (5:02-5:26).
Lock in ISO 800: Use ISO 800 for D-Log2 to balance dynamic range with low shadow noise, keeping white clipping around 89 IRE (1:08, 1:30-2:48). 
Note that D-Log2 is not available on the 3x lens, where D-Log is used instead (2:56-3:05).
Use ND filters to expose to the right: Power off the camera before twisting on ND/PL filters (3:50-4:40). 
Aim for around +2.0 EV for balanced shadows and highlights, or +3.0 EV if prioritizing clean shadows over the brightest highlights (6:10-6:15, 7:41-9:46).

Grade and export: Apply the D-Log2 to Rec.709 conversion LUT (or a look) under Creative, then adjust exposure, highlights, shadows, blacks, and white balance (12:07-15:18, 17:54-18:45). 
Export using Match Source, CBR at 100 (or 65 to save space), and Render at Maximum Depth / Maximum Render Quality (23:18-24:25).


---
When shooting in D-Log 2 on the DJI Osmo Pocket 4P, you should generally overexpose by +0.7 to +2.0 EV (Expose to the Right) to minimize shadow noise while still protecting highlights.
Because the Pocket 4P’s 1-inch LOFIC sensor holds immense highlight latitude—tested by CineD at over 10 stops of exposure latitude—underexposing or shooting at 0.0 EV often leaves the shadows noisy.

Recommended EV Targets by Scenario

• Auto Exposure / Everyday Shooting (+0.3 to +0.7 EV). Several commenters on Reddit's r/osmopocket and YouTube creators recommend bumping EV slightly to keep darker areas clean without letting the camera's auto-metering blow out bright skies.
• High-Contrast / Controlled Lighting (+1.7 to +2.0 EV). Creators testing the sensor's limits found that pushing up to +2 EV maximizes shadow cleanliness. You can easily pull the exposure back down in post-production without losing detail in clouds or bright surfaces. (Note: One commenter on Reddit noted they prefer underexposing by -0.3 to -1.0 EV for a naturally contrastier look, though most users favor overexposing).

Key Tips for D-Log 2 Exposure

• Mind Your ISO Clipping Point. According to Gamut.io's D-Log 2 analysis, highlight clipping shifts based on your ISO. At ISO 100, highlights clip early (around 70 IRE), whereas raising your ISO to 400 or 800 unlocks significantly more highlight headroom (up to ~94 IRE at ISO 1600).
• Turn Off Color Recovery. Disable the in-camera D-Log 2 color recovery preview LUT when judging exposure. Viewing the flat log signal directly prevents you from falsely thinking highlights are clipped when plenty of data is still retained.
• Wide Lens Only. D-Log 2 is only supported on the main 20mm wide-angle lens; switching to the 3x telephoto lens limits you to standard D-Log.
For a visual breakdown of how D-Log 2 handles overexposure at different stops and which camera settings pair best with it, watch this walkthroug
