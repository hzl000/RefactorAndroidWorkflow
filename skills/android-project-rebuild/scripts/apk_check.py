"""Verify the copied APK using Android SDK Build Tools before committing an archive."""
import datetime,os,re,shutil,subprocess,zipfile
from pathlib import Path

def tool(name):
    for key in ('ANDROID_SDK_ROOT','ANDROID_HOME',None):
        root=os.environ.get(key) if key else str(Path.home()/'Library/Android/sdk')
        if not root:
            continue
        candidates=[p for p in (Path(root)/'build-tools').glob('*/'+name)
                    if re.fullmatch(r'\d+(?:\.\d+)*',p.parent.name)]
        if candidates:
            return str(max(candidates,key=lambda p:tuple(map(int,p.parent.name.split('.')))))
    result=shutil.which(name)
    if not result:
        raise ValueError('找不到 Android SDK Build Tools 中的 '+name)
    return result

def metadata(version,built):
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:[-+][\w.-]+)? \([1-9]\d*\)',version):
        raise ValueError('版本应使用 versionName (versionCode)，如 1.0.0 (1)')
    dt=datetime.datetime.fromisoformat(built.replace('Z','+00:00'))
    if dt.tzinfo is None or not re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}',built):
        raise ValueError('构建时间使用带时区的 ISO 8601 时间戳')

def check(path,debug,version):
    if not zipfile.is_zipfile(path):
        raise ValueError('不是有效 APK')
    with zipfile.ZipFile(path) as z:
        if not {'AndroidManifest.xml','classes.dex'}<=set(z.namelist()) or z.testzip():
            raise ValueError('APK 内容不完整')
    def execute(*cmd):
        proc=subprocess.run(cmd,text=True,capture_output=True,timeout=120)
        if proc.returncode:
            raise ValueError(Path(cmd[0]).name+' 无法验证 APK')
        return proc.stdout
    info=execute(tool('aapt2'),'dump','badging',str(path))
    pkg=re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'",info,re.M)
    if not pkg or f'{pkg[3]} ({pkg[2]})'!=version:
        raise ValueError('APK 实际版本与记录不一致')
    if ('application-debuggable' in info.splitlines())!=debug:
        raise ValueError('APK 调试标记与交付类型不一致')
    sign=execute(tool('apksigner'),'verify','--print-certs',str(path))
    fingerprints=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})$',sign,re.M)
    if not fingerprints:
        raise ValueError('签名验证失败')
    return pkg[1],sorted(fingerprints)

def verify_payload(folder,data):
    apks=data.get('apks',{'debug':'debug.apk','release':'release.apk'})
    debug,release=apks['debug'],apks.get('release')
    if release in data['files'] and data['files'][debug]==data['files'][release]:
        raise ValueError('不能把同一 APK 当作两种构建')
    identity=check(folder/debug,True,data['version'])
    if release in data['files'] and check(folder/release,False,data['version'])!=identity:
        raise ValueError('两个包的应用标识或签名不同')
