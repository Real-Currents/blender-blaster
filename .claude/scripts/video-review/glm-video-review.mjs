#!/usr/bin/env node
/**
 * glm-video-review.mjs — have GLM-5V-Turbo actually watch a rendered video.
 *
 * Usage:
 *   node .claude/scripts/video-review/glm-video-review.mjs <video.mp4> [--prompt "..."] [--model z-ai/glm-5v-turbo]
 *
 * Requires OPENROUTER_API_KEY in the environment (.env).
 *
 * Hard-won invocation shape (do not "simplify" — each point was a real failure):
 *   - Model MUST be a video-capable one (z-ai/glm-5v-turbo). Routing video to
 *     z-ai/glm-5.2 fails upstream with "empty stream with no finish_reason".
 *   - The Speakeasy-generated SDK wraps the body: chat.send({ chatRequest: {...} }).
 *   - Content part is { type: "video_url", videoUrl: { url } } — literal snake_case
 *     type string but camelCase videoUrl field. The SDK serializes it to
 *     video_url on the wire; passing video_url directly fails Zod validation.
 *   - The video must be INLINED as a base64 data URL. Passing a local file path
 *     as text sends only the string — the provider cannot read your disk.
 *   - NON-streaming. A streaming call that fails upstream yields an empty SSE
 *     stream and masks the real error; non-streaming returns a readable body.
 *   - The provider decodes and frame-samples the video server-side (a 540 KB
 *     base64 clip came back as ~780 prompt tokens, not 100k+). Cost ≈ $0.006.
 *
 * Caveat: frame-sampling is a COIN FLIP for subtle motion. On the same 2.5s
 * low-amplitude water clip, one run described the motion accurately and a
 * later run confidently reported "not animating" — a miss is asserted as
 * stillness, not hedged. Use ffmpeg PSNR as the arbiter of whether motion
 * exists (identical frames → "inf"; finite dB → real change); use this
 * script only to judge whether the output reads right visually.
 */
import { readFileSync, statSync } from "node:fs";
import { extname, resolve } from "node:path";
import { OpenRouter } from "@openrouter/sdk";

const MIME = {
  ".mp4": "video/mp4",
  ".mpeg": "video/mpeg",
  ".mov": "video/mov",
  ".webm": "video/webm",
};

const DEFAULT_MODEL = "z-ai/glm-5v-turbo";
const DEFAULT_PROMPT = [
  "You are reviewing a CGI render sequence from Blender (a short looping clip).",
  "Report precisely:",
  "1) Motion: is anything animating? What, how fast, what direction?",
  "2) Water (if present): does the surface read as believable water — transparency, reflection sharpness, ripple scale?",
  "3) Defects: flicker, black/blank frames, popping geometry, seams, blown-out (pure white) surfaces, compression banding.",
  "4) Overall: what single change would most improve realism?",
].join("\n");

// Above ~25 MB the base64 payload (~4/3 × file size) risks provider rejection.
const WARN_BYTES = 25 * 1024 * 1024;

function parseArgs(argv) {
  const args = { videoPath: null, prompt: DEFAULT_PROMPT, model: DEFAULT_MODEL };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--prompt") args.prompt = argv[++i];
    else if (a === "--model") args.model = argv[++i];
    else if (!a.startsWith("--") && !args.videoPath) args.videoPath = a;
    else throw new Error(`Unknown argument: ${a}`);
  }
  if (!args.videoPath) {
    throw new Error(
      "Usage: glm-video-review.mjs <video.mp4|mov|webm|mpeg> [--prompt \"...\"] [--model id]"
    );
  }
  return args;
}

async function main() {
  const { videoPath, prompt, model } = parseArgs(process.argv.slice(2));

  const apiKey = process.env.OPENROUTER_API_KEY;
  if (!apiKey) {
    throw new Error("OPENROUTER_API_KEY is not set. Add it to .env or export it.");
  }

  const absPath = resolve(videoPath);
  const mime = MIME[extname(absPath).toLowerCase()];
  if (!mime) {
    throw new Error(`Unsupported extension "${extname(absPath)}". Supported: ${Object.keys(MIME).join(", ")}`);
  }

  const bytes = statSync(absPath).size;
  if (bytes > WARN_BYTES) {
    console.warn(
      `⚠ ${(bytes / 1e6).toFixed(1)} MB is large for base64 inlining. ` +
        `Consider compressing first: ffmpeg -i in.mp4 -vf scale=1024:-2 -crf 28 small.mp4`
    );
  }

  const b64 = readFileSync(absPath).toString("base64");
  const url = `data:${mime};base64,${b64}`;
  console.log(`model:  ${model}`);
  console.log(`video:  ${absPath} (${(bytes / 1024).toFixed(0)} KB → ${(url.length / 1024).toFixed(0)} KB payload)`);

  const client = new OpenRouter({ apiKey });
  const messages = [
    {
      role: "user",
      content: [
        { type: "text", text: prompt },
        { type: "video_url", videoUrl: { url } },
      ],
    },
  ];

  const t0 = Date.now();
  const response = await client.chat.send({
    chatRequest: { model, messages, stream: false },
  });
  const elapsed = ((Date.now() - t0) / 1000).toFixed(1);

  const reply = response?.choices?.[0]?.message?.content;
  if (!reply) {
    console.error("No content in response:", JSON.stringify(response, null, 2));
    process.exitCode = 1;
    return;
  }

  console.log(`\n--- review (${elapsed}s) ---\n`);
  console.log(reply);
  const usage = response?.usage;
  if (usage) {
    console.log(
      `\n--- usage: prompt=${usage.promptTokens} completion=${usage.completionTokens}` +
        (usage.cost != null ? ` cost=$${usage.cost}` : "") +
        " ---"
    );
  }
}

main().catch((err) => {
  console.error("❌", err?.message ?? err);
  // Surface upstream body when the SDK attaches it — this is where the real
  // provider error lives (the thing streaming mode would have swallowed).
  if (err?.response) console.error("response:", JSON.stringify(err.response, null, 2));
  if (err?.error) console.error("detail:", JSON.stringify(err.error, null, 2));
  process.exitCode = 1;
});
