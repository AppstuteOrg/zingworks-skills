#!/usr/bin/env node
/**
 * security-test-skill/options-picker.js
 *
 * Presents available test categories, validates destructive level input,
 * and returns a proposed option set for the invoking agent to confirm.
 *
 * This is guidance logic, not an executor. It does not run any tests.
 */

const fs = require("fs");
const path = require("path");

const CONFIG_PATH = path.join(__dirname, "skill-config.yaml");

function loadConfig() {
  const raw = fs.readFileSync(CONFIG_PATH, "utf8");
  // Simple YAML-like parsing is out of scope for this helper.
  // In practice, an agent should treat this file as structured guidance
  // and implement its own config reading. This stub keeps the skill
  // self-describing.
  return { raw };
}

function categoryList() {
  return [
    {
      id: "recon",
      name: "Surface discovery and inventory",
      why: "Enumerate Angular routes, .NET API endpoints, parameters, auth flows, and entry points.",
      destructiveFloor: 0,
    },
    {
      id: "sast-sca",
      name: "Code and dependency audit",
      why: "SAST for source code patterns, SCA for dependencies and container images, plus secret detection.",
      destructiveFloor: 0,
    },
    {
      id: "dast",
      name: "Runtime application scanning",
      why: "DAST and template scanning against the running staging or authorized target.",
      destructiveFloor: 0,
    },
    {
      id: "auth-access",
      name: "Auth and access control testing",
      why: "Test IDOR, role/claim variation, session handling, and state-flow abuse on disposable test data.",
      destructiveFloor: 3,
    },
    {
      id: "input-adversarial",
      name: "Input and adversarial mutation testing",
      why: "Fuzz and mutate parameters, headers, uploads, and state transitions with controlled payloads.",
      destructiveFloor: 2,
    },
    {
      id: "owasp-api-top10",
      name: "OWASP API Security Top 10 explicit pass",
      why: "Deliberately exercise all ten OWASP API categories (BOLA, broken auth, excessive data exposure/mass assignment, resource consumption, BFLA, business-flow abuse, SSRF, misconfiguration, inventory, unsafe upstream consumption) and report coverage against the checklist.",
      destructiveFloor: 0,
    },
    {
      id: "cloud-ip-deployment",
      name: "Cloud, public IP, and deployment security",
      why: "Cloud posture, public IP and whitelisting checks, external surface/port verification, and IaC/deployment config review.",
      destructiveFloor: 0,
    },
    {
      id: "cloud-storage-backups",
      name: "Cloud storage, backups, and data-lifecycle exposure",
      why: "Storage-account/bucket anonymous-access review, scoped proof of public readability, and escalated handling of backup-named containers.",
      destructiveFloor: 0,
    },
    {
      id: "destructive-escalation",
      name: "Controlled destructive escalation",
      why: "Higher-impact mutation and adversarial testing with strict guardrails and cleanup readiness.",
      destructiveFloor: 5,
    },
  ];
}

function destructiveLevelInfo(level) {
  const map = {
    0: "Passive only: discovery and read-only observation.",
    1: "Read-oriented probing without changing state.",
    2: "Low-impact input variation; non-destructive fuzzing focused on validation and error behavior.",
    3: "Expanded probing with broader parameter coverage.",
    4: "Safe stateful mutation on resettable test data with cleanup.",
    5: "Controlled destructive actions on throwaway or resettable data.",
    6: "Auth and access-control stress under controlled conditions with isolated identities and data.",
    7: "Aggressive mutation with strict guardrails, monitoring, and rollback readiness.",
    8: "Heavy adversarial testing combining input fuzzing, authz variation, and state-transition abuse in owned scope.",
    9: "Near-live stress destructive pass on owned test scope after lower levels validated safety and rollback.",
    10:
      "Full destructive red-team-style pass on isolated owned environment with written approval, controlled data, monitoring, and rollback.",
  };
  return map[level] || `Unknown destructive level: ${level}`;
}

function validateDestructiveLevel(level) {
  const n = Number(level);
  if (!Number.isInteger(n) || n < 0 || n > 10) {
    return {
      ok: false,
      error: "Destructive level must be an integer from 0 to 10.",
    };
  }
  return { ok: true, level: n };
}

function suggestBundle(appProfile, options) {
  // appProfile is a plain object describing the app.
  // options is a plain object describing what the user asked for.

  const categories = categoryList();
  const selected = new Set(options.selected || []);

  const bundle = {
    proposed: [],
    reasons: [],
    missingApproval: [],
  };

  if (options.selected && options.selected.length > 0) {
    // User picked specific categories.
    for (const id of options.selected) {
      const cat = categories.find((c) => c.id === id);
      if (!cat) {
        bundle.reasons.push(`Unknown category: ${id}`);
        continue;
      }
      bundle.proposed.push(cat.id);
      bundle.reasons.push(`Selected: ${cat.name}`);
      if (options.destructiveLevel != null) {
        const v = validateDestructiveLevel(options.destructiveLevel);
        if (!v.ok) {
          bundle.reasons.push(v.error);
        } else if (options.destructiveLevel < cat.destructiveFloor) {
          bundle.reasons.push(
            `${cat.name} needs destructive level at least ${cat.destructiveFloor}`
          );
        }
      }
    }
  } else {
    // No explicit selection: suggest by app profile.
    const profile = (appProfile || "").toLowerCase();

    bundle.proposed.push("recon");
    bundle.reasons.push(
      "Always start with surface discovery when a running target exists."
    );

    if (profile.includes("dot net") || profile.includes(".net") || profile.includes("api")) {
      bundle.proposed.push("sast-sca");
      bundle.reasons.push(
        "For a .NET app, include code and dependency audit when source or manifests are available."
      );
    }

    if (profile.includes("angular") || profile.includes("spa") || profile.includes("front end")) {
      bundle.proposed.push("dast");
      bundle.reasons.push(
        "For a browser-facing app, include runtime scanning on an authorized staging target."
      );
    }

    if (
      profile.includes("role") ||
      profile.includes("tenant") ||
      profile.includes("auth") ||
      profile.includes("login") ||
      profile.includes("permission")
    ) {
      bundle.proposed.push("auth-access");
      bundle.reasons.push(
        "If auth, roles, or tenants exist, include access-control testing on disposable test data."
      );
    }

    if (
      profile.includes("upload") ||
      profile.includes("export") ||
      profile.includes("file") ||
      profile.includes("state") ||
      profile.includes("checkout") ||
      profile.includes("payment")
    ) {
      bundle.proposed.push("input-adversarial");
      bundle.reasons.push(
        "If there are uploads, exports, or critical state transitions, include input and adversarial mutation testing."
      );
    }

    if (
      options.cloudInScope ||
      profile.includes("cloud") ||
      profile.includes("deployment") ||
      profile.includes("infra") ||
      profile.includes("terraform") ||
      profile.includes("kubernetes") ||
      profile.includes("docker")
    ) {
      bundle.proposed.push("cloud-ip-deployment");
      bundle.reasons.push(
        "If cloud, public IP, or deployment artifacts are in scope, include cloud and deployment security tests."
      );
    }

    if (options.highAssurance) {
      bundle.proposed.push("destructive-escalation");
      bundle.reasons.push(
        "High-assurance pass includes controlled destructive escalation with explicit approval."
      );
    }
  }

  return bundle;
}

function presentOptions(appProfile, options) {
  const categories = categoryList();
  const lines = [];

  lines.push("Available security test categories:");
  lines.push("");

  for (const cat of categories) {
    lines.push(`- ${cat.id}: ${cat.name}`);
    lines.push(`  Why: ${cat.why}`);
    lines.push(`  Minimum destructive level: ${cat.destructiveFloor}`);
    lines.push("");
  }

  const destructiveLevel = options.destructiveLevel != null ? options.destructiveLevel : "not set";
  const levelValidation = validateDestructiveLevel(destructiveLevel);

  lines.push("Destructive level selected: " + destructiveLevel);
  if (!levelValidation.ok) {
    lines.push("Invalid destructive level: " + levelValidation.error);
  } else {
    lines.push( destructiveLevelInfo(levelValidation.level));
  }
  lines.push("");

  const bundle = suggestBundle(appProfile, options);
  lines.push("Suggested bundle for this case:");
  for (const id of bundle.proposed) {
    const cat = categories.find((c) => c.id === id);
    if (cat) {
      lines.push(`- ${cat.id}: ${cat.name}`);
    } else {
      lines.push(`- ${id}`);
    }
  }
  lines.push("");

  if (bundle.reasons.length > 0) {
    lines.push("Reasoning:");
    for (const reason of bundle.reasons) {
      lines.push(`- ${reason}`);
    }
    lines.push("");
  }

  lines.push(
    "Before running active tests, confirm: owned or authorized scope, test environment, authentication context, and destructive level."
  );

  if (bundle.proposed.some((id) => id === "destructive-escalation")) {
    lines.push(
      "Destructive escalation requires explicit approval and disposable or resettable test data."
    );
  }

  return lines.join("\n");
}

// If run directly, print a sample presentation.
if (require.main === module) {
  const appProfile =
    "Angular SPA with a separate .NET API, role-based access, file uploads, and a staging environment.";
  const options = {
    destructiveLevel: 4,
    cloudInScope: true,
    highAssurance: false,
  };
  console.log(presentOptions(appProfile, options));
}

module.exports = {
  categoryList,
  destructiveLevelInfo,
  validateDestructiveLevel,
  suggestBundle,
  presentOptions,
};
