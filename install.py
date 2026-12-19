"""Install missing skills only. No downloads, deletes or overwrites."""
import os,sys,shutil,hashlib,json,tempfile
from pathlib import Path
def fingerprint(d):
    files={}
    for p in d.rglob('*'):
        if p.is_symlink(): raise ValueError('不接受符号链接 '+str(p))
        if p.is_file() and p.name!='.DS_Store' and '__pycache__' not in p.parts and not p.name.startswith('._'):
            files[p.relative_to(d).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return files
def main():
    base=Path(__file__).resolve().parent
    source=base/'skills'
    manifest=json.loads((base/'manifest.json').read_text(encoding='utf8'))
    if source.is_symlink() or len(manifest)!=6 or set(manifest)!={p.name for p in source.iterdir() if p.is_dir()}:
        raise ValueError('目录不完整，请重新解压。')
    for name,files in manifest.items():
        if 'SKILL.md' not in files or (source/name).is_symlink() or fingerprint(source/name)!=files:
            raise ValueError('文件校验失败，请重新解压 '+name)
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--list',action='store_true')
    parser.add_argument('--target',choices=['agents','codex'])
    parser.add_argument('--skill',choices=sorted(manifest))
    opt=parser.parse_args()
    if opt.list:
        print(*manifest,sep='\n')
        return 0
    if not opt.target:parser.error('Choose --target agents or --target codex')
    if opt.skill:manifest={opt.skill:manifest[opt.skill]}
    target=Path.home()/'.agents'/'skills' if opt.target=='agents' else Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex').expanduser()/'skills'
    if not target.is_absolute():raise ValueError('CODEX_HOME 需要是绝对路径')
    print('安装位置',target)
    target.mkdir(parents=True,exist_ok=True)
    conflict=False
    for name,files in manifest.items():
        dst=target/name
        if dst.is_symlink() or dst.exists():
            try: same=not dst.is_symlink() and dst.is_dir() and fingerprint(dst)==files
            except (ValueError,OSError):same=False
            print('已安装' if same else '保留已有版本，跳过',name)
            conflict|=not same
            continue
        with tempfile.TemporaryDirectory(dir=target) as t:
            temp=Path(t)/name
            shutil.copytree(source/name,temp,ignore=shutil.ignore_patterns('._*','.DS_Store','__pycache__'))
            if fingerprint(temp)!=files:raise ValueError('复制校验失败 '+name)
            if os.path.lexists(dst):raise FileExistsError(dst)
            temp.rename(dst)
        print('已安装',name)
    print('请重新加载客户端，并核对技能列表。')
    if sys.version_info<(3,10):print('制作 Word 请另备 Python 3.10 或以上。')
    return 2 if conflict else 0
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('安装中止',e);sys.exit(1)
