"""Record one chat answer (or failure) exactly as received.

Round 1 (a new conversation per attempt):
    python submit.py --package hand-cream-v1 --service chatgpt --rep 1 --response answer.md \
        --model-shown "<화면 모델명>" --mode-shown "<모드>" --new-conversation --memory off \
        --attachments-as-package --operator 이름

Round 2 (the same conversation as that run's round 1, after sending its feedback.md):
    python submit.py --run-id r-abc123 --round 2 --response answer2.md \
        --model-shown "<화면 모델명>" --mode-shown "<모드>" --same-conversation --operator 이름

Failures are results too: pass the shown text as --response and --outcome refused|usage_limit|service_error.
"no HTML" and "cut off" are detected from the text. Only usage_limit / service_error may be retried
(round 1: in a new conversation, round 2: in the same conversation), at most 3 attempts in all.
The answer is stored verbatim (response.md); page.raw.html is the mechanical extraction; page.html
differs from it only by the allowed path fixes, each listed in changes.json.
"""
import argparse
import shutil
import sys
from pathlib import Path

from common import (CONFIG, MAX_ATTEMPTS, OPERATOR_OUTCOMES, RETRYABLE, RUNS, PACKAGES, apply_allowed_fixes,
                    extract_html, find_run, iter_runs, load_config, new_run_id, now, package_dir, package_images,
                    read_json, sha_file, sha_text, slot_runs, write_json)


def check_model(config, service, model_shown, mode_shown):
    fixed = config['services'][service]
    if (model_shown.strip(), mode_shown.strip()) != (fixed['model'], fixed['mode']):
        raise SystemExit(f'고정한 모델과 다릅니다: 고정 "{fixed["model"]} / {fixed["mode"]}", 화면 "{model_shown} / {mode_shown}". '
                         '모델이 바뀌었다면 이 파일럿에 넣지 말고 새 pilot_id로 시작하세요.')


def store_attempt(target: Path, response_file: Path, outcome_flag, image_names):
    """Save the answer and its mechanical extraction into target; return the attempt record.

    Everything is checked before anything is written, and files are written to a staging folder that is
    renamed at the end, so a rejected submission leaves nothing behind and can simply be sent again.
    """
    raw_bytes = response_file.read_bytes()
    try:
        text = raw_bytes.decode('utf-8')
    except UnicodeDecodeError:
        raise SystemExit('답변 파일이 UTF-8이 아닙니다. 답변을 UTF-8 텍스트로 다시 저장하세요.')
    html, auto_outcome, extraction = extract_html(text)
    if outcome_flag and auto_outcome == 'ok':
        raise SystemExit(f'답변에 완전한 HTML이 있는데 결과를 "{outcome_flag}"로 적었습니다. 완전한 HTML이 있으면 정상 출력입니다.')
    if target.exists():
        raise SystemExit(f'{target}가 이미 있습니다. 기록되지 않은 이전 시도의 흔적인지 확인하세요.')
    record = {'submitted_at': now(), 'auto_outcome': auto_outcome, 'extraction': extraction,
              'response_sha256': None, 'raw_sha256': None, 'page_sha256': None, 'changes': 0,
              'outcome': outcome_flag or auto_outcome, 'outcome_source': 'operator' if outcome_flag else 'auto'}
    staging = target.parent / f'.{target.name}.tmp'
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    (staging / 'response.md').write_bytes(raw_bytes)
    record['response_sha256'] = sha_file(staging / 'response.md')
    if html is not None:
        (staging / 'page.raw.html').write_text(html, encoding='utf-8')
        fixed, changes = apply_allowed_fixes(html, image_names)
        (staging / 'page.html').write_text(fixed, encoding='utf-8')
        write_json(staging / 'changes.json', changes)
        record.update(raw_sha256=sha_text(html), page_sha256=sha_text(fixed), changes=len(changes))
    staging.rename(target)
    return record


def submit_round1(args, config, config_sha, runs: Path, packages: Path):
    if args.service not in config['services']:
        raise SystemExit(f'서비스는 {", ".join(config["services"])} 중 하나입니다.')
    if args.package not in config['packages']:
        raise SystemExit(f'이 파일럿의 패키지가 아닙니다: {args.package}')
    if not 1 <= args.rep <= config['repetitions']:
        raise SystemExit(f'--rep는 1~{config["repetitions"]}입니다.')
    if not args.new_conversation:
        raise SystemExit('1라운드는 새 대화에서만 실행합니다(--new-conversation).')
    if args.extra_messages:
        raise SystemExit('1라운드는 추가 요청 0회입니다. 추가 요청을 했다면 이 시도는 기록하지 말고 새 대화로 다시 하세요.')
    if args.memory is None:
        raise SystemExit('--memory off|on 을 적으세요(메모리·맞춤 지시 사용 여부).')
    if args.memory == 'on' and not args.memory_note.strip():
        raise SystemExit('--memory on이면 --memory-note에 켜져 있던 메모리·맞춤 지시 내용을 적으세요.')
    check_model(config, args.service, args.model_shown, args.mode_shown)
    pkg = package_dir(args.package, packages)
    manifest = read_json(pkg / 'MANIFEST.json')
    previous = slot_runs(runs, args.service, args.package, args.rep, config['pilot_id'])
    if any(c['rounds']['1']['outcome'] not in RETRYABLE for _, c in previous):
        raise SystemExit('이 칸은 이미 1라운드 결과가 있습니다. 모델 쪽 결과(HTML 없음·잘림·거부 포함)는 다시 시도하지 않습니다.')
    if len(previous) >= MAX_ATTEMPTS:
        raise SystemExit(f'이 칸은 서비스 측 실패로 {MAX_ATTEMPTS}회 시도했습니다. "중단"으로 남습니다.')
    if args.attachments_as_package:
        attachments = manifest['image_order']
    elif args.attachments is not None:
        attachments = [a.strip() for a in args.attachments.split(',') if a.strip()]
        if not attachments:
            raise SystemExit('--attachments가 비어 있습니다. 첨부한 사진 이름을 적으세요(첨부하지 않았다면 그 시도는 기록하지 말고 다시 하세요).')
    else:
        raise SystemExit('첨부한 사진을 적으세요: --attachments-as-package 또는 --attachments a.png,b.png')

    run_id = new_run_id({c['run_id'] for _, c in iter_runs(runs)})
    run_dir = runs / args.package / run_id
    record = store_attempt(run_dir / 'round-1', args.response, args.outcome, package_images(pkg))
    record.update(n=1, dir='round-1', tools_used=args.tools, extra_messages=0,
                  model_shown=args.model_shown, mode_shown=args.mode_shown, operator=args.operator, note=args.note)
    card = {
        'run_id': run_id, 'pilot_id': config['pilot_id'], 'track': config['track'], 'config_sha256': config_sha,
        'package': args.package, 'package_manifest_sha256': sha_file(pkg / 'MANIFEST.json'),
        'prompt_version': manifest['prompt_version'], 'service': args.service,
        'model': config['services'][args.service]['model'], 'mode': config['services'][args.service]['mode'],
        'rep': args.rep, 'slot_attempt': len(previous) + 1, 'created_at': record['submitted_at'],
        'new_conversation': True, 'memory_and_custom_instructions': args.memory, 'memory_note': args.memory_note,
        'attachments': attachments, 'attachments_match_package': attachments == manifest['image_order'],
        'rounds': {'1': {'outcome': record['outcome'], 'attempts': [record]}},
    }
    write_json(run_dir / 'run-card.json', card)
    return run_dir, card


def submit_round2(args, config, runs: Path, packages: Path):
    if not args.same_conversation:
        raise SystemExit('2라운드는 그 실행의 1라운드 대화에서 이어서 합니다(--same-conversation).')
    if args.extra_messages:
        raise SystemExit('2라운드는 feedback.md 한 번만 보냅니다(추가 요청 0회). 추가 요청을 했다면 이 결과는 기록하지 말고 알려 주세요.')
    run_dir = find_run(args.run_id, runs)
    card = read_json(run_dir / 'run-card.json')
    if card['pilot_id'] != config['pilot_id']:
        raise SystemExit(f'다른 파일럿({card["pilot_id"]})의 실행입니다.')
    check_model(config, card['service'], args.model_shown, args.mode_shown)
    if card['rounds']['1']['outcome'] in RETRYABLE:
        raise SystemExit('1라운드가 서비스 측 실패로 끝난 실행입니다. 2라운드를 할 수 없습니다.')
    feedback = run_dir / 'round-1' / 'feedback.md'
    made = card['rounds']['1'].get('feedback')
    if not made or not feedback.is_file():
        raise SystemExit('먼저 feedback.py로 이 실행의 피드백을 만들고 같은 대화에 보내세요.')
    if sha_file(feedback) != made['sha256']:
        raise SystemExit('feedback.md가 feedback.py가 만든 내용과 다릅니다. 손으로 쓰거나 고친 피드백은 쓸 수 없습니다.')
    round2 = card['rounds'].get('2', {'attempts': [], 'same_conversation': True, 'feedback_sha256': sha_file(feedback)})
    if round2['attempts'] and round2['attempts'][-1]['outcome'] not in RETRYABLE:
        raise SystemExit('이 실행은 이미 2라운드 결과가 있습니다.')
    if len(round2['attempts']) >= MAX_ATTEMPTS:
        raise SystemExit(f'2라운드를 서비스 측 실패로 {MAX_ATTEMPTS}회 시도했습니다. "중단"으로 남습니다.')
    n = len(round2['attempts']) + 1
    pkg = package_dir(card['package'], packages)
    record = store_attempt(run_dir / 'round-2' / f'attempt-{n}', args.response, args.outcome, package_images(pkg))
    record.update(n=n, dir=f'round-2/attempt-{n}', tools_used=args.tools, extra_messages=args.extra_messages,
                  model_shown=args.model_shown, mode_shown=args.mode_shown, operator=args.operator, note=args.note)
    round2['attempts'].append(record)
    round2['outcome'] = record['outcome']
    card['rounds']['2'] = round2
    write_json(run_dir / 'run-card.json', card)
    return run_dir, card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--round', type=int, choices=[1, 2], default=1)
    parser.add_argument('--package')
    parser.add_argument('--service')
    parser.add_argument('--rep', type=int, default=1)
    parser.add_argument('--run-id')
    parser.add_argument('--response', type=Path, required=True, help='답변 전문을 그대로 저장한 파일(실패 메시지도 그대로)')
    parser.add_argument('--outcome', choices=sorted(OPERATOR_OUTCOMES))
    parser.add_argument('--model-shown', required=True, help='화면에 표시된 정확한 모델명')
    parser.add_argument('--mode-shown', required=True, help='화면에 표시된 모드(추론 모드 등)')
    parser.add_argument('--new-conversation', action='store_true')
    parser.add_argument('--same-conversation', action='store_true')
    parser.add_argument('--memory', choices=['off', 'on'])
    parser.add_argument('--memory-note', default='')
    parser.add_argument('--attachments')
    parser.add_argument('--attachments-as-package', action='store_true')
    parser.add_argument('--tools', default='', help='화면에 보인 도구(캔버스, 코드 실행 등)')
    parser.add_argument('--extra-messages', type=int, default=0)
    parser.add_argument('--operator', required=True)
    parser.add_argument('--note', default='')
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--runs', type=Path, default=RUNS)
    parser.add_argument('--packages', type=Path, default=PACKAGES)
    args = parser.parse_args(argv)

    config, config_sha = load_config(args.config)
    if not config.get('locked_at'):
        raise SystemExit('먼저 pilot.py lock으로 모델을 고정하세요.')
    if not args.response.is_file():
        raise SystemExit(f'답변 파일이 없습니다: {args.response}')
    if args.round == 1:
        if not (args.package and args.service):
            raise SystemExit('1라운드는 --package와 --service가 필요합니다.')
        run_dir, card = submit_round1(args, config, config_sha, args.runs, args.packages)
    else:
        if not args.run_id:
            raise SystemExit('2라운드는 --run-id가 필요합니다.')
        run_dir, card = submit_round2(args, config, args.runs, args.packages)
    attempt = card['rounds'][str(args.round)]['attempts'][-1]
    print(f'{card["run_id"]} {args.round}라운드 시도 {attempt["n"]}: {attempt["outcome"]} '
          f'(자동 판정 {attempt["auto_outcome"]}, 경로 수정 {attempt["changes"]}건) → {run_dir}')
    if attempt['outcome'] in RETRYABLE:
        print('서비스 측 실패입니다. 재시도 규칙에 따라 다시 시도할 수 있습니다' +
              (' (새 대화).' if args.round == 1 else ' (같은 대화).'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
