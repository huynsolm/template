"""Make a blind design-rating sheet for one round: images only, random codes, random order per rater.

    python blind_sheet.py --round 1 --out blind/pilot-1-round-1

The sheet folder holds index.html and images named by sheet codes only. The code → run key is written
next to the folder (<out>-key.json), not inside it; do not open it before every rating is in.
The rater fills the form in a browser and downloads ratings.json. Nothing is sent anywhere.
"""
import argparse
import json
import secrets
import shutil
import sys
from pathlib import Path

from check_run import verify_attempt
from common import CONFIG, PACKAGES, RETRYABLE, RUNS, attempt_dir, iter_runs, load_config, now, write_json

CRITERIA = [
    ('hierarchy', '정보 위계', '첫 화면에서 상품과 핵심 가치가 3초 안에 읽히고 강약이 있다', '무엇을 파는지 첫 화면에서 알기 어렵다'),
    ('readability', '가독성', '휴대폰 축소본에서 모든 본문을 확대 없이 읽을 수 있다', '휴대폰 축소본에서 대부분 확대해야 읽힌다'),
    ('imagery', '이미지 배치', '사진이 잘리거나 늘어나지 않고 크고 적절하게 쓰였다', '사진이 잘리거나 작거나 엉뚱한 곳에 있다'),
    ('persuasion', '구매 설득력', '고민→해결→근거→정보 흐름이 자연스럽다', '흐름 없이 정보가 나열되어 있다'),
    ('consistency', '일관성', '장식·색·글꼴 규칙이 페이지 전체에서 하나다', '구간마다 규칙이 달라 산만하다'),
    ('brand_fit', '브랜드 적합성', '상품 범주·브랜드 색·사진 분위기와 잘 맞는다', '다른 상품에 그대로 써도 될 만큼 상품과 무관하다'),
    ('density', '문구 밀도', '빽빽하거나 휑한 구간 없이 리듬이 있다', '빽빽하거나 휑한 구간이 많다'),
    ('finish', '시각적 완성도', '정렬·여백·마감이 판매 페이지로 바로 쓸 수준이다', '정렬·여백이 어긋나 초안처럼 보인다'),
]
USABILITY = [('as_is', '이대로 쓸 수 있다'), ('with_edits', '손보면 쓸 수 있다'), ('unusable', '못 쓴다')]


def collect(round_no: int, runs: Path, config, packages: Path = PACKAGES):
    items = []
    for run_dir, card in iter_runs(runs):
        if card['pilot_id'] != config['pilot_id'] or str(round_no) not in card['rounds']:
            continue
        data = card['rounds'][str(round_no)]
        if data['outcome'] in RETRYABLE:
            continue
        path = attempt_dir(run_dir, card, round_no)
        record = data['attempts'][-1]
        check = record.get('check') or {}
        problems = check.get('integrity') or (verify_attempt(run_dir, card, record, packages) if check else [])
        if problems:  # recorded at check time, or files changed since the check
            print(f'제외(무결성 문제): {card["run_id"]} {round_no}라운드 — ' + ' '.join(problems))
            continue
        for kind in ('fixed', 'raw'):  # rate the fixed page; fall back to raw when page.html could not be rendered
            jpg = path / 'check' / kind / 'page.jpg'
            if check.get(kind) and jpg.is_file():
                items.append({'run_id': card['run_id'], 'package': card['package'], 'service': card['service'],
                              'rendered_from': kind, 'jpg': jpg, 'mobile': path / 'check' / kind / 'page-mobile.jpg'})
                break
    return items


PAGE = """<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>디자인 평가</title><style>
:root{--bg:#f6f5f2;--fg:#1d1f22;--muted:#5d6168;--line:#d9d6cf;--card:#fff;--accent:#2f5d50}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 system-ui,sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 80px}h1{font-size:24px;margin:0 0 4px}h2{font-size:20px;margin:40px 0 12px}
.note{color:var(--muted);font-size:14px}.item{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:16px 0;display:grid;grid-template-columns:410px 1fr;gap:20px}
.shots{display:flex;gap:8px;align-items:flex-start}.shots img{display:block;border:1px solid var(--line)}.shots .m{width:390px}.shots a{font-size:13px}
.view{max-height:720px;overflow:auto;border:1px solid var(--line)}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:6px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
td.s{white-space:nowrap}.code{font-weight:700;font-size:18px}textarea{width:100%;min-height:60px}button{font:inherit;padding:10px 18px;border-radius:8px;border:0;background:var(--accent);color:#fff;cursor:pointer}
.bar{position:sticky;bottom:0;background:var(--bg);padding:12px 0;border-top:1px solid var(--line);display:flex;gap:12px;align-items:center}
@media(max-width:820px){.item{grid-template-columns:1fr}}
</style></head><body><main>
<h1>상세페이지 디자인 평가 — __ROUND__라운드</h1>
<p class="note">서비스 이름은 가려져 있습니다. 왼쪽 작은 그림은 휴대폰 폭(390px) 축소본, 링크는 860px 원본입니다. 기준마다 1~5점(5가 가장 좋음), 같은 상품 안에서 순위(1이 가장 좋음)를 매기고 다 끝나면 아래 버튼으로 ratings.json을 내려받으세요. 이 페이지는 아무 데도 전송하지 않습니다.</p>
<p><label>평가자 이름 <input id="rater" required></label></p>
<div id="groups"></div>
<div class="bar"><button id="save">ratings.json 내려받기</button><span id="msg" class="note"></span></div>
</main><script>
const SHEET=__SHEET__;
const order={};
function shuffle(a){for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
const groups=document.getElementById('groups');
for(const pkg of SHEET.packages){
  const items=shuffle(SHEET.items.filter(i=>i.package===pkg));order[pkg]=items.map(i=>i.code);
  const h=document.createElement('h2');h.textContent='상품 '+pkg+' ('+items.length+'개)';groups.append(h);
  for(const it of items){
    const box=document.createElement('section');box.className='item';
    const crit=SHEET.criteria.map(c=>`<tr><th>${c.label}<div class="note">5: ${c.high}<br>1: ${c.low}</div></th><td class="s">`+[1,2,3,4,5].map(v=>`<label><input type="radio" name="${it.code}-${c.key}" value="${v}">${v}</label>`).join(' ')+'</td></tr>').join('');
    const ranks=items.map((_,i)=>`<option>${i+1}</option>`).join('');
    const use=SHEET.usability.map(u=>`<label><input type="radio" name="${it.code}-use" value="${u[0]}">${u[1]}</label>`).join(' ');
    box.innerHTML=`<div><div class="code">${it.code}</div><div class="shots"><div class="view"><img class="m" src="${it.mobile}" alt="${it.code} 휴대폰 축소본"></div></div><a href="${it.full}" target="_blank" rel="noopener">860px 원본 열기</a></div>
      <div><table>${crit}<tr><th>순위</th><td><select name="${it.code}-rank"><option value="">-</option>${ranks}</select></td></tr><tr><th>사용 가능성</th><td>${use}</td></tr></table>
      <p><textarea name="${it.code}-comment" placeholder="의견(선택)"></textarea></p></div>`;
    groups.append(box);
  }
}
function val(n){const el=document.querySelector(`[name="${n}"]:checked`)||document.querySelector(`select[name="${n}"],textarea[name="${n}"]`);return el?el.value:''}
document.getElementById('save').onclick=()=>{
  const rater=document.getElementById('rater').value.trim();const missing=[];
  const ratings=SHEET.items.map(it=>{const scores={};for(const c of SHEET.criteria){const v=val(`${it.code}-${c.key}`);if(!v)missing.push(it.code);scores[c.key]=v?Number(v):null}
    const rank=val(`${it.code}-rank`),use=val(`${it.code}-use`);if(!rank||!use)missing.push(it.code);
    return {code:it.code,package:it.package,scores,rank:rank?Number(rank):null,usability:use||null,comment:val(`${it.code}-comment`)}});
  if(!rater){document.getElementById('msg').textContent='평가자 이름을 적으세요.';return}
  const dup=[];for(const pkg of SHEET.packages){const r=ratings.filter(x=>x.package===pkg&&x.rank!==null).map(x=>x.rank);if(new Set(r).size!==r.length)dup.push(pkg)}
  if(dup.length){document.getElementById('msg').textContent='같은 상품 안에서 순위가 겹칩니다: '+dup.join(', ')+' — 순위를 서로 다르게 고르세요.';return}
  const blob=new Blob([JSON.stringify({sheet_id:SHEET.sheet_id,round:SHEET.round,rater,submitted_at:new Date().toISOString(),complete:missing.length===0,order_shown:order,ratings},null,2)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='ratings-'+SHEET.sheet_id+'-'+rater+'.json';a.click();
  document.getElementById('msg').textContent=missing.length?'빈 칸이 있는 결과: '+[...new Set(missing)].join(', ')+' (미완성으로 저장됨)':'저장했습니다.';
};
</script></body></html>
"""


def make_sheet(round_no: int, out: Path, runs: Path = RUNS, config_path: Path = CONFIG, packages: Path = PACKAGES):
    config, _ = load_config(config_path)
    items = collect(round_no, runs, config, packages)
    if not items:
        raise SystemExit('평가할 렌더링 결과가 없습니다. check_run.py를 먼저 실행하세요.')
    if out.exists():
        raise SystemExit(f'{out}가 이미 있습니다. 평가 시트는 덮어쓰지 않습니다.')
    sheet_id = f'{config["pilot_id"]}-r{round_no}-{secrets.token_hex(3)}'
    (out / 'images').mkdir(parents=True)
    used, sheet_items, key = set(), [], {}
    for item in items:
        code = None
        while code is None or code in used:
            code = 'D' + ''.join(secrets.choice('ABCDEFGHJKMNPQRSTUVWXYZ23456789') for _ in range(4))
        used.add(code)
        # copyfile, not copy2: file times would hint at the rendering order.
        shutil.copyfile(item['jpg'], out / 'images' / f'{code}.jpg')
        shutil.copyfile(item['mobile'], out / 'images' / f'{code}-m.jpg')
        sheet_items.append({'code': code, 'package': item['package'], 'full': f'images/{code}.jpg', 'mobile': f'images/{code}-m.jpg'})
        key[code] = {k: item[k] for k in ('run_id', 'package', 'service', 'rendered_from')}
    sheet = {'sheet_id': sheet_id, 'round': round_no, 'packages': sorted({i['package'] for i in sheet_items}),
             'items': sheet_items, 'usability': USABILITY,
             'criteria': [{'key': k, 'label': l, 'high': h, 'low': lo} for k, l, h, lo in CRITERIA]}
    page = PAGE.replace('__ROUND__', str(round_no)).replace('__SHEET__', json.dumps(sheet, ensure_ascii=False).replace('</', '<\\/'))
    (out / 'index.html').write_text(page, encoding='utf-8')
    key_path = out.parent / f'{out.name}-key.json'
    write_json(key_path, {'sheet_id': sheet_id, 'round': round_no, 'pilot_id': config['pilot_id'], 'created_at': now(), 'codes': key})
    return out, key_path, sheet


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--round', type=int, choices=[1, 2], required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--runs', type=Path, default=RUNS)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--packages', type=Path, default=PACKAGES)
    args = parser.parse_args(argv)
    out, key_path, sheet = make_sheet(args.round, args.out, args.runs, args.config, args.packages)
    print(f'평가 시트: {out / "index.html"} ({len(sheet["items"])}개, 상품 {", ".join(sheet["packages"])})')
    print(f'정답 키(평가 끝날 때까지 열지 마세요): {key_path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
