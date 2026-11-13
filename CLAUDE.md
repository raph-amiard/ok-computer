# Working on this project

- `enclosure.py` is the single source of truth (see README.md). After a design change, rebuild both joint
  modes and check that the interference check says "none":
  `python enclosure.py` and `python enclosure.py --joints=butt`.
- **Renders:** while iterating, only produce the quick OpenSCAD renders (`render_*.png`, `section_*.png`,
  made by the default run). Do **not** run the Blender renders (`--blender`, even `--fast`) unless the user
  explicitly asks for them. So the `hq_*.png` and `okcomputer.blend` files in `out/` may be out of date.
- Look at the quick renders (front 3/4, back 3/4, side cutaway, `section_cooling.png`) to check a change,
  and show the relevant ones to the user.
