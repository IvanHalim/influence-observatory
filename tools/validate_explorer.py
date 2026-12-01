"""Browser regression checks for v0.3; optional Playwright + Chromium development tools.

Run: python tools/validate_explorer.py
Requires: pip install playwright && playwright install chromium
Managed Work environments use their supported browser interface for UI validation;
this script provides the equivalent reproducible suite for local development.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from influence_observatory.core import Post, parse_timestamp
from influence_observatory.demo import make_content_demo
from influence_observatory.content import relationship_pairs
from influence_observatory.report import build_payload, save_report


def main():
    from playwright.sync_api import sync_playwright
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screenshots',type=Path)
    args=parser.parse_args()
    options={'headless':True}
    if os.environ.get('OBSERVATORY_BROWSER_CONFIG'):
        options.update(json.loads(Path(os.environ['OBSERVATORY_BROWSER_CONFIG']).read_text()))
    posts,truth=make_content_demo()
    payload=build_payload(posts,truth=truth,repeats=3,minimum_similarity=0)
    checks=[]
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
        temp=Path(temp)
        report=save_report(payload,temp/'report.html')
        browser=p.chromium.launch(**options)
        context=browser.new_context(viewport={'width':1440,'height':1100},accept_downloads=True)
        page=context.new_page();errors=[];requests=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http:','https:')) else None)
        page.goto(report.as_uri())
        assert page.locator('#postCount').inner_text()=='78'
        assert page.locator('#pairCount').inner_text()=='5'
        assert page.locator('#signal option[value=semantic]').is_disabled()
        configurations=0
        for method in payload['analyses']:
            for similarity in (0,50,70,100):
                for window in (0,60,14*86400,90*86400):
                    page.evaluate('''([m,s,w])=>{
                      document.getElementById('signal').value=m;
                      document.getElementById('similarity').value=s;
                      document.getElementById('window').value=w;
                      document.getElementById('window').dispatchEvent(new Event('input'));
                    }''',[method,similarity,window])
                    actual=page.evaluate('currentEdges.map(({shared_objects,...rest})=>rest)')
                    expected=relationship_pairs(payload['analyses'][method]['evidence'],3,similarity,window)
                    assert actual==expected,(method,similarity,window)
                    assert page.locator('#observedBaseline').inner_text()=='5'
                    configurations+=1
        checks.append(f'Full Python/browser witness parity for {configurations} settings; fixed reference unchanged')
        page.locator('#reset').click()
        page.locator('#heatmap button[data-sim="50"][data-win="1209600"]').click()
        assert page.locator('#similarity').input_value()=='50'
        assert page.locator('#pairCount').inner_text()=='6'
        page.locator('#pairSearch').fill('delayed_A')
        assert page.locator('#pairs button').count()==1
        page.locator('#pairs button').click()
        assert '75.00 / 100' in page.locator('#evidence').inner_text()
        page.locator('#nextEvent').click()
        assert page.locator('#witness').input_value()=='1'
        assert 'content_0051' in page.locator('#evidence').inner_text()
        page.locator('#previousEvent').click()
        assert page.locator('#witness').input_value()=='0'
        checks.append('Heatmap applies settings, table search, side-by-side chronological evidence')
        with page.expect_download() as download:page.locator('#download').click()
        destination=temp/'pairs.csv';download.value.save_as(destination)
        with destination.open(newline='') as stream:exported=list(csv.DictReader(stream))
        assert len(exported)==6 and all(row['minimum_similarity']=='50' for row in exported)
        assert all(row['source_post_ids'] and row['analysis_start_utc'] for row in exported)
        checks.append('CSV retains all pairs despite search; active parameters and source IDs included')
        page.locator('#periodStart').fill('2026-02-01T00:00:00')
        assert page.locator('#pairCount').inner_text()=='0'
        page.locator('#window').fill('7776001')
        assert 'Time gap must' in page.locator('#parameterError').inner_text()
        assert page.locator('#download').is_disabled()
        page.locator('#reset').click()
        page.locator('#threshold').fill('0')
        assert 'positive integer' in page.locator('#parameterError').inner_text()
        page.locator('#reset').click()
        page.locator('#periodEnd').fill('2025-01-01T00:00:00')
        assert 'valid analysis period' in page.locator('#parameterError').inner_text()
        checks.append('Date filters, invalid settings clear stale results and disable export')
        page.locator('#reset').click()
        page.locator('#network [data-edge="1"]').focus()
        page.keyboard.press('Enter')
        assert 'debate_A' in page.locator('#pairTitle').inner_text()
        page.locator('#csvHelp').click();assert page.locator('#csvDialog').is_visible()
        page.keyboard.press('Escape');assert not page.locator('#csvDialog').is_visible()
        page.locator('#referenceType').select_option('legacy')
        assert page.locator('#observedBaseline').inner_text()=='3'
        page.locator('#referenceType').select_option('content')
        checks.append('Graph keyboard activation, modal dismissal and preserved legacy reference')
        for width,height in ((1440,1100),(390,844)):
            page.set_viewport_size({'width':width,'height':height})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.select_option('#signal','tfidf')
            assert page.locator('#pairCount').inner_text()=='6'
            if args.screenshots:
                args.screenshots.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(args.screenshots/f'{width}.png'),full_page=True)
        checks.append('Desktop and mobile layouts and controls')
        malicious=[]
        for i in range(3):
            for a in ['<img src=x onerror="window.__xss__=1">','B']:
                malicious.append(Post(str(len(malicious)),a,parse_timestamp('2026-01-01T00:00:00Z'),
                    f'</script><script>window.__xss__=1</script> story {i}',f'https://example.org/{i}'))
        hostile=save_report(build_payload(malicious,title='<img src=x onerror="window.__xss__=1">',repeats=1,minimum_similarity=0),temp/'hostile.html')
        page.goto(hostile.as_uri())
        assert page.evaluate('typeof window.__xss__')=='undefined'
        assert page.locator('#evidence img').count()==0
        assert '</script>' in page.locator('#evidence').inner_text()
        checks.append('Imported hostile text remains inert in title, graph, table and evidence')
        limited=save_report(build_payload(posts,repeats=1,minimum_similarity=50),temp/'limited.html')
        page.goto(limited.as_uri())
        assert page.locator('#heatmap button[data-sim="30"]').first.is_disabled()
        page.locator('#similarity').evaluate("el=>{el.value='30';el.dispatchEvent(new Event('input'));}")
        assert 'supports similarity 50' in page.locator('#parameterError').inner_text()
        checks.append('Precomputation limits cannot silently produce incomplete results')
        assert not errors,errors
        assert not requests,requests
        browser.close()
    result={'status':'passed','engine':'Chromium via Playwright','checks':checks,
            'scorer_configurations':configurations,'javascript_errors':errors,'automatic_http_requests':requests}
    (ROOT/'benchmarks/browser_validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
