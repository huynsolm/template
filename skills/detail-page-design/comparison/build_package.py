"""Build a frozen input package: one self-contained PROMPT.md, input.json, images and a hash manifest.

Usage:
    python build_package.py --input evals/hand-cream/files/input.json --pkg-id hand-cream --version 1

Every model gets the same single message (PROMPT.md) plus the same images, so no result depends on how
a service reads project or Gem knowledge files. A package is never rebuilt in place: change anything
and bump --version; results of different versions are not compared.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from common import PACKAGES, SKILL, now, render, sha_file, write_json

REFERENCES = ['moods.md', 'section-patterns.md', 'design-principles.md', 'input-format.md']
INSTRUCTIONS = SKILL / 'portable' / 'instructions.md'


def prompt_version(text: str) -> str:
    found = re.search(r'prompt_version:\s*([\w.\-]+)', text)
    if not found:
        raise SystemExit('instructions.md에 prompt_version 표시가 없습니다.')
    return found.group(1)


def build_prompt(package: str, version: str, instructions: str, doc: dict, images):
    body = re.sub(r'^<!--.*?-->\s*', '', instructions, flags=re.S).strip()
    required = []
    for _, text in render.required_strings(doc):
        if text not in required:
            required.append(text)
    lines = [
        f'# 상세페이지 디자인 요청 — 패키지 {package}, 지시문 {version}',
        '',
        '이 메시지 하나에 지시, 참고 기준, 입력이 모두 들어 있습니다. 첨부한 사진과 함께 사용하세요.',
        '',
        '## 지시',
        '',
        body,
        '',
        '## 반드시 페이지에 그대로 넣을 문구',
        '',
        *[f'- {text}' for text in required],
        '',
        '## 스스로 덧붙이면 안 되는 표현',
        '',
        '- 입력에 없는 숫자(순서 번호 01·STEP 02는 예외)',
        *[f'- {kind}: {pattern.replace("|", ", ").replace(chr(92), "")}' for kind, pattern in render.CLAIM_KINDS.items()],
        '',
        '## 출력 규격',
        '',
        '- 폭 860px 세로형 HTML 한 파일, ```html 코드 블록 하나로, </html>까지.',
        f'- 첨부 사진 파일 이름(이 이름 그대로 쓰기, 폴더 경로 없이): {", ".join(images)}',
        '- 글꼴 link: fonts/pretendard/fonts.css, fonts/gowun-batang/fonts.css, fonts/black-han-sans/fonts.css 중에서.',
        '',
        '## 참고 기준',
        '',
    ]
    for name in REFERENCES:
        text = (SKILL / 'references' / name).read_text(encoding='utf-8').strip()
        lines += [f'===== 참고 기준 시작: {name} =====', '', text, '', f'===== 참고 기준 끝: {name} =====', '']
    lines += ['## 입력 (승인된 문구, input.json)', '', '```json', json.dumps(doc, ensure_ascii=False, indent=2), '```', '']
    return '\n'.join(lines)


def build(input_path: Path, pkg_id: str, version: int, out: Path = PACKAGES, images_dir: Path | None = None,
          reference_dir: Path | None = None) -> Path:
    if not re.fullmatch(r'[a-z][a-z0-9-]*', pkg_id):
        raise SystemExit('--pkg-id는 소문자·숫자·하이픈만 씁니다.')
    package = f'{pkg_id}-v{version}'
    target = out / package
    if target.exists():
        raise SystemExit(f'{target}가 이미 있습니다. 패키지는 고치지 않습니다 — 버전을 올리세요.')
    doc = json.loads(input_path.read_text(encoding='utf-8'))
    images_dir = images_dir or input_path.parent
    images = render.image_paths(doc)
    missing = [name for name in images if not (images_dir / name).is_file()]
    if missing or any('/' in name for name in images):
        raise SystemExit(f'사진 파일이 없거나 경로에 폴더가 있습니다: {missing or images}')
    instructions = INSTRUCTIONS.read_text(encoding='utf-8')
    version_label = prompt_version(instructions)

    staging = out / f'.{package}.tmp'
    shutil.rmtree(staging, ignore_errors=True)
    (staging / 'images').mkdir(parents=True)
    shutil.copy2(input_path, staging / 'input.json')
    for name in images:
        shutil.copy2(images_dir / name, staging / 'images' / name)
    if reference_dir:
        shutil.copytree(reference_dir, staging / 'reference')
    (staging / 'PROMPT.md').write_text(build_prompt(package, version_label, instructions, doc, images), encoding='utf-8')
    files = {str(p.relative_to(staging)): sha_file(p) for p in sorted(staging.rglob('*')) if p.is_file()}
    write_json(staging / 'MANIFEST.json', {
        'package': package, 'pkg_id': pkg_id, 'version': version, 'prompt_version': version_label,
        'instructions_sha256': sha_file(INSTRUCTIONS),
        'references_sha256': {name: sha_file(SKILL / 'references' / name) for name in REFERENCES},
        'image_order': images, 'created_at': now(), 'files': files,
    })
    staging.rename(target)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--pkg-id', required=True)
    parser.add_argument('--version', type=int, required=True)
    parser.add_argument('--images-dir', type=Path)
    parser.add_argument('--reference-dir', type=Path, help='참고 디자인(모든 모델에 같은 파일)')
    parser.add_argument('--out', type=Path, default=PACKAGES)
    args = parser.parse_args(argv)
    target = build(args.input, args.pkg_id, args.version, args.out, args.images_dir, args.reference_dir)
    manifest = json.loads((target / 'MANIFEST.json').read_text(encoding='utf-8'))
    print(f'패키지: {target}')
    print(f'지시문 {manifest["prompt_version"]}, 사진 {len(manifest["image_order"])}장: {", ".join(manifest["image_order"])}')
    print(f'보낼 메시지: {target / "PROMPT.md"} ({len((target / "PROMPT.md").read_text(encoding="utf-8"))}자)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
