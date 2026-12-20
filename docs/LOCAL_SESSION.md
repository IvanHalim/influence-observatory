# Local CSV sessions

Install once using the [quick start](../README.md#quick-start). Then run the following from a terminal, substituting the path to your own CSV.

```sh
influence-observatory analyze "my_posts.csv"
```

The same command without a path opens the file picker, drop zone and **Try an example** action. Add `--no-open` to start without launching a browser. The module form is `python -m influence_observatory analyze "my_posts.csv" --no-open`. Both use the same installed Python application. The basic workflow runs without a JavaScript runtime installed on the command line, model downloads, credentials or a remote service.

## Open, refresh and stop

The terminal prints a private address on `127.0.0.1` with an available port and a random session key. Open the entire address, including its final slash, on the same computer if the browser does not launch. Keep that terminal running. If a local network policy forbids binding a loopback socket, use the [advanced offline commands](WORKFLOWS.md) or another permitted local environment.

The app reads the command-line file once. A file selected in the page travels from your browser to the local Python process. The original stays unchanged. A rerun uses the retained bytes. To incorporate disk edits, select the edited file again. See [supported CSV inputs](QUICK_INPUTS.md) for the mapping rules and scope.

Refresh can recover current progress, submitted settings and the latest completed result while that session runs. One analysis runs at a time. **Cancel** stops the active worker and discards unfinished output. A local file read already in progress may finish before cancellation. You can adjust settings and retry with the retained data. A failed or canceled attempt leaves the preceding completed result intact. A successful new run replaces that result. Save any earlier study you want to keep before starting another.

Press **Ctrl+C** in the terminal to end the session. Closing the browser tab alone leaves the service running. Session data expires when the process stops. After a restart or crash, launch a new session and load the source again.

## Save and share

**Save report** downloads a self-contained HTML file. The suggested name uses a random download ID and the local run number, for example `observatory-7c31de0905a2-run-1.html`. The ID is independent of the private session key. Find the file in your browser's downloads or the location you chose. A repeated download of the same run can reuse the suggested name. If the browser blocks the download or the destination is unwritable, choose a writable location with free space and try again before stopping the service. The application cannot check whether your browser wrote the file.

The HTML keeps the analyzed scope, original source evidence for that scope and embedded advanced workspace. A sampled report remains a sample offline. Keep the original CSV for a deeper rerun. Opening the saved report requires only a browser with JavaScript enabled. Links you explicitly open may leave your computer.

Save annotations separately with the relevant advanced review export before switching runs or stopping. Browser storage can depend on the report's origin, including its port. Reopening a downloaded copy or launching a different session can change that origin. Use the matching report and [compatible review history](WORKFLOWS.md#review-and-restore) to restore decisions. Changed inputs, row selections or analytical settings can require reassessment. Notes and bookmarks leave the analytical evidence unchanged.

The advanced pair-table CSV exporter quotes fields and doubles embedded quotes. It prefixes a single quote to cells starting with `=`, `+`, `-`, `@`, a tab or a carriage return to reduce spreadsheet formula interpretation. This display precaution can change the exported text. Consult the original records in the HTML or JSON for exact values.

## Privacy and limits

Keep the address, reports, exported evidence and review files private. The terminal and browser history may retain the session URL. The server checks the loopback host, session path, browser origin and a session header on changes. It serves only the application, progress and session artifacts. Browser requests cannot ask the server to open local paths. HTTP request logging is disabled. These controls assume a trusted computer and browser profile. They provide no isolation from other software with access to those resources.

Input and completed results stay in memory. The importer uses temporary working files under the system temporary directory. Normal completion, cancellation and terminal shutdown clean up the worker's scratch directory. A forced process kill or machine failure can leave temporary data behind. Downloads and browser storage can persist after shutdown.

The service limits a CSV to 16 MiB and settings to 64 KiB. A worker stops after five minutes and rejects serialized analysis results above 128 MiB. Memory use during analysis or browser rendering can exceed the serialized size. For dense or large inputs, shorten the study interval, reduce comparison methods or export a smaller CSV. The [research workspace commands](WORKFLOWS.md) have separate resource limits.
