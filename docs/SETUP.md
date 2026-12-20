# Setup by workflow

[Documentation index](README.md) · [First report](../README.md#quick-start) · [Release environment and checks](validation/V071_VALIDATION_REPORT.md)

Use a checkout or extracted source ZIP for examples, scripts and notebooks. The wheel contains the application, including its offline interface. Run commands from the source root unless stated otherwise.

| Workflow | What you need |
| --- | --- |
| [Analyze a CSV](LOCAL_SESSION.md) | Installed Python package and a browser with JavaScript enabled. The session needs a free loopback port. |
| Open an existing HTML report | Chrome with JavaScript enabled, reading the local file. No server, Python or weights. Explicit source links can leave the report. |
| Use account views in the browser | Same browser. Enable local storage for persistence and allow downloads for exports. Keep a portable copy before moving a report or changing profiles. |
| Generate basic reports, including `--accounts` | Python 3.10+ with the standard library. On Windows install the package for `tzdata`. Named zones need a system IANA database or `tzdata` on other systems. |
| Build a community report | Core Python with `--bundle` or `--input ... --communities`. Node 18+ enables study replay and the `--study` builder option. |
| Export a computed account view | Node.js 18+ on PATH for `--account-query`, `analyze_account_view` and the standalone JS exporter. No npm packages needed for this operation. |
| Replay the model example | Core Python and matching bundled recording. No model runtime, weights or Node. |
| Run new model predictions | Model extra, compatible native build and exact GGUF below. |
| Compute new sentence similarities | Separate semantic extra and a compatible local encoder. |
| Run lessons | Notebook extra. Account Histories and Communities, Claims and Context also need Node. Optional live inference cells need the corresponding runtime and local weights. |
| Run development checks | Git, Python and Node for the full unit and parity suite. Add locked npm dependencies for DOM and browser tests, Chromium for visual interactions and the dev extra for Python browser, kernel and build tools. [Commands](../CONTRIBUTING.md) |

Use [Python 3.12](https://devguide.python.org/versions/) and, when needed, [Node 24 LTS](https://nodejs.org/en/about/previous-releases). Minimum versions describe compatibility. The release checks used Python 3.12.16, Node 24.22.3 and Chrome 158 on Apple Silicon, macOS 13.4. Linux, Windows, Intel Macs, other browser engines and minimum runtime versions were **not tested in this release**.

## macOS

Use a fresh environment to install the command once. If your Python 3.12 interpreter has another name, substitute its full path. Installing from source can require network access for Python build tools.

```sh
python3.12 -m venv .venv-overview
source .venv-overview/bin/activate
python -m pip install .
influence-observatory analyze "my_posts.csv"
```

In a later terminal, repeat just the activation and launch steps. If you have the wheel, you can replace the install step with `python -m pip install /path/to/influence_observatory-0.7.1-py3-none-any.whl`. Omit the CSV path to select a file or try the fictional example. Press **Ctrl+C** in the terminal to stop.

## Linux

Use the POSIX commands above with a compatible interpreter and its venv module. If a system lacks zone data, install `python -m pip install tzdata` in the environment before loading named zones such as Europe/London. This platform was not tested in this release.

## Windows

PowerShell example, not tested in this release. Use the environment's interpreter in place of `python3` in the quickstart. The package declares `tzdata>=2024.1` on Windows.

```powershell
py -3.12 -m venv .venv-overview
.\.venv-overview\Scripts\Activate.ps1
python -m pip install .
influence-observatory analyze "my_posts.csv"
```

## Notebooks

In an activated environment, run `python -m pip install ".[notebook]"` and then `jupyter lab notebooks`. Choose the matching kernel and run from the beginning. The six [lessons](README.md#lessons) retain their published outputs. Re-execution can replace those outputs, so work in a copy for historical comparisons. The English lesson uses recorded predictions by default. The optional live switch is off. No lesson downloads weights on execution.

## Replay the recorded model

```sh
python3 tools/build_model_case.py --out outputs/replay.html
```

The journal contains responses for [16 fictional development posts](../data/model_case/SOURCE.md). The builder rechecks evidence against the inputs and makes zero model calls. Open **Narrative → Targets and claims → rent control** and compare the first two authors. Replaying a response checks reproducibility. Only a fresh run tests the runtime.

## Local model setup

### Apple Silicon

Use native arm64 Python 3.12 in a separate environment. The [Metal wheel instructions](https://llama-cpp-python.readthedocs.io/en/latest/) apply to this setup. Install the pinned binary before installing the project's model extra. Skip steps already completed. The v0.7.0 checks used both an existing runtime and a clean installation with the same verified local weights. Skip the curl command if the file is already complete.

```sh
python3.12 -m venv .venv-model
source .venv-model/bin/activate
python -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/metal llama-cpp-python==0.3.16
python -m pip install ".[model]"
mkdir -p .cache/observatory
MODEL=.cache/observatory/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
curl -fL -C - 'https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf' -o "$MODEL"
echo "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597  $MODEL" | shasum -a 256 -c -
```

The explicit download is 2,497,281,120 bytes. Budget additional disk for the environment, checkpoints and reports. Repeat the curl command to resume an interrupted transfer. Verify the digest before use. See [model and data sources](DATA_CARD.md#source-notices). On a 16 GiB M1 the [historical study](IMPROVEMENT_REPORT.md#measured-run) took about 11 minutes for 337 calls. The [two v0.7.0 pilot runs](validation/V07_VALIDATION_REPORT.md) took about 29 and 36 seconds of model calls. These are observations on one machine, without a minimum memory guarantee.

### Other platforms

Linux, Windows, Intel Macs and alternative builds were **not tested in this release**. Check [upstream build instructions](https://llama-cpp-python.readthedocs.io/en/latest/) for a native runtime compatible with version 0.3.16 and your hardware. The package extra pins the Python dependency. It cannot ensure a functioning backend. Keep the pinned model and prompt or use recorded replay.

### Run or resume

With the matching interpreter and `MODEL` set as above, use a private output location.

```sh
python -m influence_observatory --input data/model_case/posts.jsonl --namespace pilot --accounts --narrative-profile open-model --gguf "$MODEL" --model-checkpoint outputs/pilot.jsonl --out outputs/pilot.html
```

Protect the journal like the input. Raw answers can quote source text. Repeating the same command reuses first results, including failures. To read existing predictions only, replace `--gguf "$MODEL"` with `--model-replay`. An input, namespace or configuration mismatch can make entries unavailable. Use a new checkpoint to retry after correcting a problem. The application never substitutes the separate grammar comparison for missing model evidence. Inspect status counts and per-record reasons before interpreting any result.

## Optional sentence embeddings

In a separate environment, install `python -m pip install ".[semantic]"` and pass `--semantic-model /path/to/local/sentence-model` to a report command. A Hub identifier also needs an immutable 40-character revision. Only `--allow-model-download` permits a download. The [Parliament example](UK_PARLIAMENT_CASE_STUDY.md) uses frozen vectors and does not need this installation. Fresh embedding inference was not tested in this release.

The SQLite cache under `.cache/observatory/` stores text hashes, model identifiers and vectors. Protect it with the study. Set `--embedding-cache` to isolate projects. Topic overlap can look strong even when positions differ. Long inputs may exceed model token limits.
