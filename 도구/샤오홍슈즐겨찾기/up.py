import json,sys,subprocess,concurrent.futures as cf
b=json.load(open(sys.argv[1])); ids=sys.argv[2].split(',')
assert len(b)==len(ids),(len(b),len(ids))
def go(p):
    num,u=p
    r=subprocess.run(['curl','-s','-o','/dev/null','-w','%{http_code}','-X','POST','-H','Content-Type: image/jpeg','--data-binary',f'@covers/{num}.jpg',f'https://mcp.figma.com/mcp/upload/{u}/submit?scaleMode=FILL&currentPageId=1582%3A2'],capture_output=True,text=True)
    return r.stdout
with cf.ThreadPoolExecutor(8) as ex: res=list(ex.map(go,zip(b,ids)))
from collections import Counter; print(Counter(res))
