#!/usr/bin/env node
/**
 * security-test-skill/bundle-picker.js
 *
 * Takes the app profile and a user request, then proposes a bundled set of
 * test categories with a recommended destructive level and open questions.
 *
 * A bundled run is still a proposal. The invoking agent must confirm scope,
 * environment, auth, and destructive level before execution.
 */

const optionsPicker = require("./options-picker");

function profileHas(profile, terms) {
  const lower = (profile || "").toLowerCase();
  return terms.some((term) => lower.includes(term.toLowerCase()));
}

function decideCategories(appProfile, request) {
  const categories = optionsPicker.categoryList();
  const selected = [];

  // Discovery is always useful when there is a running target.
  if (!request.excludeRecon) {
    selected.push("recon");
  }

  // Code and dependency audit when source or manifests may exist.
  if (
    profileHas(appProfile, ["dot net", ".net", "api", "backend", "node", "angular", "spa"])
    && !request.excludeSastSca
  ) {
    selected.push("sast-sca");
  }

  // Runtime scanning when there is a browser-facing app and an authorized target.
  if (
    profileHas(appProfile, ["angular", "spa", "frontend", "front end", "web app"])
    && !request.excludeDast
  ) {
    selected.push("dast");
  }

  // Auth and access control when the app has auth, roles, or tenants.
  if (
    profileHas(appProfile, ["role", "tenant", "auth", "login", "permission", "claim", "identity"])
    && !request.excludeAuthAccess
  ) {
    selected.push("auth-access");
  }

  // Input and adversarial testing when there are sensitive mutation paths.
  if (
    profileHas(appProfile, ["upload", "export", "import", "file", "state", "checkout", "payment", "order", "write"])
    && !request.excludeInputAdversarial
  ) {
    selected.push("input-adversarial");
  }

  // OWASP API Top 10 explicit pass when the target looks API-shaped, or a
  // regulatory/compliance-driven ask was made (an advisory, audit checklist,
  // "OWASP", "compliance" or similar). Don't wait for the user to say
  // "OWASP" explicitly if the profile already screams "API".
  if (
    (profileHas(appProfile, ["api", "rest", "graphql", "endpoint", "microservice"])
      || request.apiInScope
      || request.regulated
      || request.compliance)
    && !request.excludeOwaspApiTop10
  ) {
    selected.push("owasp-api-top10");
  }

  // Cloud, public IP, and deployment when that surface is in scope.
  // (Parenthesized explicitly — `||` and `&&` don't associate the way a
  // flat chain visually suggests.)
  if (
    (profileHas(appProfile, ["cloud", "deployment", "infra", "terraform", "kubernetes", "k8s", "docker", "helm"])
      || request.cloudInScope
      || request.externalSurfaceInScope)
    && !request.excludeCloudIpDeployment
  ) {
    selected.push("cloud-ip-deployment");
  }

  // Cloud storage, backups, and data-lifecycle exposure — a single
  // misconfigured anonymous-access flag here can expose the entire
  // dataset, so include it whenever storage or cloud is plausibly in play.
  if (
    (profileHas(appProfile, ["storage", "blob", "bucket", "s3", "gcs", "backup"])
      || request.cloudInScope
      || request.storageInScope)
    && !request.excludeCloudStorageBackups
  ) {
    selected.push("cloud-storage-backups");
  }

  // Destructive escalation only for high-assurance requests.
  if (request.highAssurance && !request.excludeDestructiveEscalation) {
    selected.push("destructive-escalation");
  }

  // If the user explicitly said they want a full or thorough pass, broaden coverage.
  if (request.thorough || request.full) {
    if (!selected.includes("sast-sca")) selected.push("sast-sca");
    if (!selected.includes("dast")) selected.push("dast");
    if (!selected.includes("auth-access")) selected.push("auth-access");
    if (!selected.includes("input-adversarial")) selected.push("input-adversarial");
    if (!selected.includes("owasp-api-top10") && !request.excludeOwaspApiTop10) {
      selected.push("owasp-api-top10");
    }
    if (!selected.includes("cloud-ip-deployment") && (request.cloudInScope || request.externalSurfaceInScope)) {
      selected.push("cloud-ip-deployment");
    }
    if (!selected.includes("cloud-storage-backups") && (request.cloudInScope || request.storageInScope)) {
      selected.push("cloud-storage-backups");
    }
  }

  // Dedup while preserving order.
  const seen = new Set();
  const ordered = [];
  for (const id of selected) {
    if (!seen.has(id)) {
      seen.add(id);
      ordered.push(id);
    }
  }

  return ordered;
}

function buildBundle(appProfile, request) {
  const categories = optionsPicker.categoryList();
  const selected = decideCategories(appProfile, request);

  // Suggest destructive level from requested intensity, then clamp by selected categories.
  let suggestedLevel = request.destructiveLevel != null ? Number(request.destructiveLevel) : 2;
  if (isNaN(suggestedLevel) || suggestedLevel < 0) suggestedLevel = 2;
  if (suggestedLevel > 10) suggestedLevel = 10;

  const selectedCats = categories.filter((c) => selected.includes(c.id));
  const requiredLevel = selectedCats.reduce((max, c) => Math.max(max, c.destructiveFloor), 0);
  if (suggestedLevel < requiredLevel) {
    suggestedLevel = requiredLevel;
  }

  const needsDisposal =
    selected.includes("auth-access") ||
    selected.includes("input-adversarial") ||
    selected.includes("destructive-escalation");

  const questions = [];

  if (!request.scope) {
    questions.push(
      "What URLs, endpoints, cloud accounts, or deployment artifacts are in scope?"
    );
  }
  if (!request.outOfScope) {
    questions.push("What is explicitly out of scope?");
  }
  if (
    selected.includes("dast") ||
    selected.includes("auth-access") ||
    selected.includes("input-adversarial")
  ) {
    questions.push(
      "What is the target environment, and do you have an authorized staging or test instance to run active checks against?"
    );
  }
  if (selected.length > 1 || selected.includes("dast") || selected.includes("auth-access")) {
    questions.push(
      "How should the tests authenticate, if authentication is needed?"
    );
  }
  if (needsDisposal && suggestedLevel >= 4) {
    questions.push(
      "Is test data disposable or resettable for stateful and destructive tests?"
    );
  }
  if (selected.includes("destructive-escalation") || suggestedLevel >= 8) {
    questions.push(
      "Do you explicitly approve a high-assurance or destructive pass on the chosen environment?"
    );
  }
  if (selected.includes("cloud-ip-deployment")) {
    questions.push(
      "What cloud provider access model should be used, and is read-only cloud access available?"
    );
    questions.push(
      "Are deployment artifacts such as Terraform, Dockerfiles, Kubernetes YAMLs, or Helm charts in scope?"
    );
  }
  if (selected.includes("cloud-storage-backups")) {
    questions.push(
      "Which specific storage accounts/buckets and container/path names are authorized for listing and a scoped unauthenticated-read proof? (Don't open anything named like a backup or production container unless it's explicitly in scope.)"
    );
  }
  if (selected.includes("owasp-api-top10") && !selected.includes("auth-access")) {
    questions.push(
      "A full OWASP API Top 10 pass needs at least one low-privilege authenticated account for BOLA/BFLA checks (API1/API5) — is one available, or should this run stay to the unauthenticated items (API8/API9)?"
    );
  }

  const bundle = {
    appProfile,
    request,
    selectedCategories: selected,
    suggestedDestructiveLevel: suggestedLevel,
    destructiveLevelRationale:
      suggestedLevel >= requiredLevel
        ? `Selected categories require at least level ${requiredLevel}; requested level is ${request.destructiveLevel != null ? request.destructiveLevel : "not set"}.`
        : `Selected categories require at least level ${requiredLevel}.`,
    needsDisposalForLevel4Plus: needsDisposal && suggestedLevel >= 4,
    openQuestions: questions,
    recommendedNextStep:
      questions.length > 0
        ? "Confirm the open questions before running active tests."
        : "Approved bundle is ready for confirmation and execution.",
  };

  return bundle;
}

function summarize(bundle) {
  const lines = [];
  lines.push("Proposed security test bundle");
  lines.push("");
  lines.push("App profile: " + bundle.appProfile);
  lines.push("");
  lines.push("Selected categories:");
  for (const id of bundle.selectedCategories) {
    const cat = optionsPicker.categoryList().find((c) => c.id === id);
    lines.push(`- ${id}: ${cat ? cat.name : id}`);
  }
  lines.push("");
  lines.push("Suggested destructive level: " + bundle.suggestedDestructiveLevel);
  lines.push(bundle.destructiveLevelRationale);
  lines.push("");
  if (bundle.needsDisposalForLevel4Plus) {
    lines.push("This bundle includes tests that can change state.");
    lines.push(
      "Disposable or resettable test data is required for destructive level 4 and above."
    );
  }
  lines.push("");
  lines.push("Open questions:");
  if (bundle.openQuestions.length === 0) {
    lines.push("- None; ready for confirmation.");
  } else {
    for (const q of bundle.openQuestions) {
      lines.push(`- ${q}`);
    }
  }
  lines.push("");
  lines.push(bundle.recommendedNextStep);
  return lines.join("\n");
}

// If run directly, print a sample bundle.
if (require.main === module) {
  const appProfile =
    "Angular SPA with a separate .NET API, role-based access, file uploads, and a staging environment.";
  const request = {
    destructiveLevel: 4,
    cloudInScope: true,
  };
  const bundle = buildBundle(appProfile, request);
  console.log(summarize(bundle));
}

module.exports = { buildBundle, summarize, decideCategories };
