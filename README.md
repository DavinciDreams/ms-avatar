# MS Avatar

Prototype repo for turning a VRM avatar into an audio-driven agent avatar.

Current scope:

- Load a `.vrm` avatar in the browser.
- Load a portrait/face image as a reference.
- Preview a generated face-skin texture on the VRM face material.
- Play voice audio and drive VRM mouth expressions from audio energy.
- Provide sliders for the older face-plane fitting overlay, kept only for calibration.

## Run

```bash
npm install
npm run dev
```

Open the local Vite URL and load:

- `Mega.vrm`
- `ops_ai_agent.webp`
- a voice/audio clip

## Asset Note

The requested Windows paths were not visible inside this Linux workspace:

- `C:\Users\lmwat\Downloads\Mega.vrm`
- `C:\Users\lmwat\Downloads\ops_ai_agent.webp`

Copy those files into `public/assets/` when available. The app also supports direct upload from the UI.

## Next Step

Generated files:

- `public/generated/textures/`: embedded VRM textures extracted from `Mega.vrm`
- `public/generated/face_skin_candidate.png`: first generated face-skin texture candidate
- `public/generated/Mega.ops-face.vrm`: VRM with the candidate face texture embedded in image slot 5 (`_04`)

The first candidate is intentionally conservative and preserves the VRM expressions. It needs aesthetic iteration because the source image is closer to an icon/medallion than a clean face-albedo photo.

Useful commands:

```bash
python3 tools/extract_vrm_textures.py public/assets/Mega.vrm --out public/generated/textures
python3 tools/make_face_texture_candidate.py \
  --base public/generated/textures/05__04.png \
  --face public/assets/ops_ai_agent.webp \
  --out public/generated/face_skin_candidate.png
python3 tools/replace_glb_image.py \
  --input public/assets/Mega.vrm \
  --output public/generated/Mega.ops-face.vrm \
  --image-index 5 \
  --replacement public/generated/face_skin_candidate.png
```
