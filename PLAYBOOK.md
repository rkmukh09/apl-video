# Making a topic video (from the padel court dimensions video, Nov to Dec 2026)

## 1. Facts and storyboard
- Pull every number from the live article (website repo `rkmukh09/american-padel-labs`, `origin/main`, `src/data/blogPosts.ts`). Never invent numbers.
- Storyboard table: Google Doc "APL - July 2026 Blog Content" (1eta5V7OTsyuLDztYGdg9JgE_tg4jyVKxQy6ajpJbex0), tab "6. Infographics".
  Columns: Page | Frames (all 4 formats) | Visual | On-screen text | Talk track | Changes. Keep `storyboards/<slug>.json` in sync.
- Tab layout: "How to post" at the top, then one Heading 2 per article with Status, Video (storyboard table), Posting checklist (Channel | File | Caption | Posted), LinkedIn article, Carousel. Add a new article as a new Heading 2 in the same shape, and add a linked line for it in the Contents list at the top.
- Re-read the table before every render; Raj edits copy there.

## 2. Stills (iterate here until approved)
- `render/styles/pages_fmt.py`: one function per page (`pg_*`), registered in `PAGES`.
  `FMT=reel|feed|square|wide python3 pages_fmt.py [keys]` writes `/home/claude/video/pages/<fmt>/<key>.jpg`.
- Formats and safe zones are in `FMTS` at the top. Text: white with a slight black outline, one caption size and one label size per format, balanced wrapping.
- Upload a 4-format composite per page to Drive (folder "v2 illustrated frames", 1Q0G13n8HVoI_YFEeWvi112vhib8PBk5u) and point each row's "View frames" link at it.
- Send a one-image storyboard grid of the Reels frames.

## 3. Video
- `render/video.py`: `FMT=<fmt> python3 video.py [page keys]` renders one file per page and joins them.
  `ORDER` sets pages and seconds (40 s total for Instagram). `TEXT_T` sets when titles and captions come in.
  Page layers come from `pages_fmt` via `capture()`; state flags in `pages_fmt` (NOCLOUD, NOSUN, NOGLASS, UPSCALE, LIT, TICKS, LBL_ONLY, TEXT_PART) give the animation states.
- Show Raj any new character animation by itself first (see `render/page_clip.py` pattern: compose one page into a short clip).
- About 4 to 5 minutes per format on this machine; run two formats in parallel at most.

## 4. Sound
- Generated nature bed (no licensing): `brand/birds_C_final.wav` (40 s). Mux with
  `ffmpeg -i video.mp4 -i birds_C_final.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 160k -shortest`.
  For a different length, regenerate with the same recipe (very quiet 400 to 2200 Hz breeze, songbird phrases, twitters, distant dove).

## 5. Deliverables
- Four files: reel 9:16, feed 4:5, square 1:1, wide 16:9 (watermark on wide only).
- Thumbnails from the key-answer page: YouTube 1280x720 (wide), Shorts/Reels cover 1080x1920 (reel), LinkedIn 1080x1080 (square).
- Posting list with short captions: YouTube regular (wide), YouTube Shorts (reel), Instagram Reels (reel), TikTok (reel), LinkedIn (square), Facebook (feed), X / x.com (reel 9:16, caption under 280 characters, article link in a reply).
- Drive uploads over about 3 MB fail from this session; Raj drags those in.
- End every video with the full posting checklist (Raj, Dec 1), one entry per channel: a) channel, b) caption, c) for Instagram Reels, the Story link-sticker steps:
  1. After adding the Reel to your Story, tap the sticker icon at the top (the square smiley face).
  2. Tap Link.
  3. Paste `americanpadellabs.com/<article slug>`.
  4. Tap Customize sticker text and enter a short line for the topic (dimensions: "How much space you need").
  5. Tap Done, then drag the sticker somewhere it doesn't cover the video's text, such as just below the Reel.

## Turf color per video (Raj, Dec 1)
- Same scene in every video (sunset backyard, same court, text, sound). Every new video gets a new turf color; nothing else changes.
- The turf color must contrast with the green lawn (no green turf on this scene).
- `pages_fmt.py` reads `TURF` (default terracotta); each video's page module sets its own default.
- Used so far: dimensions = terracotta (184,92,62); maintenance = blue (54,104,166). Add each new video here before rendering.
- `SEASON=autumn` exists for tests only; not used (a season dates evergreen videos).

## 6. Website
- Update the matching article to say what the video says (answer first, same tips, related-article links); keep its copy in the "3. Published" tab of the blog content doc; open a PR (Raj merges).
- Once the regular YouTube video is up, set the post's `video` field and add a `[youtube]` block in the content (renders the embed and VideoObject schema).
