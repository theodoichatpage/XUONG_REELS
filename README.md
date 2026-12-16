# Xưởng Reels

Turns one short video into versions in several languages (EN · JA · KO · TH · VI). Everything runs **on your own computer**: the frames are never redrawn and no ChatGPT tokens are spent making images. ChatGPT is used only for the translation, through its web page and your own account, with no paid API.

The original picture is kept. Xưởng only:
- **replaces the on-screen text** with the translation, in each language's own font, and puts in your channel name;
- **applies a style** if you pick one: Gốc (no change), Pixel or 2D, as a filter over the original picture;
- **speeds the video up 1.25×**, while the music keeps its pitch;
- **zooms in** on the parts worth a closer look;
- **adds a personal comment** card and a **follow-the-channel** card at the end;
- **replaces the music** with new music for each country, built from the original's rhythm and tune with that country's instruments, without harsh sounds.

## How to use it
1. Open `Xưởng Reels.exe`.
2. Paste a video link (Facebook / YouTube / TikTok / Instagram) or pick an MP4 file.
3. Choose the options, then press **Bắt đầu**.

Each export goes into a new folder (`<name>_01`, `_02`, …), so earlier exports are never overwritten.

## ChatGPT through Codex (the default)
If Codex CLI is installed and signed in with your ChatGPT account (`npm install -g @openai/codex`, then `codex login`), Xưởng sends the prompt and frames straight to `codex exec`. ChatGPT looks at the video, reads the text, translates it, picks the parts to zoom in on and writes the commentary. There is no paid API, and you don't need a chatgpt.com tab or the extension. The top bar shows **● Codex** when this is working.

## The ChatGPT extension (backup, install once)
1. Chrome → `chrome://extensions` → turn on Developer mode → **Load unpacked** → pick the folder `%USERPROFILE%\Xuong Reels - extension`. Clicking the "ChatGPT" label in Xưởng opens this folder.
2. Keep a chatgpt.com tab open, signed in.

Every new version of Xưởng copies the new extension into that same folder. The extension then reloads itself and reloads the ChatGPT tab, so you never install it again.

If the extension isn't connected yet, Xưởng shows **Chép câu lệnh** (copy the prompt) and **Dán trả lời** (paste the reply) so you can do this step by hand.

## Running from source
```
python -m pip install numpy opencv-python pillow scipy rapidocr_onnxruntime yt-dlp
python "Xuong Reels.pyw"
python -m xuong_reels --tu-kiem            # self-test
python build.py --ffmpeg <path to ffmpeg.exe>   # package
```
FFmpeg is required (`winget install Gyan.FFmpeg`).
