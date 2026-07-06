#!/usr/bin/env node
/**
 * compare-videos-glm.mjs — have GLM-5V-Turbo compare two videos side-by-side.
 *
 * Usage:
 *   node .claude/scripts/video-review/compare-videos-glm.mjs <videoA.mp4> <videoB.mp4> [--prompt "..."] [--model z-ai/glm-5v-turbo]
 *
 * Requires OPENROUTER_API_KEY in the environment (.env).
 *
 * Same invocation constraints as glm-video-review.mjs:
 *   - Model MUST be z-ai/glm-5v-turbo (NOT glm-5.2 which lacks video support)
 *   - Videos must be INLINED as base64 data URLs (file paths are unreadable)
 *   - NON-streaming (streaming masks upstream errors)
 *   - Content part: { type: "video_url", videoUrl: { url } }
 *
 * Caveat: GLM's frame-sampling limitation applies — it may miss subtle motion.
 * Use for qualitative element comparison (color, texture, shape), not motion detection.
 * PSNR remains the arbiter of whether motion exists.
 *
 * Cost ≈ $0.01 per comparison (video inputs require $1.00+ balance).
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
  "I am showing you two videos of Lake Champlain.",
  "Video A (first) is the original reference footage.",
  "Video B (second) is a VR180 fisheye stereo render from a Blender 3D scene.",
  "Please compare the quality of the following elements between the two videos:",
  "1. WATER: Compare the appearance, motion, and realism of the water surface.",
  "2. TREES: Compare the dead trees / branches — their shape, texture, and placement.",
  "3. TERRAIN: Compare the landscape / ground — elevation, texture, and naturalness.",
  "For each element, describe what you see in both videos and assess how closely",
  "the Blender render (Video B) matches the reference footage (Video A).",
  "Be specific about differences in color, detail, and realism.",
].join("\n");

const WARN_BYTES = 25 * 1024 * 1024;

function loadVideoDataUrl(path) {
  const absPath = resolve(path);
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
  return { url: `data:${mime};base64,${b64}`, bytes };
}

function parseArgs(argv) {
  const args = { videoA: null, videoB: null, prompt: DEFAULT_PROMPT, model: DEFAULT_MODEL };
  const positional = [];
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--prompt") args.prompt = argv[++i];
    else if (a === "--model") args.model = argv[++i];
    else if (!a.startsWith("--")) positional.push(a);
    else throw new Error(`Unknown argument: ${a}`);
  }
  if (positional.length < 2) {
    throw new Error(
      "Usage: compare-videos-glm.mjs <videoA.mp4> <videoB.mp4> [--prompt \"...\"] [--model id]"
    );
  }
  args.videoA = positional[0];
  args.videoB = positional[1];
  return args;
}

async function main() {
  const { videoA, videoB, prompt, model } = parseArgs(process.argv.slice(2));

  const apiKey = process.env.OPENROUTER_API_KEY;
  if (!apiKey) {
    throw new Error("OPENROUTER_API_KEY is not set. Add it to .env or export it.");
  }

  console.log(`model:   ${model}`);
  console.log(`Video A: ${videoA}`);
  console.log(`Video B: ${videoB}`);

  const a = loadVideoDataUrl(videoA);
  const b = loadVideoDataUrl(videoB);
  console.log(`Video A: ${(a.bytes / 1024 / 1024).toFixed(1)} MB (${(a.url.length / 1024).toFixed(0)} KB base64 payload)`);
  console.log(`Video B: ${(b.bytes / 1024 / 1024).toFixed(1)} MB (${(b.url.length / 1024).toFixed(0)} KB base64 payload)`);
  console.log("Sending non-streaming request...\n");

  const client = new OpenRouter({ apiKey });

  const messages = [
    {
      role: "user",
      content: [
        { type: "text", text: prompt },
        { type: "text", text: "Video A (reference footage):" },
        { type: "video_url", videoUrl: { url: a.url } },
        { type: "text", text: "Video B (Blender VR180 render):" },
        { type: "video_url", videoUrl: { url: b.url } },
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

  console.log(`\n=== GLM-5V-Turbo Comparison (${elapsed}s) ===\n`);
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
  if (err?.response) console.error("response:", JSON.stringify(err.response, null, 2));
  if (err?.error) console.error("detail:", JSON.stringify(err.error, null, 2));
  process.exitCode = 1;
});
