"""Packt Medien verschlüsselt nach advent/import. Zustand in import-state.json.
python3 pack.py add <quelle> <ziel>        z. B. audio/01.mp3, foto.jpg, bilder/1/k1a.jpg
python3 pack.py cfg <id> '<json>'          Konfig-Operation (einmalig angewendet)
python3 pack.py build                      schreibt advent/import/
"""
import sys, os, json, hashlib, shutil
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
BASE='/home/claude/advent'; REPO='/home/claude/drohnenprotokoll/advent/import'
KEYF=BASE+'/import.key'; STATE=BASE+'/import-state.json'
if not os.path.exists(KEYF): open(KEYF,'w').write(os.urandom(32).hex())
key=bytes.fromhex(open(KEYF).read().strip())
st=json.load(open(STATE)) if os.path.exists(STATE) else {'items':{},'config':[]}
def enc(data):
    iv=os.urandom(12); ct=AESGCM(key).encrypt(iv,data,None)
    return iv+ct[-16:]+ct[:-16]
cmd=sys.argv[1]
if cmd=='add':
    src,ziel=sys.argv[2],sys.argv[3]; data=open(src,'rb').read(); h=hashlib.sha256(data).hexdigest()[:16]
    os.makedirs(BASE+'/import-src',exist_ok=True); shutil.copy(src,BASE+'/import-src/'+h)
    st['items'][ziel]=h; print('add',ziel,h)
elif cmd=='cfg':
    op=json.loads(sys.argv[3]); op['id']=sys.argv[2]
    st['config']=[c for c in st['config'] if c['id']!=op['id']]+[op]; print('cfg',op['id'])
elif cmd=='build':
    os.makedirs(REPO,exist_ok=True)
    want={h+'.bin' for h in st['items'].values()}
    for f in os.listdir(REPO):
        if f!='index.bin' and f not in want: os.remove(os.path.join(REPO,f))
    for ziel,h in st['items'].items():
        out=os.path.join(REPO,h+'.bin')
        if not os.path.exists(out): open(out,'wb').write(enc(open(BASE+'/import-src/'+h,'rb').read()))
    idx={'items':[{'src':h+'.bin','ziel':z,'hash':h} for z,h in st['items'].items()],'config':st['config']}
    open(os.path.join(REPO,'index.bin'),'wb').write(enc(json.dumps(idx).encode()))
    print('build', len(st['items']),'Dateien')
json.dump(st,open(STATE,'w'),indent=1)
