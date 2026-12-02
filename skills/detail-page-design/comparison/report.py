"""Summarise a pilot by round: run outcomes, technical checks and blind design ratings, kept apart.

    python report.py --ratings ratings-*.json --keys blind/*-key.json --out reports/pilot-1.md

No combined score is computed: technical checks and design ratings answer different questions.
Claim candidates count as claims only after a person marks them in <attempt>/claim-verdicts.json
({"verdicts": [{"index": 0, "verdict": "claim" | "not_claim", "note": ""}]}).
"""
import argparse
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from common import CONFIG, MAX_ATTEMPTS, OUTCOMES, RETRYABLE, RUNS, attempt_dir, iter_runs, load_config, read_json
from blind_sheet import CRITERIA, USABILITY

NO_DATA = '—'
# Every render must agree on these; a second distinct combination is reported as a warning.
CONDITION_KEYS = ('chromium', 'render_py_sha256', 'git_commit', 'viewport_width', 'device_scale_factor', 'mobile_width',
                  'network', 'served_from', 'page_javascript', 'fonts_sha256')
VERDICTS = {'claim', 'not_claim'}


def claim_counts(path: Path, record):
    if not record.get('check') or not record['check'].get('fixed') and not record['check'].get('raw'):
        return None
    kind = 'fixed' if record['check'].get('fixed') else 'raw'
    report = read_json(path / 'check' / kind / 'check-report.json')
    verdicts, invalid = {}, 0
    if (path / 'claim-verdicts.json').is_file():
        for v in read_json(path / 'claim-verdicts.json')['verdicts']:
            if v.get('verdict') in VERDICTS and isinstance(v.get('index'), int):
                verdicts[v['index']] = v['verdict']
            else:
                invalid += 1  # typo such as "not-claim": counted as pending and reported
    counts = Counter(verdicts.get(i, 'pending') for i in range(len(report['claim_candidates'])))
    return {'total': len(report['claim_candidates']), 'claim': counts['claim'], 'not_claim': counts['not_claim'],
            'pending': counts['pending'], 'invalid': invalid}


def slot_rows(config, config_sha, runs: Path, round_no: int):
    rows, warnings = [], []
    by_slot = defaultdict(list)
    for run_dir, card in iter_runs(runs, config['pilot_id']):
        if card['config_sha256'] != config_sha and not warnings:
            warnings.append('설정 파일이 실행 기록 이후 바뀌었습니다(config_sha256 불일치). 모델 고정이 유지됐는지 확인하세요.')
        by_slot[(card['service'], card['package'], card['rep'])].append((run_dir, card))
    for package in config['packages']:
        for service in config['services']:
            for rep in range(1, config['repetitions'] + 1):
                runs_here = sorted(by_slot.get((service, package, rep), []), key=lambda x: x[1]['created_at'])
                row = {'service': service, 'package': package, 'rep': rep, 'run_id': None, 'attempts': 0,
                       'outcome': 'pending', 'changes': None, 'raw': None, 'fixed': None, 'claims': None, 'integrity': [],
                       'service_failures': Counter(), 'render_errors': {}}
                final = next(((d, c) for d, c in runs_here if c['rounds']['1']['outcome'] not in RETRYABLE), None)
                if round_no == 1:
                    row['attempts'] = len(runs_here)
                    row['service_failures'].update(c['rounds']['1']['outcome'] for _, c in runs_here
                                                   if c['rounds']['1']['outcome'] in RETRYABLE)
                    if not final and len(runs_here) >= MAX_ATTEMPTS:
                        row['outcome'] = 'stopped'
                if final:
                    run_dir, card = final
                    row['run_id'] = card['run_id']
                    data = card['rounds'].get(str(round_no))
                    if data:
                        record = data['attempts'][-1]
                        if round_no == 2:
                            row['attempts'] = len(data['attempts'])
                            row['service_failures'].update(a['outcome'] for a in data['attempts'] if a['outcome'] in RETRYABLE)
                            if data['outcome'] in RETRYABLE and len(data['attempts']) >= MAX_ATTEMPTS:
                                row['outcome'] = 'stopped'
                        if row['outcome'] != 'stopped':
                            row['outcome'] = data['outcome'] if data['outcome'] not in RETRYABLE else 'pending'
                        row['changes'] = record['changes'] if record['raw_sha256'] else None
                        check = record.get('check') or {}
                        row.update(raw=check.get('raw'), fixed=check.get('fixed'), integrity=check.get('integrity', []),
                                   render_errors=check.get('render_errors') or {})
                        row['claims'] = claim_counts(attempt_dir(run_dir, card, round_no), record)
                rows.append(row)
    return rows, warnings


def design_scores(rating_files, key_files, round_no):
    keys = {}
    for key_file in key_files:
        key = read_json(key_file)
        if key['round'] == round_no:
            for code, info in key['codes'].items():
                keys[(key['sheet_id'], code)] = info
    per_service = defaultdict(lambda: {'scores': defaultdict(list), 'ranks': [], 'usability': Counter(), 'n': 0})
    raters, incomplete, latest = set(), 0, {}
    for rating_file in rating_files:
        data = read_json(rating_file)
        if data['round'] != round_no:
            continue
        key = (data['sheet_id'], data['rater'])
        if key not in latest or data.get('submitted_at', '') > latest[key].get('submitted_at', ''):
            latest[key] = data  # the same rater saving twice counts once (latest file)
    for data in latest.values():
        raters.add(data['rater'])
        incomplete += 0 if data.get('complete') else 1
        for item in data['ratings']:
            info = keys.get((data['sheet_id'], item['code']))
            if not info:
                continue
            bucket = per_service[info['service']]
            bucket['n'] += 1
            for key, value in item['scores'].items():
                if value is not None:
                    bucket['scores'][key].append(value)
            if item['rank'] is not None:
                bucket['ranks'].append(item['rank'])
            if item['usability']:
                bucket['usability'][item['usability']] += 1
    return per_service, raters, incomplete


def integrity_text(row):
    if row['integrity']:
        return f'문제 {len(row["integrity"])}'
    return '정상' if row['raw'] else NO_DATA


def fmt_check(summary, render_error=None):
    if render_error:
        return '렌더링 실패'
    if not summary:
        return NO_DATA
    codes = ', '.join(f'{k} {v}' for k, v in sorted(summary['errors_by_code'].items()))
    return f'{summary["errors"]}' + (f' ({codes})' if codes else '')


def build_report(config_path: Path = CONFIG, runs: Path = RUNS, rating_files=(), key_files=()):
    config, config_sha = load_config(config_path)
    lines = [f'# 비교 보고서 — {config["pilot_id"]} (트랙 {config["track"]})', '',
             '> 이 결과는 **동일한 입력 패키지에서 각 서비스·모델 조합이 만든 결과**의 비교이며, 모델 자체의 절대 성능을 뜻하지 않습니다. '
             '표본이 작아 경향을 보는 용도입니다. 기술 검사와 디자인 평가는 합산하지 않습니다.', '',
             '## 조건', '',
             f'- 모델 고정: {config.get("locked_at") or "고정 안 됨"}']
    for key, s in config['services'].items():
        lines.append(f'  - {key}: {s["label"]} / 모델 "{s["model"]}" / 모드 "{s["mode"]}"')
    lines += [f'- 지시문: {config["prompt_version"]}', f'- 패키지: {", ".join(config["packages"])}, 반복 {config["repetitions"]}회',
              f'- 평가자: {config["evaluators"]}']
    conditions = set()
    for _, card in iter_runs(runs, config['pilot_id']):
        for data in card['rounds'].values():
            for record in data['attempts']:
                rc = (record.get('check') or {}).get('render_conditions')
                if rc:
                    conditions.add(tuple(str(rc.get(key)) for key in CONDITION_KEYS))
    for values in sorted(conditions):
        rc = dict(zip(CONDITION_KEYS, values))
        lines.append(f'- 렌더링: Chromium {rc["chromium"]}, render.py {rc["render_py_sha256"][:12]}, 커밋 {rc["git_commit"][:12]}, '
                     f'폭 {rc["viewport_width"]}px·배율 {rc["device_scale_factor"]}, 네트워크 {rc["network"]}, 페이지 스크립트 {rc["page_javascript"]}, '
                     f'글꼴 {rc["fonts_sha256"][:12]}')
    if len(conditions) > 1:
        lines.append('- **주의: 렌더링 조건이 실행마다 다릅니다.**')

    label = {**OUTCOMES, 'pending': '대기', 'stopped': '중단'}
    for round_no in config['rounds']:
        rows, warnings = slot_rows(config, config_sha, runs, round_no)
        lines += ['', f'## {round_no}라운드' + (' — 첫 출력' if round_no == 1 else ' — 같은 규칙의 피드백 1회 후'), '']
        pending = sum(r['claims']['pending'] for r in rows if r['claims'])
        invalid = sum(r['claims']['invalid'] for r in rows if r['claims'])
        broken = [r['run_id'] for r in rows if r['integrity']]
        if pending:
            warnings.append(f'표현 검토 후보 {pending}건이 판정 대기입니다. 판정 전에는 이 라운드의 표현 관련 결론을 내리지 마세요.')
        if invalid:
            warnings.append(f'claim-verdicts.json에 알 수 없는 판정값 {invalid}건이 있습니다(claim / not_claim만 인정, 대기로 셈).')
        if broken:
            warnings.append(f'무결성 문제로 검사·평가에서 빠진 실행: {", ".join(broken)}')
        failed_render = [f'{r["run_id"]}({", ".join(sorted(r["render_errors"]))})' for r in rows if r['render_errors']]
        if failed_render:
            warnings.append(f'렌더링에 실패한 사본: {", ".join(failed_render)}')
        lines += [f'> {w}' for w in warnings]
        lines += ['### 실행 결과', '', '| 서비스 | 상품 | 반복 | run_id | 시도 | 결과 | 경로 수정 | raw 오류 | 수정본 오류 | 표현 검토 후보(주장/아님/대기) | 무결성 |',
                  '|---|---|---|---|---|---|---|---|---|---|---|']
        for r in rows:
            claims = r['claims']
            claim_text = NO_DATA if not claims else f'{claims["total"]} ({claims["claim"]}/{claims["not_claim"]}/{claims["pending"]})'
            lines.append(f'| {r["service"]} | {r["package"]} | {r["rep"]} | {r["run_id"] or NO_DATA} | {r["attempts"]} | '
                         f'{label[r["outcome"]]} | {NO_DATA if r["changes"] is None else r["changes"]} | {fmt_check(r["raw"], r["render_errors"].get("raw"))} | '
                         f'{fmt_check(r["fixed"], r["render_errors"].get("fixed"))} | {claim_text} | {integrity_text(r)} |')
        lines += ['', '### 서비스별 기술 검사', '',
                  '| 서비스 | 정상 출력 | 최종 실패·중단 | 서비스 측 실패(재시도 포함 전체 시도) | 무결성 문제 | 수정본 오류 0건 | 수정본 오류 합계(코드별) | 경로 수정 합계 |',
                  '|---|---|---|---|---|---|---|---|']
        for service in config['services']:
            mine = [r for r in rows if r['service'] == service]
            ok = sum(r['outcome'] == 'ok' for r in mine)
            failed = Counter(label[r['outcome']] for r in mine if r['outcome'] not in ('ok', 'pending'))
            clean = sum(1 for r in mine if r['fixed'] and r['fixed']['errors'] == 0)
            codes = Counter()
            for r in mine:
                if r['fixed']:
                    codes.update(r['fixed']['errors_by_code'])
            service_failures = Counter()
            for r in mine:
                service_failures.update(r['service_failures'])
            lines.append(f'| {service} | {ok}/{len(mine)} | {", ".join(f"{k} {v}" for k, v in failed.items()) or "없음"} | '
                         f'{", ".join(f"{label[k]} {v}" for k, v in sorted(service_failures.items())) or "없음"} | '
                         f'{sum(1 for r in mine if r["integrity"])} | {clean}/{len(mine)} | {", ".join(f"{k} {v}" for k, v in sorted(codes.items())) or "없음"} | '
                         f'{sum(r["changes"] or 0 for r in mine)} |')

        per_service, raters, incomplete = design_scores(rating_files, key_files, round_no)
        lines += ['', '### 디자인 평가 (블라인드)', '']
        if not per_service:
            lines.append('평가 결과가 아직 없습니다.')
            continue
        lines.append(f'평가자 {len(raters)}명' + (' — **단일 평가자 결과**' if len(raters) == 1 else '') +
                     (f', 미완성 평가 파일 {incomplete}개' if incomplete else '') + '. 값은 중앙값(최소–최대).')
        lines += ['', '| 서비스 | 평가 수 | ' + ' | '.join(c[1] for c in CRITERIA) + ' | 순위 분포 | 사용 가능성 |',
                  '|---|---|' + '---|' * len(CRITERIA) + '---|---|']
        for service in config['services']:
            bucket = per_service.get(service)
            if not bucket:
                lines.append(f'| {service} | 0 | ' + ' | '.join(NO_DATA for _ in CRITERIA) + f' | {NO_DATA} | {NO_DATA} |')
                continue
            cells = []
            for key, *_ in CRITERIA:
                values = bucket['scores'].get(key, [])
                cells.append(f'{statistics.median(values):g} ({min(values)}–{max(values)})' if values else NO_DATA)
            ranks = ', '.join(f'{k}위 {v}' for k, v in sorted(Counter(bucket['ranks']).items())) or NO_DATA
            usable = ', '.join(f'{name} {bucket["usability"][key]}' for key, name in USABILITY if bucket['usability'][key]) or NO_DATA
            lines.append(f'| {service} | {bucket["n"]} | ' + ' | '.join(cells) + f' | {ranks} | {usable} |')
    lines.append('')
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ratings', type=Path, nargs='*', default=[])
    parser.add_argument('--keys', type=Path, nargs='*', default=[])
    parser.add_argument('--out', type=Path)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--runs', type=Path, default=RUNS)
    args = parser.parse_args(argv)
    text = build_report(args.config, args.runs, args.ratings, args.keys)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding='utf-8')
        print(f'보고서: {args.out}')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
