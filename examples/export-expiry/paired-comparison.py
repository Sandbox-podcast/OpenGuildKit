"""Replay #259's fixed references against OpenGuildKit and the shared script."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import time

CASES = [{"repo":"azerothl/documentalist","minutes":45,"base":"cf02c6e80753e12766341526192fbe320a546c9d","head":"4f3460eb63939d72e25c059dd378be3fb075296e","pr":"https://github.com/azerothl/documentalist/pull/28","start":"2026-11-30T22:17:10Z","project":"documentalist"},{"repo":"azerothl/Rbitnet","minutes":30,"base":"527954b0a7d1e118e823cd2986a1331ded8f7742","head":"92e5739dabbd8c265ee2380476ee671aaa1449f1","pr":"https://github.com/azerothl/Rbitnet/pull/213","start":"2026-11-30T22:17:24Z","project":"rbitnet"}]
POLICIES = {
    60: "47d07968628bf9004ed2d8c2cd6e656bbfb4c1bd",
    30: "d7dcb47194caecd4b993a183ba2ecc75ae0156b4",
}
POLICY_PATH = "examples/export-expiry/policy/packs/export-link-expiry.json"
ASSET = "openguildkit-0.18.0.tgz"
ARCHIVE_HASH = "c658547bb7ffb1cd61e6e4b1f83dd1b4f1b6297cf384184ac2a2caab02fa0456"
URL = f"https://github.com/Sandbox-podcast/OpenGuildKit/releases/download/v0.18.0/{ASSET}"


def run(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd)


def fetch(path, repository, *commits):
    run("git", "init", "--bare", "-q", path)
    run("git", "-C", path, "fetch", "--no-tags", "--depth=1", f"https://github.com/{repository}.git", *commits)


def install(kit):
    kit.mkdir()
    archive = kit / ASSET
    run("curl", "--proto", "=https", "--tlsv1.2", "-fsSL", "--max-time", "120", "-o", archive, URL)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_HASH:
        raise ValueError("The release archive checksum does not match the published digest.")
    run("tar", "-xf", archive, "-C", kit)
    cli = kit / "package/bin/openguildkit.mjs"
    if run("node", cli, "--version").strip() != b"0.18.0":
        raise ValueError("Unexpected OpenGuildKit version.")
    return cli


def main():
    case = next(row for row in CASES if row["project"] == sys.argv[1])
    out = pathlib.Path("comparison").resolve()
    out.mkdir()
    rows = []
    with tempfile.TemporaryDirectory(prefix="ogk260-") as directory:
        root = pathlib.Path(directory)
        target, policy = root / "target.git", root / "policy.git"
        # Both arms use these same local, read-only Git objects.
        fetch(target, case["repo"], case["head"], case["base"])
        fetch(policy, "Sandbox-podcast/OpenGuildKit", *POLICIES.values())
        profile = run("git", "-C", target, "show", f"{case['base']}:openguildkit.json")
        profile_hash = hashlib.sha256(profile).hexdigest()
        for trial in range(1, 4):
            order = ["openguildkit", "shared"] if (trial % 2 == (case["project"] == "documentalist")) else ["shared", "openguildkit"]
            for limit, policy_commit in POLICIES.items():
                expected = "success" if case["minutes"] <= limit else "failure"
                for arm in order:
                    path = out / f"{trial}-{limit}-{arm}"
                    refs = ["--policy-repo", policy, "--policy-commit", policy_commit,
                            "--target-repo", target, "--commit", case["head"], "--output", path]
                    start = time.perf_counter()
                    if arm == "openguildkit":
                        if limit == 60:
                            cli = install(root / f"kit-{trial}")
                        evaluation = time.perf_counter()
                        run("node", cli, "check", *refs, "--profile-commit", case["base"])
                    else:
                        evaluation = start
                        run(sys.executable, "examples/export-expiry/shared-check.py", *refs, "--policy-path", POLICY_PATH)
                    end = time.perf_counter()
                    evidence = json.loads((path / "evidence.json").read_text(encoding="utf-8"))
                    assert (path / "AGENTS.md").stat().st_size
                    assert evidence["commit"] == case["head"]
                    if arm == "openguildkit":
                        assert evidence["profileCommit"] == case["base"]
                        assert evidence["profileSha256"] == profile_hash
                        assert (evidence["policyCommit"], evidence["actualMinutes"], evidence["maxMinutes"], evidence["state"]) == (policy_commit, case["minutes"], limit, expected)
                    else:
                        assert (evidence["policy_commit"], evidence["actual_minutes"], evidence["max_minutes"], evidence["status"]) == (policy_commit, case["minutes"], limit, expected)
                    rows.append({"trial": trial, "order": order, "arm": arm, "limit": limit,
                                 "verdict": expected, "seconds": end - start,
                                 "setup_seconds": evaluation - start, "evaluation_seconds": end - evaluation})
    record = {"case": case, "policies": POLICIES, "profile_sha256": profile_hash, "samples": rows}
    (out / "comparison.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
