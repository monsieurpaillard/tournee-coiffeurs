import re,sys,html,subprocess,os
src,out=sys.argv[1],sys.argv[2]
h=open(src,encoding='utf-8').read()
ok=0;bad=[]
for tr in re.findall(r'<tr.*?</tr>',h,flags=re.S):
    m=re.search(r'Bouquet\s*(\d+)',tr); im=re.search(r'<img[^>]+src="([^"]+)"',tr)
    if not(m and im): continue
    n=int(m.group(1)); u=html.unescape(im.group(1)); u=re.sub(r'=w\d+-h\d+$','=s1000',u)
    if not u.startswith('https://docs.google.com/'): bad.append((n,'host')); continue
    p=os.path.join(out,f'bouquet-{n:02d}.jpg')
    r=subprocess.run(['curl','-sS','-L','-m','60','-o',p,'-w','%{http_code}',u],capture_output=True,text=True)
    if r.stdout.strip()=='200' and os.path.getsize(p)>5000: ok+=1
    else: bad.append((n,r.stdout,r.stderr[-80:]))
print(ok,'ok',bad)
