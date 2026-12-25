"""Reproducible download of the M5 files from the organizers' public Google Drive folder (linked in the M5-methods README)."""
import sys, pathlib, re, urllib.request, urllib.parse, http.cookiejar, datetime as dt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.common import CFG, RAW, REFERENCE, save, sha256

def fetch(file_id, dest):
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    op.addheaders = [('User-Agent','Mozilla/5.0')]
    r = op.open('https://drive.google.com/uc?export=download&id='+file_id, timeout=120)
    if 'text/html' in r.headers.get('Content-Type',''):            # large file: Google's standard "cannot virus-scan" form
        page = r.read().decode('utf8','ignore')
        action = re.search(r'action="([^"]+)"', page)
        if not action: raise RuntimeError('Unexpected response from Google Drive for '+dest.name)
        fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', page))
        r = op.open(action.group(1).replace('&amp;','&')+'?'+urllib.parse.urlencode(fields), timeout=600)
    tmp = dest.with_name(dest.name+'.part')
    with open(tmp,'wb') as f:
        while (b := r.read(1<<20)): f.write(b)
    tmp.rename(dest)

def main():
    rows = []
    for name, fid in CFG['dataset']['files'].items():
        p = RAW/name
        status = 'already present'
        if not p.exists(): fetch(fid, p); status = 'downloaded'
        rows.append({'file': name, 'bytes': p.stat().st_size, 'sha256': sha256(p), 'status': status,
                     'file_time_utc': dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).isoformat(timespec='seconds')})
        print(status, name, rows[-1]['bytes'], rows[-1]['sha256'][:16], flush=True)
    ref = REFERENCE/'raw_checksums.json'
    if ref.exists():
        import json
        old = {r['file']: r['sha256'] for r in json.loads(ref.read_text())}
        assert all(old[r['file']] == r['sha256'] for r in rows), 'Raw data changed since it was first acquired'
        print('Checksums match the recorded originals')
    else: save(rows, ref)

if __name__ == '__main__': main()
