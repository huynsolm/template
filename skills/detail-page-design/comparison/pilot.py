"""Pilot bookkeeping: lock the model choice before the first run, and show which slots are left.

    python pilot.py set-model --service claude --model "<화면 모델명>" --mode "<화면 모드>"   # each service
    python pilot.py lock      # after every service has its model and mode
    python pilot.py status
"""
import argparse
import sys
from pathlib import Path

from common import CONFIG, MAX_ATTEMPTS, OUTCOMES, RETRYABLE, RUNS, iter_runs, load_config, now, read_json, write_json


def lock(config_path: Path = CONFIG):
    config = read_json(config_path)
    if config.get('locked_at'):
        raise SystemExit(f'이미 고정했습니다({config["locked_at"]}). 모델을 바꾸려면 새 pilot_id로 시작하세요.')
    empty = [key for key, s in config['services'].items() if not s.get('model', '').strip() or not s.get('mode', '').strip()]
    if empty:
        raise SystemExit(f'정확한 모델명·모드를 먼저 적으세요: {", ".join(empty)}')
    config['locked_at'] = now()
    write_json(config_path, config)
    return config


def set_model(service: str, model: str, mode: str, config_path: Path = CONFIG):
    config = read_json(config_path)
    if config.get('locked_at'):
        raise SystemExit(f'이미 고정했습니다({config["locked_at"]}). 모델을 바꾸려면 새 pilot_id로 시작하세요.')
    if service not in config['services']:
        raise SystemExit(f'서비스는 {", ".join(config["services"])} 중 하나입니다.')
    if not model.strip() or not mode.strip():
        raise SystemExit('모델명과 모드를 화면에 보이는 그대로 적으세요.')
    config['services'][service].update(model=model.strip(), mode=mode.strip())
    write_json(config_path, config)
    return config


def slot_status(config_path: Path = CONFIG, runs: Path = RUNS):
    config, _ = load_config(config_path)
    rows = []
    all_runs = list(iter_runs(runs, config['pilot_id']))
    for package in config['packages']:
        for service in config['services']:
            for rep in range(1, config['repetitions'] + 1):
                mine = [c for _, c in all_runs if (c['service'], c['package'], c['rep']) == (service, package, rep)]
                row = {'slot': f'{service}|{package}|rep{rep}', 'attempts': len(mine), 'round1': None, 'round2': None, 'run_id': None}
                final = next((c for c in mine if c['rounds']['1']['outcome'] not in RETRYABLE), None)
                if final:
                    row.update(round1=final['rounds']['1']['outcome'], run_id=final['run_id'])
                    if '2' in final['rounds']:
                        round2 = final['rounds']['2']
                        stopped = round2['outcome'] in RETRYABLE and len(round2['attempts']) >= MAX_ATTEMPTS
                        row['round2'] = 'stopped' if stopped else round2['outcome']
                elif len(mine) >= MAX_ATTEMPTS:
                    row['round1'] = 'stopped'
                rows.append(row)
    return config, rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['set-model', 'lock', 'status'])
    parser.add_argument('--service')
    parser.add_argument('--model', default='')
    parser.add_argument('--mode', default='')
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--runs', type=Path, default=RUNS)
    args = parser.parse_args(argv)
    if args.command == 'set-model':
        config = set_model(args.service or '', args.model, args.mode, args.config)
        empty = [k for k, s in config['services'].items() if not s['model'] or not s['mode']]
        print(f'{args.service}: {args.model} / {args.mode}' + (f' (아직 비어 있음: {", ".join(empty)})' if empty else ' — 모두 채웠습니다. 이제 lock'))
        return 0
    if args.command == 'lock':
        config = lock(args.config)
        for key, s in config['services'].items():
            print(f'{key}: {s["model"]} / {s["mode"]}')
        print(f'고정: {config["locked_at"]}')
        return 0
    config, rows = slot_status(args.config, args.runs)
    print(f'{config["pilot_id"]} (트랙 {config["track"]}, 모델 고정: {config.get("locked_at") or "아직 안 함"})')
    label = {**OUTCOMES, 'stopped': f'중단(시도 {MAX_ATTEMPTS}회 모두 서비스 측 실패)', None: '대기'}
    for row in rows:
        print(f'  {row["slot"]:<40} 1라운드: {label[row["round1"]]:<12} 2라운드: {label[row["round2"]]:<12} '
              f'시도 {row["attempts"]}회 {row["run_id"] or ""}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
