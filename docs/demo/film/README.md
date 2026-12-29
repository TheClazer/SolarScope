# Demo film

A three.js scene drawn frame by frame from one real scan of the RVCE campus: the photo, the 20 attributes, the votes, the
shapes and the arrays are the detector's own output. The app section is a recording of the real app. The music is synthesised in `score.py`.

To make it again, run these in this folder:

1. `npm i three@0.170`, and copy the Instrument Sans font from `web/dist/assets/` to `font.woff2`
2. `python export.py data 12.9231 77.5000` (make the `data` folder first)
3. `python srv.py` in one window, `python rec.py` in another (set `PIX=[474,544]`)
4. `python -m http.server 8792`, then `python render.py 372 6360 film.mp4` and `python score.py`
5. Join `film.mp4` and `score.wav` with ffmpeg

`export.py` and `srv.py` need the project's Python environment, models and cache. The others need Playwright, SciPy and ffmpeg.
