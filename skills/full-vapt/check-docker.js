#!/usr/bin/env node
/**
 * security-test-skill/check-docker.js
 *
 * Checks whether Docker is installed and whether its daemon is responding.
 * If the daemon is down but Docker Desktop (or an equivalent) is installed,
 * offers to start it and polls until it's ready, so the skill doesn't just
 * silently fail every Docker-based category (SAST/SCA/secrets/DAST/IaC/bbot).
 *
 * Usage:
 *   node check-docker.js             # check, and attempt to start + wait if down
 *   node check-docker.js --check-only  # just report status, never launch anything
 *   node check-docker.js --timeout 120 # max seconds to wait for the daemon (default 90)
 *
 * Exit codes: 0 = Docker is up and usable. 1 = Docker CLI missing. 2 = CLI
 * present but daemon never came up within the timeout.
 *
 * This only launches an application the user already has installed on their
 * own machine (Docker Desktop / a Linux Docker service) — it does not install
 * anything, change settings, or touch the network. Narrate it to the user
 * ("starting Docker Desktop so the scanners can run") rather than doing it
 * silently, the same way this skill has done it in prior runs.
 */

const { execFile, spawn } = require("child_process");
const os = require("os");
const path = require("path");
const fs = require("fs");

function run(cmd, args, opts = {}) {
  return new Promise((resolve) => {
    execFile(cmd, args, { timeout: 8000, ...opts }, (err, stdout, stderr) => {
      resolve({ ok: !err, code: err && err.code, stdout: String(stdout || ""), stderr: String(stderr || "") });
    });
  });
}

async function dockerCliPresent() {
  const r = await run("docker", ["--version"]);
  return r.ok;
}

async function daemonUp() {
  // `docker info` fails fast (and distinctly) when the CLI exists but the
  // daemon isn't reachable, which is exactly the "Docker Desktop isn't
  // running yet" state this script exists to fix.
  const r = await run("docker", ["info"]);
  return r.ok;
}

function candidateStartCommands() {
  const platform = os.platform();
  if (platform === "win32") {
    const candidates = [
      "C:\\Program Files\\Docker\\Docker\\Docker Desktop.exe",
      path.join(os.homedir(), "AppData", "Local", "Docker", "Docker Desktop.exe"),
    ];
    const found = candidates.find((p) => {
      try {
        return fs.existsSync(p);
      } catch (_) {
        return false;
      }
    });
    if (found) return { kind: "spawn", cmd: found, args: [] };
    return null;
  }
  if (platform === "darwin") {
    return { kind: "spawn", cmd: "open", args: ["-a", "Docker"] };
  }
  // Linux: Docker is usually a system service, not a GUI app. Try the
  // service manager; this may need privileges this script doesn't have,
  // in which case the caller should tell the user to start it themselves.
  return { kind: "spawn", cmd: "systemctl", args: ["start", "docker"] };
}

async function attemptStart() {
  const candidate = candidateStartCommands();
  if (!candidate) {
    return { attempted: false, reason: "No known Docker Desktop install path found for this platform." };
  }
  try {
    const child = spawn(candidate.cmd, candidate.args, {
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    });
    child.unref();
    return { attempted: true, via: `${candidate.cmd} ${candidate.args.join(" ")}`.trim() };
  } catch (e) {
    return { attempted: false, reason: `Failed to launch: ${e.message}` };
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function main() {
  const args = process.argv.slice(2);
  const checkOnly = args.includes("--check-only");
  const timeoutIdx = args.indexOf("--timeout");
  const timeoutSec = timeoutIdx !== -1 ? parseInt(args[timeoutIdx + 1], 10) || 90 : 90;

  const cliPresent = await dockerCliPresent();
  if (!cliPresent) {
    console.log(JSON.stringify({
      status: "docker_not_installed",
      message: "The `docker` CLI was not found. Docker-based categories (SAST/SCA/secrets/DAST/IaC/bbot) can't run. Either install Docker Desktop (or the Docker Engine) and re-run this check, or fall back to any native/non-Docker alternative named in skill-config.yaml's tool_hints, or ask the user to skip that category.",
    }, null, 2));
    process.exit(1);
  }

  if (await daemonUp()) {
    console.log(JSON.stringify({ status: "ready", message: "Docker daemon is up and responding." }, null, 2));
    process.exit(0);
  }

  if (checkOnly) {
    console.log(JSON.stringify({
      status: "daemon_down",
      message: "Docker CLI is installed but the daemon isn't responding (Docker Desktop probably isn't running). Re-run without --check-only to attempt starting it, or start it yourself.",
    }, null, 2));
    process.exit(2);
  }

  const startResult = await attemptStart();
  if (!startResult.attempted) {
    console.log(JSON.stringify({
      status: "daemon_down",
      message: `Docker CLI is installed but the daemon isn't responding, and this script couldn't start it automatically (${startResult.reason}). Ask the user to start Docker Desktop (or the Docker service) themselves, then re-run this check.`,
    }, null, 2));
    process.exit(2);
  }

  console.log(JSON.stringify({ status: "starting", message: `Launched Docker via: ${startResult.via}. Waiting up to ${timeoutSec}s for the daemon to come up — this is normal, Docker Desktop can take 30-60s on a cold start.` }, null, 2));

  const deadline = Date.now() + timeoutSec * 1000;
  let waited = 0;
  while (Date.now() < deadline) {
    await sleep(5000);
    waited += 5;
    if (await daemonUp()) {
      console.log(JSON.stringify({ status: "ready", message: `Docker daemon came up after ~${waited}s.` }, null, 2));
      process.exit(0);
    }
  }

  console.log(JSON.stringify({
    status: "timeout",
    message: `Docker was launched but the daemon hadn't responded after ${timeoutSec}s. It may still be starting (check manually), or something is blocking it (e.g. virtualization not enabled, a prior crash). Tell the user and offer to wait longer or skip Docker-based categories for this run.`,
  }, null, 2));
  process.exit(2);
}

main();

module.exports = { dockerCliPresent, daemonUp, attemptStart, candidateStartCommands };
