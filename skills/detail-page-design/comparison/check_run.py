"""Verify a run's files are untouched and run the technical check on both page.raw.html and page.html.

    python check_run.py --all            # every run and round not checked yet
    python check_run.py --run-id r-abc123 [--force]

Each attempt gets check/raw/ and check/fixed/ (page.jpg, page-mobile.jpg, check-report.json),
rendered from copies in render/raw/ and render/fixed/ with the package images, under the fixed
render conditions recorded in the report. If anything does not match what was recorded (the package,
response.md, page.raw.html, or a page.html that differs from what the allowed fixes give), the problems
are reported and nothing of that attempt is rendered, so it cannot reach the blind rating sheet.
"""
import argparse
import shutil
import sys
from collections import Counter
from pathlib import Path

from common import (PACKAGES, RUNS, apply_allowed_fixes, find_run, iter_runs, package_dir, package_images, read_json,
                    render, sha_file, sha_text, write_json)


def summary(report):
    return {
        'ok': report['ok'], 'errors': len(report['errors']),
        'errors_by_code': dict(Counter(e['code'] for e in report['errors'])),
        'warnings': len(report['warnings']), 'added_text': len(report['added_text']),
        'claim_candidates': len(report['claim_candidates']), 'visual_checks': len(report['visual_checks']),
        'height': report['info'].get('height'),
    }


def package_problems(pkg: Path, card):
    """The package must be the one the run was made with, unchanged."""
    problems = []
    if sha_file(pkg / 'MANIFEST.json') != card['package_manifest_sha256']:
        problems.append('패키지 MANIFEST.json이 실행 이후 바뀌었습니다.')
    manifest = read_json(pkg / 'MANIFEST.json')
    for rel, digest in manifest['files'].items():
        if not (pkg / rel).is_file() or sha_file(pkg / rel) != digest:
            problems.append(f'패키지 파일이 MANIFEST와 다릅니다: {rel}')
    return problems


def integrity(attempt_path: Path, record, image_names):
    """Problems with the stored answer: any one of them means nothing of this attempt is rendered."""
    problems = []
    response = attempt_path / 'response.md'
    if not response.is_file():
        return ['response.md가 없습니다.']
    if sha_file(response) != record['response_sha256']:
        problems.append('response.md가 제출 후 바뀌었습니다.')
    raw_path, page_path = attempt_path / 'page.raw.html', attempt_path / 'page.html'
    if record['raw_sha256']:
        if not raw_path.is_file():
            return problems + ['page.raw.html이 없습니다.']
        raw = raw_path.read_text(encoding='utf-8')
        if sha_text(raw) != record['raw_sha256']:
            problems.append('page.raw.html이 제출 후 바뀌었습니다.')
        expected, _ = apply_allowed_fixes(raw, image_names)
        if not page_path.is_file() or page_path.read_text(encoding='utf-8') != expected:
            problems.append('page.html에 기록되지 않은 수작업 변경이 있습니다(허용된 경로 수정 외).')
    return problems


ASSETS = ('page.jpg', 'page-mobile.jpg', 'check-report.json')


def render_copy(html_file: Path, pkg: Path, stage: Path, out: Path):
    """Render one copy; a browser or page failure is returned as text, not raised, so the other copy
    and the other attempts are still checked."""
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    shutil.copyfile(html_file, stage / 'page.html')
    for image in (pkg / 'images').iterdir():
        shutil.copyfile(image, stage / image.name)
    shutil.rmtree(out, ignore_errors=True)
    try:
        return render.run(stage / 'page.html', pkg / 'input.json', out, images_dir=pkg / 'images'), None
    except (Exception, SystemExit) as error:  # noqa: BLE001 — recorded as the attempt's render failure
        return None, f'{type(error).__name__}: {error}'


def asset_hashes(folder: Path):
    return {name: sha_file(folder / name) for name in ASSETS if (folder / name).is_file()}


def verify_attempt(run_dir: Path, card, record, packages: Path = PACKAGES):
    """Everything recorded still matches the files: package, answer, extraction, page.html and the
    rendered check results. Used before reusing a check and before a page goes on a rating sheet."""
    pkg = package_dir(card['package'], packages)
    path = run_dir / record['dir']
    problems = package_problems(pkg, card) + integrity(path, record, package_images(pkg))
    for kind, recorded in ((record.get('check') or {}).get('assets') or {}).items():
        if asset_hashes(path / 'check' / kind) != recorded:
            problems.append(f'검사 결과(check/{kind})가 검사 이후 바뀌었습니다.')
    return problems


def check_attempt(run_dir: Path, card, record, packages: Path, force=False):
    path = run_dir / record['dir']
    if record.get('check') and not force:
        if not record['check']['integrity'] and not verify_attempt(run_dir, card, record, packages):
            return False  # unchanged since its check
    pkg = package_dir(card['package'], packages)
    problems = package_problems(pkg, card) + integrity(path, record, package_images(pkg))
    result = {'integrity': problems, 'raw': None, 'fixed': None, 'render_errors': {}, 'assets': {}}
    if problems:
        shutil.rmtree(path / 'check', ignore_errors=True)
    if record['raw_sha256'] and not problems:
        for kind, source in (('raw', 'page.raw.html'), ('fixed', 'page.html')):
            report, error = render_copy(path / source, pkg, path / 'render' / kind, path / 'check' / kind)
            if error:
                result['render_errors'][kind] = error
                continue
            result[kind] = summary(report)
            result['assets'][kind] = asset_hashes(path / 'check' / kind)
            result.setdefault('render_conditions', report['info']['render_conditions'])
    record['check'] = result
    return True


def check(run_id=None, runs: Path = RUNS, packages: Path = PACKAGES, force=False):
    targets = [(find_run(run_id, runs), None)] if run_id else [(d, None) for d, _ in iter_runs(runs)]
    done = []
    for run_dir, _ in targets:
        card = read_json(run_dir / 'run-card.json')
        changed = False
        for round_no, data in sorted(card['rounds'].items()):
            for record in data['attempts']:
                if check_attempt(run_dir, card, record, packages, force):
                    changed = True
                    done.append((card['run_id'], round_no, record['n'], record['check']))
        if changed:
            write_json(run_dir / 'run-card.json', card)
    return done


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run-id')
    group.add_argument('--all', action='store_true')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--runs', type=Path, default=RUNS)
    parser.add_argument('--packages', type=Path, default=PACKAGES)
    args = parser.parse_args(argv)
    for run_id, round_no, n, result in check(args.run_id, args.runs, args.packages, args.force):
        def short(s):
            return '렌더링 없음' if not s else f'오류 {s["errors"]} {s["errors_by_code"] or ""} 검토 후보 {s["claim_candidates"]}'
        print(f'{run_id} {round_no}라운드 시도 {n}: raw {short(result["raw"])} / 수정본 {short(result["fixed"])}')
        for kind, error in result.get('render_errors', {}).items():
            print(f'  [렌더링 실패] {kind}: {error}')
        for problem in result['integrity']:
            print(f'  [무결성] {problem}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
