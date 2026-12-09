// 대시보드 빌드: dash_src/(로컬 원본, 책 페이지 평문) → docs/(공개 배포본, 책 페이지 암호화)
// 사용: node tools/dash_build.mjs   (비밀번호는 .env 의 DASH_PW — 저장소에 넣지 않음)
// 암호화: PBKDF2-SHA256(60만 회) → AES-256-GCM. 브라우저 WebCrypto로 복호화.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '..');
const SRC = path.join(ROOT, 'dash_src'), OUT = path.join(ROOT, 'docs');
const env = Object.fromEntries(fs.readFileSync(path.join(ROOT, '.env'), 'utf8').split(/\r?\n/).filter(l => /^[A-Z_]+=/.test(l)).map(l => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1).trim()]));
const PW = env.DASH_PW; if (!PW) throw new Error('.env 에 DASH_PW 가 없습니다');

// 잠글 페이지: 페이지 id → 렌더 함수
const LOCKED = { bklist: 'renderBKLIST', book4: 'renderBOOK4', book3: 'renderBOOK3', book2: 'renderBOOK2', book: 'renderBOOK', books: 'renderBooks' };
const DATA_KEYS = ['book', 'book2', 'book3', 'book4', 'booklist'];

let html = fs.readFileSync(path.join(SRC, 'index.html'), 'utf8').split(String.fromCharCode(13)).join('');
const data10 = JSON.parse(fs.readFileSync(path.join(SRC, 'data10.json'), 'utf8'));
const cut = [];   // [start, end, replacement]
const take = (a, b, rep = '') => { cut.push([a, b, rep]); return html.slice(a, b); };
const must = (i, what) => { if (i < 0) throw new Error('찾지 못함: ' + what); return i; };

// 1) 섹션 HTML
const sections = {};
for (const id of Object.keys(LOCKED)) {
  const a = must(html.indexOf(`<section class="page" id="p-${id}">`), 'section ' + id);
  const b = must(html.indexOf('</section>', a), 'section end ' + id) + '</section>'.length;
  const h1 = (html.slice(a, b).match(/<h1>(.*?)<\/h1>/) || [, ''])[1];
  sections[id] = take(a, b, `<section class="page" id="p-${id}">
  <h1>🔒 잠긴 페이지 — 책 학습 기록</h1>
  <div class="panel lockbox"><p>이 페이지에는 학습한 책 정보가 들어 있어 비밀번호를 입력해야 볼 수 있습니다.</p>
  <form onsubmit="LOCK.submit(this);return false"><input type="password" inputmode="numeric" autocomplete="off" placeholder="비밀번호"> <button type="submit">열기</button> <span class="lockmsg"></span></form></div>
</section>`);
  void h1;
}
// 2) 렌더 함수 · BOOKS 상수
let js = '';
const fnEnd = a => { const r = /\n(?=function |const |let |\/\*)/g; r.lastIndex = a + 10; const m = r.exec(html); return must(m ? m.index + 1 : -1, 'fn end'); };
for (const c of ['BOOKS', 'BK_PROB', 'BK_NET', 'B2_PROB']) { const a = must(html.indexOf(`\nconst ${c}=[`) + 1, c); js += take(a, fnEnd(a)).replace(`const ${c}=`, `var ${c}=`) + '\n'; }
for (const fn of Object.values(LOCKED)) { const a = must(html.indexOf(`\nfunction ${fn}(`) + 1, fn); js += take(a, fnEnd(a)) + '\n'; }
// 3) 요약(EXEC) 항목
const e0 = must(html.indexOf('const EXEC={\n'), 'EXEC') + 'const EXEC={\n'.length, e1 = html.lastIndexOf('};', must(html.indexOf('\nfunction execHTML', e0), 'EXEC end'));
const starts = [...html.slice(e0, e1).matchAll(/^ ([a-z0-9]+):\{d:/gm)].map(m => [m[1], e0 + m.index]);
const execKeys = [];
starts.forEach(([k, a], i) => { if (!(k in LOCKED)) return; const b = i + 1 < starts.length ? starts[i + 1][1] : e1; execKeys.push(k); js += 'Object.assign(EXEC,{' + take(a, b).trim().replace(/,\s*$/, '') + '});\n'; });
// 4) 라우터: 잠긴 페이지는 LOCK.go 로
cut.sort((x, y) => y[0] - x[0]); for (let i = 1; i < cut.length; i++) if (cut[i][1] > cut[i - 1][0]) throw new Error('겹침');
for (const [a, b, rep] of cut) html = html.slice(0, a) + rep + html.slice(b);
for (const [id, fn] of Object.entries(LOCKED)) {
  const re = new RegExp(`\\b${id}:(need10\\(${fn}\\)|${fn})`); must(html.search(re), 'RENDER ' + id);
  html = html.replace(re, `${id}:()=>LOCK.go('${id}')`);
}
// 메뉴에 자물쇠 표시
for (const id of Object.keys(LOCKED)) html = html.replace(new RegExp(`(<a href="#${id}" data-p="${id}"[^>]*>(?:<svg.*?</svg>)?<span class="nm">)`), '$1🔒 ');
// 5) 암호화
const payload = { html: sections, js, exec: execKeys, render: LOCKED, data10: Object.fromEntries(DATA_KEYS.map(k => [k, data10[k]])) };
const salt = crypto.randomBytes(16), iv = crypto.randomBytes(12), it = 600000;
const key = crypto.pbkdf2Sync(PW, salt, it, 32, 'sha256');
const ci = crypto.createCipheriv('aes-256-gcm', key, iv);
const ct = Buffer.concat([ci.update(JSON.stringify(payload), 'utf8'), ci.final(), ci.getAuthTag()]);
const blob = JSON.stringify({ i: it, s: salt.toString('base64'), v: iv.toString('base64'), c: ct.toString('base64') });
const RUNTIME = `<style>.lockbox{max-width:520px;margin-top:16px;padding:18px 20px}.lockbox p{margin:0 0 12px;color:var(--sub);font-size:13.5px}.lockbox input{background:var(--panel-2);border:1px solid var(--border);color:inherit;border-radius:8px;padding:8px 12px;font-size:15px;width:180px}.lockbox button{background:var(--accent);color:#111;border:0;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer}.lockmsg{margin-left:8px;font-size:13px}</style>
<script id="lockData" type="application/json">${blob}</script>
<script>
const LOCK={ok:false,P:null,
  b64:s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)),
  async open(pw){const b=JSON.parse(document.getElementById('lockData').textContent),E=new TextEncoder();
    const km=await crypto.subtle.importKey('raw',E.encode(pw),'PBKDF2',false,['deriveKey']);
    const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt:LOCK.b64(b.s),iterations:b.i,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['decrypt']);
    let pt;try{pt=await crypto.subtle.decrypt({name:'AES-GCM',iv:LOCK.b64(b.v)},key,LOCK.b64(b.c))}catch(e){return false}
    const P=JSON.parse(new TextDecoder().decode(pt));LOCK.P=P;
    for(const id in P.html){const el=document.getElementById('p-'+id);if(el)el.outerHTML=P.html[id]}
    const sc=document.createElement('script');sc.textContent=P.js;document.body.appendChild(sc);
    if(!D10)D10=await fetch('data10.json').then(r=>r.json());Object.assign(D10,P.data10);
    for(const k of P.exec){const s=document.getElementById('p-'+k);if(!s||!EXEC[k])continue;const a=s.querySelector(':scope > p.sub')||s.querySelector(':scope > h1');a.insertAdjacentHTML('afterend',execHTML(k,EXEC[k]));s.querySelector('details.exec').open=true}
    document.querySelectorAll('.side a .nm').forEach(n=>{n.textContent=n.textContent.replace(/^🔒 /,'')});
    LOCK.ok=true;try{sessionStorage.setItem('dashpw',pw)}catch(e){}route();return true},
  async submit(f){const m=f.querySelector('.lockmsg'),v=f.querySelector('input').value;m.textContent='확인 중…';m.className='lockmsg';
    if(!(await LOCK.open(v))){m.textContent='비밀번호가 틀렸습니다';m.className='lockmsg down'}},
  go(id){if(LOCK.ok)return need10(window[LOCK.P.render[id]])();const i=document.querySelector('#p-'+id+' input');if(i)setTimeout(()=>i.focus(),50)}};
addEventListener('DOMContentLoaded',()=>{let pw=null;try{pw=sessionStorage.getItem('dashpw')}catch(e){}if(!pw)return;const t=setInterval(()=>{if(D){clearInterval(t);LOCK.open(pw)}},100)});
</script>
`;
// 6) 잠기지 않은 페이지에 남은 저자 이름 → '책' (원문은 잠긴 책 페이지에서 확인)
const MASK = /로페즈 데 프라도|오닐|미너비니|와인스타인|카버|엘더|다바스|리버모어|코너스|불코우스키|킨들버거|자카뮬린|안토나치|파버|강환국|프라도|키셀|클레나우|클레노|아론슨|탈레브|슈웨거|황족|오명근|29PER|재승씨|타프|바소|오쇼너시|홍용찬|Carver|Minervini|O'Neil|Weinstein|Elder|Darvas|Connors|Bulkowski|Clenow|Grinold/g;
html = html.replace(MASK, '책');
html = html.replace('</body>', RUNTIME + '</body>');
const pub = { ...data10 }; for (const k of DATA_KEYS) delete pub[k];
fs.writeFileSync(path.join(OUT, 'index.html'), html);
fs.writeFileSync(path.join(OUT, 'data10.json'), JSON.stringify(pub).replace(MASK, '책'));
console.log('ok · 잠근 페이지', Object.keys(sections).join(','), '· 요약', execKeys.join(','), '· 암호문', (ct.length / 1024).toFixed(0) + 'KB');
