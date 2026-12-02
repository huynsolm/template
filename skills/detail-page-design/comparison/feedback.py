"""Make the round-2 feedback for one run from its own round-1 check, with one fixed rule and layout.

    python feedback.py --run-id r-abc123

Writes round-1/feedback.md. Send its content, unchanged, in the same conversation as that run's
round 1. Every run gets feedback by the same rule: its own automatic check errors (not warnings,
not claim candidates, not a person's design opinion), so the messages differ only in that list.
"""
import argparse
import sys
from pathlib import Path

from check_run import verify_attempt
from common import PACKAGES, RETRYABLE, RUNS, find_run, now, read_json, sha_file, sha_text, write_json

FEEDBACK_VERSION = 'feedback-v1'
MAX_ITEMS = 30
CLOSING = ('위 항목만 고치세요. 문구는 바꾸지 말고, 디자인 방향은 유지하세요. '
           '수정한 HTML 전체를 ```html 코드 블록 하나로 </html>까지 다시 보내 주세요.')
OUTCOME_LINES = {
    'no_html': 'HTML 코드 블록이 없습니다.',
    'truncated': 'HTML이 </html> 전에 끊겼습니다.',
    'refused': '요청한 HTML을 만들지 않았습니다.',
    'render_failed': 'HTML을 브라우저에서 열 수 없었습니다.',
}


def build_feedback(run_dir: Path, packages: Path = PACKAGES):
    card = read_json(run_dir / 'run-card.json')
    record = card['rounds']['1']['attempts'][-1]
    if record['outcome'] in RETRYABLE:
        raise SystemExit('1라운드가 서비스 측 실패로 끝난 실행에는 피드백을 만들지 않습니다.')
    lines = []
    if '2' in card['rounds']:
        raise SystemExit('이미 2라운드를 제출한 실행입니다. 보낸 feedback.md를 바꾸지 않습니다.')
    if record['outcome'] in OUTCOME_LINES:
        # Plan §4: no HTML, cut off or refused get their fixed line only.
        lines.append(OUTCOME_LINES[record['outcome']])
    elif record['raw_sha256']:
        check = record.get('check')
        if not check:
            raise SystemExit('먼저 check_run.py로 검사하세요.')
        # The report must be the one written by the check (hashes recorded then), not a file edited since.
        problems = check['integrity'] or verify_attempt(run_dir, card, record, packages)
        if problems:
            raise SystemExit('무결성 문제가 있는 실행입니다(check_run.py로 다시 검사하세요): ' + ' '.join(problems))
        fixed_error = (check.get('render_errors') or {}).get('fixed')
        if fixed_error or not check.get('fixed'):
            # Same rule for everyone: a page that could not be rendered gets one fixed line.
            lines.append(OUTCOME_LINES['render_failed'])
        else:
            report = read_json(run_dir / record['dir'] / 'check' / 'fixed' / 'check-report.json')
            lines += [f'[{e["code"]}] {e["message"]}' + (f' (구간: {e["section"]})' if e['section'] else '') for e in report['errors']]
    total = len(lines)
    shown = lines[:MAX_ITEMS]
    body = [f'[자동 검사 결과 — {FEEDBACK_VERSION}]', '아래는 모든 결과에 같은 규칙으로 적용한 자동 검사의 오류 목록입니다.', '']
    if shown:
        body += [f'{i}. {line}' for i, line in enumerate(shown, 1)]
        if total > MAX_ITEMS:
            body.append(f'(처음 {MAX_ITEMS}건만 표시, 전체 {total}건)')
    else:
        body.append('자동 검사에서 규칙 위반이 발견되지 않았습니다.')
    body += ['', CLOSING, '']
    text = '\n'.join(body)
    (run_dir / 'round-1' / 'feedback.md').write_text(text, encoding='utf-8')
    # Recorded in the run card: round 2 accepts only this exact file (not a hand-written one).
    check_report = run_dir / record['dir'] / 'check' / 'fixed' / 'check-report.json'
    card['rounds']['1']['feedback'] = {
        'version': FEEDBACK_VERSION, 'sha256': sha_text(text), 'created_at': now(),
        'check_report_sha256': sha_file(check_report) if check_report.is_file() else None,
    }
    write_json(run_dir / 'run-card.json', card)
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--runs', type=Path, default=RUNS)
    parser.add_argument('--packages', type=Path, default=PACKAGES)
    args = parser.parse_args(argv)
    run_dir = find_run(args.run_id, args.runs)
    print(build_feedback(run_dir, args.packages))
    print(f'→ {run_dir / "round-1" / "feedback.md"} (이 내용을 같은 대화에 그대로 보내세요)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
