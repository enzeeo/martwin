# Martwin on Northflank Sandbox

Use one combined service on **Northflank Cloud → Sandbox**. Sandbox advertises
up to $20/month in cloud resources across two services, two jobs and one
database, with always-on compute and a payment method required to verify the
account. Start with `nf-compute-50` (0.5 vCPU, 1,024 MiB, $12/month at the
published rate). Confirm that this plan is available and covered by your
remaining free allocation in the dashboard. Use one replica and ephemeral
storage. Stay on Sandbox. [Northflank pricing](https://northflank.com/pricing) ·
[Compute plans and quotas](https://northflank.com/docs/v1/application/billing/resource-plans-and-quotas)

## Calibrate before publishing the branch

Pinecone Starter supplies embeddings for the catalog passages and objective
queries using `multilingual-e5-large`. Martwin stores the catalog vectors in the
image and compares them locally. No Pinecone index is required.

On a machine with the existing INDUS export and Python environment, run the
calibration with a Starter key you set privately in your shell as
`PINECONE_API_KEY`. The key is runtime input only.

```sh
uv run --no-sync python -m tools.calibrate_pinecone --output src/backend/catalog/pinecone_embeddings.json
```

The tool uses nine objectives to fit a threshold and compares the resulting
feature selections with the pinned INDUS model on eight separate objectives.
Review the additions and omissions in the report, including the paraphrases and
exclusions, before including the generated file in the branch you publish.
Regenerate the file when the source catalog changes. It contains the model name,
catalog digest, threshold and vectors. The local INDUS baseline ran on all 17
objectives. The Pinecone side of the comparison requires your Starter key and a
production threshold has yet to be verified.

Starter includes 5 million embedding tokens per model per month, temporarily
increased to 10 million through December 31, 2026. The provider enforces the
monthly allowance and Martwin reports its HTTP 429 without retrying or switching
models. OpenRouter is separate. Its free account allows 50 free-model calls per
day and 20 per minute. A normal selection uses two OpenRouter calls when it has
eligible families, for up to 25 complete selections per day before other usage
or failed calls. [Pinecone limits](https://docs.pinecone.io/reference/api/database-limits/rate-limits) ·
[Pinecone promotion](https://docs.pinecone.io/release-notes/2026) ·
[OpenRouter pricing](https://openrouter.ai/pricing)

## Dashboard setup

The service builds from a published Git branch. Use `pinecone-northflank` after
the calibrated catalog has been reviewed and the push approved.

1. In your Sandbox project, choose **Create new → Service → Combined**. Choose
   the Martwin repository and branch `pinecone-northflank`.
2. Under **Build options**, set **Dockerfile**, engine **BuildKit**, Dockerfile
   path **`/Dockerfile`**, context **`/`**, and **Target build stage**
   **`northflank`**. Keep the Docker CMD default and the build arguments empty.
   This target installs the server and terrain dependencies and skips the INDUS
   export stage. [Dockerfile build settings](https://northflank.com/docs/v1/application/build/build-with-a-dockerfile)
3. Use **one instance** on `nf-compute-50` if it is covered by Sandbox. Under
   **Networking**, configure **`7860`**, protocol **HTTP**, port name **`http`**.
   Choose **Public** to get an HTTPS URL. [Port settings](https://northflank.com/docs/v1/application/network/configure-ports)
4. Under **Runtime environment**, set the following configuration. Enter only
   the secret values yourself, either in a linked runtime secret group or in
   the service's runtime secret fields.

   | Name | Value |
   | --- | --- |
   | `PORT` | `7860` |
   | `MARTWIN_FEATURE_ENCODER` | `pinecone` (also set by the target) |
   | `PINECONE_API_KEY` | Pinecone Starter key |
   | `OPENROUTER_API_KEY` | OpenRouter free account key |
   | `OPENROUTER_MODEL` | Leave unset for `nvidia/nemotron-3-ultra-550b-a55b:free` |
   | `MARTWIN_DATA_REPO` | `enzeeoai/martwin-scoring` |
   | `MARTWIN_DATA_REVISION` | Full commit SHA for the prepared dataset version you intend to serve |
   | `HF_TOKEN` | Hugging Face read token scoped to the private dataset |
   | `GUARDIANS_TERRAIN_DIR` | Leave unset to download the bundle |
   | `MARTWIN_PINECONE_CATALOG` | Leave unset to use the artifact included in the image |

   The prepared dataset must have `manifest.json` at its root alongside the
   terrain arrays and any prepared sidecars. The app downloads it to
   `/home/user/app/data/scoring` before opening the HTTP port. Allow enough
   ephemeral disk for the download and expect a fresh instance to download it
   again. If a complete bundle is already available on a mounted path, set
   `GUARDIANS_TERRAIN_DIR` to the path containing its manifest and leave the
   download settings unset. Confirm Sandbox coverage before adding a
   persistent disk. [Prepared bundle format](starman-integration.md) ·
   [Combined service setup](https://northflank.com/docs/v1/application/getting-started/build-and-deploy-your-code)
5. Under **Health checks**, use HTTP GET **`/healthz`** on **`7860`** for startup
   and readiness. Set a startup grace period that covers a fresh terrain
   download. Start with a 300-second budget (10-second period, 30 failures) and
   a 5-second timeout if the dashboard accepts those values. Set the readiness
   check to a 10-second period and 5-second timeout. Compare the startup budget
   with the measured first download before relying on it. The health route
   checks the web server. A selection and scoring request verify the providers
   and bundle. [Health check settings](https://northflank.com/docs/v1/application/observe/configure-health-checks)
6. After the service starts, verify `GET /healthz` returns
   `{"status":"ok"}`. Run a real objective from the UI and confirm
   `POST /api/select/stream` reaches `done`. Review the returned comparisons and
   run `POST /api/score` through **Find Earth matches**. Check the score response
   against the prepared bundle, and record cold download time and peak memory
   for a global search in the service metrics. Repeat with Accessibility
   enabled if the production bundle includes the corresponding sidecars.

## Local verification and its limits

The Northflank target built locally for ARM64 and AMD64 without ONNX Runtime,
tokenizers, PyTorch or an INDUS export. Both architectures served the selection
stream with offline provider fixtures, returned the expected statuses for
Pinecone quota exhaustion and outage, and scored 8,806 Utah cells with real
terrain arrays. Under a local 0.5 vCPU and 1 GiB cap on ARM64, app-process startup
to health took 2.46 seconds with the bundle already mounted. The first
two-feature search took 1.12 seconds, with a 177 MiB container peak and 127 MiB
Uvicorn peak RSS. This run did not include image pull, terrain download, or live
provider latency. Global terrain memory and Sandbox limits for the specific
account and service still need a live check.
