"""Giao diện web LOCAL cho cả 2 công cụ (chỉ thư viện chuẩn Python, chỉ nghe 127.0.0.1).
Chạy: python webui.py  ->  mở http://127.0.0.1:8765"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from analyst.brief import deterministic_brief  # noqa: E402
from analyst.config import get_spec, load_config  # noqa: E402
from analyst.facts import FactBook, build_facts, detect_filters  # noqa: E402
from analyst.loader import load  # noqa: E402
from analyst.prompt import build_pack  # noqa: E402
from analyst.verify import report, verify  # noqa: E402
from colfinder import catalog, sqldraft, sqlgen, sqllearn  # noqa: E402
from colfinder.cli import DEFAULT_DB, _learned  # noqa: E402
from colfinder.matcher import Matcher  # noqa: E402

PAGE = """<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Trợ lý báo cáo</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{background:#1f3a5f;color:#fff;padding:10px 20px}nav button{margin-right:6px}
main{padding:16px 20px;max-width:1200px}textarea{width:100%;font-family:monospace}
button{padding:6px 12px;border:1px solid #1f3a5f;background:#fff;border-radius:4px;cursor:pointer}
button.pri{background:#1f3a5f;color:#fff}nav button{background:transparent;color:#cfd8e3;border-color:#4a6585}nav button.on{background:#fff;color:#1f3a5f}
.card{background:#fff;border:1px solid #dde1e7;border-radius:6px;padding:12px;margin:10px 0}
.c{display:flex;gap:8px;align-items:baseline;border-top:1px solid #eee;padding:6px 0}
.ref{font-family:monospace;font-weight:600;min-width:330px}.sc{color:#1f3a5f;font-weight:700;min-width:50px}
.why{color:#555;font-size:13px}pre{background:#0f1720;color:#e6edf3;padding:10px;border-radius:4px;overflow:auto;white-space:pre-wrap}
.pass{color:#0a7a2f;font-weight:700}.fail{color:#b42318;font-weight:700}small{color:#667}
select,input{padding:5px}</style></head><body>
<header><b>Trợ lý báo cáo – local</b> &nbsp; <nav style="display:inline">
<button class="on" onclick="tab('mp',this)">Mapping BRD</button>
<button onclick="tab('map',this)">Tìm cột cho BRD</button>
<button onclick="tab('tk',this)">Thiết kế báo cáo</button>
<button onclick="tab('rep',this)">Phân tích báo cáo</button></nav></header>
<main>
<section id="mp">
<div class="card"><b>BRD</b> <small>mỗi dòng: Tên trường | cách tính (nếu BRD có ghi)</small>
<textarea id="mbrd" rows="9"></textarea>
<b>SQL báo cáo general (BC01)</b> <small>copy từ Toad</small>
<textarea id="msql" rows="8"></textarea>
<button class="pri" onclick="doMp()">Lập MAP</button> <span id="mtk"></span></div>
<div id="mpout"></div></section>
<section id="map" style="display:none">
<div class="card"><b>Trường trong BRD</b> <small>mỗi dòng: Tên trường | giá trị thấy trên ảnh (nếu có)</small>
<textarea id="brd" rows="7">Mã khách hàng |
Số điện thoại | 0901234567
Số thẻ | 412345******1234
Số tiền đề nghị | 10000000
Người tạo
Chi nhánh | VN001</textarea>
<button class="pri" onclick="doMap()">Tìm</button>
 &nbsp; hoặc ảnh chụp form: <input type="file" id="img" accept="image/*" onchange="doOcr()"></div>
<div id="mapout"></div></section>
<section id="tk" style="display:none">
<div class="card"><b>SQL gốc của báo cáo</b> <small>sinh spec, layout tổng hợp/chi tiết, SQL form tổng hợp, luật kiểm tra</small>
<textarea id="tsql" rows="8"></textarea><button class="pri" onclick="doTk()">Thiết kế từ SQL</button>
<button onclick="doSo()">So với BRD</button> <small>(lấy danh sách trường ở tab Tìm cột)</small><pre id="soout"></pre></div>
<div id="tkout"></div>
<div class="card"><b>Kiểm kê cả thư mục SQL</b> <small>mỗi file .sql là một báo cáo</small><br>
<input id="tdir" size="60" placeholder="vd D:\\sql_bao_cao"> <button class="pri" onclick="doDm()">Lập danh mục</button><pre id="dmout"></pre></div>
<div class="card"><b>Đối chiếu form tổng hợp ↔ chi tiết</b> <small>dán CSV (dòng đầu là tên cột)</small><br>
Tổng hợp<textarea id="th" rows="6"></textarea>Chi tiết<textarea id="ct" rows="6"></textarea>
<button class="pri" onclick="doDc()">Đối chiếu form</button><pre id="dcout"></pre></div></section>
<section id="rep" style="display:none">
<div class="card">Báo cáo <select id="bc"></select>
<input id="q" size="60" placeholder="Câu hỏi (để trống = brief)">
<button class="pri" onclick="doRep()">Tạo FACTS + prompt</button>
<button onclick="doLien()">Chi nhánh nóng (BC01+BC01A)</button>
<br><small>Dữ liệu: mặc định file mẫu. Hoặc ảnh chụp bảng kết quả (chọn nhiều ảnh nếu phải cuộn):</small>
<input type="file" id="timg" accept="image/*" multiple onchange="doOcrTable()"> <span id="tinfo"></span></div>
<div id="repout"></div>
<div class="card"><b>Dán câu trả lời của AI để kiểm chứng</b>
<textarea id="ans" rows="8"></textarea><button class="pri" onclick="doVerify()">Kiểm chứng</button>
<pre id="vout"></pre></div></section>
</main>
<script>
const $=id=>document.getElementById(id);let FB=null,Q='';
function tab(id,b){for(const s of['mp','map','tk','rep'])$(s).style.display=s==id?'':'none';
 document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('on',x==b))}
async function api(p,d){const r=await fetch(p,{method:'POST',body:JSON.stringify(d)});return r.json()}
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function doMap(){
 const fields=$('brd').value.split('\\n').filter(l=>l.trim()).map(l=>{const[a,b]=l.split('|');
  return b&&b.trim()?{ten:a.trim(),vi_du:b.trim()}:{ten:a.trim()}});
 const r=await api('/api/map',{fields});
 let h='<div class="card"><b>Bảng nghi là nơi form lưu:</b> '+r.tables.map(t=>esc(t[0])+' ('+t[1]+')').join(' · ')+'</div>';
 if(r.warn)h+='<div class="card" style="border-left:4px solid #e90"><b>⚠ 2 bảng đầu điểm sát nhau</b> (1 bảng có thể là master chứa cùng giá trị). Chạy SQL để phân xử:<pre>'+esc(r.warn)+'</pre></div>';
 for(const f of fields){h+='<div class="card"><b>'+esc(f.ten)+'</b> '+(f.vi_du?'<small>ví dụ '+esc(f.vi_du)+'</small>':'');
  for(const x of r.out[f.ten]||[]){h+='<div class="c"><span class="sc">'+x.score+'</span><span class="ref">'+esc(x.ref)+
   '</span><span class="why">'+x.why.map(esc).join(' · ')+'</span> <button onclick="conf(\\''+esc(f.ten)+'\\',\\''+x.ref+'\\')">Đúng</button>'+
   (f.vi_du?' <button onclick="probe(\\''+esc(f.ten)+'\\',\\''+esc(f.vi_du)+'\\')">SQL kiểm</button>':'')+'</div>'}
  h+='</div>'}
 window._sql=r.sql;h+='<div class="card"><b>SQL nháp</b> <button onclick="dl(window._sql,\\'brd_nhap.sql\\')">Tải .sql</button><pre>'+esc(r.sql)+'</pre></div><pre id="probe"></pre>';$('mapout').innerHTML=h}
async function doOcr(){const f=$('img').files[0];if(!f)return;const b64=await new Promise(r=>{const fr=new FileReader();
 fr.onload=()=>r(fr.result.split(',')[1]);fr.readAsDataURL(f)});const r=await api('/api/ocr',{b64});
 if(r.error)return alert(r.error);$('brd').value=r.fields.map(x=>x.ten+(x.vi_du?' | '+x.vi_du:'')).join('\\n');doMap()}
function dl(t,n){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t],{type:'text/plain'}));a.download=n;a.click()}
async function doLien(){Q=$('q').value;const r=await api('/api/lienbc',{q:Q});FB=r.facts_json;window.P=r.pack;
 $('repout').innerHTML='<div class="card"><b>FACTS liên báo cáo</b><pre>'+esc(r.facts_md)+'</pre></div>'+
 '<div class="card"><b>Prompt cho Copilot</b> <button onclick="navigator.clipboard.writeText(P)">Copy</button><pre>'+esc(r.pack)+'</pre></div>'}
async function conf(t,ref){const r=await api('/api/confirm',{ten:t,ref});alert(r.msg)}
async function probe(t,v){const r=await api('/api/probe',{ten:t,vi_du:v});$('probe').textContent=r.sql;$('probe').scrollIntoView()}
let CSV=null;
async function doOcrTable(){const fs=[...$('timg').files];$('tinfo').textContent='Đang đọc...';
 const imgs=await Promise.all(fs.map(f=>new Promise(r=>{const fr=new FileReader();fr.onload=()=>r(fr.result.split(',')[1]);fr.readAsDataURL(f)})));
 const r=await api('/api/ocrtable',{imgs});if(r.error){$('tinfo').textContent=r.error;return}
 CSV=r.csv;$('tinfo').textContent=r.info;$('repout').innerHTML='<div class="card"><b>Bảng đọc từ ảnh</b><pre>'+esc(r.preview)+'</pre></div>'}
async function doRep(){Q=$('q').value;const r=await api('/api/facts',{bc:$('bc').value,q:Q,csv:CSV});if(r.error)return alert(r.error);FB=r.facts_json;
 $('repout').innerHTML='<div class="card"><b>FACTS</b> <small>'+esc(r.info)+'</small><pre>'+esc(r.facts_md)+'</pre></div>'+
 '<div class="card"><b>Prompt cho Copilot</b> <button onclick="navigator.clipboard.writeText(P)">Copy</button><pre>'+esc(r.pack)+'</pre></div>'+
 '<div class="card"><b>Brief tự động (không AI)</b><pre>'+esc(r.auto)+'</pre></div>';window.P=r.pack}
async function doVerify(){if(!FB)return alert('Tạo FACTS trước');const r=await api('/api/verify',{facts_json:FB,answer:$('ans').value,q:Q});
 const L=$('ans').value.split('\\n').map((x,i)=>(r.bad_lines.includes(i+1)?'<mark style="background:#fcc">'+esc(x)+'</mark>':esc(x))).join('\\n');
 $('vout').innerHTML='<span class="'+(r.ok?'pass':'fail')+'">'+(r.ok?'PASS':'FAIL')+'</span>\\n'+esc(r.report)+'\\n\\n<b>Câu trả lời (dòng lỗi tô đỏ):</b>\\n'+L}
async function doTk(){const r=await api('/api/thietke',{sql:$('tsql').value});
 $('tkout').innerHTML=r.error?'<div class="card fail">'+esc(r.error)+'</div>':'<div class="card"><button onclick="dlMd()">Tải .md</button> <button onclick="dlX()">Tải Excel mẫu</button> <button onclick="dlB()">Tải mẫu BRD</button><pre>'+esc(window._md=r.md)+'</pre></div>';window._x=r.xlsx;window._b=r.brd}
function dlX(){const a=document.createElement("a");a.href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,"+window._x;a.download="mau_bao_cao.xlsx";a.click()}
async function doDm(){const r=await api('/api/danhmuc',{dir:$('tdir').value});$('dmout').textContent=r.error||r.md}
async function doSo(){const t=$('brd').value.split('\\n').map(x=>x.split('|')[0].trim()).filter(x=>x);
 const r=await api('/api/sobrd',{truong:t,sql:$('tsql').value});$('soout').textContent=r.error||r.text}
function dlB(){const a=document.createElement("a");a.href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,"+window._b;a.download="mau_brd.xlsx";a.click()}
function dlMd(){dl(window._md,"thiet_ke.md")}
async function doDc(){const r=await api('/api/doichieu',{th:$('th').value,ct:$('ct').value});
 $('dcout').textContent=r.error||r.text;$('dcout').className=r.error||!r.ok?'fail':'pass'}
let M=[];const TT=['OK','Sai – sửa lại','Đã xác nhận trước','Lấy từ BC01','Nháp – cần xác nhận','Ngoài BC01 – cần JOIN thêm','Chưa tìm được'];
const MAU={'OK':'#a9d08e','Đã xác nhận trước':'#c6e0b4','Lấy từ BC01':'#e2efda','Nháp – cần xác nhận':'#fff2cc','Ngoài BC01 – cần JOIN thêm':'#fce4d6','Chưa tìm được':'#f8cbad','Sai – sửa lại':'#f4b6b6'};
async function doMp(){$('mtk').textContent='Đang lập...';const r=await api('/api/mapping',{brd:$('mbrd').value,sql:$('msql').value});
 if(r.error){$('mtk').textContent='';$('mpout').innerHTML='<div class="card fail">'+esc(r.error)+'</div>';return}M=r.rows;veMp()}
function veMp(){const dem={};M.forEach(r=>dem[r.trang_thai]=(dem[r.trang_thai]||0)+1);
 $('mtk').innerHTML=Object.entries(dem).map(([k,v])=>'<span style="background:'+(MAU[k]||'#fff')+';padding:2px 6px;border-radius:3px">'+esc(k)+': '+v+'</span>').join(' ');
 const H=['STT','TRƯỜNG TRONG BRD','TÊN BẢNG','TÊN CỘT','CỘT TRONG SCRIPT (ALIAS)','BIỂU THỨC / CÔNG THỨC','KIỂU DỮ LIỆU','TRẠNG THÁI MAP','GHI CHÚ'];
 let h='<div class="card"><button onclick="duyetHet()">Duyệt tất cả = OK</button> &nbsp; Mã báo cáo <input id="mbc" size="8" value="BC05"> <button class="pri" onclick="luuMp()">Lưu dòng OK vào từ điển</button> <button onclick="xlMp()">Tải Excel MAP</button> <button onclick="xoaTd()">Xóa từ điển (làm lại demo)</button> <span id="mmsg"></span>'+
 '<table style="border-collapse:collapse;margin-top:8px;font-size:13px;width:100%"><tr>'+H.map(x=>'<th style="background:#305496;color:#fff;padding:4px;border:1px solid #ccc">'+x+'</th>').join('')+'</tr>';
 M.forEach((r,i)=>{const td=(v,k)=>'<td style="border:1px solid #ddd;padding:4px;vertical-align:top;white-space:pre-wrap"'+(k?' contenteditable oninput="M['+i+'].'+k+'=this.innerText"':'')+'>'+esc(v||'')+'</td>';
  h+='<tr>'+td(i+1)+td(r.truong)+td(r.bang)+td(r.cot)+td(r.cot_bc01,'cot_bc01')+td(r.cong_thuc,'cong_thuc')+td(r.kieu)+
  '<td style="border:1px solid #ddd;padding:4px;background:'+(MAU[r.trang_thai]||'#fff')+'"><select onchange="M['+i+'].trang_thai=this.value;veMp()">'+
  (TT.includes(r.trang_thai)?TT:[r.trang_thai,...TT]).map(t=>'<option'+(t==r.trang_thai?' selected':'')+'>'+esc(t)+'</option>').join('')+'</select></td>'+
  td([r.cach_tinh?'BRD: '+r.cach_tinh:'',r.ghi_chu].filter(x=>x).join('; '))+'</tr>'});
 $('mpout').innerHTML=h+'</table><small>Sửa trực tiếp ô ALIAS / CÔNG THỨC nếu cần. Chọn OK cho dòng đúng rồi bấm Lưu: lần lập MAP sau các trường này tự điền "Đã xác nhận trước".</small></div>'}
function duyetHet(){M.forEach(r=>r.trang_thai='OK');veMp()}
async function luuMp(){const r=await api('/api/mapluu',{rows:M,bc:$('mbc').value});$('mmsg').textContent=r.error||r.msg}
async function xoaTd(){const r=await api('/api/mapxoa',{});$('mmsg').textContent=r.error||r.msg}
async function xlMp(){const r=await api('/api/mapexcel',{rows:M});if(r.error)return alert(r.error);
 const a=document.createElement("a");a.href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,"+r.xlsx;a.download="map.xlsx";a.click()}
fetch('/api/vidu').then(r=>r.json()).then(v=>{$('mbrd').value=v.brd;$('msql').value=v.bc01;$('tsql').value=v.sql;$('th').value=v.th;$('ct').value=v.ct});
fetch('/api/reports').then(r=>r.json()).then(l=>$('bc').innerHTML=l.map(x=>'<option>'+x+'</option>').join(''));
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    db_path = str(DEFAULT_DB)

    def _send(self, obj, ctype="application/json"):
        body = obj.encode() if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/api/vidu":
            import yaml
            v = ROOT / "colfinder"
            brd = yaml.safe_load((v / "vi_du_mapping/brd.yaml").read_text(encoding="utf-8"))
            return self._send({"brd": "\n".join(f["ten"] + (" | " + f["cach_tinh"] if f.get("cach_tinh") else "") for f in brd),
                               "bc01": (v / "vi_du_mapping/bc01_general.sql").read_text(encoding="utf-8"),
                               "sql": (v / "vi_du_sql/bc_yeu_cau.sql").read_text(encoding="utf-8"),
                               "th": (v / "vi_du_doi_chieu/tong_hop.csv").read_text(encoding="utf-8"),
                               "ct": (v / "vi_du_doi_chieu/chi_tiet.csv").read_text(encoding="utf-8")})
        if self.path == "/api/reports":
            return self._send(list(load_config()))
        self._send(PAGE, "text/html")

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        try:
            self._send(getattr(self, "api_" + self.path.split("/")[-1])(d))
        except Exception as e:  # trả lỗi rõ ràng cho giao diện
            self._send({"error": str(e)})

    def _m(self):
        db = catalog.connect(self.db_path)
        m = Matcher()
        m.know = sqllearn.load_knowledge(db)
        return db, m, catalog.load_all(db)

    def api_mapping(self, d):
        from colfinder import mapping as mp
        brd = []
        for line in d["brd"].splitlines():
            ten, _, ct = line.partition("|")
            if ten.strip():
                brd.append({"ten": ten.strip(), "cach_tinh": ct.strip()})
        if not brd or not d["sql"].strip():
            return {"error": "Cần nhập danh sách trường BRD và SQL BC01."}
        db, m, cols = self._m()
        return {"rows": mp.lap_map(brd, d["sql"], mp.nap_tu_dien(db), cols, m if cols else None)}

    def api_mapluu(self, d):
        from colfinder import mapping as mp
        if not d.get("bc", "").strip():
            return {"error": "Nhập mã báo cáo (vd BC05)."}
        n = mp.luu_tu_dien(catalog.connect(self.db_path), d["rows"], d["bc"].strip())
        return {"msg": f"Đã lưu {n} trường đã duyệt vào từ điển mapping. Bấm Lập MAP lại để thấy tự điền."}

    def api_mapxoa(self, d):
        from colfinder import mapping as mp
        db = catalog.connect(self.db_path)
        db.execute(mp.SCHEMA)
        n = db.execute("DELETE FROM map_xac_nhan").rowcount
        db.commit()
        return {"msg": f"Đã xóa {n} trường khỏi từ điển mapping."}

    def api_mapexcel(self, d):
        import base64
        import tempfile

        from colfinder import mapping as mp
        with tempfile.TemporaryDirectory() as t:
            mp.xuat_excel(d["rows"], t + "/map.xlsx")
            return {"xlsx": base64.b64encode(open(t + "/map.xlsx", "rb").read()).decode()}

    def api_thietke(self, d):
        from colfinder import thietke
        import base64
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            x = thietke.xuat_excel(d["sql"], t + "/mau.xlsx")
            b64 = base64.b64encode(open(x, "rb").read()).decode()
            y = thietke.mau_brd(d["sql"], t + "/brd.xlsx")
            brd = base64.b64encode(open(y, "rb").read()).decode()
        return {"md": thietke.markdown(d["sql"]), "xlsx": b64, "brd": brd}

    def api_sobrd(self, d):
        from colfinder import thietke
        gy = {}
        return {"text": thietke.so_brd_text(*thietke.so_brd(d["truong"], d["sql"], gy), gy)}

    def api_danhmuc(self, d):
        from pathlib import Path

        from colfinder import thietke
        if not Path(d["dir"]).is_dir():
            return {"error": "Không thấy thư mục: " + d["dir"]}
        return {"md": thietke.danh_muc(d["dir"])}

    def api_doichieu(self, d):
        import io

        import pandas as pd
        from colfinder import thietke
        kq = thietke.doi_chieu(pd.read_csv(io.StringIO(d["th"])), pd.read_csv(io.StringIO(d["ct"])))
        return {"ok": not kq[2], "text": thietke.doi_chieu_text(*kq), "loi": kq[2]}

    def api_lienbc(self, d):
        import pandas as pd
        from analyst.lienbc import chi_nhanh_nong
        rd = lambda n: pd.read_csv(ROOT / f"data/sample/{n}.csv", encoding="utf-8-sig", dtype={"KY": str})
        from analyst.lienbc import factbook, pack
        a, b = rd("BC01"), rd("BC01A")
        fb = factbook(a, b)
        return {"facts": chi_nhanh_nong(a, b)[1], "facts_json": fb.to_json(), "facts_md": fb.to_markdown(),
                "pack": pack(a, b, cau_hoi=d.get("q") or None)}

    def api_map(self, d):
        db, m, cols = self._m()
        out, tables = m.map_brd(d["fields"], cols, _learned(db), 3)
        clean = {f: [{"ref": x["ref"], "score": x["score"], "why": x["why"]} for x in v] for f, v in out.items()}
        warn = ""
        if len(tables) > 1 and tables[1][1] >= 0.85 * tables[0][1]:
            warn = sqlgen.cooccur([t for t, _ in tables[:2]], d["fields"], None, m.full)
        return {"out": clean, "tables": [[".".join(t), round(s, 1)] for t, s in tables],
                "sql": sqldraft.draft(out, tables, cols, m.know), "warn": warn}

    def api_ocr(self, d):
        import base64
        import tempfile
        from colfinder.ocr import read_image
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(base64.b64decode(d["b64"]))
        return {"fields": read_image(f.name)}

    def api_confirm(self, d):
        db, _, _ = self._m()
        catalog.confirm(db, d["ten"], d["ref"])
        return {"msg": f"Đã lưu '{d['ten']}' -> {d['ref']}"}

    def api_probe(self, d):
        db, m, cols = self._m()
        rk = m.rank(d["ten"], cols, d["vi_du"], _learned(db), 10)
        sql = sqlgen.probe(d["vi_du"], [x["ref"] for x in rk]) if rk else "-- Không có ứng viên."
        for x in rk[:3]:
            if any("cột mã" in w for w in x["why"]):  # form hiện nhãn, DB lưu mã
                sql += f"\n\n-- {x['ref']} là cột mã: SQL trên sẽ không thấy nhãn. Dùng thêm:\n"
                sql += sqlgen.probe_code(d["vi_du"], x["ref"], [x["ref"].split(".")[0]])
        return {"sql": sql}

    def api_ocrtable(self, d):
        import base64
        import tempfile
        from colfinder.ocr_table import merge_pages, read_table, to_frame
        pages, issues = [], []
        for b in d["imgs"]:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                f.write(base64.b64decode(b))
            df, iss = to_frame(read_table(f.name))
            pages.append(df)
            issues += iss
        df, dropped = merge_pages(pages)
        out = ROOT / "out" / "ocr_bang.csv"
        out.parent.mkdir(exist_ok=True)
        df.to_csv(out, index=False, encoding="utf-8-sig")
        info = f"{len(df)} dòng x {len(df.columns)} cột; chồng lấn bỏ {dropped}; {len(issues)} ô cần soát lại"
        return {"csv": str(out), "info": info, "preview": df.head(15).to_string()}

    def api_facts(self, d):
        spec = get_spec(d["bc"])
        df = load(spec, d.get("csv"))
        q = (d.get("q") or "").strip() or None
        loc, ky, miss = detect_filters(q, df, spec) if q else ({}, None, [])
        fb = build_facts(df, spec, loc, ky, khong_tim_thay=miss, cau_hoi=q)
        return {"facts_json": fb.to_json(), "facts_md": fb.to_markdown(), "pack": build_pack(spec, fb, q),
                "auto": deterministic_brief(fb), "info": f"bộ lọc {fb.bo_loc or 'không'}, kỳ {fb.ky}"}

    def api_verify(self, d):
        fb = FactBook.from_json(d["facts_json"])
        r = verify(d["answer"], fb, d.get("q") or "")
        bad = {ln for ln, _, _ in r["errors"] if ln}
        return {"ok": r["ok"], "report": report(r), "bad_lines": sorted(bad)}


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"Mở http://127.0.0.1:{port}  (Ctrl+C để dừng)")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
