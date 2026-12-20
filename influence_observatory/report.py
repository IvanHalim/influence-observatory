"""Package evidence into an offline, interactive HTML report."""

from dataclasses import asdict
from pathlib import Path
import json

from .core import shared_evidence, null_comparison, score_pairs, evaluate_pairs
from .content import content_evidence, finite_number
from .experiments import content_null
from . import __version__


def build_payload(posts, title=None, truth=None, repeats=31, *, minimum_similarity=30,
                  max_window_seconds=90*86400, encoder=None, comparison_limit=2000000,
                  run_references=True, methods=None, skip_dense_layers=False):
    if not posts:
        raise ValueError("A report requires at least one post")
    finite_number(max_window_seconds, "max_window_seconds")
    finite_number(minimum_similarity, "minimum_similarity", maximum=100)
    rows = []
    for post in posts:
        row = asdict(post)
        row["timestamp"] = post.timestamp.isoformat()
        row["timestamp_seconds"] = post.timestamp.timestamp()
        rows.append(row)
    title = title or ("Synthetic sharing study" if truth is not None else "Imported dataset")
    stamps = [p.timestamp.timestamp() for p in posts]
    scope_window = min(max_window_seconds, max(stamps)-min(stamps))
    methods = list(methods) if methods is not None else ["url", "text", "exact", "normalized", "jaccard", "tfidf"]
    if not methods or len(set(methods)) != len(methods) or set(methods) - {"url", "text", "exact", "normalized", "jaccard", "tfidf", "semantic"}:
        raise ValueError("Choose unique supported analysis methods")
    if encoder is not None:
        if "semantic" not in methods:
            methods.append("semantic")
    analyses, omitted = {}, {}
    for method in methods:
        try:
            analyses[method] = content_evidence(posts, method, minimum_similarity, scope_window,
                                                encoder=encoder, comparison_limit=comparison_limit)
        except ValueError as exc:
            if not skip_dense_layers or not str(exc).startswith("Too many content comparisons"):
                raise
            # Only the lightweight CSV preset may drop a whole comparison layer.
            # Never return the part of a layer examined before the guard fired.
            omitted[method] = str(exc)
    payload = {"schema_version": 4, "version": __version__, "title": title,
               "synthetic": truth is not None, "posts": rows,
               "max_window_seconds": 300,
               "signals": {signal: shared_evidence(posts, 300, signal, comparison_limit=comparison_limit)
                           for signal in ("url", "text")} if run_references else {},
               "reference": null_comparison(posts, repeats=repeats, comparison_limit=comparison_limit) if run_references else None,
               "analyses": analyses,
               "scope": {"start": min(stamps), "end": max(stamps),
                         "max_window_seconds": scope_window, "minimum_similarity": minimum_similarity,
                         "complete_within_bounds": True},
               "semantic": encoder.metadata() if encoder is not None else {
                   "unavailable": "Not precomputed. Rebuild with --semantic-model and a local sentence model."},
               "event_definition": "Maximum one-to-one matching of distinct normalized text per account pair (canonical URLs for links). Repeated identical content counts once across the selected period.",
               "defaults": {"method": "jaccard" if "jaccard" in analyses else next(iter(analyses), methods[0]), "similarity": max(70, minimum_similarity),
                            "window_seconds": min(14*86400, scope_window), "min_events": 3},
               "content_reference": content_null(posts, repeats=repeats, comparison_limit=comparison_limit) if run_references else None}
    if omitted:
        payload["scope"]["omitted_methods"] = omitted
        if not analyses:
            payload["scope"]["complete_within_bounds"] = False
            payload["semantic"]["unavailable"] = "No pair comparisons completed within the quick limit. Try a shorter gap in the advanced settings."
    if truth is not None and run_references:
        payload["synthetic_evaluation"] = evaluate_pairs(
            score_pairs(payload["signals"]["url"], 3, 60), truth)
        payload["ground_truth"] = truth
    return payload


def attach_community(payload, result, capabilities, *, days=7, method="normalized", minimum=2,
                     gap=3600, score=70, repeats=19, seed=17, comparison_limit=2_000_000):
    """Attach fixed full-import comparisons. The browser/Node engine builds the windows."""
    from .contextual import compare
    from .core import parse_timestamp

    config = result.manifest["config"]
    period = result.manifest.get("period") or {}
    stamps = [p.timestamp for p in result.posts]
    settings = dict(days=days, method=method, minimum=minimum, gap=gap, score=score,
                    platform="", overlap=0.25, shared=1, basis="reviewed")
    for key, boundary in [("start", min), ("end", max)]:
        value = config.get(key) or period.get(key)
        if value or stamps:
            timestamp = parse_timestamp(value) if value else boundary(stamps)
            settings[key] = timestamp.date().isoformat()
    reference = (compare(result, method=method, min_events=minimum, min_similarity=score, window_seconds=gap,
                         seed=seed, repeats=repeats, comparison_limit=comparison_limit)
                 if repeats else {"status": "skipped", "reason": "Reference experiments disabled at import."})
    payload["community"] = dict(settings=settings, capabilities=capabilities, reference=reference)


def explorer_template(include_narrative=False, include_accounts=False, parliament_case=False, include_community=False):
    template = Path(__file__).with_name("explorer.html").read_text(encoding="utf-8")
    assets = {"SCORER": "relationships.js", "REVIEW": "review.js",
              "NARRATIVE_PANEL": "narrative_desk.html", "NARRATIVE_SCRIPT": "narrative_desk.js"}
    for token, name in assets.items():
        include = include_narrative or not token.startswith("NARRATIVE")
        source = Path(__file__).with_name(name).read_text(encoding="utf-8") if include else ""
        if token == "NARRATIVE_SCRIPT" and include:
            source += "\nstartNarrativeDesk(data);"
        template = template.replace("__OBSERVATORY_" + token + "__", source)
    panel = ""
    script = ""
    if include_accounts:
        panel = Path(__file__).with_name("account_desk.html").read_text(encoding="utf-8")
        names = ("account_history.js", "account_engagement.js", "account_layers.js", "account_contradictions.js", "account_desk.js")
        script = "\n".join(Path(__file__).with_name(name).read_text(encoding="utf-8") for name in names)
        script += "\nstartAccountDesk(data);"
        if parliament_case:
            panel = Path(__file__).with_name("parliament_tour.html").read_text(encoding="utf-8") + panel
            script += "\n" + Path(__file__).with_name("parliament_tour.js").read_text(encoding="utf-8")
    template = template.replace("__OBSERVATORY_ACCOUNT_PANEL__", panel).replace("__OBSERVATORY_ACCOUNT_SCRIPT__", script)
    panel = script = ""
    if include_community:
        panel = Path(__file__).with_name("community_desk.html").read_text(encoding="utf-8")
        script = "\n".join(Path(__file__).with_name(name).read_text(encoding="utf-8")
                           for name in ("communities.js", "community_desk.js"))
        script += "\nstartCommunityDesk(data);"
    return template.replace("__OBSERVATORY_COMMUNITY_PANEL__", panel).replace("__OBSERVATORY_COMMUNITY_SCRIPT__", script)


def render_html(payload):
    template = explorer_template("narrative" in payload, "accounts" in payload,
                                 payload.get("case_study", {}).get("id") == "uk-parliament", "community" in payload)
    # The JSON lives inside a script element. Escape '<' even for application/json
    # so imported text cannot terminate that element with a closing script tag.
    encoded = json.dumps(payload, ensure_ascii=True).replace("<", "\\u003c").replace(
        ">", "\\u003e").replace("&", "\\u0026")
    return template.replace("__OBSERVATORY_PAYLOAD__", encoded)


def build_import_payload(result, title=None, *, include_narrative=True, narrative_config=None, narrative_profile="civic",
                         narrative_cache=None, model_session=None, review_weights=None, review_seed=17, include_accounts=False,
                         observations=None, experimental=True, **kwargs):
    """Incomplete datasets still get a review desk without fabricated timestamps."""
    from .review import attach_import
    posts = result.posts
    if posts:
        payload = build_payload(posts, title or "Imported research dataset", **kwargs)
    else:
        payload = {"schema_version": 4, "version": __version__, "title": title or "Review-only import",
                   "synthetic": False, "posts": [], "analyses": {}, "reference": None,
                   "content_reference": None, "scope": {"start": 0, "end": 0, "minimum_similarity": 0,
                   "max_window_seconds": 0, "complete_within_bounds": True},
                   "defaults": {"method": "jaccard", "similarity": 70, "window_seconds": 0, "min_events": 3},
                   "semantic": {"unavailable": "No analysis-eligible posts"},
                   "event_definition": "No account/time analysis available. Inspect retained records and validation issues."}
    attach_import(payload, result)
    if include_narrative:
        from .narrative import analyze_narratives
        from .priority import build_queue
        records = _with_linked_context(result)
        import_scope = result.manifest["config"]
        settings = {k: import_scope[k] for k in ("max_records", "start", "end")}
        settings.update(narrative_config or {})
        run = analyze_narratives(records, result.manifest["dataset_fingerprint"],
                                 config=settings, cache=narrative_cache, profile=narrative_profile, model_session=model_session)
        run["queue"] = build_queue(run, weights=review_weights, seed=review_seed)
        payload["narrative"] = run
        if narrative_profile in {"open-en", "open-model"}:
            from .narrative import DEFAULT_CONFIG
            shared = {k: v for k, v in settings.items() if k in DEFAULT_CONFIG}
            payload["narrative_baseline"] = analyze_narratives(
                records, result.manifest["dataset_fingerprint"], config=shared,
                profile="open-en" if narrative_profile == "open-model" else "civic")
    if include_accounts:
        from .accounts import account_bundle
        payload["accounts"] = account_bundle(result, payload.get("narrative"), observations, experimental=experimental)
    return payload


def _with_linked_context(result):
    """Resolve only retained, unambiguous, same-namespace references in this import."""
    by_source = {(r.get("platform_namespace", result.manifest["config"]["namespace"]), r["source_post_id"]): r for r in result.records
                 if not {"conflicting_id", "time_filter_unresolved"}.intersection(r["quality_flags"])}
    records = []
    for r in result.records:
        metadata = dict(r["metadata"])
        linked = {}
        for relation in ("reply_to", "quote_of", "repost_of"):
            other = by_source.get((r.get("platform_namespace", result.manifest["config"]["namespace"]), metadata.get(relation)))
            if other is not None and other["post_id"] != r["post_id"]:
                linked[relation] = {k: other[k] for k in ("post_id", "account_id", "text")}
        if linked:
            metadata["linked_context"] = linked
        # Account-only projections must not invalidate v0.5 corrections for identical
        # model inputs. Raw source metadata was already part of the original key.
        source = {k: v for k, v in r.items() if k not in {"platform_namespace", "source_account_id", "display_name", "timestamp_precision", "repost_author_id"}}
        records.append({**source, "metadata": metadata})
    return records


def save_report(payload, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Rebuild the same bytes as the LF-normalized offline examples on every OS.
    path.write_text(render_html(payload), encoding="utf-8", newline="\n")
    return path
