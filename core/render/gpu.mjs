/**
 * explainer-video · core/render/gpu.mjs
 * Regra do projeto: GPU no lugar da CPU sempre que der.
 *  - gravar: h264_nvenc quando o ffmpeg/placa tiver; reserva libx264.
 *  - decodificar: -hwaccel cuda (o ffmpeg cai para a CPU sozinho se não der).
 * EXPLAINER_ENCODER=x264 força a CPU; EXPLAINER_ENCODER=nvenc força a GPU (falha se não houver).
 */
import { spawnSync } from "node:child_process";

let _nvenc = null;
export function hasNvenc() {
  if (_nvenc !== null) return _nvenc;
  const force = (process.env.EXPLAINER_ENCODER || "").toLowerCase();
  if (force === "x264") return (_nvenc = false);
  if (force === "nvenc") return (_nvenc = true);
  const r = spawnSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"], { encoding: "utf-8" });
  return (_nvenc = r.status === 0);
}

/** argumentos de codificação H.264. `crf` é a qualidade equivalente do x264 (o NVENC usa cq ≈ crf + 1). */
export function videoEncoderArgs({ crf = 18, x264Preset = "fast" } = {}) {
  if (hasNvenc()) return ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", String(crf + 1), "-b:v", "0"];
  return ["-c:v", "libx264", "-preset", x264Preset, "-crf", String(crf)];
}

/** pôr antes de cada -i de vídeo. */
export function hwaccelArgs() {
  return (process.env.EXPLAINER_HWACCEL || "cuda") === "nenhum" ? [] : ["-hwaccel", "cuda"];
}

export function encoderName() {
  return hasNvenc() ? "h264_nvenc" : "libx264";
}
