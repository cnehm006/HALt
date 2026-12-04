# Build diagnosis and container delivery

The pipeline runs Linux and Windows validation, sanitizers, and a container check. It also saves a short diagnosis beside the raw logs when a wrapped stage fails.

## Diagnose a build locally

Activate the Python environment first:

```bash
python scripts/ci_step.py build -- bash scripts/build.sh
PYTHONPATH=python python -m halt.triage reports/ci/build.log --exit-code 1
python -m pytest tests/tooling -v --junitxml=reports/tooling-junit.xml
```

Use the actual exit code when diagnosing an existing log. The wrapper does this automatically and returns the child command's exit code. A successful diagnosis does not turn a failed build green.

The classifier uses ordered regular expressions for dependency, compiler, linker, sanitizer, test, infrastructure, and cancellation messages. Reports include matching line numbers and suggestions, retain multiple matches, and use `unknown` when nothing matches. These are likely causes, not proof. This is an offline rules baseline, not an LLM or a self-healing system. It never executes a suggested fix or retries a stage.

Common credential patterns are redacted in diagnostic excerpts. The raw log remains unchanged for debugging, so don't put credentials in command output. The redactor cannot guarantee removal of every possible secret.

An AI extension would consume reviewed, redacted excerpts and return a structured suggestion with supporting lines. Before allowing any automated recovery, evaluate it on labeled failures, measure false classifications, restrict actions to an allowlist, bound retries, and preserve the original failure. No external model is called by this project.

## Windows dependency builds

The October CI run spent nearly an hour building dependencies and was cancelled during gRPC's debug build. The workflow now checks out a fixed vcpkg commit, uses a release-only host and target triplet, and caches binary archives. The test script already builds HALt in Release on Windows.

The cache key includes the runner label, pinned vcpkg revision, manifest, and triplet contents. vcpkg also checks package ABI compatibility; a cache hit is not a reason to skip tests. The 120-minute job limit allows a cold build to finish. This is not a measured speedup until comparable runs complete.

See Microsoft's [binary-cache configuration](https://learn.microsoft.com/en-us/vcpkg/reference/binarycaching). Linux still uses Ubuntu packages; neither the Ubuntu image tag nor apt packages are pinned to immutable digests or a package snapshot.

## Container

```bash
docker build -t halt:local .
bash scripts/container_check.sh halt:local
docker run --rm -p 127.0.0.1:8051:8000 halt:local
```

Open http://127.0.0.1:8051. Bind the published port to loopback: the console is a local lab tool, not an authenticated public service. Inside the container, HTTP listens on all interfaces so Docker can forward the port; the C++ gRPC process remains on container loopback. The runtime runs as UID 10001.

The build stage compiles C++ and runs its unit tests. The runtime contains the simulator, Python client, console, and test sources so validation buttons still work. CI starts the console and runs the gRPC integration suite inside the image before saving it as an artifact. That suite owns a separate simulator process; the console health check tests the console's own process. The native web suite separately tests HTTP controls and validation against the same console device.

## Continuous delivery

Run **Deliver tested container** manually on `main`. It calls the complete CI workflow for that commit. Only if every required job passes does the publish job load the tested image artifact, verify its revision label, and push it to:

```text
ghcr.io/cnehm006/halt:sha-<full commit SHA>
```

The publishing job alone gets `packages: write`. Pull requests do not run it. The image is promoted from the tested artifact, not rebuilt after validation. The workflow summary records the registry digest; use that digest when an immutable deployment reference is needed. A SHA-named tag is a naming convention, not registry-enforced immutability.

This is continuous delivery to a registry with a manual release trigger. There is no automatic production deployment, Kubernetes cluster, Jenkins installation, or rollback controller. A rollback would run a previously verified image digest. Package visibility is separate from repository visibility and may need adjustment before anonymous pulls work.
