import requests, time, re, json

s = requests.Session()
s.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
})

r1 = s.get('https://kns.cnki.net/', timeout=15)
print('Step1 homepage:', r1.status_code, 'cookies:', dict(s.cookies))
time.sleep(2)

search_data = {
    'classid': 'YSTT4HG0',
    'korder': 'SU',
    'kw': '人工智能',
    'dbPrefix': 'CFLS',
    'crossDbcodes': 'CFLS',
    'dbPrefix_O': 'CJFQ,CJRF,CDMD,CCND,BDZK,CPFD,IPFD',
}
r2 = s.post('https://kns.cnki.net/kns8s/defaultresult/index', data=search_data, timeout=20)
print('Step2 POST search:', r2.status_code, 'len:', len(r2.text))

searchid_m = re.search(r"searchid['\"]?\s*[:=]\s*['\"]?([^'\"\s,}&]+)", r2.text)
print('searchid match:', searchid_m.group(1) if searchid_m else 'NOT FOUND')

token_m = re.search(r'name="__RequestVerificationToken".*?value="([^"]+)"', r2.text)
print('CSRF token:', token_m.group(1)[:60] if token_m else 'NOT FOUND')

with open('probe_step2.html', 'w', encoding='utf-8') as f:
    f.write(r2.text)
print('Saved step2 HTML to probe_step2.html')

time.sleep(2)

# Step 3: try brief/grid with proper referer
s.headers.update({'Referer': 'https://kns.cnki.net/kns8s/defaultresult/index'})
r3 = s.post('https://kns.cnki.net/kns8s/brief/grid', data={
    'classid': 'YSTT4HG0',
    'korder': 'SU',
    'kw': '人工智能',
    'dbPrefix': 'CFLS',
    'crossDbcodes': 'CFLS',
    'curpage': '1',
    'pageSize': '20',
}, timeout=20)
print('Step3 grid:', r3.status_code, 'len:', len(r3.text))
print('Grid content (first 1000):', r3.text[:1000])

with open('probe_step3.html', 'w', encoding='utf-8') as f:
    f.write(r3.text)
print('Saved step3 HTML to probe_step3.html')
